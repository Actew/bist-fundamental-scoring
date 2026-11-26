import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from sqlalchemy import text

from src.database import create_database_engine, get_database_url
from src.database import get_database_engine, get_session_factory


class DatabaseConfigurationTests(unittest.TestCase):
    def test_local_imports_do_not_create_an_engine_without_database_settings(self):
        code = """
import sqlalchemy
def forbidden(*args, **kwargs):
    raise AssertionError('Local imports must not create a database engine')
sqlalchemy.create_engine = forbidden
import src.database as database
import src.models, src.datastore_models
import src.services.database_ratios
assert database.get_database_engine.cache_info().currsize == 0
assert database.get_session_factory.cache_info().currsize == 0
"""
        environment = dict(os.environ, PYTHON_DOTENV_DISABLED='1')
        environment.pop('DATABASE_URL', None)
        result = subprocess.run([sys.executable, '-B', '-c', code],
            cwd=Path(__file__).resolve().parents[1], env=environment,
            capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_database_session_still_requires_explicit_configuration(self):
        get_session_factory.cache_clear()
        get_database_engine.cache_clear()
        try:
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaisesRegex(RuntimeError, 'DATABASE_URL'):
                    get_session_factory()
        finally:
            get_session_factory.cache_clear()
            get_database_engine.cache_clear()

    def test_default_session_factory_reuses_the_engine_and_original_options(self):
        get_session_factory.cache_clear()
        get_database_engine.cache_clear()
        database_engine = MagicMock()
        try:
            with patch('src.database.create_database_engine', return_value=database_engine) as create:
                factory = get_session_factory()
                self.assertIs(get_session_factory(), factory)
                self.assertIs(get_database_engine(), database_engine)
                self.assertIs(factory.kw['bind'], database_engine)
                self.assertFalse(factory.kw['autocommit'])
                self.assertFalse(factory.kw['expire_on_commit'])
                create.assert_called_once_with()
                database_engine.connect.assert_not_called()
        finally:
            get_session_factory.cache_clear()
            get_database_engine.cache_clear()

    def test_get_database_url_reads_environment(self) -> None:
        with patch.dict(os.environ, {"DATABASE_URL": "sqlite+pysqlite:///:memory:"}):
            self.assertEqual(get_database_url(), "sqlite+pysqlite:///:memory:")

    def test_get_database_url_rejects_missing_setting(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "DATABASE_URL"):
                get_database_url()

    def test_create_database_engine_builds_working_engine(self) -> None:
        database_engine = create_database_engine("sqlite+pysqlite:///:memory:")
        try:
            with database_engine.connect() as connection:
                value = connection.execute(text("SELECT 1")).scalar_one()
            self.assertEqual(value, 1)
            self.assertTrue(database_engine.pool._pre_ping)
        finally:
            database_engine.dispose()


if __name__ == "__main__":
    unittest.main()
