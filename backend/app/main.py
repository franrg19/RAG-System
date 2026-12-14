import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError

from app.api import auth, consultas, documentos, especialidades, revision, usuarios
from app.auth.servicio import ErrorUsuario, crear_admin_inicial
from app.config import get_settings
from app.db import nueva_sesion
from app.ingesta.extraer import ErrorDocumento
from app.ingesta.servicio import estado_indice
from app.llm_client import ErrorLLM

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    with nueva_sesion() as db:
        if crear_admin_inicial(db):
            log.info("Creado el administrador inicial. Deberá cambiar la contraseña al entrar.")
        db.commit()
        aviso = estado_indice(db).aviso
    if aviso:
        log.warning(aviso)
    yield


app = FastAPI(title=get_settings().clinic_name, lifespan=ciclo_de_vida)
app.include_router(auth.router)
app.include_router(usuarios.router)
app.include_router(consultas.router)
app.include_router(documentos.router)
app.include_router(especialidades.router)
app.include_router(revision.router)


@app.middleware("http")
async def sin_cache(peticion: Request, siguiente):
    # PCs compartidos: el navegador no debe guardar respuestas de una sesión ya cerrada
    respuesta = await siguiente(peticion)
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


@app.exception_handler(ErrorLLM)
def error_llm(_: Request, error: ErrorLLM) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=503)


@app.exception_handler(IntegrityError)
def cambio_simultaneo(_: Request, error: IntegrityError) -> JSONResponse:
    log.warning("Conflicto al guardar: %s", error.orig.__class__.__name__)
    return JSONResponse(
        {"detail": "No se ha guardado: alguien acaba de hacer un cambio incompatible. Actualiza la página."},
        status_code=409,
    )


@app.exception_handler(DataError)
def dato_imposible(_: Request, __: DataError) -> JSONResponse:
    return JSONResponse({"detail": "Hay un dato no válido. Revísalo y vuelve a intentarlo."}, status_code=422)


@app.exception_handler(Exception)
def error_inesperado(_: Request, __: Exception) -> JSONResponse:
    # El detalle queda en el registro del servidor, nunca en la respuesta
    return JSONResponse({"detail": "Algo ha fallado. Vuelve a intentarlo."}, status_code=500)


@app.exception_handler(ErrorDocumento)
@app.exception_handler(ErrorUsuario)
def operacion_no_permitida(_: Request, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=400)


@app.exception_handler(RequestValidationError)
def datos_no_validos(_: Request, error: RequestValidationError) -> JSONResponse:
    # La respuesta por defecto está en inglés y repite lo enviado, contraseñas incluidas
    campos = sorted({str(e["loc"][-1]) for e in error.errors()})
    return JSONResponse({"detail": f"Revisa estos datos: {', '.join(campos)}."}, status_code=422)


@app.get("/api/salud")
def salud() -> dict:
    return {"estado": "ok"}


@app.get("/api/configuracion")
def configuracion() -> dict:
    """Lo que necesita la pantalla de login. Es pública: no añadir nada sensible."""
    ajustes = get_settings()
    return {"nombre_clinica": ajustes.clinic_name, "logo_url": ajustes.clinic_logo_url}
