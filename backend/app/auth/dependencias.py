from typing import Annotated

from fastapi import Cookie, Depends, HTTPException

from app.auth.servicio import usuario_de_sesion
from app.db import SesionDB
from app.models import Usuario

COOKIE = "sesion"


def usuario_con_sesion(db: SesionDB, sesion: Annotated[str | None, Cookie()] = None) -> Usuario:
    """Sesión vigente, aunque falte cambiar la contraseña temporal."""
    usuario = usuario_de_sesion(db, sesion) if sesion else None
    if usuario is None:
        raise HTTPException(401, "Tu sesión ha caducado. Vuelve a entrar.")
    db.commit()  # guarda la actividad aunque la petición falle después
    return usuario


def usuario_actual(usuario: Annotated[Usuario, Depends(usuario_con_sesion)]) -> Usuario:
    if usuario.debe_cambiar_password:
        raise HTTPException(403, "Debes cambiar la contraseña antes de continuar.")
    return usuario


def solo_admin(usuario: Annotated[Usuario, Depends(usuario_actual)]) -> Usuario:
    if usuario.rol != "admin":
        raise HTTPException(403, "No tienes permiso para entrar aquí.")
    return usuario


UsuarioConSesion = Annotated[Usuario, Depends(usuario_con_sesion)]
UsuarioActual = Annotated[Usuario, Depends(usuario_actual)]
Admin = Annotated[Usuario, Depends(solo_admin)]
