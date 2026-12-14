"""Convierte un archivo en una lista de bloques: títulos, párrafos y tablas."""

import io
import re
import zipfile
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import docx
import pdfplumber
from docx.oxml.ns import qn

MAX_DESCOMPRIMIDO = 200 * 1024 * 1024  # un DOCX es un ZIP: evita que uno pequeño agote la memoria


class ErrorDocumento(Exception):
    """El archivo no se puede usar. El mensaje se muestra tal cual al usuario."""


@dataclass
class Bloque:
    tipo: Literal["titulo", "parrafo", "tabla"]
    texto: str = ""
    nivel: int = 1
    filas: list[list[str]] = field(default_factory=list)  # la primera es la cabecera


def extraer(nombre: str, contenido: bytes) -> list[Bloque]:
    extension = Path(nombre).suffix.lower()
    lector = LECTORES.get(extension)
    if lector is None:
        raise ErrorDocumento("Formato no admitido. Usa PDF, DOCX, Markdown o TXT.")
    try:
        bloques = lector(contenido)
    except ErrorDocumento:
        raise
    except Exception as e:
        raise ErrorDocumento("No se ha podido leer el archivo. Puede estar dañado o protegido con contraseña.") from e
    if not any(b.texto.strip() or b.filas for b in bloques):
        raise ErrorDocumento("El archivo no contiene texto.")
    return bloques


def _limpiar(texto: str | None) -> str:
    return re.sub(r"\s+", " ", (texto or "").replace("\x00", "")).strip()


def _tabla(filas: list[list[str | None]]) -> Bloque | None:
    limpias = [[_limpiar(c) for c in fila] for fila in filas]
    limpias = [f for f in limpias if any(f)]
    return Bloque("tabla", filas=limpias) if limpias else None


# --- TXT y Markdown ---


def _decodificar(contenido: bytes) -> str:
    if contenido.startswith((b"\xff\xfe", b"\xfe\xff")):  # «Unicode» del Bloc de notas
        return _saltos(contenido.decode("utf-16"))
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = contenido.decode("cp1252")  # Bloc de notas antiguo
    return _saltos(texto)


def _saltos(texto: str) -> str:
    return texto.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")


def _leer_markdown(contenido: bytes) -> list[Bloque]:
    bloques: list[Bloque] = []
    parrafo: list[str] = []
    tabla: list[list[str]] = []

    def cerrar() -> None:
        if parrafo:
            bloques.append(Bloque("parrafo", "\n".join(parrafo)))
            parrafo.clear()
        if tabla:
            bloque = _tabla(tabla)
            if bloque:
                bloques.append(bloque)
            tabla.clear()

    for linea in _decodificar(contenido).split("\n"):
        linea = linea.strip()
        titulo = re.match(r"(#{1,6})\s+(.+?)\s*#*$", linea)
        if titulo:
            cerrar()
            bloques.append(Bloque("titulo", titulo[2], nivel=len(titulo[1])))
        elif linea.startswith("|"):
            if parrafo:
                cerrar()
            celdas = [c.strip().replace(r"\|", "|") for c in re.split(r"(?<!\\)\|", linea.strip("|"))]
            if not all(re.fullmatch(r":?-+:?", c) for c in celdas):
                tabla.append(celdas)
        elif not linea:
            cerrar()
        else:
            if tabla:
                cerrar()
            parrafo.append(linea)
    cerrar()
    return bloques


def _leer_txt(contenido: bytes) -> list[Bloque]:
    bloques = []
    for trozo in re.split(r"\n\s*\n", _decodificar(contenido)):
        lineas = [linea.strip() for linea in trozo.split("\n") if linea.strip()]
        # Una primera línea corta en mayúsculas se trata como título
        if lineas and len(lineas[0]) <= 80 and lineas[0].isupper():
            bloques.append(Bloque("titulo", lineas.pop(0)))
        if lineas:
            bloques.append(Bloque("parrafo", "\n".join(lineas)))
    return bloques


# --- DOCX ---


# Word guarda dos copias de cada cuadro de texto: Fallback es la de versiones antiguas
_OMITIR = {qn("w:moveFrom"), qn("w:del"), "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"}
_CUADRO = qn("w:txbxContent")


def _leer_docx(contenido: bytes) -> list[Bloque]:
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        if sum(f.file_size for f in z.infolist()) > MAX_DESCOMPRIMIDO:
            raise ErrorDocumento("El archivo es demasiado grande. Divídelo en documentos más pequeños.")
    documento = docx.Document(io.BytesIO(contenido))
    estilos = {e.style_id: e.name or "" for e in documento.styles}
    return list(_bloques_docx(documento.element.body, estilos))


def _bloques_docx(elemento, estilos: dict[str, str]) -> Iterator[Bloque]:
    """Recorre el contenido en orden. No usa la lectura de python-docx porque ignora sin avisar
    los cuadros de texto, los controles de contenido y lo añadido con control de cambios."""
    for hijo in elemento.iterchildren():
        if hijo.tag in _OMITIR:
            continue
        if hijo.tag == qn("w:p"):
            texto = _limpiar(_texto_docx(hijo))
            estilo = estilos.get(hijo.style or "", "")
            nivel = re.match(r"Heading (\d)", estilo)
            if texto and (nivel or estilo == "Title"):
                yield Bloque("titulo", texto, nivel=int(nivel[1]) if nivel else 1)
            elif texto:
                yield Bloque("parrafo", f"- {texto}" if estilo.startswith("List") else texto)
            yield from _cuadros_docx(hijo, estilos)
        elif hijo.tag == qn("w:tbl"):
            bloque = _tabla(_filas_docx(hijo))
            if bloque:
                yield bloque
            yield from _cuadros_docx(hijo, estilos)
        elif hijo.tag in (qn("w:sdt"), qn("w:sdtContent"), qn("w:ins"), qn("w:moveTo"), qn("w:customXml")):
            yield from _bloques_docx(hijo, estilos)


