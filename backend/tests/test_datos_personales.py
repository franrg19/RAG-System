import pytest

from app.consulta.datos_personales import contiene_dni, detectar


@pytest.mark.parametrize(
    ("texto", "tipo"),
    [
        ("cita de 12345678Z", "DNI o NIE"),
        ("cita de 12.345.678-z", "DNI o NIE"),
        ("su DNI es 12345678", "DNI o NIE"),
        ("el nie X1234567L", "DNI o NIE"),
        ("x-1234567-l", "DNI o NIE"),
        ("llámale al 612345678", "teléfono"),
        ("tel. 91 234 56 78", "teléfono"),
        ("612-34-56-78", "teléfono"),
        ("+34 612 345 678", "teléfono"),
        ("0034612345678", "teléfono"),
        ("+44 20 7946 0958", "teléfono"),
        ("escribe a ana.perez+1@correo.es", "email"),
    ],
)
def test_detecta(texto, tipo):
    assert tipo in detectar(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "¿Qué documentación trae? ¿El DNI o el NIE?",
        "¿Con 24 o 48 horas de antelación?",
        "¿La consulta de 110 € dura 30 minutos, de 9:00 a 14:00?",
        "tarifas desde el 14/12/2026 o 2026-12-14",
        "extensión 102 o 120",
        "factura 2026/000123",
        "¿Hace falta el DNI para la prueba de las 10:30 del día 14?",
    ],
)
def test_no_molesta_con_preguntas_normales(texto):
    assert detectar(texto) == []


@pytest.mark.parametrize(
    ("texto", "tipo"),
    [
        ("1234 5678 Z", "DNI o NIE"),
        ("12345678 - Z", "DNI o NIE"),
        ("12345678​Z", "DNI o NIE"),  # carácter invisible al copiar y pegar
        ("612  345  678", "teléfono"),
        ("612–345–678", "teléfono"),  # guion largo
        ("612/345/678", "teléfono"),
        ("ana @ gmail . com", "email"),
        ("ana arroba gmail punto com", "email"),
        ("historia 12345678", "número identificativo"),
        ("nº SS 281234567840", "número identificativo"),
        ("ES91 2100 0418 4502 0005 1332", "número identificativo"),
        ("4111 1111 1111 1111", "número identificativo"),
        ("pasaporte AAA123456", "número identificativo"),
    ],
)
def test_detecta_formas_menos_habituales(texto, tipo):
    assert detectar(texto) == [tipo]


@pytest.mark.parametrize("texto", ["cita del 9-12-2026 10:30", "del 9/12/2026 al 10/12/2026", "lote 1234567"])
def test_las_fechas_no_parecen_telefonos(texto):
    assert detectar(texto) == []


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Paciente 12345678Z", True),
        ("DNI es 12345678", True),
        ("NIF: B12345678", False),  # CIF de una empresa
        ("NIF B-12345678. IBAN ES91 2100 0418 4502 0005 1332. Tel. 912 345 678", False),
        ("Traer el DNI 15 minutos antes", False),
    ],
)
def test_dni_en_documentos(texto, esperado):
    assert contiene_dni(texto) is esperado
