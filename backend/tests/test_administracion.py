import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.ingesta import servicio
from app.llm_client import ErrorLLM
from app.models import Consulta, Documento, Especialidad, Feedback, Fragmento, Usuario

pytestmark = pytest.mark.usefixtures("embeddings_falsos")

RUTA = "/api/admin/documentos"


@pytest.fixture
def admin(entrar):
    return entrar("admin")


@pytest.fixture
def derma(db):
    especialidad = Especialidad(nombre="Dermatología")
    db.add(especialidad)
    db.commit()
    return especialidad


def subir(admin, contenido="Abrimos de 9 a 20.", nombre="Horario de verano.txt", **campos):
    datos = {
        "titulo": "Horario",
        "categoria": "horarios_agenda",
        "fecha_actualizacion": "2026-01-15",
        "ambito": "general",
    } | campos
    return admin.post(RUTA, data=datos, files={"archivo": (nombre, contenido.encode())})


def contextos(db):
    return list(db.scalars(select(Fragmento.contexto)))


# --- Documentos ---


def test_subir_listar_descargar_y_borrar(admin, db):
    r = subir(admin)
    assert r.status_code == 201
    documento = r.json()
    assert (documento["especialidad"], documento["nombre_archivo"]) == ("General", "Horario de verano.txt")
    assert [d["id"] for d in admin.get(RUTA).json()] == [documento["id"]]

    descarga = admin.get(f"{RUTA}/{documento['id']}/archivo")
    assert descarga.content.decode() == "Abrimos de 9 a 20."
    assert descarga.headers["content-disposition"].startswith("attachment")

    assert admin.delete(f"{RUTA}/{documento['id']}").status_code == 204
    assert admin.get(RUTA).json() == []
    assert db.scalar(select(func.count()).select_from(Fragmento)) == 0
    assert admin.delete(f"{RUTA}/{documento['id']}").status_code == 404


@pytest.mark.parametrize(
    ("campos", "estado", "mensaje"),
    [
        ({"nombre": "foto.jpg"}, 400, "Formato no admitido"),
        ({"contenido": "  "}, 400, "no contiene texto"),
        ({"contenido": "Paciente con DNI 12345678Z"}, 400, "DNI o NIE"),
        ({"ambito": "999999"}, 404, "especialidad"),
        ({"ambito": ""}, 422, "ambito"),
        ({"categoria": "otra"}, 422, "categoria"),
        ({"titulo": " "}, 422, "titulo"),
    ],
)
def test_subidas_rechazadas(admin, db, campos, estado, mensaje):
    r = subir(admin, **campos)
    assert r.status_code == estado
    assert mensaje in r.json()["detail"]
    assert db.scalar(select(func.count()).select_from(Documento)) == 0


def test_los_telefonos_y_emails_del_negocio_se_admiten(admin):
    assert subir(admin, "Citas: 912 345 678, citas@clinica.es").status_code == 201


def test_archivo_demasiado_grande(admin, monkeypatch):
    monkeypatch.setattr(servicio, "MAX_BYTES", 10)
    r = subir(admin)
    assert r.status_code == 400 and "20 MB" in r.json()["detail"]


def test_editar_etiquetas_actualiza_el_indice(admin, db, derma):
    documento = subir(admin).json()
    cambios = {
        "titulo": "Horario de consulta",
        "especialidad_id": derma.id,
        "categoria": "citas",
        "fecha_actualizacion": "2026-03-01",
    }
    r = admin.patch(f"{RUTA}/{documento['id']}", json=cambios)
    assert r.status_code == 200
    assert cambios.items() <= r.json().items()
    assert contextos(db) == ["Horario de consulta · Dermatología"]


def test_cambiar_solo_la_fecha_no_llama_a_la_ia(admin, monkeypatch):
    documento = subir(admin).json()

    def prohibido(_):
        raise AssertionError("no hace falta reindexar")

    monkeypatch.setattr(servicio, "generar_embeddings", prohibido)
    cambios = {c: documento[c] for c in ("titulo", "especialidad_id", "categoria")}
    r = admin.patch(f"{RUTA}/{documento['id']}", json=cambios | {"fecha_actualizacion": "2026-05-05"})
    assert r.json()["fecha_actualizacion"] == "2026-05-05"


def test_mover_un_documento_donde_ya_esta_ese_archivo(admin, derma):
    subir(admin, titulo="El de Dermatología", ambito=str(derma.id))
    general = subir(admin).json()
    cambios = {c: general[c] for c in ("titulo", "categoria", "fecha_actualizacion")} | {"especialidad_id": derma.id}
    r = admin.patch(f"{RUTA}/{general['id']}", json=cambios)
    assert r.status_code == 400 and "ya está subido como «El de Dermatología»" in r.json()["detail"]


def test_reemplazar(admin, db):
    documento = subir(admin).json()
    r = admin.put(
        f"{RUTA}/{documento['id']}/archivo",
        data={"fecha_actualizacion": "2026-06-01"},
        files={"archivo": ("nuevo.txt", b"Abrimos de 8 a 21.")},
    )
    assert (r.json()["nombre_archivo"], r.json()["fecha_actualizacion"]) == ("nuevo.txt", "2026-06-01")
    assert list(db.scalars(select(Fragmento.texto))) == ["Abrimos de 8 a 21."]


# --- Especialidades ---


def test_crear_especialidad_sin_repetir_ni_usar_nombres_reservados(admin):
    ruta = "/api/admin/especialidades"
    r = admin.post(ruta, json={"nombre": " Cardiología "})
    assert r.status_code == 201
    assert r.json() | {"id": 0} == {"id": 0, "nombre": "Cardiología", "activa": True, "documentos": 0}
    for nombre in ("CARDIOLOGÍA", "General", "todas"):
        assert admin.post(ruta, json={"nombre": nombre}).status_code == 400