def _filas_docx(tabla) -> list[list[str]]:
    filas: list[list[str]] = []
    for fila in tabla.iter(qn("w:tr")):
        if next(fila.iterancestors(qn("w:tbl"))) is not tabla:
            continue  # de una tabla anidada: su texto va dentro de la celda
        valores: list[str] = []
        for celda in fila.iter(qn("w:tc")):
            if next(celda.iterancestors(qn("w:tr"))) is not fila:
                continue
            if celda.vMerge == "continue" and filas and len(valores) < len(filas[-1]):
                # Combinada en vertical: se repite el valor para que cada fila se entienda sola
                valores.append(filas[-1][len(valores)])
            else:
                valores.append(_texto_docx(celda))
            # Combinada en horizontal: huecos vacíos para no descolocar las columnas
            valores.extend([""] * (celda.grid_span - 1))
        filas.append(valores)
    return filas


def _texto_docx(elemento) -> str:
    partes = []
    for hijo in elemento.iterchildren():
        if hijo.tag in _OMITIR or hijo.tag == _CUADRO:
            continue
        if hijo.tag == qn("w:t"):
            partes.append(hijo.text or "")
        elif hijo.tag in (qn("w:tab"), qn("w:br"), qn("w:cr")):
            partes.append(" ")
        elif hijo.tag == qn("w:noBreakHyphen"):
            partes.append("-")
        else:
            partes.append(_texto_docx(hijo))
            if hijo.tag in (qn("w:p"), qn("w:tc")):
                partes.append(" ")
    return "".join(partes)


def _cuadros_docx(elemento, estilos: dict[str, str]) -> Iterator[Bloque]:
    for hijo in elemento.iterchildren():
        if hijo.tag == _CUADRO:
            yield from _bloques_docx(hijo, estilos)
        elif hijo.tag not in _OMITIR:
            yield from _cuadros_docx(hijo, estilos)


# --- PDF ---


def _leer_pdf(contenido: bytes) -> list[Bloque]:
    with pdfplumber.open(io.BytesIO(contenido)) as pdf:
        # Indexar a medias sería peor que rechazar: nadie sabría que falta información.
        escaneadas = [str(p.page_number) for p in pdf.pages if _parece_escaneada(p)]
        if escaneadas:
            raise ErrorDocumento(
                f"Hay páginas escaneadas o sin texto seleccionable (página {', '.join(escaneadas)}). "
                "Sube una versión con texto o quita esas páginas."
            )

        tamanos = Counter(round(c["size"]) for p in pdf.pages for c in p.chars if c["text"].strip())
        tamano_cuerpo = tamanos.most_common(1)[0][0] if tamanos else 0

        bloques: list[Bloque] = []
        for pagina in pdf.pages:
            bloques.extend(_leer_pagina(pagina, tamano_cuerpo))
        return bloques


def _parece_escaneada(pagina) -> bool:
    letras = len((pagina.extract_text() or "").strip())
    if not letras:
        return bool(pagina.images)
    # Un escaneado puede llevar encima algo de texto, como un sello o el número de página
    cubierta = max((i["width"] * i["height"] for i in pagina.images), default=0) / (pagina.width * pagina.height)
    return letras < 100 and cubierta > 0.5


def _leer_pagina(pagina, tamano_cuerpo: int) -> list[Bloque]:
    tablas = pagina.find_tables()

    def fuera_de_tablas(objeto: dict) -> bool:
        x = (objeto["x0"] + objeto["x1"]) / 2
        y = (objeto["top"] + objeto["bottom"]) / 2
        return not any(t.bbox[0] <= x <= t.bbox[2] and t.bbox[1] <= y <= t.bbox[3] for t in tablas)

    con_posicion: list[tuple[float, Bloque]] = []
    for tabla in tablas:
        bloque = _tabla(tabla.extract())
        if bloque:
            con_posicion.append((tabla.bbox[1], bloque))

    parrafo: Bloque | None = None
    fondo_anterior = 0.0
    limites = sorted(t.bbox[1] for t in tablas)
    for linea in pagina.filter(fuera_de_tablas).extract_text_lines():
        texto = _limpiar(linea["text"])
        letras = [c for c in linea["chars"] if c["text"].strip()]
        if not texto or not letras:
            continue
        tamano = sum(c["size"] for c in letras) / len(letras)
        negrita = all("bold" in c["fontname"].lower() for c in letras)
        es_titulo = len(texto) <= 100 and (
            tamano >= tamano_cuerpo * 1.15 or (negrita and not texto.endswith((".", ":", ",")))
        )
        hay_tabla_en_medio = any(fondo_anterior <= y <= linea["top"] for y in limites)
        if es_titulo:
            parrafo = None
            nivel = 1 if tamano >= tamano_cuerpo * 1.5 else 2
            con_posicion.append((linea["top"], Bloque("titulo", texto, nivel=nivel)))
        elif parrafo and not hay_tabla_en_medio and linea["top"] - fondo_anterior < tamano * 0.8:
            parrafo.texto += "\n" + texto
        else:
            parrafo = Bloque("parrafo", texto)
            con_posicion.append((linea["top"], parrafo))
        fondo_anterior = linea["bottom"]

    return [b for _, b in sorted(con_posicion, key=lambda par: par[0])]


LECTORES = {
    ".pdf": _leer_pdf,
    ".docx": _leer_docx,
    ".md": _leer_markdown,
    ".markdown": _leer_markdown,
    ".txt": _leer_txt,
}
