import os
from functools import lru_cache

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


load_dotenv()


def get_database_url() -> str:
    """Ortamdan zorunlu veritabanı bağlantı adresini döndür."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is not set")
    return database_url


def create_database_engine(database_url: str | None = None) -> Engine:
    """Uygulama için canlı bağlantıları önceden doğrulayan SQLAlchemy motoru oluştur."""
    url = database_url or get_database_url()
    engine_options: dict[str, object] = {"pool_pre_ping": True}
    if url.startswith("postgresql"):
        engine_options["connect_args"] = {"connect_timeout": 5}
    return create_engine(url, **engine_options)


@lru_cache(maxsize=1)
def get_database_engine() -> Engine:
    """Veritabanı motorunu yalnız istendiğinde oluştur ve süreçte tekrar kullan."""
    return create_database_engine()


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker:
    """Yerel dosya okuyucuları veritabanı ayarlarına ihtiyaç duymaz."""
    return sessionmaker(
        bind=get_database_engine(),
        autocommit=False,
        expire_on_commit=False,
    )


def test_connection(database_engine: Engine | None = None) -> tuple[str, str]:
    """PostgreSQL bağlantısını doğrula ve parola içermeyen kimlik bilgisini döndür."""
    if database_engine is None:
        database_engine = get_database_engine()
    with database_engine.connect() as connection:
        database_name, user_name = connection.execute(
            text("SELECT current_database(), current_user")
        ).one()
    return str(database_name), str(user_name)
