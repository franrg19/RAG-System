"""Único punto de contacto con OpenRouter (chat y embeddings).

Para cambiar de proveedor basta con reescribir este archivo manteniendo
`generar_respuesta` y `generar_embeddings`.
"""

import logging
from dataclasses import dataclass
from functools import lru_cache

import openai

from app.config import get_settings
from app.models import DIMENSION_EMBEDDING

log = logging.getLogger(__name__)

URL_BASE = "https://openrouter.ai/api/v1"
TAMANO_LOTE = 64

# Se envía en TODAS las peticiones: solo proveedores que no entrenan con los datos
# (data_collection) y que no los retienen (zdr). Si no hay ninguno, la petición falla.
PRIVACIDAD = {"data_collection": "deny", "zdr": True}


class ErrorLLM(Exception):
    """Fallo del servicio de IA, con un mensaje apto para mostrar al usuario."""


@dataclass(frozen=True)
class RespuestaLLM:
    texto: str
    modelo: str


@lru_cache
def _cliente() -> openai.OpenAI:
    clave = get_settings().openrouter_api_key
    if not clave:
        raise ErrorLLM("Falta configurar OPENROUTER_API_KEY en el archivo .env.")
    return openai.OpenAI(base_url=URL_BASE, api_key=clave, timeout=60, max_retries=2)


def _traducir_error(error: openai.OpenAIError) -> ErrorLLM:
    # No se registra el cuerpo del error: podría incluir parte de la pregunta.
    log.error("Error de OpenRouter: %s (estado %s)", type(error).__name__, getattr(error, "status_code", "-"))
    if isinstance(error, openai.AuthenticationError):
        return ErrorLLM("La clave de OpenRouter no es válida.")
    if isinstance(error, openai.RateLimitError):
        return ErrorLLM("El servicio de IA está saturado. Espera unos segundos y vuelve a intentarlo.")
    if isinstance(error, openai.APIStatusError) and error.status_code == 402:
        return ErrorLLM("La cuenta de OpenRouter no tiene saldo suficiente.")
    if isinstance(error, openai.NotFoundError):
        return ErrorLLM("Ningún proveedor disponible para ese modelo cumple la política de privacidad.")
    return ErrorLLM("No se ha podido contactar con el servicio de IA. Vuelve a intentarlo.")


def generar_respuesta(mensajes: list[dict], esquema: dict | None = None, max_tokens: int = 1500) -> RespuestaLLM:
    """Pide una respuesta al modelo. Con `esquema` (JSON Schema), la respuesta es un JSON que lo cumple."""
    ajustes = get_settings()
    proveedor: dict = dict(PRIVACIDAD)
    opciones: dict = {}
    if esquema:
        proveedor["require_parameters"] = True
        opciones["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "respuesta", "strict": True, "schema": esquema},
        }

    extra: dict = {"provider": proveedor}
    if ajustes.llm_fallback_model:
        extra["models"] = [ajustes.llm_model, ajustes.llm_fallback_model]

    try:
        r = _cliente().chat.completions.create(
            model=ajustes.llm_model,
            messages=mensajes,
            max_tokens=max_tokens,
            extra_body=extra,
            **opciones,
        )
    except openai.OpenAIError as e:
        raise _traducir_error(e) from e

    # OpenRouter puede devolver un 200 sin contenido si el proveedor falla a medias.
    if not r.choices or not r.choices[0].message.content:
        raise ErrorLLM("El servicio de IA no ha devuelto ninguna respuesta. Vuelve a intentarlo.")
    if r.choices[0].finish_reason == "length":
        raise ErrorLLM("La respuesta del servicio de IA ha llegado incompleta. Vuelve a intentarlo.")
    return RespuestaLLM(texto=r.choices[0].message.content, modelo=r.model)


def generar_embeddings(textos: list[str]) -> list[list[float]]:
    """Devuelve un vector por texto, en el mismo orden. Envía varios textos por petición."""
    vectores: list[list[float]] = []
    for i in range(0, len(textos), TAMANO_LOTE):
        lote = textos[i : i + TAMANO_LOTE]
        try:
            r = _cliente().embeddings.create(
                model=get_settings().embedding_model,
                input=lote,
                encoding_format="float",
                extra_body={"provider": dict(PRIVACIDAD)},
            )
        except openai.OpenAIError as e:
            raise _traducir_error(e) from e

        datos = sorted(r.data or [], key=lambda d: d.index)
        if len(datos) != len(lote):
            raise ErrorLLM("El servicio de IA ha devuelto una indexación incompleta. Vuelve a intentarlo.")
        vectores.extend(d.embedding for d in datos)

    if any(len(v) != DIMENSION_EMBEDDING for v in vectores):
        raise ErrorLLM(
            f"EMBEDDING_MODEL debe generar vectores de {DIMENSION_EMBEDDING} dimensiones. "
            "Usar otro tamaño requiere una migración de la base de datos."
        )
    return vectores