def test_renombrar_especialidad_reindexa_sus_documentos(admin, db, derma):
    subir(admin, ambito=str(derma.id))
    subir(admin, "Otro contenido")
    r = admin.patch(f"/api/admin/especialidades/{derma.id}", json={"nombre": "Dermatología y láser"})
    assert (r.json()["nombre"], r.json()["documentos"]) == ("Dermatología y láser", 1)
    assert sorted(contextos(db)) == ["Horario · Dermatología y láser", "Horario · General"]


def test_si_falla_la_ia_no_se_renombra(admin, db, derma, monkeypatch):
    subir(admin, ambito=str(derma.id))

    def fallar(_):
        raise ErrorLLM("Sin conexión con la IA.")

    monkeypatch.setattr(servicio, "generar_embeddings", fallar)
    assert admin.patch(f"/api/admin/especialidades/{derma.id}", json={"nombre": "Otra"}).status_code == 503
    db.rollback()
    db.expire_all()
    assert db.get(Especialidad, derma.id).nombre == "Dermatología"


def test_desactivar_especialidad_la_quita_del_chat(admin, derma):
    r = admin.patch(f"/api/admin/especialidades/{derma.id}", json={"activa": False})
    assert r.json()["activa"] is False
    assert admin.get("/api/especialidades").json() == []
    assert len(admin.get("/api/admin/especialidades").json()) == 1


def test_borrar_especialidad_solo_sin_documentos(admin, db, derma):
    ruta = f"/api/admin/especialidades/{derma.id}"
    documento = subir(admin, ambito=str(derma.id)).json()
    r = admin.delete(ruta)
    assert r.status_code == 400 and "tiene documentos (1)" in r.json()["detail"]

    admin.delete(f"{RUTA}/{documento['id']}")
    consulta = Consulta(
        usuario_id=db.scalar(select(Usuario.id)), pregunta="P", respuesta="R", tipo="respondida", especialidad_id=derma.id
    )
    db.add(consulta)
    db.commit()
    assert admin.delete(ruta).status_code == 204
    assert admin.get("/api/admin/especialidades").json() == []
    db.refresh(consulta)
    assert (consulta.pregunta, consulta.especialidad_id) == ("P", None)
    assert admin.delete(ruta).status_code == 404


# --- Revisión ---


def test_preguntas_sin_respuesta_y_votos_negativos(admin, db, derma):
    usuario = db.scalar(select(Usuario))

    def consulta(pregunta, tipo, voto=None, especialidad_id=None):
        c = Consulta(usuario_id=usuario.id, pregunta=pregunta, respuesta="R", tipo=tipo, especialidad_id=especialidad_id)
        db.add(c)
        db.flush()
        if voto:
            db.add(Feedback(consulta_id=c.id, valor=voto))

    consulta("¿Hay aparcamiento?", "sin_informacion")
    consulta("¿hay aparcamiento?", "sin_informacion")
    consulta("¿Hay aparcamiento?", "sin_informacion", especialidad_id=derma.id)
    consulta("¿Precio?", "respondida", -1)
    consulta("¿Horario?", "respondida", 1)
    db.commit()

    preguntas = admin.get("/api/admin/preguntas-sin-respuesta").json()
    assert {(p["pregunta"].lower(), p["especialidad"], p["veces"]) for p in preguntas} == {
        ("¿hay aparcamiento?", None, 2),
        ("¿hay aparcamiento?", "Dermatología", 1),
    }
    votos = admin.get("/api/admin/feedback").json()
    assert {(v["pregunta"], v["valor"], v["usuario"]) for v in votos} == {
        ("¿Precio?", -1, "usuario.admin"),
        ("¿Horario?", 1, "usuario.admin"),
    }


def test_recepcion_no_entra_en_ninguna_ruta_de_administracion(entrar):
    recepcion = entrar("recepcion")
    rutas = recepcion.get("/openapi.json").json()["paths"]
    admin = [(m, r) for r, metodos in rutas.items() if r.startswith("/api/admin") for m in metodos]
    assert len(admin) >= 15
    for metodo, ruta in admin:
        r = recepcion.request(metodo.upper(), re.sub(r"{\w+}", "1", ruta))
        assert r.status_code == 403, ruta


@pytest.mark.parametrize(
    ("metodo", "ruta", "opciones"),
    [
        ("DELETE", f"{RUTA}/{10**12}", {}),
        ("DELETE", f"{RUTA}/{10**30}", {}),
        ("POST", "/api/admin/especialidades", {"json": {"nombre": "a\x00b"}}),
        ("POST", "/api/auth/login", {"json": {"usuario": "a\x00b", "password": "x"}}),
        ("POST", "/api/ask", {"json": {"pregunta": "hola", "especialidad_id": 10**12}}),
        ("POST", "/api/ask", {"json": {"pregunta": "hola", "preguntas_anteriores": ["hola"] * 4}}),
    ],
)
def test_los_datos_imposibles_no_provocan_errores_internos(admin, metodo, ruta, opciones):
    r = admin.request(metodo, ruta, **opciones)
    assert r.status_code in (404, 422)
    assert isinstance(r.json()["detail"], str)


def test_un_error_inesperado_no_revela_detalles(admin, monkeypatch):
    def fallar(*_):
        raise RuntimeError("detalle interno")

    monkeypatch.setattr(servicio, "borrar_documento", fallar)
    cliente = TestClient(admin.app, base_url="https://localhost", cookies=admin.cookies, raise_server_exceptions=False)
    r = cliente.delete(f"{RUTA}/{subir(admin).json()['id']}")
    assert (r.status_code, r.json()) == (500, {"detail": "Algo ha fallado. Vuelve a intentarlo."})
