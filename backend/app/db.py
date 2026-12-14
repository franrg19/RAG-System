from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # hide_parameters: si falla una consulta SQL, el texto de la pregunta no acaba en los logs
    return create_engine(get_settings().database_url, pool_pre_ping=True, hide_parameters=True)


def nueva_sesion() -> Session:
    return sessionmaker(get_engine(), expire_on_commit=False)()


def get_db() -> Iterator[Session]:
    with nueva_sesion() as db:
        yield db


SesionDB = Annotated[Session, Depends(get_db)]
