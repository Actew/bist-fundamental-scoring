import os
import unittest
from unittest.mock import patch

from sqlalchemy import text

from src.database import create_database_engine, get_database_url


class DatabaseConfigurationTests(unittest.TestCase):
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
