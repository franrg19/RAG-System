from datetime import date, datetime
from pathlib import PurePath
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.auth.dependencias import Admin
from app.db import SesionDB
from app.ingesta import servicio
from app.models import CATEGORIAS, Documento, Especialidad

router = APIRouter(prefix="/api/admin/documentos")

Titulo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Categoria = Literal[CATEGORIAS]


class Etiquetas(BaseModel):
    titulo: Titulo
    especialidad_id: int | None  # None = General
    categoria: Categoria
    fecha_actualizacion: date


class DatosDocumento(BaseModel):
    id: int
    titulo: str
    especialidad_id: int | None
    especialidad: str
    categoria: str
    fecha_actualizacion: date
    nombre_archivo: str
    subido_en: datetime


def _datos(d: Documento) -> DatosDocumento:
    return DatosDocumento(
        id=d.id,
        titulo=d.titulo,
        especialidad_id=d.especialidad_id,
        especialidad=d.ambito,
        categoria=d.categoria,
        fecha_actualizacion=d.fecha_actualizacion,
        nombre_archivo=d.nombre_archivo,
        subido_en=d.subido_en,
    )


def _buscar(db: SesionDB, documento_id: int) -> Documento:
    documento = db.get(Documento, documento_id, with_for_update=True)
    if documento is None:
        raise HTTPException(404, "Ese documento ya no existe. Actualiza la página.")
    return documento


def _especialidad(db: SesionDB, especialidad_id: int | None) -> Especialidad | None:
    if especialidad_id is None:
        return None
    especialidad = db.get(Especialidad, especialidad_id)
    if especialidad is None:
        raise HTTPException(404, "Esa especialidad no existe. Actualiza la página.")
    return especialidad


def _leer(archivo: UploadFile) -> tuple[str, bytes]:
    nombre = PurePath((archivo.filename or "").replace("\\", "/")).name[-200:]
    # Un byte de más basta para que el servicio lo rechace sin cargar entero un archivo enorme
    return nombre, archivo.file.read(servicio.MAX_BYTES + 1)


@router.get("")
def listar(db: SesionDB, _: Admin) -> list[DatosDocumento]:
    documentos = db.scalars(select(Documento).options(joinedload(Documento.especialidad)).order_by(Documento.titulo))
    return [_datos(d) for d in documentos]


@router.post("", status_code=201)
def subir(
    db: SesionDB,
    _: Admin,
    archivo: UploadFile,
    titulo: Annotated[Titulo, Form()],
    categoria: Annotated[Categoria, Form()],
    fecha_actualizacion: Annotated[date, Form()],
    ambito: Annotated[Literal["general"] | int, Form(description="«general» o el id de la especialidad")],
) -> DatosDocumento:
    nombre, contenido = _leer(archivo)
    documento = servicio.crear_documento(
        db,
        titulo=titulo,
        nombre_archivo=nombre,
        contenido=contenido,
        categoria=categoria,
        fecha_actualizacion=fecha_actualizacion,
        especialidad=_especialidad(db, None if ambito == "general" else ambito),
    )
    db.commit()
    return _datos(documento)


@router.patch("/{documento_id}")
def editar(documento_id: int, etiquetas: Etiquetas, db: SesionDB, _: Admin) -> DatosDocumento:
    documento = _buscar(db, documento_id)
    servicio.editar_documento(
        db,
        documento,
        titulo=etiquetas.titulo,
        categoria=etiquetas.categoria,
        fecha_actualizacion=etiquetas.fecha_actualizacion,
        especialidad=_especialidad(db, etiquetas.especialidad_id),
    )
    db.commit()
    return _datos(documento)


@router.put("/{documento_id}/archivo")
def reemplazar(
    documento_id: int, db: SesionDB, _: Admin, archivo: UploadFile, fecha_actualizacion: Annotated[date, Form()]
) -> DatosDocumento:
    nombre, contenido = _leer(archivo)
    documento = _buscar(db, documento_id)
    servicio.reemplazar_archivo(
        db, documento, nombre_archivo=nombre, contenido=contenido, fecha_actualizacion=fecha_actualizacion
    )
    db.commit()
    return _datos(documento)


@router.get("/{documento_id}/archivo")
def descargar(documento_id: int, db: SesionDB, _: Admin) -> Response:
    documento = _buscar(db, documento_id)
    return Response(
        documento.archivo,
        media_type="application/octet-stream",
        headers={
            # Siempre como descarga: nunca se abre dentro de la aplicación
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(documento.nombre_archivo, safe='')}",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/{documento_id}", status_code=204)
def borrar(documento_id: int, db: SesionDB, _: Admin) -> None:
    servicio.borrar_documento(db, _buscar(db, documento_id))
    db.commit()
