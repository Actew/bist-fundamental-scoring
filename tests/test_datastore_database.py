import tempfile
import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker

from src.datastore_models import DataStoreDailyPrice, DataStoreMonthlyValuation, DataStoreSource
from src.services.import_datastore import import_datastore_sources
from src.services.persist_datastore import persist_datastore
from tests.test_datastore_import import daily_fixture, valuation_fixture


class DataStoreDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        self.addCleanup(self.engine.dispose)
        with self.engine.connect() as connection:
            connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS finance")
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            for model in (DataStoreSource, DataStoreMonthlyValuation, DataStoreDailyPrice):
                model.__table__.create(connection)
            connection.commit()
        self.factory = sessionmaker(bind=self.engine)
        self.prices, self.valuations = self.root / "prices.csv", self.root / "oran202506.xlsx"
        daily_fixture(self.prices)
        valuation_fixture(self.valuations)

    def dataset(self, **kwargs):
        return import_datastore_sources(valuation_paths=[self.valuations], price_paths=[self.prices],
                                        company_codes=["TEST", "OTHER"], **kwargs)

    def count(self, model):
        with self.factory() as session:
            return session.scalar(select(func.count()).select_from(model))

    def test_roundtrip_preserves_null_zero_precision_and_unknown_availability(self):
        result = persist_datastore(self.dataset(), session_factory=self.factory)
        self.assertEqual((result.sources_inserted, result.monthly_inserted, result.daily_inserted), (2, 2, 2))
        with self.factory() as session:
            row = session.scalars(select(DataStoreMonthlyValuation).where(
                DataStoreMonthlyValuation.company_code == "TEST")).one()
            self.assertIsNone(row.pe)
            self.assertEqual(row.net_cash_dividend_try, 0)
            self.assertEqual(row.record_data["market_cap_try"], "1234567.000")
            self.assertIsNone(row.available_at)
            self.assertEqual(row.verification_status, "SOURCE_REPORTED")
            price = session.scalars(select(DataStoreDailyPrice).order_by(DataStoreDailyPrice.session_date)).first()
            self.assertEqual(price.record_data["open"], "16.370")
            self.assertEqual(price.price_adjustment, "UNKNOWN")

    def test_retry_is_idempotent_and_larger_date_subset_extends_same_source(self):
        first = persist_datastore(self.dataset(price_end=date(2026, 10, 23)), session_factory=self.factory)
        repeat = persist_datastore(self.dataset(price_end=date(2026, 10, 23)), session_factory=self.factory)
        self.assertEqual(first.daily_inserted, 1)
        self.assertEqual((repeat.sources_inserted, repeat.monthly_inserted, repeat.daily_inserted), (0, 0, 0))
        self.assertEqual(repeat.records_existing, 3)
        extended = persist_datastore(self.dataset(), session_factory=self.factory)
        self.assertEqual(extended.daily_inserted, 1)
        self.assertEqual(self.count(DataStoreDailyPrice), 2)

    def test_conflict_rolls_back_other_new_records_in_transaction(self):
        dataset = self.dataset()
        persist_datastore(dataset, session_factory=self.factory)
        new_record = {**dataset.daily_prices[0], "session_date": date(2026, 10, 27)}
        conflicting = {**dataset.daily_prices[0], "close": Decimal("999")}
        changed = replace(dataset, daily_prices=(new_record, conflicting))
        with self.assertRaisesRegex(ValueError, "differs"):
            persist_datastore(changed, session_factory=self.factory)
        self.assertEqual(self.count(DataStoreDailyPrice), 2)

    def test_changed_source_and_verification_promotion_are_rejected(self):
        dataset = self.dataset()
        promoted = replace(dataset, daily_prices=({**dataset.daily_prices[0],
                                                 "verification_status": "VERIFIED"},))
        with self.assertRaisesRegex(ValueError, "promote"):
            persist_datastore(promoted, session_factory=self.factory)
        self.assertEqual(self.count(DataStoreSource), 0)
        self.prices.write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "changed"):
            persist_datastore(dataset, session_factory=self.factory)


if __name__ == "__main__":
    unittest.main()
