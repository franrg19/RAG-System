from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from app.auth import servicio
from app.auth.dependencias import Admin
from app.db import SesionDB
from app.models import Usuario

router = APIRouter(prefix="/api/admin/usuarios")

NombreUsuario = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9._@+\-]{3,100}$")
]


class NuevoUsuario(BaseModel):
    usuario: NombreUsuario
    rol: Literal["recepcion", "admin"]


class CambioEstado(BaseModel):
    activo: bool


class DatosUsuario(BaseModel):
    id: int
    usuario: str
    rol: str
    activo: bool
    bloqueado: bool
    debe_cambiar_password: bool
    creado_en: datetime


class ConPasswordTemporal(BaseModel):
    usuario: DatosUsuario
    password_temporal: str


def _datos(u: Usuario) -> DatosUsuario:
    return DatosUsuario(
        id=u.id,
        usuario=u.usuario,
        rol=u.rol,
        activo=u.activo,
        bloqueado=bool(u.bloqueado_hasta and u.bloqueado_hasta > datetime.now(UTC)),
        debe_cambiar_password=u.debe_cambiar_password,
        creado_en=u.creado_en,
    )


def _buscar(db: SesionDB, usuario_id: int) -> Usuario:
    usuario = db.get(Usuario, usuario_id, with_for_update=True)
    if usuario is None:
        raise HTTPException(404, "Ese usuario no existe.")
    return usuario


@router.get("")
def listar(db: SesionDB, _: Admin) -> list[DatosUsuario]:
    return [_datos(u) for u in db.scalars(select(Usuario).order_by(Usuario.usuario))]


@router.post("", status_code=201)
def crear(nuevo: NuevoUsuario, db: SesionDB, _: Admin) -> ConPasswordTemporal:
    usuario, temporal = servicio.crear_usuario(db, nuevo.usuario, nuevo.rol)
    db.commit()
    return ConPasswordTemporal(usuario=_datos(usuario), password_temporal=temporal)


@router.patch("/{usuario_id}")
def cambiar_estado(usuario_id: int, cambio: CambioEstado, db: SesionDB, admin: Admin) -> DatosUsuario:
    usuario = _buscar(db, usuario_id)
    servicio.cambiar_estado(db, usuario, cambio.activo, admin)
    db.commit()
    return _datos(usuario)


@router.post("/{usuario_id}/resetear-password")
def resetear_password(usuario_id: int, db: SesionDB, admin: Admin) -> ConPasswordTemporal:
    if usuario_id == admin.id:
        raise HTTPException(400, "Para cambiar tu propia contraseña usa «Cambiar contraseña».")
    usuario = _buscar(db, usuario_id)
    temporal = servicio.resetear_password(db, usuario)
    db.commit()
    return ConPasswordTemporal(usuario=_datos(usuario), password_temporal=temporal)
