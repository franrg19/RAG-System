"""esquema inicial"""

from alembic import op
import sqlalchemy as sa
import pgvector.sqlalchemy
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    # Búsqueda en español (reduce a raíces) y literal (nombres propios), ambas sin acentos
    for nombre, base, diccionario in (
        ("es_clinica", "spanish", "spanish_stem"),
        ("literal_clinica", "simple", "simple"),
    ):
        op.execute(f"CREATE TEXT SEARCH CONFIGURATION public.{nombre} (COPY = pg_catalog.{base})")
        op.execute(
            f"ALTER TEXT SEARCH CONFIGURATION public.{nombre} "
            f"ALTER MAPPING FOR hword, hword_part, word WITH unaccent, {diccionario}"
        )

    op.create_table('especialidades',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('nombre', sa.Text(), nullable=False),
    sa.Column('activa', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_especialidades'))
    )
    op.create_index('uq_especialidades_nombre', 'especialidades', [sa.literal_column('lower(nombre)')], unique=True)
    op.create_table('usuarios',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('usuario', sa.Text(), nullable=False),
    sa.Column('hash_password', sa.Text(), nullable=False),
    sa.Column('rol', sa.Text(), nullable=False),
    sa.Column('departamento', sa.Text(), server_default='recepcion', nullable=False),
    sa.Column('activo', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('debe_cambiar_password', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('intentos_fallidos', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('bloqueado_hasta', sa.DateTime(timezone=True), nullable=True),
    sa.Column('creado_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("rol IN ('recepcion', 'admin')", name=op.f('ck_usuarios_rol')),
    sa.CheckConstraint('usuario = lower(usuario)', name=op.f('ck_usuarios_usuario_minusculas')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_usuarios')),
    sa.UniqueConstraint('usuario', name=op.f('uq_usuarios_usuario'))
    )
    op.create_table('consultas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('usuario_id', sa.Integer(), nullable=False),
    sa.Column('especialidad_id', sa.Integer(), nullable=True),
    sa.Column('pregunta', sa.Text(), nullable=False),
    sa.Column('respuesta', sa.Text(), nullable=False),
    sa.Column('tipo', sa.Text(), nullable=False),
    sa.Column('fuentes', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
    sa.Column('creada_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("tipo IN ('respondida', 'sin_informacion', 'clinica', 'aclaracion')", name=op.f('ck_consultas_tipo')),
    sa.ForeignKeyConstraint(['especialidad_id'], ['especialidades.id'], name=op.f('fk_consultas_especialidad_id'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], name=op.f('fk_consultas_usuario_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_consultas'))
    )
    op.create_index(op.f('ix_consultas_creada_en'), 'consultas', ['creada_en'], unique=False)
    op.create_index(op.f('ix_consultas_usuario_id'), 'consultas', ['usuario_id'], unique=False)
    op.create_table('documentos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('titulo', sa.Text(), nullable=False),
    sa.Column('especialidad_id', sa.Integer(), nullable=True),
    sa.Column('categoria', sa.Text(), nullable=False),
    sa.Column('fecha_actualizacion', sa.Date(), nullable=False),
    sa.Column('visibilidad_departamentos', postgresql.ARRAY(sa.Text()), nullable=True),
    sa.Column('nombre_archivo', sa.Text(), nullable=False),
    sa.Column('archivo', sa.LargeBinary(), nullable=False),
    sa.Column('hash_archivo', sa.Text(), nullable=False),
    sa.Column('subido_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("categoria IN ('tarifas', 'citas', 'aseguradoras', 'preparacion_pruebas', 'documentacion', 'horarios_agenda', 'normas_internas', 'derivaciones')", name=op.f('ck_documentos_categoria')),
    sa.ForeignKeyConstraint(['especialidad_id'], ['especialidades.id'], name=op.f('fk_documentos_especialidad_id'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_documentos')),
    sa.UniqueConstraint('hash_archivo', 'especialidad_id', name='uq_documentos_archivo_ambito', postgresql_nulls_not_distinct=True)
    )
    op.create_index(op.f('ix_documentos_especialidad_id'), 'documentos', ['especialidad_id'], unique=False)
    op.create_table('sesiones',
    sa.Column('hash_token', sa.Text(), nullable=False),
    sa.Column('usuario_id', sa.Integer(), nullable=False),
    sa.Column('creada_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('ultima_actividad', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expira_en', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], name=op.f('fk_sesiones_usuario_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('hash_token', name=op.f('pk_sesiones'))
    )
    op.create_index(op.f('ix_sesiones_usuario_id'), 'sesiones', ['usuario_id'], unique=False)
    op.create_table('feedback',
    sa.Column('consulta_id', sa.Integer(), nullable=False),
    sa.Column('valor', sa.SmallInteger(), nullable=False),
    sa.Column('creado_en', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('valor IN (-1, 1)', name=op.f('ck_feedback_valor')),
    sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], name=op.f('fk_feedback_consulta_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('consulta_id', name=op.f('pk_feedback'))
    )
    op.create_table('fragmentos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('documento_id', sa.Integer(), nullable=False),
    sa.Column('orden', sa.Integer(), nullable=False),
    sa.Column('contexto', sa.Text(), nullable=False),
    sa.Column('texto', sa.Text(), nullable=False),
    sa.Column('embedding', pgvector.sqlalchemy.vector.VECTOR(dim=1536), nullable=False),
    sa.Column('modelo_embedding', sa.Text(), nullable=False),
    sa.Column('tsv', postgresql.TSVECTOR(), sa.Computed("to_tsvector('public.es_clinica'::regconfig, contexto || ' ' || texto) || to_tsvector('public.literal_clinica'::regconfig, contexto || ' ' || texto)", persisted=True), nullable=False),
    sa.ForeignKeyConstraint(['documento_id'], ['documentos.id'], name=op.f('fk_fragmentos_documento_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fragmentos'))
    )
    op.create_index(op.f('ix_fragmentos_documento_id'), 'fragmentos', ['documento_id'], unique=False)
    op.create_index('ix_fragmentos_embedding', 'fragmentos', ['embedding'], unique=False, postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'})
    op.create_index('ix_fragmentos_tsv', 'fragmentos', ['tsv'], unique=False, postgresql_using='gin')


def downgrade() -> None:
    op.drop_index('ix_fragmentos_tsv', table_name='fragmentos', postgresql_using='gin')
    op.drop_index('ix_fragmentos_embedding', table_name='fragmentos', postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'})
    op.drop_index(op.f('ix_fragmentos_documento_id'), table_name='fragmentos')
    op.drop_table('fragmentos')
    op.drop_table('feedback')
    op.drop_index(op.f('ix_sesiones_usuario_id'), table_name='sesiones')
    op.drop_table('sesiones')
    op.drop_index(op.f('ix_documentos_especialidad_id'), table_name='documentos')
    op.drop_table('documentos')
    op.drop_index(op.f('ix_consultas_usuario_id'), table_name='consultas')
    op.drop_index(op.f('ix_consultas_creada_en'), table_name='consultas')
    op.drop_table('consultas')
    op.drop_table('usuarios')
    op.drop_index('uq_especialidades_nombre', table_name='especialidades')
    op.drop_table('especialidades')
    op.execute("DROP TEXT SEARCH CONFIGURATION public.literal_clinica")
    op.execute("DROP TEXT SEARCH CONFIGURATION public.es_clinica")
    op.execute("DROP EXTENSION unaccent")
    op.execute("DROP EXTENSION vector")
