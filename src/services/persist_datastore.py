from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from src.database import get_session_factory
from src.datastore_models import DataStoreDailyPrice, DataStoreMonthlyValuation, DataStoreSource
from src.services.import_datastore import DataStoreDataset


@dataclass(frozen=True)
class DataStoreDatabaseSummary:
    sources_inserted: int
    monthly_inserted: int
    daily_inserted: int
    records_existing: int


def _json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(f"Unsupported JSON type: {type(value).__name__}")


def persist_datastore(dataset: DataStoreDataset, *, session_factory=None) -> DataStoreDatabaseSummary:
    """Atomic, insert-only persistence. Same source can safely extend a date/universe subset.

    Historical source versions coexist by source hash. No automatic latest-version
    selection, ticker aliasing, verification promotion or Company upsert occurs.
    """
    sources = {source["source_id"]: source for source in dataset.manifest["sources"]}
    for source_id, source in sources.items():
        if hashlib.sha256(Path(source["source_path"]).read_bytes()).hexdigest() != source_id:
            raise ValueError("Source changed before database import")
    added_sources = existing = 0
    counts = []
    if session_factory is None:
        session_factory = get_session_factory()
    with session_factory.begin() as session:
        dialect = session.get_bind().dialect.name
        insert = pg_insert if dialect == "postgresql" else sqlite_insert if dialect == "sqlite" else None
        if insert is None:
            raise ValueError("Unsupported database dialect")
        for source_id, source in sources.items():
            statement = insert(DataStoreSource).values(source_id=source_id, kind=source["kind"],
                metadata_json=source).on_conflict_do_nothing(index_elements=["source_id"])
            added_sources += session.execute(statement.returning(DataStoreSource.source_id)).scalar_one_or_none() is not None
        for model, records in ((DataStoreMonthlyValuation, dataset.monthly_valuations),
                               (DataStoreDailyPrice, dataset.daily_prices)):
            count = 0
            date_key = "snapshot_date" if model is DataStoreMonthlyValuation else "session_date"
            for record in records:
                if record["source_id"] not in sources:
                    raise ValueError("Record has no source manifest entry")
                if record["verification_status"] != "SOURCE_REPORTED":
                    raise ValueError("Import cannot promote source verification")
                payload = json.loads(json.dumps(record, default=_json_value))
                row = {key: record[key] for key in model.__table__.columns.keys() if key != "record_data"}
                row["record_data"] = payload
                primary = {key: row[key] for key in ("source_id", "instrument_code", date_key)}
                statement = insert(model).values(**row).on_conflict_do_nothing(index_elements=list(primary))
                inserted = session.execute(statement.returning(model.source_id)).scalar_one_or_none()
                if inserted is None:
                    stored = session.execute(select(model.record_data).filter_by(**primary)).scalar_one()
                    if stored != payload:
                        raise ValueError("Existing source record differs; no overwrite performed")
                    existing += 1
                else:
                    count += 1
            counts.append(count)
    return DataStoreDatabaseSummary(added_sources, counts[0], counts[1], existing)
