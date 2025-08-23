import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

# 1. Define the database URL from environment variables
DB_URL = f"postgresql://{os.environ.get('POSTGRES_USER')}:{os.environ.get('POSTGRES_PASSWORD')}@db:5432/{os.environ.get('POSTGRES_DB')}"

# 2. Create the single, shared Engine
engine = create_engine(DB_URL)

# 3. Create a session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 4. Create the dependency function for FastAPI
def get_db():
    """
    A FastAPI dependency that creates a new session for each request
    and ensures it's closed afterward.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()