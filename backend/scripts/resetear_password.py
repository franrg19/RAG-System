"""Último recurso si ningún administrador puede entrar. Pone una contraseña temporal.

Uso: python -m scripts.resetear_password USUARIO
"""

import sys

from sqlalchemy import select

from app.auth.servicio import resetear_password
from app.db import nueva_sesion
from app.models import Usuario

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m scripts.resetear_password USUARIO")
    with nueva_sesion() as db:
        usuario = db.scalar(select(Usuario).where(Usuario.usuario == sys.argv[1].lower()))
        if usuario is None:
            sys.exit("Ese usuario no existe.")
        temporal = resetear_password(db, usuario)
        db.commit()
        print(f"Contraseña temporal de {usuario.usuario}: {temporal}")
        if not usuario.activo:
            print("Atención: el usuario está desactivado y no podrá entrar hasta que se active.")
