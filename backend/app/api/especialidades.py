from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import func, select, update

from app.auth.dependencias import Admin
from app.db import SesionDB
from app.ingesta.servicio import renombrar_especialidad
from app.models import Consulta, Documento, Especialidad

router = APIRouter(prefix="/api/admin/especialidades")

Nombre = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60, pattern=r'^[^"<>\n]+$')]
# Se confundirían con las opciones fijas de la aplicación
RESERVADOS = ("general", "todas")


class NuevaEspecialidad(BaseModel):
    nombre: Nombre


class CambioEspecialidad(BaseModel):
    nombre: Nombre | None = None
    activa: bool | None = None


class DatosEspecialidad(BaseModel):
    id: int
    nombre: str
    activa: bool
    documentos: int


def _datos(db: SesionDB, e: Especialidad) -> DatosEspecialidad:
    total = db.scalar(select(func.count()).select_from(Documento).where(Documento.especialidad_id == e.id))
    return DatosEspecialidad(id=e.id, nombre=e.nombre, activa=e.activa, documentos=total)


def _buscar(db: SesionDB, especialidad_id: int) -> Especialidad:
    especialidad = db.get(Especialidad, especialidad_id, with_for_update=True)
    if especialidad is None:
        raise HTTPException(404, "Esa especialidad no existe. Actualiza la página.")
    return especialidad


def _comprobar_nombre(db: SesionDB, nombre: str, propia: int | None = None) -> None:
    if nombre.lower() in RESERVADOS:
        raise HTTPException(400, f"«{nombre}» es un nombre reservado. Elige otro.")
    repetida = select(Especialidad.id).where(
        func.lower(Especialidad.nombre) == nombre.lower(), Especialidad.id.is_distinct_from(propia)
    )
    if db.scalar(repetida):
        raise HTTPException(400, "Ya existe una especialidad con ese nombre.")


@router.get("")
def listar(db: SesionDB, _: Admin) -> list[DatosEspecialidad]:
    filas = db.execute(
        select(Especialidad, func.count(Documento.id))
        .outerjoin(Documento, Documento.especialidad_id == Especialidad.id)
        .group_by(Especialidad.id)
        .order_by(func.lower(Especialidad.nombre))
    )
    return [DatosEspecialidad(id=e.id, nombre=e.nombre, activa=e.activa, documentos=n) for e, n in filas]


@router.post("", status_code=201)
def crear(nueva: NuevaEspecialidad, db: SesionDB, _: Admin) -> DatosEspecialidad:
    _comprobar_nombre(db, nueva.nombre)
    especialidad = Especialidad(nombre=nueva.nombre, activa=True)
    db.add(especialidad)
    db.commit()
    return _datos(db, especialidad)


@router.patch("/{especialidad_id}")
def cambiar(especialidad_id: int, cambio: CambioEspecialidad, db: SesionDB, _: Admin) -> DatosEspecialidad:
    especialidad = _buscar(db, especialidad_id)
    if cambio.activa is not None:
        especialidad.activa = cambio.activa
    if cambio.nombre is not None:
        _comprobar_nombre(db, cambio.nombre, especialidad.id)
        renombrar_especialidad(db, especialidad, cambio.nombre)
    db.commit()
    return _datos(db, especialidad)


@router.delete("/{especialidad_id}", status_code=204)
def borrar(especialidad_id: int, db: SesionDB, _: Admin) -> None:
    especialidad = _buscar(db, especialidad_id)
    documentos = _datos(db, especialidad).documentos
    if documentos:
        raise HTTPException(
            400,
            f"«{especialidad.nombre}» tiene documentos ({documentos}). "
            "Bórralos o cámbialos de especialidad antes de borrarla.",
        )
    # Las preguntas del historial se conservan, ya sin especialidad
    db.execute(update(Consulta).where(Consulta.especialidad_id == especialidad.id).values(especialidad_id=None))
    db.delete(especialidad)
    db.commit()
