"""Comprueba lo que se envía a OpenRouter, interceptando las peticiones HTTP."""

import json

import httpx2
import openai
import pytest

from app import llm_client
from app.models import DIMENSION_EMBEDDING


@pytest.fixture
def openrouter(monkeypatch):
    estado = {"peticiones": [], "dimension": DIMENSION_EMBEDDING, "error": None}

    def responder(peticion: httpx2.Request) -> httpx2.Response:
        cuerpo = json.loads(peticion.content)
        estado["peticiones"].append((peticion.url.path, cuerpo))
        if estado["error"]:
            return httpx2.Response(estado["error"], json={"error": {"message": "fallo"}})
        if peticion.url.path.endswith("/embeddings"):
            datos = [
                {"object": "embedding", "index": i, "embedding": [float(i)] * estado["dimension"]}
                for i in range(len(cuerpo["input"]))
            ]
            return httpx2.Response(200, json={"object": "list", "model": "m", "data": datos[::-1]})
        mensaje = {"role": "assistant", "content": "hola"}
        opcion = {"index": 0, "finish_reason": "stop", "message": mensaje}
        return httpx2.Response(
            200, json={"id": "1", "object": "chat.completion", "created": 1, "model": "m", "choices": [opcion]}
        )

    cliente = openai.OpenAI(
        base_url=llm_client.URL_BASE,
        api_key="prueba",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(responder)),
    )
    monkeypatch.setattr(llm_client, "_cliente", lambda: cliente)
    return estado


def test_todas_las_peticiones_exigen_privacidad(openrouter):
    llm_client.generar_embeddings(["a"])
    llm_client.generar_respuesta([{"role": "user", "content": "a"}])
    llm_client.generar_respuesta([{"role": "user", "content": "a"}], esquema={"type": "object"})
    assert len(openrouter["peticiones"]) == 3
    for _, cuerpo in openrouter["peticiones"]:
        assert cuerpo["provider"]["data_collection"] == "deny"
        assert cuerpo["provider"]["zdr"] is True


def test_embeddings_por_lotes_y_en_orden(openrouter):
    vectores = llm_client.generar_embeddings(["texto"] * (llm_client.TAMANO_LOTE + 2))
    assert [len(c["input"]) for _, c in openrouter["peticiones"]] == [llm_client.TAMANO_LOTE, 2]
    assert [v[0] for v in vectores[:3]] == [0.0, 1.0, 2.0]


def test_rechaza_un_modelo_con_otra_dimension(openrouter):
    openrouter["dimension"] = 1024
    with pytest.raises(llm_client.ErrorLLM, match="1536"):
        llm_client.generar_embeddings(["a"])


@pytest.mark.parametrize(("estado", "mensaje"), [(401, "clave"), (402, "saldo"), (429, "saturado"), (500, "contactar")])
def test_los_errores_se_traducen(openrouter, estado, mensaje):
    openrouter["error"] = estado
    with pytest.raises(llm_client.ErrorLLM, match=mensaje):
        llm_client.generar_respuesta([{"role": "user", "content": "a"}])
