from alembic import context
from sqlalchemy import NullPool, create_engine

from app.core.config import load_settings
from app.models import Base

# Tests pass their own database, so they can never migrate the one in .env.
url = context.config.attributes.get("database_url")
if url is None:
    url = load_settings().database_url.get_secret_value()

with create_engine(url, poolclass=NullPool).connect() as connection:
    context.configure(
        connection=connection, target_metadata=Base.metadata, compare_server_default=True
    )
    with context.begin_transaction():
        context.run_migrations()
