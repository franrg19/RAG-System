from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    MetaData,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Dimensión de la columna de embeddings. Cambiarla exige una migración.
DIMENSION_EMBEDDING = 1536

ROLES = ("recepcion", "admin")
CATEGORIAS = (
    "tarifas",
    "citas",
    "aseguradoras",
    "preparacion_pruebas",
    "documentacion",
    "horarios_agenda",
    "normas_internas",
    "derivaciones",
)
TIPOS_CONSULTA = ("respondida", "sin_informacion", "clinica", "aclaracion")

# Dos lecturas del mismo texto: español (con raíces) y literal (para nombres propios).
# Ambas ignoran acentos. Las configuraciones se crean en la primera migración.
EXPRESION_TSV = (
    "to_tsvector('public.es_clinica'::regconfig, contexto || ' ' || texto) || "
    "to_tsvector('public.literal_clinica'::regconfig, contexto || ' ' || texto)"
)


def _en(columna: str, valores: tuple[str, ...]) -> str:
    return f"{columna} IN ({', '.join(repr(v) for v in valores)})"


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {str: Text, datetime: DateTime(timezone=True)}


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint(_en("rol", ROLES), name="rol"),
        CheckConstraint("usuario = lower(usuario)", name="usuario_minusculas"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario: Mapped[str] = mapped_column(unique=True)
    hash_password: Mapped[str]
    rol: Mapped[str]
    departamento: Mapped[str] = mapped_column(server_default="recepcion")
    activo: Mapped[bool] = mapped_column(server_default=text("true"))
    debe_cambiar_password: Mapped[bool] = mapped_column(server_default=text("true"))
    intentos_fallidos: Mapped[int] = mapped_column(server_default=text("0"))
    bloqueado_hasta: Mapped[datetime | None]
    creado_en: Mapped[datetime] = mapped_column(server_default=func.now())


class Sesion(Base):
    __tablename__ = "sesiones"

    # Solo se guarda el hash: leer la base de datos no permite suplantar una sesión.
    hash_token: Mapped[str] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    creada_en: Mapped[datetime] = mapped_column(server_default=func.now())
    ultima_actividad: Mapped[datetime] = mapped_column(server_default=func.now())
    expira_en: Mapped[datetime]


class Especialidad(Base):
    __tablename__ = "especialidades"
    __table_args__ = (Index("uq_especialidades_nombre", text("lower(nombre)"), unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str]
    activa: Mapped[bool] = mapped_column(server_default=text("true"))


class Documento(Base):
    __tablename__ = "documentos"
    __table_args__ = (
        CheckConstraint(_en("categoria", CATEGORIAS), name="categoria"),
        # El mismo archivo no puede estar dos veces en el mismo ámbito (General incluido).
        UniqueConstraint(
            "hash_archivo",
            "especialidad_id",
            name="uq_documentos_archivo_ambito",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str]
    # NULL = documento General
    especialidad_id: Mapped[int | None] = mapped_column(
        ForeignKey("especialidades.id", ondelete="RESTRICT"), index=True
    )
    categoria: Mapped[str]
    fecha_actualizacion: Mapped[date]
    # NULL = visible para todos los departamentos (en v1, siempre)
    visibilidad_departamentos: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    nombre_archivo: Mapped[str]
    archivo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    hash_archivo: Mapped[str]
    subido_en: Mapped[datetime] = mapped_column(server_default=func.now())

    especialidad: Mapped[Especialidad | None] = relationship()
    fragmentos: Mapped[list["Fragmento"]] = relationship(
        back_populates="documento",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Fragmento.orden",
    )

    @property
    def ambito(self) -> str:
        return self.especialidad.nombre if self.especialidad else "General"


class Fragmento(Base):
    __tablename__ = "fragmentos"
    __table_args__ = (
        Index("ix_fragmentos_tsv", "tsv", postgresql_using="gin"),
        Index(
            "ix_fragmentos_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id", ondelete="CASCADE"), index=True)
    orden: Mapped[int]
    # Título del documento, ámbito y sección: se indexa junto al texto
    contexto: Mapped[str]
    texto: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(Vector(DIMENSION_EMBEDDING))
    modelo_embedding: Mapped[str]
    tsv: Mapped[str] = mapped_column(TSVECTOR, Computed(EXPRESION_TSV, persisted=True), deferred=True)

    documento: Mapped[Documento] = relationship(back_populates="fragmentos")


class Consulta(Base):
    __tablename__ = "consultas"
    __table_args__ = (CheckConstraint(_en("tipo", TIPOS_CONSULTA), name="tipo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), index=True)
    especialidad_id: Mapped[int | None] = mapped_column(ForeignKey("especialidades.id", ondelete="RESTRICT"))
    pregunta: Mapped[str]
    respuesta: Mapped[str]
    tipo: Mapped[str]
    # Copia de título, ámbito y fecha: sigue siendo legible aunque se borre el documento
    fuentes: Mapped[list[dict]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    creada_en: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (CheckConstraint("valor IN (-1, 1)", name="valor"),)

    consulta_id: Mapped[int] = mapped_column(ForeignKey("consultas.id", ondelete="CASCADE"), primary_key=True)
    valor: Mapped[int] = mapped_column(SmallInteger)
    creado_en: Mapped[datetime] = mapped_column(server_default=func.now())
