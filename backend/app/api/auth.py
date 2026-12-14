from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import BaseModel, Field

from app.auth import servicio
from app.auth.dependencias import COOKIE, UsuarioConSesion
from app.config import get_settings
from app.db import SesionDB
from app.models import Usuario

router = APIRouter(prefix="/api/auth")

# El límite solo evita textos enormes; las reglas de la contraseña las valida el servicio
Password = Annotated[str, Field(max_length=1000)]


class Credenciales(BaseModel):
    usuario: Annotated[str, Field(max_length=200)]
    password: Password


class CambioPassword(BaseModel):
    actual: Password
    nueva: Password


class DatosSesion(BaseModel):
    usuario: str
    rol: str
    debe_cambiar_password: bool
    minutos_inactividad: int


def _datos(usuario: Usuario) -> DatosSesion:
    return DatosSesion(
        usuario=usuario.usuario,
        rol=usuario.rol,
        debe_cambiar_password=usuario.debe_cambiar_password,
        minutos_inactividad=get_settings().session_timeout_minutes,
    )


# Secure: los navegadores la aceptan sin HTTPS solo en localhost.
_ATRIBUTOS = {"httponly": True, "secure": True, "samesite": "strict", "path": "/api"}


@router.post("/login")
def login(credenciales: Credenciales, respuesta: Response, db: SesionDB) -> DatosSesion:
    resultado = servicio.iniciar_sesion(db, credenciales.usuario, credenciales.password)
    db.commit()  # también si falla: hay que guardar el intento
    if resultado is None:
        raise HTTPException(401, "Usuario o contraseña incorrectos")
    usuario, token = resultado
    respuesta.set_cookie(COOKIE, token, **_ATRIBUTOS)
    return _datos(usuario)


@router.post("/logout", status_code=204)
def logout(respuesta: Response, db: SesionDB, sesion: Annotated[str | None, Cookie()] = None) -> None:
    if sesion:
        servicio.cerrar_sesion(db, sesion)
        db.commit()
    respuesta.delete_cookie(COOKIE, **_ATRIBUTOS)


@router.get("/yo")
def yo(usuario: UsuarioConSesion) -> DatosSesion:
    return _datos(usuario)


@router.post("/cambiar-password")
def cambiar_password(
    cambio: CambioPassword, respuesta: Response, db: SesionDB, usuario: UsuarioConSesion
) -> DatosSesion:
    token = servicio.cambiar_password(db, usuario, cambio.actual, cambio.nueva)
    db.commit()
    if token is None:
        raise HTTPException(400, "La contraseña actual no es correcta.")
    respuesta.set_cookie(COOKIE, token, **_ATRIBUTOS)
    return _datos(usuario)
