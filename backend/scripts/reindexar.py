"""Rehace los fragmentos y embeddings de todos los documentos.

Uso: python -m scripts.reindexar            reindexa todo
     python -m scripts.reindexar --estado   solo muestra con qué modelo está indexado

Todo ocurre en una transacción: si algo falla, se conserva el índice anterior.
"""

import argparse
import sys

from sqlalchemy import select

from app.db import nueva_sesion
from app.ingesta.extraer import ErrorDocumento
from app.ingesta.servicio import estado_indice, reindexar
from app.llm_client import ErrorLLM
from app.models import Documento

if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description="Reindexa todos los documentos.")
    argumentos.add_argument("--estado", action="store_true", help="solo muestra el estado del índice")
    solo_estado = argumentos.parse_args().estado

    with nueva_sesion() as db:
        if not solo_estado:
            for documento in db.scalars(select(Documento).order_by(Documento.id)):
                try:
                    print(f"{documento.titulo}: {reindexar(db, documento)} fragmentos")
                except (ErrorDocumento, ErrorLLM) as e:
                    db.rollback()
                    sys.exit(f"Reindexado cancelado, se conserva el índice anterior. {e}")
            db.commit()

        estado = estado_indice(db)
        print(f"Modelo configurado: {estado.modelo_configurado}")
        for modelo, n in estado.fragmentos_por_modelo.items():
            print(f"Indexados con {modelo}: {n} fragmentos")
        print(estado.aviso or ("Índice correcto." if estado.fragmentos_por_modelo else "Todavía no hay documentos."))
