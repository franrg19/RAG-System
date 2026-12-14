import json

import pytest
from sqlalchemy import select

from app.api import consultas
from app.consulta import busqueda, responder
from app.consulta.busqueda import fusionar
from app.ingesta import servicio
from app.llm_client import RespuestaLLM
from app.models import Consulta, Especialidad, Feedback
from scripts.cargar_ejemplos import cargar
from tests.conftest import embedding_falso


@pytest.fixture
def datos(db, embeddings_falsos, monkeypatch):
    monkeypatch.setattr(busqueda, "generar_embeddings", lambda textos: [embedding_falso(t) for t in textos])
    cargar(db)
    db.commit()
    return db


@pytest.fixture
def modelo(monkeypatch):
    """Sustituye al LLM. Cita el fragmento cuyo texto contenga `cita`."""
    estado = {"salida": {}, "cita": None, "mensajes": []}

    def generar(mensajes, esquema=None):
        contenido = mensajes[-1]["content"]
        estado["mensajes"].append(contenido)
        numeros = []
        if estado["cita"]:
            trozos = contenido.split("<fragmento numero=")[1:]
            numeros = [int(t.split('"')[1]) for t in trozos if estado["cita"] in t]
            assert numeros, "la búsqueda no ha encontrado el fragmento esperado"
        base = {"tipo": "respondida", "respuesta_directa": "", "detalle": "", "opciones": [], "fragmentos": numeros}
        return RespuestaLLM(json.dumps(base | estado["salida"]), "falso")

    monkeypatch.setattr(responder, "generar_respuesta", generar)
    return estado


@pytest.fixture
def api(datos, entrar):
    return entrar("recepcion")


def especialidad(db, nombre):
    return db.scalar(select(Especialidad).where(Especialidad.nombre == nombre))


# --- Búsqueda ---


def test_rrf_premia_aparecer_en_varias_listas():
    assert fusionar([[1, 2, 3], [4, 2, 5]])[0] == 2


@pytest.mark.parametrize(
    ("consulta", "esperado"),
    [
        ("¿Qué días pasa consulta el Dr. Zubiaurre?", "Zubiaurre"),
        ("que dias pasa consulta la doctora pena", "Peña"),
        ("¿Dónde trabajamos con Asistia Plus?", "Asistia Plus"),
        ("¿Pasa consulta el doctor ARNEDO?", "Arnedo"),
    ],
)
def test_un_nombre_propio_sale_el_primero_en_la_busqueda_de_texto(datos, consulta, esperado):
    ids = busqueda._por_texto(datos, consulta, None)
    assert esperado in busqueda._cargar(datos, ids[:1])[0].texto


def test_el_filtro_excluye_otras_especialidades(datos):
    derma = especialidad(datos, "Dermatología")
    resultados = busqueda.buscar(datos, ["precio ecografía Asistia Plus Zubiaurre"], derma.id, 50)
    assert {r.ambito for r in resultados} == {"General", "Dermatología"}


def test_una_especialidad_desactivada_no_aparece(datos):
    especialidad(datos, "Traumatología").activa = False
    datos.flush()
    resultados = busqueda.buscar(datos, ["ecografía Zubiaurre"], None, 50)
    assert {r.ambito for r in resultados} == {"General", "Dermatología"}


# --- Comprobación de la respuesta ---

SIN_INFORMACION = "No tengo esa información, consulta con"


def preguntar(api, pregunta="¿Cuánto cuesta la primera consulta de dermatología?", **campos):
    return api.post("/api/ask", json={"pregunta": pregunta, **campos})


def test_respuesta_con_fuente_y_registro(api, modelo, datos):
    modelo.update(cita="90 €", salida={"respuesta_directa": "Cuesta 90 €.", "detalle": "Dura 20 minutos."})
    r = preguntar(api).json()
    assert (r["tipo"], r["respuesta_directa"]) == ("respondida", "Cuesta 90 €.")
    assert r["fuentes"][0]["documento"] == "Tarifas y aseguradoras de Dermatología"
    assert r["fuentes"][0]["especialidad"] == "Dermatología"
    assert r["fuentes"][0]["fecha_actualizacion"] == "2026-11-02"

    registro = datos.get(Consulta, r["consulta_id"])
    assert registro.respuesta == "Cuesta 90 €.\n\nDura 20 minutos."
    assert registro.fuentes == r["fuentes"]


