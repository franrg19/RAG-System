"""Alta, reemplazo, borrado y reindexado de documentos.

Ninguna función hace commit: lo hace quien llama, de modo que el documento y sus
fragmentos cambian siempre en la misma transacción.
"""

import hashlib
from dataclasses import dataclass
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.consulta.datos_personales import contiene_dni
from app.ingesta.extraer import ErrorDocumento, extraer
from app.ingesta.trocear import trocear
from app.llm_client import generar_embeddings
from app.models import CATEGORIAS, Documento, Especialidad, Fragmento

MAX_BYTES = 20 * 1024 * 1024


@dataclass(frozen=True)
class EstadoIndice:
    modelo_configurado: str
    fragmentos_por_modelo: dict[str, int]

    @property
    def necesita_reindexar(self) -> bool:
        return any(m != self.modelo_configurado for m in self.fragmentos_por_modelo)

    @property
    def aviso(self) -> str | None:
        if not self.necesita_reindexar:
            return None
        return (
            f"Hay documentos indexados con un modelo distinto de {self.modelo_configurado}. "
            "Las búsquedas no serán fiables hasta reindexar: python -m scripts.reindexar"
        )


def estado_indice(db: Session) -> EstadoIndice:
    filas = db.execute(select(Fragmento.modelo_embedding, func.count()).group_by(Fragmento.modelo_embedding))
    return EstadoIndice(get_settings().embedding_model, {modelo: n for modelo, n in filas})


def crear_documento(
    db: Session,
    *,
    titulo: str,
    nombre_archivo: str,
    contenido: bytes,
    categoria: str,
    fecha_actualizacion: date,
    especialidad: Especialidad | None,
) -> Documento:
    if categoria not in CATEGORIAS:
        raise ErrorDocumento(f"Categoría no válida: {categoria}")
    if not titulo.strip():
        raise ErrorDocumento("El documento necesita un título.")
    documento = Documento(
        titulo=titulo.strip(),
        especialidad=especialidad,
        categoria=categoria,
        fecha_actualizacion=fecha_actualizacion,
    )
    _asignar_archivo(db, documento, nombre_archivo, contenido)
    fragmentos = _preparar_fragmentos(documento, revisar=True)
    db.add(documento)
    db.flush()
    _guardar_fragmentos(db, documento, fragmentos)
    return documento


def reemplazar_archivo(
    db: Session, documento: Documento, *, nombre_archivo: str, contenido: bytes, fecha_actualizacion: date
) -> None:
    with db.no_autoflush:
        _asignar_archivo(db, documento, nombre_archivo, contenido)
        documento.fecha_actualizacion = fecha_actualizacion
        fragmentos = _preparar_fragmentos(documento, revisar=True)
    _guardar_fragmentos(db, documento, fragmentos)


def editar_documento(
    db: Session,
    documento: Documento,
    *,
    titulo: str,
    categoria: str,
    fecha_actualizacion: date,
    especialidad: Especialidad | None,
) -> None:
    if categoria not in CATEGORIAS:
        raise ErrorDocumento(f"Categoría no válida: {categoria}")
    if not titulo.strip():
        raise ErrorDocumento("El documento necesita un título.")
    cambia_el_indice = (titulo.strip(), especialidad) != (documento.titulo, documento.especialidad)
    with db.no_autoflush:
        documento.titulo = titulo.strip()
        documento.especialidad = especialidad
        documento.categoria = categoria
        documento.fecha_actualizacion = fecha_actualizacion
        _comprobar_repetido(db, documento)
        fragmentos = _preparar_fragmentos(documento) if cambia_el_indice else None
    if fragmentos is not None:
        _guardar_fragmentos(db, documento, fragmentos)
    db.flush()


def renombrar_especialidad(db: Session, especialidad: Especialidad, nombre: str) -> None:
    """El nombre forma parte del texto indexado de sus documentos: se rehacen todos."""
    if nombre == especialidad.nombre:
        return
    especialidad.nombre = nombre
    db.flush()
    for documento in db.scalars(select(Documento).where(Documento.especialidad_id == especialidad.id)):
        reindexar(db, documento)


def borrar_documento(db: Session, documento: Documento) -> None:
    # Los fragmentos se borran en la base de datos con ON DELETE CASCADE
    db.delete(documento)
    db.flush()


def reindexar(db: Session, documento: Documento) -> int:
    """Rehace los fragmentos desde el archivo guardado. Necesario al cambiar el modelo,
    y también el título o el ámbito, porque forman parte del texto indexado."""
    fragmentos = _preparar_fragmentos(documento)
    _guardar_fragmentos(db, documento, fragmentos)
    return len(fragmentos)


def _asignar_archivo(db: Session, documento: Documento, nombre: str, contenido: bytes) -> None:
    if len(contenido) > MAX_BYTES:
        raise ErrorDocumento("El archivo supera el máximo de 20 MB.")
    documento.nombre_archivo = nombre
    documento.archivo = contenido
    documento.hash_archivo = hashlib.sha256(contenido).hexdigest()
    _comprobar_repetido(db, documento)


def _comprobar_repetido(db: Session, documento: Documento) -> None:
    especialidad_id = documento.especialidad.id if documento.especialidad else None
    with db.no_autoflush:
        repetido = db.scalar(
            select(Documento.titulo).where(
                Documento.hash_archivo == documento.hash_archivo,
                Documento.especialidad_id.is_not_distinct_from(especialidad_id),
                Documento.id.is_distinct_from(documento.id),
            )
        )
    if repetido:
        raise ErrorDocumento(f"Este archivo ya está subido como «{repetido}».")


def _preparar_fragmentos(documento: Documento, revisar: bool = False) -> list[Fragmento]:
    """Extrae, trocea y genera embeddings. No toca la base de datos: si falla, no queda nada a medias."""
    trozos = trocear(extraer(documento.nombre_archivo, documento.archivo))
    if revisar and contiene_dni("\n".join(t.texto for t in trozos)):
        raise ErrorDocumento(
            "El archivo parece contener un DNI o NIE. Aquí solo va información del negocio: "
            "quita los datos de personas y vuelve a subirlo."
        )
    contextos = [
        " · ".join(filter(None, [documento.titulo, documento.ambito, trozo.seccion])) for trozo in trozos
    ]
    vectores = generar_embeddings([f"{c}\n\n{t.texto}" for c, t in zip(contextos, trozos)])
    modelo = get_settings().embedding_model
    return [
        Fragmento(orden=i, contexto=c, texto=t.texto, embedding=v, modelo_embedding=modelo)
        for i, (c, t, v) in enumerate(zip(contextos, trozos, vectores))
    ]


def _guardar_fragmentos(db: Session, documento: Documento, fragmentos: list[Fragmento]) -> None:
    db.execute(delete(Fragmento).where(Fragmento.documento_id == documento.id))
    for fragmento in fragmentos:
        fragmento.documento_id = documento.id
    db.add_all(fragmentos)
    db.flush()
    db.expire(documento, ["fragmentos"])
