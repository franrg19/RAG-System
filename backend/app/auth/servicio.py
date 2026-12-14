"""Contraseñas, sesiones y usuarios."""

import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Sesion, Usuario

log = logging.getLogger("uvicorn.error")

MIN_PASSWORD = 10
MAX_PASSWORD = 128  # evita gastar CPU calculando el hash de textos enormes
MAX_INTENTOS = 5
MINUTOS_BLOQUEO = 15
HORAS_MAXIMAS_SESION = 12  # aunque haya actividad: cubre un turno largo

_hasher = PasswordHasher()  # argon2id
# Se comprueba cuando el usuario no existe, para que la respuesta tarde lo mismo
_HASH_SENUELO = _hasher.hash(secrets.token_hex(16))


class ErrorUsuario(Exception):
    """Operación no permitida. El mensaje se muestra tal cual."""


# --- Contraseñas ---


def hashear(password: str) -> str:
    return _hasher.hash(password)


def _coincide(hash_guardado: str, password: str) -> bool:
    try:
        return _hasher.verify(hash_guardado, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def password_temporal() -> str:
    # Sin caracteres que se confundan al dictarla o copiarla a mano
    return "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(12))


def validar_password(password: str, usuario: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise ErrorUsuario(f"La contraseña debe tener al menos {MIN_PASSWORD} caracteres.")
    if len(password) > MAX_PASSWORD:
        raise ErrorUsuario(f"La contraseña no puede superar los {MAX_PASSWORD} caracteres.")
    if password.strip().lower() == usuario.lower():
        raise ErrorUsuario("La contraseña no puede ser igual que el usuario.")


def _comprobar_password(db: Session, usuario: Usuario, password: str) -> bool:
    """Comprueba la contraseña y lleva la cuenta de fallos. Con el acceso bloqueado, siempre falla.

    Quien llama debe haber bloqueado la fila (FOR UPDATE): si no, varios intentos
    simultáneos podrían saltarse el límite.
    """
    correcta = _coincide(usuario.hash_password, password)
    ahora = datetime.now(UTC)
    if usuario.bloqueado_hasta:
        if usuario.bloqueado_hasta > ahora:
            return False
        usuario.bloqueado_hasta = None
        usuario.intentos_fallidos = 0

    if correcta:
        usuario.intentos_fallidos = 0
        return True

    usuario.intentos_fallidos += 1
    if usuario.intentos_fallidos >= MAX_INTENTOS:
        usuario.bloqueado_hasta = ahora + timedelta(minutes=MINUTOS_BLOQUEO)
        # Si alguien prueba contraseñas desde una sesión abierta, también se queda fuera
        cerrar_todas(db, usuario)
        log.warning("Acceso bloqueado por intentos fallidos: usuario %s", usuario.id)
    return False


# --- Sesiones ---


def _hash_token(token: str) -> str:
    return hmac.new(get_settings().secret_key.encode(), token.encode(), hashlib.sha256).hexdigest()


def iniciar_sesion(db: Session, nombre: str, password: str) -> tuple[Usuario, str] | None:
    """Devuelve el usuario y el token, o None. No distingue el motivo del fallo."""
    usuario = db.scalar(select(Usuario).where(Usuario.usuario == nombre.strip().lower()).with_for_update())
    if usuario is None:
        _coincide(_HASH_SENUELO, password)
        return None
    if not _comprobar_password(db, usuario, password) or not usuario.activo:
        return None
    if _hasher.check_needs_rehash(usuario.hash_password):
        usuario.hash_password = hashear(password)
    return usuario, abrir_sesion(db, usuario)


def abrir_sesion(db: Session, usuario: Usuario) -> str:
    ahora = datetime.now(UTC)
    db.execute(delete(Sesion).where(or_(Sesion.expira_en < ahora, Sesion.ultima_actividad < _limite_inactividad(ahora))))
    token = secrets.token_urlsafe(32)
    db.add(
        Sesion(
            hash_token=_hash_token(token),
            usuario_id=usuario.id,
            creada_en=ahora,
            ultima_actividad=ahora,
            expira_en=ahora + timedelta(hours=HORAS_MAXIMAS_SESION),
        )
    )
    db.flush()
    return token


def usuario_de_sesion(db: Session, token: str) -> Usuario | None:
    """Usuario de una sesión vigente. Cuenta como actividad y renueva el plazo."""
    ahora = datetime.now(UTC)
    fila = db.execute(
        select(Sesion, Usuario)
        .join(Usuario, Usuario.id == Sesion.usuario_id)
        .where(
            Sesion.hash_token == _hash_token(token),
            Sesion.expira_en > ahora,
            Sesion.ultima_actividad > _limite_inactividad(ahora),
            Usuario.activo,
        )
    ).one_or_none()
    if fila is None:
        return None
    sesion, usuario = fila
    sesion.ultima_actividad = ahora
    return usuario


def _limite_inactividad(ahora: datetime) -> datetime:
    return ahora - timedelta(minutes=get_settings().session_timeout_minutes)


def cerrar_sesion(db: Session, token: str) -> None:
    db.execute(delete(Sesion).where(Sesion.hash_token == _hash_token(token)))


def cerrar_todas(db: Session, usuario: Usuario) -> None:
    db.execute(delete(Sesion).where(Sesion.usuario_id == usuario.id))


def cambiar_password(db: Session, usuario: Usuario, actual: str, nueva: str) -> str | None:
    """Cambia la contraseña, cierra todas las sesiones y devuelve el token de una nueva.

    Devuelve None si la contraseña actual no es correcta.
    """
    db.refresh(usuario, with_for_update=True)
    if not _comprobar_password(db, usuario, actual):
        return None
    validar_password(nueva, usuario.usuario)
    if nueva == actual:
        raise ErrorUsuario("La contraseña nueva debe ser distinta de la actual.")
    usuario.hash_password = hashear(nueva)
    usuario.debe_cambiar_password = False
    cerrar_todas(db, usuario)
    return abrir_sesion(db, usuario)


# --- Gestión de usuarios ---


def crear_usuario(db: Session, nombre: str, rol: str) -> tuple[Usuario, str]:
    """Crea un usuario y devuelve su contraseña temporal, que no se podrá volver a consultar."""
    temporal = password_temporal()
    nuevo_id = db.scalar(
        insert(Usuario)
        .values(usuario=nombre.lower(), hash_password=hashear(temporal), rol=rol)
        .on_conflict_do_nothing(index_elements=[Usuario.usuario])
        .returning(Usuario.id)
    )
    if nuevo_id is None:
        raise ErrorUsuario("Ya existe un usuario con ese nombre.")
    return db.get_one(Usuario, nuevo_id), temporal


def resetear_password(db: Session, usuario: Usuario) -> str:
    """Pone una contraseña temporal, desbloquea el acceso y cierra sus sesiones."""
    temporal = password_temporal()
    usuario.hash_password = hashear(temporal)
    usuario.debe_cambiar_password = True
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    cerrar_todas(db, usuario)
    return temporal


def cambiar_estado(db: Session, usuario: Usuario, activo: bool, quien: Usuario) -> None:
    # Evita que el único administrador se quede fuera
    if usuario.id == quien.id and not activo:
        raise ErrorUsuario("No puedes desactivar tu propio usuario.")
    usuario.activo = activo
    if not activo:
        cerrar_todas(db, usuario)


def crear_admin_inicial(db: Session) -> bool:
    """En el primer arranque crea el admin de ADMIN_USER y ADMIN_PASSWORD. Después no hace nada."""
    if db.scalar(select(func.count()).select_from(Usuario).where(Usuario.rol == "admin")):
        return False
    ajustes = get_settings()
    nombre = ajustes.admin_user.strip().lower()
    if not nombre or not ajustes.admin_password:
        raise RuntimeError("Configura ADMIN_USER y ADMIN_PASSWORD en el .env para crear el primer administrador.")
    try:
        validar_password(ajustes.admin_password, nombre)
    except ErrorUsuario as e:
        raise RuntimeError(f"ADMIN_PASSWORD no es válida. {e}") from e
    db.execute(
        insert(Usuario)
        .values(usuario=nombre, hash_password=hashear(ajustes.admin_password), rol="admin")
        .on_conflict_do_nothing(index_elements=[Usuario.usuario])
    )
    return True
