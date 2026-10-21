from sqlalchemy import create_engine, pool

from alembic import context
from app.core.config import Settings
from app.db.base import Base
from app.models import Department, Location, Role, Ticket, TicketHistory, User  # noqa: F401

target_metadata = Base.metadata
url = Settings().database_url

if context.is_offline_mode():
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    # Migrations use a fresh connection, independent of the application's pool.
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