@pytest.mark.parametrize(
    ("cita", "salida"),
    [
        (None, {"respuesta_directa": "Cuesta 90 €."}),  # sin fuente
        (None, {"respuesta_directa": "Cuesta 90 €.", "fragmentos": [99, 0, -1]}),  # fuente inexistente
        ("90 €", {"respuesta_directa": "Cuesta 95 €."}),  # precio inventado
        ("90 €", {"respuesta_directa": "Cuesta 90 €.", "detalle": "Se cancela con 72 horas."}),
        ("90 €", {"respuesta_directa": ""}),
        ("90 €", {"tipo": "sin_informacion", "respuesta_directa": "Quizá 90 €."}),
    ],
)
def test_sin_respaldo_dice_que_no_lo_sabe(api, modelo, cita, salida):
    modelo.update(cita=cita, salida=salida)
    r = preguntar(api).json()
    assert r["tipo"] == "sin_informacion"
    assert r["respuesta_directa"].startswith(SIN_INFORMACION)
    assert r["detalle"] == "" and r["fuentes"] == []


def test_una_consulta_clinica_solo_da_la_derivacion(api, modelo):
    modelo.update(
        cita="Extensión 120",
        salida={"tipo": "clinica", "respuesta_directa": "Enfermería, extensión 120.", "detalle": "Que repose."},
    )
    r = preguntar(api, "Le duele la rodilla, ¿qué toma?").json()
    assert r["tipo"] == "clinica"
    assert r["respuesta_directa"] == "Enfermería, extensión 120."
    assert "repose" not in r["detalle"]


def test_la_pregunta_anterior_ayuda_a_buscar(api, modelo):
    modelo.update(cita="110 €", salida={"respuesta_directa": "Cuesta 110 €."})
    r = preguntar(api, "¿Y en traumatología?", preguntas_anteriores=["¿Cuánto cuesta la primera consulta?"])
    assert r.json()["tipo"] == "respondida"


# --- La respuesta cambia según la especialidad ---


@pytest.fixture
def aclaracion(modelo, monkeypatch):
    """El modelo propone un dato por especialidad, cada uno citando el fragmento que contiene `cita`."""

    def proponer(*propuestas):
        def generar(mensajes, esquema=None):
            trozos = mensajes[-1]["content"].split("<fragmento numero=")[1:]
            opciones = [
                {"especialidad": e, "dato": dato, "fragmentos": [int(t.split('"')[1]) for t in trozos if cita in t]}
                for e, dato, cita in propuestas
            ]
            salida = {"tipo": "aclaracion", "respuesta_directa": "Depende. ¿A cuál se refiere?", "detalle": ""}
            return RespuestaLLM(json.dumps(salida | {"opciones": opciones, "fragmentos": []}), "falso")

        monkeypatch.setattr(responder, "generar_respuesta", generar)

    return proponer


def test_aclaracion_con_el_dato_de_cada_especialidad(api, aclaracion, datos):
    aclaracion(("Traumatología", "110 €", "110 €"), ("Dermatología", "90 €", "90 €"))
    r = preguntar(api, "¿Cuánto cuesta la primera consulta?").json()
    assert r["tipo"] == "aclaracion"
    assert [(o["especialidad"], o["dato"]) for o in r["opciones"]] == [
        ("Dermatología", "90 €"),
        ("Traumatología", "110 €"),
    ]
    assert r["opciones"][0]["especialidad_id"] == especialidad(datos, "Dermatología").id
    assert {f["especialidad"] for f in r["fuentes"]} == {"Dermatología", "Traumatología"}
    assert "- Traumatología: 110 €" in datos.get(Consulta, r["consulta_id"]).respuesta


