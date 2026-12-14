from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from app.auth.dependencias import UsuarioActual
from app.consulta.datos_personales import detectar
from app.consulta.responder import responder
from app.db import SesionDB
from app.ingesta.servicio import estado_indice
from app.models import Consulta, Especialidad, Feedback

router = APIRouter(prefix="/api")

# Muy por encima de un uso normal: solo evita que un error o un abuso dispare el gasto en IA
MAX_POR_MINUTO = 20

Pregunta = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=500)]


class PeticionConsulta(BaseModel):
    pregunta: Pregunta
    especialidad_id: int | None = None
    # Para entender «¿y en dermatología?». Las envía el navegador; «Nueva consulta» las vacía.
    preguntas_anteriores: list[Pregunta] = Field(default=[], max_length=3)


class Fuente(BaseModel):
    documento_id: int
    documento: str
    especialidad: str
    fecha_actualizacion: str


class Opcion(BaseModel):
    especialidad_id: int
    especialidad: str
    dato: str


class RespuestaConsulta(BaseModel):
    consulta_id: int
    tipo: Literal["respondida", "sin_informacion", "clinica", "aclaracion"]
    respuesta_directa: str
    detalle: str
    opciones: list[Opcion]
    fuentes: list[Fuente]


class EspecialidadActiva(BaseModel):
    id: int
    nombre: str


class Voto(BaseModel):
    valor: Literal[1, -1] | None  # None = quitar el voto


@router.get("/especialidades")
def especialidades(db: SesionDB, _: UsuarioActual) -> list[EspecialidadActiva]:
    activas = db.scalars(select(Especialidad).where(Especialidad.activa).order_by(func.lower(Especialidad.nombre)))
    return [EspecialidadActiva(id=e.id, nombre=e.nombre) for e in activas]


@router.post("/ask")
def preguntar(peticion: PeticionConsulta, db: SesionDB, usuario: UsuarioActual) -> RespuestaConsulta:
    # Lo primero: nada con datos personales llega al modelo ni se guarda
    encontrados = detectar("\n".join([peticion.pregunta, *peticion.preguntas_anteriores]))
    if encontrados:
        raise HTTPException(
            400,
            f"La pregunta parece contener datos personales ({', '.join(encontrados)}). "
            "Quítalos y vuelve a enviarla.",
        )

    especialidad = None
    if peticion.especialidad_id is not None:
        especialidad = db.get(Especialidad, peticion.especialidad_id)
        if especialidad is None or not especialidad.activa:
            raise HTTPException(404, "Esa especialidad ya no está disponible. Elige otra.")

    if estado_indice(db).necesita_reindexar:
        raise HTTPException(503, "La base de conocimiento necesita actualizarse. Avisa al administrador.")

    recientes = select(func.count()).where(
        Consulta.usuario_id == usuario.id, Consulta.creada_en > datetime.now(UTC) - timedelta(minutes=1)
    )
    if db.scalar(recientes) >= MAX_POR_MINUTO:
        raise HTTPException(429, "Has hecho muchas preguntas seguidas. Espera un minuto y vuelve a intentarlo.")

    respuesta = responder(db, peticion.pregunta, especialidad, peticion.preguntas_anteriores)
    consulta = Consulta(
        usuario_id=usuario.id,
        especialidad_id=peticion.especialidad_id,
        pregunta=peticion.pregunta,
        respuesta=respuesta.texto,
        tipo=respuesta.tipo,
        fuentes=respuesta.fuentes,
    )
    db.add(consulta)
    db.commit()
    return RespuestaConsulta(
        consulta_id=consulta.id,
        tipo=respuesta.tipo,
        respuesta_directa=respuesta.respuesta_directa,
        detalle=respuesta.detalle,
        opciones=respuesta.opciones,
        fuentes=respuesta.fuentes,
    )


@router.put("/consultas/{consulta_id}/feedback", status_code=204)
def votar(consulta_id: int, voto: Voto, db: SesionDB, usuario: UsuarioActual) -> None:
    consulta = db.get(Consulta, consulta_id)
    if consulta is None or consulta.usuario_id != usuario.id:
        raise HTTPException(404, "No se ha encontrado esa respuesta.")
    if voto.valor is None:
        db.execute(delete(Feedback).where(Feedback.consulta_id == consulta_id))
    else:
        nuevo = insert(Feedback).values(consulta_id=consulta_id, valor=voto.valor)
        db.execute(nuevo.on_conflict_do_update(index_elements=["consulta_id"], set_={"valor": voto.valor}))
    db.commit()
