"""Divide los bloques de un documento en fragmentos para el RAG.

Tamaño: ~400 tokens (1.500 caracteres; en español, unos 3,7 caracteres por token).
Cabe una norma o una tabla de tarifas pequeña completa, sin mezclar temas en un mismo vector.
Solapamiento: ~60 tokens (220 caracteres), una o dos frases, para no perder el hilo en un corte.

Un fragmento nunca mezcla dos secciones, y las tablas se cortan por filas repitiendo la cabecera.
"""

import re
from dataclasses import dataclass

from app.ingesta.extraer import Bloque

MAX_CARACTERES = 1500
SOLAPAMIENTO = 220


@dataclass(frozen=True)
class Trozo:
    seccion: str  # "Tarifas > Primera consulta"
    texto: str


def trocear(bloques: list[Bloque]) -> list[Trozo]:
    trozos: list[Trozo] = []
    ruta: list[tuple[int, str]] = []
    pendientes: list[Bloque] = []
    titulo_sin_contenido = False

    def cerrar_seccion() -> None:
        seccion = " > ".join(titulo for _, titulo in ruta)
        trozos.extend(Trozo(seccion, t) for t in _trocear_seccion(pendientes))
        pendientes.clear()

    for bloque in bloques:
        if bloque.tipo != "titulo":
            pendientes.append(bloque)
            titulo_sin_contenido = False
            continue
        cerrar_seccion()
        # Un título sin nada debajo puede ser una norma en sí mismo: no se pierde
        if titulo_sin_contenido and bloque.nivel <= ruta[-1][0]:
            trozos.append(Trozo(" > ".join(t for _, t in ruta[:-1]), ruta[-1][1]))
        while ruta and ruta[-1][0] >= bloque.nivel:
            ruta.pop()
        ruta.append((bloque.nivel, bloque.texto.strip()))
        titulo_sin_contenido = True

    cerrar_seccion()
    if titulo_sin_contenido:
        trozos.append(Trozo(" > ".join(t for _, t in ruta[:-1]), ruta[-1][1]))
    return trozos


def _trocear_seccion(bloques: list[Bloque]) -> list[str]:
    trozos: list[str] = []
    actual: list[str] = []

    def largo(partes: list[str]) -> int:
        return sum(len(p) + 1 for p in partes)

    for bloque in bloques:
        if bloque.tipo == "tabla":
            for parte in _partir_tabla(bloque.filas):
                if actual and largo(actual) + len(parte) > MAX_CARACTERES:
                    trozos.append("\n".join(actual))
                    actual = []
                actual.append(parte)
            continue
        for frase in _partir_texto(bloque.texto):
            if actual and largo(actual) + len(frase) > MAX_CARACTERES:
                trozos.append("\n".join(actual))
                actual = _cola(actual)
            actual.append(frase)

    if actual:
        trozos.append("\n".join(actual))
    return [t for t in trozos if t.strip()]


def _cola(partes: list[str]) -> list[str]:
    """Últimas frases que caben en el solapamiento. Las tablas no se solapan."""
    cola: list[str] = []
    for parte in reversed(partes):
        if parte.startswith("|") or sum(map(len, cola)) + len(parte) > SOLAPAMIENTO:
            break
        cola.insert(0, parte)
    return cola


def _partir_texto(texto: str) -> list[str]:
    """Párrafo entero si cabe; si no, por frases; y si una frase no cabe, por palabras."""
    if len(texto) <= MAX_CARACTERES // 2:
        return [texto]
    partes = []
    for frase in re.split(r"(?<=[.!?;])\s+(?=[A-ZÁÉÍÓÚÑ¿¡0-9-])|\n", texto):
        while len(frase) > MAX_CARACTERES:
            corte = frase.rfind(" ", 0, MAX_CARACTERES)
            corte = corte if corte > 0 else MAX_CARACTERES
            partes.append(frase[:corte])
            frase = frase[corte:].strip()
        if frase.strip():
            partes.append(frase)
    return partes


def _partir_tabla(filas: list[list[str]]) -> list[str]:
    def formatear(fila: list[str]) -> str:
        return "| " + " | ".join(fila) + " |"

    cabecera = formatear(filas[0])
    if len(filas) == 1:
        return [cabecera]
    partes = []
    actual = cabecera
    for fila in map(formatear, filas[1:]):
        if actual != cabecera and len(actual) + len(fila) + 1 > MAX_CARACTERES:
            partes.append(actual)
            actual = cabecera
        actual += "\n" + fila
    partes.append(actual)
    return partes
