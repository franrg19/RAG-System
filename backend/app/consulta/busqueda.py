"""Búsqueda híbrida: vectorial (significado) + texto completo (nombres propios),
combinadas con Reciprocal Rank Fusion."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import ColumnElement, bindparam, or_, select, text
from sqlalchemy.orm import Session, contains_eager

from app.llm_client import generar_embeddings
from app.models import Documento, Especialidad, Fragmento

CANDIDATOS = 20  # por cada lista antes de combinar
K_RRF = 60  # constante habitual de RRF: suaviza la diferencia entre los primeros puestos


@dataclass(frozen=True)
class Resultado:
    fragmento_id: int
    documento_id: int
    titulo: str
    ambito: str
    fecha_actualizacion: date
    contexto: str
    texto: str


def buscar(db: Session, textos: list[str], especialidad_id: int | None, limite: int) -> list[Resultado]:
    """Busca uno o varios textos a la vez y devuelve una única lista, del más al menos relevante."""
    listas = []
    for consulta, vector in zip(textos, generar_embeddings(textos)):
        listas.append(_por_vector(db, vector, especialidad_id))
        listas.append(_por_texto(db, consulta, especialidad_id))
    return _cargar(db, fusionar(listas)[:limite])


def buscar_derivaciones(db: Session, especialidad_id: int | None) -> list[Resultado]:
    """A quién derivar una duda clínica o una urgencia. Solo usa texto: no llama a la IA."""
    consulta = "derivar derivaciones dudas clínicas síntomas medicación urgencias"
    return _cargar(db, _por_texto(db, consulta, especialidad_id)[:2])


def fusionar(listas: list[list[int]]) -> list[int]:
    puntos: dict[int, float] = defaultdict(float)
    for lista in listas:
        for puesto, fragmento_id in enumerate(lista, start=1):
            puntos[fragmento_id] += 1 / (K_RRF + puesto)
    return sorted(puntos, key=lambda i: (-puntos[i], i))


def _visible(especialidad_id: int | None) -> ColumnElement[bool]:
    """General + la especialidad elegida, o + todas las activas si no se elige ninguna."""
    if especialidad_id is None:
        return or_(Documento.especialidad_id.is_(None), Especialidad.activa)
    return or_(Documento.especialidad_id.is_(None), Documento.especialidad_id == especialidad_id)


def _por_vector(db: Session, vector: list[float], especialidad_id: int | None) -> list[int]:
    # Sin esto, HNSW aplica el filtro después de buscar y podría devolver menos resultados
    db.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
    return list(
        db.scalars(
            select(Fragmento.id)
            .join(Fragmento.documento)
            .outerjoin(Documento.especialidad)
            .where(_visible(especialidad_id))
            .order_by(Fragmento.embedding.cosine_distance(vector))
            .limit(CANDIDATOS)
        )
    )


# Cada término puntúa según lo raro que sea: «Zubiaurre» pesa mucho más que «consulta».
# Los términos literales descartan las palabras vacías del español (de, la, el…).
_SQL_TEXTO = text("""
WITH terminos AS (
    SELECT unnest(tsvector_to_array(to_tsvector('public.es_clinica', :consulta))) AS termino
    UNION
    SELECT t FROM unnest(tsvector_to_array(to_tsvector('public.literal_clinica', :consulta))) AS t
    WHERE ts_lexize('spanish_stem', t) IS DISTINCT FROM '{}'
),
visibles AS (
    SELECT f.id, f.tsv
    FROM fragmentos f
    JOIN documentos d ON d.id = f.documento_id
    LEFT JOIN especialidades e ON e.id = d.especialidad_id
    WHERE d.especialidad_id IS NULL
       OR (CAST(:especialidad_id AS integer) IS NULL AND e.activa)
       OR d.especialidad_id = :especialidad_id
),
coincidencias AS (
    SELECT t.termino, v.id
    FROM terminos t JOIN visibles v ON v.tsv @@ quote_literal(t.termino)::tsquery
),
pesos AS (
    SELECT termino, ln(1 + (SELECT count(*) FROM visibles)::float / count(*)) AS peso
    FROM coincidencias GROUP BY termino
)
SELECT c.id
FROM coincidencias c JOIN pesos p USING (termino)
GROUP BY c.id
ORDER BY sum(p.peso) DESC, c.id
LIMIT :limite
""").bindparams(bindparam("limite", CANDIDATOS))


def _por_texto(db: Session, consulta: str, especialidad_id: int | None) -> list[int]:
    return list(db.scalars(_SQL_TEXTO, {"consulta": consulta, "especialidad_id": especialidad_id}))


def _cargar(db: Session, ids: list[int]) -> list[Resultado]:
    fragmentos = db.scalars(
        select(Fragmento)
        .join(Fragmento.documento)
        .outerjoin(Documento.especialidad)
        .options(contains_eager(Fragmento.documento).contains_eager(Documento.especialidad))
        .where(Fragmento.id.in_(ids))
    )
    por_id = {
        f.id: Resultado(
            fragmento_id=f.id,
            documento_id=f.documento_id,
            titulo=f.documento.titulo,
            ambito=f.documento.ambito,
            fecha_actualizacion=f.documento.fecha_actualizacion,
            contexto=f.contexto,
            texto=f.texto,
        )
        for f in fragmentos
    }
    return [por_id[i] for i in ids if i in por_id]
