from sqlalchemy import create_engine, text
from metrics_db import Base # Import your declarative Base
import os

# --- WARNING: This will permanently delete all data. ---

# Your database connection URL
db_url = f"postgresql://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}@db:5432/{os.environ['POSTGRES_DB']}"
engine = create_engine(db_url)

print("Connecting to the database to drop all tables...")

# Drop all tables registered with SQLAlchemy's Base
Base.metadata.drop_all(engine)
print("SQLAlchemy-managed tables dropped.")

# Drop the alembic_version table with a raw SQL command
with engine.connect() as conn:
    conn.execute(text("DROP TABLE IF EXISTS alembic_version;"))
    conn.commit() # DDL in a transaction block needs a commit

print("Alembic version table dropped. The database is now empty.")
