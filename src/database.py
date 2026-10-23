import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.orm  import DeclarativeBase, sessionmaker

class Base(DeclarativeBase):
    pass

load_dotenv()

DATABASE_URL = os.getenv('DATABASE_URL')

if not DATABASE_URL:
    raise RuntimeError('DATABASE_URL environment variable is not set')

engine = create_engine(DATABASE_URL,
                       pool_pre_ping=True,)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    expire_on_commit=False,
)

def test_connection() -> tuple[str, str]:
    with engine.connect()  as connection:
        result = connection.execute(text("SELECT current_database(), current_user")).one()
        database_name = result [0]
        user_name = result[1]

        return database_name, user_name
