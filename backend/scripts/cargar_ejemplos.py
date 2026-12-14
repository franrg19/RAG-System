"""Carga las especialidades y los documentos ficticios de la carpeta `ejemplos`.

Uso: python -m scripts.cargar_ejemplos
"""

import json
import sys
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import RAIZ
from app.db import nueva_sesion
from app.ingesta.extraer import ErrorDocumento
from app.ingesta.servicio import crear_documento
from app.llm_client import ErrorLLM
from app.models import Documento, Especialidad

CARPETA = RAIZ / "ejemplos"


def cargar(db: Session) -> list[Documento]:
    manifiesto = json.loads((CARPETA / "manifiesto.json").read_text(encoding="utf-8"))
    nuevos = []
    for ficha in manifiesto:
        if db.scalar(select(Documento.id).where(Documento.titulo == ficha["titulo"])):
            continue
        especialidad = None
        if ficha["especialidad"]:
            especialidad = db.scalar(select(Especialidad).where(Especialidad.nombre == ficha["especialidad"]))
            if especialidad is None:
                especialidad = Especialidad(nombre=ficha["especialidad"])
                db.add(especialidad)
                db.flush()
        nuevos.append(
            crear_documento(
                db,
                titulo=ficha["titulo"],
                nombre_archivo=ficha["archivo"],
                contenido=(CARPETA / ficha["archivo"]).read_bytes(),
                categoria=ficha["categoria"],
                fecha_actualizacion=date.fromisoformat(ficha["fecha"]),
                especialidad=especialidad,
            )
        )
    return nuevos


if __name__ == "__main__":
    with nueva_sesion() as db:
        try:
            documentos = cargar(db)
            db.commit()
        except (ErrorDocumento, ErrorLLM) as e:
            sys.exit(f"No se ha cargado nada. {e}")
        for d in documentos:
            print(f"{d.ambito:<16} {d.titulo:<45} {len(d.fragmentos)} fragmentos")
        print(f"{len(documentos)} documentos nuevos.")
