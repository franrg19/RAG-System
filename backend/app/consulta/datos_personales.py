"""Detecta DNI/NIE, teléfonos, emails y otros números identificativos en una pregunta.

Es un filtro básico: NO reconoce nombres de pacientes.
"""

import re
import unicodedata

_SEP = r"[\s.\-]?"
_DNI = re.compile(
    rf"(?<!\w)(?:(?:\d{{1,2}}{_SEP}\d{{3}}{_SEP}\d{{3}}|\d{{4}}{_SEP}\d{{4}})|[xyz]{_SEP}\d{_SEP}\d{{3}}{_SEP}\d{{3}})"
    r"\s?[.\-]?\s?[a-z](?!\w)"
    # Con la palabra delante basta el número. Se excluye el CIF de una empresa (B12345678)
    r"|\b(?:dni|nie|nif)\b\D{0,12}(?<![a-w])(?<!\b[a-w][\s.\-])\d[\d.\s\-]{5,}\d",
    re.IGNORECASE,
)
_PATRONES = {
    "DNI o NIE": _DNI,
    "teléfono": re.compile(
        rf"(?<![\d\w])(?:(?:\+|00)\d{{1,3}}{_SEP})?[6-9](?:{_SEP}\d){{8}}(?!\d)"
        rf"|\+\d(?:{_SEP}\d){{7,14}}(?!\d)"
        r"|(?<!\d)[6-9]\d\d/\d{3}/\d{3}(?!\d)"
    ),
    "email": re.compile(
        r"[\w.+\-]+\s?@\s?[\w\-]+|\b[\w.+\-]+\s+arroba\s+[\w\-]+\s*(?:\.|\bpunto\b)\s*\w+", re.IGNORECASE
    ),
    # Historia clínica, tarjeta, cuenta, Seguridad Social, pasaporte…
    "número identificativo": re.compile(
        r"(?<![\d\w])(?:[a-z]{2}\d{2}\s?)?\d{8,}(?!\d)|(?<!\d)(?:\d{4}[\s\-]){3}\d{4}(?!\d)|\b[a-z]{3}\s?\d{6}\b",
        re.IGNORECASE,
    ),
}
_FECHA = re.compile(r"(?<![\d.\-/])(?:[0-3]?\d([.\-/])[01]?\d\1(?:19|20)\d\d|(?:19|20)\d\d-[01]\d-[0-3]\d)(?!\d)")


def _normalizar(texto: str) -> str:
    """Iguala espacios, guiones y dígitos especiales, como los que llegan al copiar y pegar."""
    texto = unicodedata.normalize("NFKC", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Cf")  # invisibles
    texto = re.sub(r"[‐-―−]", "-", texto)
    return re.sub(r"\s+", " ", texto)


def detectar(texto: str) -> list[str]:
    """Tipos de dato personal encontrados. Nunca devuelve el dato en sí."""
    texto = _FECHA.sub(" fecha ", _normalizar(texto))
    tipos = [tipo for tipo, patron in _PATRONES.items() if patron.search(texto)]
    # Un DNI o un teléfono también son números largos: basta con el nombre más concreto
    return tipos if len(tipos) == 1 else [t for t in tipos if t != "número identificativo"]


def contiene_dni(texto: str) -> bool:
    """Para documentos: ahí los teléfonos, emails y cuentas del negocio son normales, un DNI no."""
    return bool(_DNI.search(_normalizar(texto)))
