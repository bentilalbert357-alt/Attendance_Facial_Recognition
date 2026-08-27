"""
Database connection setup.

We're using SQLite for now because it needs zero setup (no server to install,
just a local file). When you're ready to move to PostgreSQL later, you only
need to change DATABASE_URL below and install psycopg2 -- none of your other
code (models.py, main.py) has to change.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = "sqlite:///./attendance.db"

# check_same_thread=False is only needed for SQLite when used with FastAPI
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """
    FastAPI will call this before each request that needs the database,
    hand the endpoint a session, then close it automatically afterwards.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
