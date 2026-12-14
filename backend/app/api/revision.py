"""Lo que el administrador revisa para mejorar los documentos."""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.consultas import Fuente
from app.auth.dependencias import Admin
from app.db import SesionDB
from app.models import Consulta, Especialidad, Feedback, Usuario

router = APIRouter(prefix="/api/admin")

MAXIMO = 500  # las más recientes


class PreguntaSinRespuesta(BaseModel):
    id: int
    pregunta: str
    especialidad: str | None
    veces: int
    ultima_vez: datetime


class RespuestaNoUtil(BaseModel):
    id: int
    pregunta: str
    respuesta: str
    especialidad: str | None
    fuentes: list[Fuente]
    usuario: str
    fecha: datetime


@router.get("/preguntas-sin-respuesta")
def preguntas_sin_respuesta(db: SesionDB, _: Admin) -> list[PreguntaSinRespuesta]:
    """Las repetidas cuentan como una sola, para ver cuáles hacen más falta."""
    filas = db.execute(
        select(
            func.max(Consulta.id).label("id"),
            func.max(Consulta.pregunta).label("pregunta"),
            Especialidad.nombre.label("especialidad"),
            func.count().label("veces"),
            func.max(Consulta.creada_en).label("ultima_vez"),
        )
        .outerjoin(Especialidad, Especialidad.id == Consulta.especialidad_id)
        .where(Consulta.tipo == "sin_informacion")
        .group_by(func.lower(Consulta.pregunta), Especialidad.nombre)
        .order_by(func.max(Consulta.creada_en).desc())
        .limit(MAXIMO)
    )
    return [PreguntaSinRespuesta(**f._mapping) for f in filas]


@router.get("/feedback")
def respuestas_no_utiles(db: SesionDB, _: Admin) -> list[RespuestaNoUtil]:
    filas = db.execute(
        select(Consulta, Especialidad.nombre, Usuario.usuario)
        .join(Feedback, Feedback.consulta_id == Consulta.id)
        .join(Usuario, Usuario.id == Consulta.usuario_id)
        .outerjoin(Especialidad, Especialidad.id == Consulta.especialidad_id)
        .where(Feedback.valor == -1)
        .order_by(Consulta.creada_en.desc())
        .limit(MAXIMO)
    )
    return [
        RespuestaNoUtil(
            id=c.id,
            pregunta=c.pregunta,
            respuesta=c.respuesta,
            especialidad=especialidad,
            fuentes=c.fuentes,
            usuario=usuario,
            fecha=c.creada_en,
        )
        for c, especialidad, usuario in filas
    ]
