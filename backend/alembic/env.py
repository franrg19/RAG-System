from alembic import context
from sqlalchemy import create_engine

from app.config import get_settings
from app.models import Base

url = context.config.attributes.get("url") or get_settings().database_url

with create_engine(url).connect() as conexion:
    context.configure(connection=conexion, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
