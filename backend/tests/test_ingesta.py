from datetime import date

import pytest
from sqlalchemy import func, select, text

from app.ingesta import servicio
from app.ingesta.extraer import ErrorDocumento
from app.llm_client import ErrorLLM
from app.models import Documento, Especialidad, Fragmento
from scripts.cargar_ejemplos import cargar

pytestmark = pytest.mark.usefixtures("embeddings_falsos")


def crear(db, contenido="Horario: de 9 a 20.", especialidad=None):
    return servicio.crear_documento(
        db,
        titulo="Horario",
        nombre_archivo="horario.txt",
        contenido=contenido.encode(),
        categoria="horarios_agenda",
        fecha_actualizacion=date(2026, 1, 1),
        especialidad=especialidad,
    )


def textos(db):
    return list(db.scalars(select(Fragmento.texto)))


def test_carga_los_ejemplos_una_sola_vez(db):
    documentos = cargar(db)
    assert len(documentos) == 6
    assert sorted(d.ambito for d in documentos) == ["Dermatología"] * 2 + ["General"] * 2 + ["Traumatología"] * 2
    assert all(d.fragmentos for d in documentos)
    assert cargar(db) == []


def test_reemplazar_elimina_los_fragmentos_anteriores(db):
    documento = crear(db, "Horario antiguo")
    servicio.reemplazar_archivo(
        db,
        documento,
        nombre_archivo="nuevo.txt",
        contenido=b"Horario nuevo",
        fecha_actualizacion=date(2026, 2, 1),
    )
    db.commit()
    assert textos(db) == ["Horario nuevo"]
    assert documento.fecha_actualizacion == date(2026, 2, 1)


def test_si_fallan_los_embeddings_se_conserva_la_version_anterior(db, monkeypatch):
    documento = crear(db, "Horario antiguo")
    db.commit()

    def fallar(_):
        raise ErrorLLM("sin conexión")

    monkeypatch.setattr(servicio, "generar_embeddings", fallar)
    with pytest.raises(ErrorLLM):
        servicio.reemplazar_archivo(
            db, documento, nombre_archivo="n.txt", contenido=b"Nuevo", fecha_actualizacion=date(2026, 2, 1)
        )
    db.rollback()
    assert textos(db) == ["Horario antiguo"]
    assert db.scalar(select(Documento.archivo)) == b"Horario antiguo"


def test_borrar_elimina_los_fragmentos_en_cascada(db):
    servicio.borrar_documento(db, crear(db))
    db.commit()
    assert db.scalar(select(func.count()).select_from(Fragmento)) == 0


def test_archivo_repetido_solo_se_admite_en_otro_ambito(db):
    crear(db)
    with pytest.raises(ErrorDocumento, match="ya está subido"):
        crear(db)
    dermatologia = Especialidad(nombre="Dermatología")
    db.add(dermatologia)
    db.flush()
    crear(db, especialidad=dermatologia)


def test_avisa_si_cambia_el_modelo_y_reindexar_lo_corrige(db, monkeypatch):
    documento = crear(db)
    assert servicio.estado_indice(db).aviso is None

    nuevo = servicio.get_settings().model_copy(update={"embedding_model": "otro/modelo"})
    monkeypatch.setattr(servicio, "get_settings", lambda: nuevo)
    assert "reindexar" in servicio.estado_indice(db).aviso

    servicio.reindexar(db, documento)
    assert servicio.estado_indice(db).aviso is None


@pytest.mark.parametrize(
    ("configuracion", "busqueda"),
    [
        ("literal_clinica", "pena"),  # sin la ñ
        ("literal_clinica", "PEÑA"),
        ("literal_clinica", "inigo zubiaurre"),
        ("literal_clinica", "mediterra"),
        ("es_clinica", "cancelar"),  # el documento dice «cancelación» y «cancelar»
        ("es_clinica", "ecografia"),  # el documento dice «ecografías»
    ],
)
def test_el_indice_de_texto_ignora_acentos_y_plurales(db, configuracion, busqueda):
    cargar(db)
    consulta = text(f"SELECT count(*) FROM fragmentos WHERE tsv @@ plainto_tsquery('{configuracion}', :q)")
    assert db.scalar(consulta, {"q": busqueda}) > 0
