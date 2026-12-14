"""Los tests usan una base de datos aparte (clinica_test) y nunca llaman a OpenRouter."""

import hashlib
import random
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.auth.servicio import hashear
from app.config import get_settings
from app.db import get_db
from app.ingesta import servicio
from app.main import app
from app.models import DIMENSION_EMBEDDING, Usuario

PASSWORD = "contraseña de prueba"


@pytest.fixture(scope="session")
def motor():
    url = make_url(get_settings().database_url)
    with create_engine(url, isolation_level="AUTOCOMMIT").connect() as c:
        c.execute(text("DROP DATABASE IF EXISTS clinica_test WITH (FORCE)"))
        c.execute(text("CREATE DATABASE clinica_test"))
    url_test = url.set(database="clinica_test")
    config = Config(Path(__file__).parents[1] / "alembic.ini")
    config.attributes["url"] = url_test
    command.upgrade(config, "head")
    motor = create_engine(url_test)
    yield motor
    motor.dispose()


@pytest.fixture
def db(motor):
    """Sesión cuyos cambios (commits incluidos) se deshacen al terminar el test."""
    with motor.connect() as conexion:
        transaccion = conexion.begin()
        with Session(conexion, join_transaction_mode="create_savepoint", expire_on_commit=False) as sesion:
            yield sesion
        transaccion.rollback()


def embedding_falso(texto: str) -> list[float]:
    azar = random.Random(hashlib.sha256(texto.encode()).digest())
    return [azar.uniform(-1, 1) for _ in range(DIMENSION_EMBEDDING)]


@pytest.fixture
def embeddings_falsos(monkeypatch):
    monkeypatch.setattr(servicio, "generar_embeddings", lambda textos: [embedding_falso(t) for t in textos])


@pytest.fixture
def navegador(db):
    """Crea navegadores independientes, cada uno con sus cookies."""
    app.dependency_overrides[get_db] = lambda: db
    yield lambda: TestClient(app, base_url="https://localhost")
    app.dependency_overrides.clear()


@pytest.fixture
def crear_usuario(db):
    def crear(nombre: str, rol: str = "recepcion", **campos) -> Usuario:
        usuario = Usuario(
            usuario=nombre, hash_password=hashear(PASSWORD), rol=rol, **({"debe_cambiar_password": False} | campos)
        )
        db.add(usuario)
        db.commit()
        db.refresh(usuario)
        return usuario

    return crear


@pytest.fixture
def entrar(navegador, crear_usuario):
    """Crea un usuario del rol indicado y devuelve un navegador con su sesión abierta."""

    def abrir(rol: str) -> TestClient:
        crear_usuario(f"usuario.{rol}", rol)
        cliente = navegador()
        r = cliente.post("/api/auth/login", json={"usuario": f"usuario.{rol}", "password": PASSWORD})
        assert r.status_code == 200
        return cliente

    return abrir
