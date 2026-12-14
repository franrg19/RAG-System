"""Comprueba la clave, los modelos y que OpenRouter respeta la política de privacidad.

Uso: python -m scripts.comprobar_openrouter   (hace llamadas reales, de coste mínimo)
"""

import sys

import openai

from app.config import get_settings
from app.llm_client import PRIVACIDAD, ErrorLLM, _cliente, generar_embeddings, generar_respuesta

# Modelo de embeddings sin ningún proveedor ZDR (diciembre de 2026): debe ser rechazado
MODELO_SIN_ZDR = "openai/text-embedding-ada-002"

if __name__ == "__main__":
    try:
        vectores = generar_embeddings(["Horario de la clínica", "Tarifas de consulta"])
        print(f"[OK] Embeddings con {get_settings().embedding_model}: {len(vectores)} vectores")
        respuesta = generar_respuesta([{"role": "user", "content": "Responde solo: correcto"}])
        print(f"[OK] Chat con {respuesta.modelo}: {respuesta.texto.strip()}")
    except ErrorLLM as e:
        sys.exit(f"[ERROR] {e}")

    try:
        _cliente().embeddings.create(
            model=MODELO_SIN_ZDR, input="prueba", encoding_format="float", extra_body={"provider": PRIVACIDAD}
        )
        sys.exit(f"[AVISO] OpenRouter ha aceptado {MODELO_SIN_ZDR}: revisa si ya ofrece ZDR o si ignora el filtro.")
    except openai.APIStatusError as e:
        print(f"[OK] Un modelo sin ZDR ha sido rechazado ({e.status_code}): {e.message}")
