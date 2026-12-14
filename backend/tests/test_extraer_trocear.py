import io

import docx
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from PIL import Image

from app.config import RAIZ
from app.ingesta import extraer as modulo
from app.ingesta.extraer import Bloque, ErrorDocumento, extraer
from app.ingesta.trocear import MAX_CARACTERES, SOLAPAMIENTO, trocear


@pytest.mark.parametrize(
    ("archivo", "fila"),
    [
        ("dermatologia_tarifas.md", ["Primera consulta", "20 minutos", "90 €"]),
        ("traumatologia_tarifas.pdf", ["Primera consulta", "30 minutos", "110 €"]),
        ("dermatologia_agenda.docx", ["Dra. Elena Peña", "Lunes y miércoles", "9:00 a 14:00"]),
    ],
)
def test_las_tablas_conservan_sus_filas(archivo, fila):
    bloques = extraer(archivo, (RAIZ / "ejemplos" / archivo).read_bytes())
    assert any(fila in b.filas for b in bloques)


def test_txt_de_windows_conserva_los_acentos():
    assert extraer("nota.TXT", "Citación: Dr. Íñigo, 35 €".encode("cp1252"))[0].texto == "Citación: Dr. Íñigo, 35 €"


def test_pdf_escaneado_se_rechaza_indicando_la_pagina():
    pdf = io.BytesIO()
    Image.new("RGB", (300, 400), "white").save(pdf, "PDF")
    with pytest.raises(ErrorDocumento, match="escaneadas.*página 1"):
        extraer("escaneo.pdf", pdf.getvalue())


@pytest.mark.parametrize(
    ("nombre", "contenido", "mensaje"),
    [
        ("hoja.xlsx", b"x", "Formato no admitido"),
        ("roto.pdf", b"no soy un pdf", "No se ha podido leer"),
        ("roto.docx", b"no soy un docx", "No se ha podido leer"),
        ("vacio.txt", b"  \n ", "no contiene texto"),
    ],
)
def test_archivos_no_validos(nombre, contenido, mensaje):
    with pytest.raises(ErrorDocumento, match=mensaje):
        extraer(nombre, contenido)


def test_texto_largo_se_corta_con_solapamiento_y_sin_perder_nada():
    frases = [f"La norma número {i} se aplica siempre en recepción." for i in range(100)]
    trozos = trocear([Bloque("parrafo", " ".join(frases))])
    assert len(trozos) > 1
    assert all(len(t.texto) <= MAX_CARACTERES + SOLAPAMIENTO for t in trozos)
    assert all(any(f in t.texto for t in trozos) for f in frases)
    for anterior, siguiente in zip(trozos, trozos[1:]):
        assert siguiente.texto.split("\n")[0] in anterior.texto


def test_tabla_larga_repite_la_cabecera():
    filas = [["Servicio", "Precio"]] + [[f"Servicio de prueba {i}", f"{i} €"] for i in range(150)]
    trozos = trocear([Bloque("tabla", filas=filas)])
    assert len(trozos) > 1
    assert all(t.texto.startswith("| Servicio | Precio |") for t in trozos)
    assert sum(t.texto.count("Servicio de prueba") for t in trozos) == 150


def test_no_mezcla_secciones_ni_pierde_titulos_sin_texto():
    trozos = trocear(
        [
            Bloque("titulo", "Normas", nivel=1),
            Bloque("titulo", "No se admiten pagos en cheque", nivel=2),
            Bloque("titulo", "Horario", nivel=2),
            Bloque("parrafo", "De 9 a 20."),
        ]
    )
    assert [(t.seccion, t.texto) for t in trozos] == [
        ("Normas", "No se admiten pagos en cheque"),
        ("Normas > Horario", "De 9 a 20."),
    ]


# --- Word: nada puede perderse sin avisar ---

W = nsdecls("w")


def leer_docx(documento) -> list[Bloque]:
    archivo = io.BytesIO()
    documento.save(archivo)
    return extraer("a.docx", archivo.getvalue())


def test_word_con_control_de_cambios():
    documento = docx.Document()
    parrafo = documento.add_paragraph("Cuesta ")._p
    parrafo.append(parse_xml(f'<w:del {W} w:id="1" w:author="x"><w:r><w:delText>90</w:delText></w:r></w:del>'))
    parrafo.append(parse_xml(f'<w:ins {W} w:id="2" w:author="x"><w:r><w:t>95 €</w:t></w:r></w:ins>'))
    assert [b.texto for b in leer_docx(documento)] == ["Cuesta 95 €"]


def test_word_con_cuadro_de_texto_y_control_de_contenido():
    documento = docx.Document()
    cuadro = (
        f'<w:r {W}><w:pict><v:shape xmlns:v="urn:schemas-microsoft-com:vml"><v:textbox><w:txbxContent>'
        "<w:p><w:r><w:t>En un cuadro</w:t></w:r></w:p></w:txbxContent></v:textbox></v:shape></w:pict></w:r>"
    )
    documento.add_paragraph("Normal")._p.append(parse_xml(cuadro))
    control = "<w:sdtContent><w:p><w:r><w:t>En un control</w:t></w:r></w:p></w:sdtContent>"
    documento.element.body.insert(0, parse_xml(f"<w:sdt {W}>{control}</w:sdt>"))
    assert [b.texto for b in leer_docx(documento)] == ["En un control", "Normal", "En un cuadro"]


def test_word_con_celdas_combinadas_y_tabla_anidada():
    documento = docx.Document()
    tabla = documento.add_table(3, 3)
    for i, fila in enumerate([["A", "B", "C"], ["Derma", "90 €", "x"], ["", "60 €", "y"]]):
        for j, valor in enumerate(fila):
            tabla.cell(i, j).text = valor
    tabla.cell(1, 0).merge(tabla.cell(2, 0)).text = "Derma"
    tabla.cell(0, 0).merge(tabla.cell(0, 1)).text = "Título"
    tabla.cell(2, 2).add_table(1, 1).cell(0, 0).text = "anidada"
    assert leer_docx(documento)[0].filas == [["Título", "", "C"], ["Derma", "90 €", "x"], ["Derma", "60 €", "y anidada"]]


def test_word_que_se_descomprime_en_demasiado(monkeypatch):
    monkeypatch.setattr(modulo, "MAX_DESCOMPRIMIDO", 100)
    with pytest.raises(ErrorDocumento, match="demasiado grande"):
        leer_docx(docx.Document())


def test_txt_unicode_del_bloc_de_notas():
    assert extraer("a.txt", "Citación".encode("utf-16"))[0].texto == "Citación"


def test_pdf_escaneado_con_un_sello_de_texto_tambien_se_rechaza():
    class Pagina:
        width, height, images = 100, 100, [{"width": 95, "height": 95}]

        def extract_text(self):
            return "Página 1 de 3"

    assert modulo._parece_escaneada(Pagina())
    Pagina.images = [{"width": 20, "height": 10}]  # solo un logo
    assert not modulo._parece_escaneada(Pagina())