def test_nunca_atribuye_a_una_especialidad_el_dato_de_otra(api, aclaracion):
    aclaracion(("Dermatología", "110 €", "110 €"), ("Traumatología", "110 €", "110 €"), ("Inventada", "1 €", "90 €"))
    r = preguntar(api, "¿Cuánto cuesta la primera consulta?").json()
    assert [(o["especialidad"], o["dato"]) for o in r["opciones"]] == [("Dermatología", ""), ("Traumatología", "110 €")]


def test_aclaracion_sin_opciones_validas(api, aclaracion):
    aclaracion(("Inventada", "90 €", "90 €"))
    assert preguntar(api, "¿Cuánto cuesta la primera consulta?").json()["tipo"] == "sin_informacion"


# --- Especialidades y votos ---


def test_el_selector_solo_ofrece_especialidades_activas(api, datos):
    assert [e["nombre"] for e in api.get("/api/especialidades").json()] == ["Dermatología", "Traumatología"]
    especialidad(datos, "Dermatología").activa = False
    datos.commit()
    assert [e["nombre"] for e in api.get("/api/especialidades").json()] == ["Traumatología"]


def test_votar_cambiar_y_quitar_el_voto(api, modelo, datos):
    modelo.update(cita="90 €", salida={"respuesta_directa": "Cuesta 90 €."})
    ruta = f"/api/consultas/{preguntar(api).json()['consulta_id']}/feedback"

    def votos():
        return datos.scalars(select(Feedback.valor)).all()

    for valor, esperado in ((1, [1]), (-1, [-1]), (None, [])):
        assert api.put(ruta, json={"valor": valor}).status_code == 204
        assert votos() == esperado
    assert api.put(ruta, json={"valor": 5}).status_code == 422


def test_no_se_puede_votar_la_respuesta_de_otra_persona(api, entrar, modelo, datos):
    modelo.update(cita="90 €", salida={"respuesta_directa": "Cuesta 90 €."})
    consulta_id = preguntar(api).json()["consulta_id"]
    assert entrar("admin").put(f"/api/consultas/{consulta_id}/feedback", json={"valor": -1}).status_code == 404
    assert api.put("/api/consultas/999999/feedback", json={"valor": 1}).status_code == 404


# --- Peticiones que no deben llegar al modelo ---


@pytest.mark.parametrize(
    "campos",
    [
        {"pregunta": "¿Cita de 12345678Z?"},
        {"pregunta": "¿Y su cita?", "preguntas_anteriores": ["Llama al 612345678"]},
    ],
)
def test_los_datos_personales_no_llegan_a_la_ia_ni_al_registro(api, datos, monkeypatch, modelo, campos):
    def prohibido(_):
        raise AssertionError("no debe generarse ningún embedding")

    monkeypatch.setattr(busqueda, "generar_embeddings", prohibido)
    r = preguntar(api, **campos)
    assert r.status_code == 400
    assert "datos personales" in r.json()["detail"]
    assert modelo["mensajes"] == []
    assert datos.scalars(select(Consulta)).all() == []


def test_especialidad_desactivada_o_inexistente(api, datos):
    derma = especialidad(datos, "Dermatología")
    derma.activa = False
    datos.commit()
    assert preguntar(api, especialidad_id=derma.id).status_code == 404
    assert preguntar(api, especialidad_id=999999).status_code == 404


def test_no_responde_si_el_indice_es_de_otro_modelo(api, modelo, monkeypatch):
    otro = servicio.get_settings().model_copy(update={"embedding_model": "otro/modelo"})
    monkeypatch.setattr(servicio, "get_settings", lambda: otro)
    assert preguntar(api).status_code == 503
    assert modelo["mensajes"] == []


def test_formato_no_valido_del_modelo(api, monkeypatch):
    monkeypatch.setattr(responder, "generar_respuesta", lambda *a, **k: RespuestaLLM("no es json", "falso"))
    r = preguntar(api)
    assert r.status_code == 503
    assert "Vuelve a intentarlo" in r.json()["detail"]


def test_limite_de_preguntas_por_minuto(api, modelo, monkeypatch):
    monkeypatch.setattr(consultas, "MAX_POR_MINUTO", 2)
    assert [preguntar(api).status_code for _ in range(3)] == [200, 200, 429]
    assert len(modelo["mensajes"]) == 2
