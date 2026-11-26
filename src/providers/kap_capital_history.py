"""Point-in-time capital observations; incomplete coverage never certifies shares."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import csv
import hashlib
from pathlib import Path
from typing import Iterable

from src.file_io import data_path
from src.providers.kap_capital import ISTANBUL, parse_capital_html
from src.providers.share_counts import ShareCountRecord


@dataclass(frozen=True)
class CapitalObservation:
    company_code: str
    disclosure_id: str
    published_at: datetime
    registration_date: date
    prior_capital: Decimal
    registered_capital: Decimal
    source_url: str
    sha256: str
    group_count: int
    group_capital_reconciled: bool
    rights_start_date: date | None = None
    capital_increase_date: date | None = None

    def __post_init__(self):
        if self.published_at.tzinfo is None:
            raise ValueError('Publication must be timezone aware')
        for amount in (self.prior_capital, self.registered_capital):
            if not amount.is_finite() or amount <= 0:
                raise ValueError('Capital must be finite and positive')

    def as_unverified_share_record(self, *, fetched_at: datetime) -> ShareCountRecord:
        """Conservative registration observation, not the market ex-date.

        Quoted nominal unit = 1 TRY remains explicit and unverified here.
        Never substitute a class amount for an issuer amount.
        """
        single = self.group_count == 1 and self.group_capital_reconciled
        return ShareCountRecord(
            company_code=self.company_code, effective_date=self.registration_date,
            available_at=self.published_at,
            shares_outstanding=self.registered_capital, paid_in_capital=self.registered_capital,
            nominal_value=Decimal(1), currency='TRY', source_name='KAP_CAPITAL_OBSERVATION',
            source_id=self.disclosure_id, source_url=self.source_url, fetched_at=fetched_at,
            validation_status='KAP_REPORTED', share_class_verified=single,
            quantity_basis='QUOTED_NOMINAL_UNITS',
            valuation_scope='SINGLE_PRICE_ISSUER' if single else
                            'MULTI_PRICE_ISSUER' if self.group_count > 1 else 'UNSPECIFIED',
        )


def load_capital_observations(root: str | Path, company_codes: set[str]) -> tuple[CapitalObservation, ...]:
    root = data_path(root)
    observations = []
    with (root / 'notice_manifest.csv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if row['company_code'] not in company_codes or row['download_status'] != 'DOWNLOADED':
                continue
            content = (root / 'notices' / row['company_code'] / row['disclosure_id'] / 'notice.html').read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            if not row['sha256'] or digest != row['sha256']:
                raise ValueError(f'Capital evidence hash mismatch: {row["disclosure_id"]}')
            parsed = parse_capital_html(content)
            # A proposal, approval, or merger registration is not a capital
            # registration observation. Retain it in the original manifest.
            published = datetime.fromisoformat(row['published_at'])
            if (parsed['parse_status'] != 'PARSED' or not parsed['registration_date']
                    or parsed['registration_date'] > published.date()):
                continue
            groups = parsed['capital_groups']
            reconciled = (bool(groups) and len({g['isin'] for g in groups}) == len(groups)
                          and all(g['current_capital'] is not None for g in groups)
                          and sum(g['current_capital'] for g in groups) == parsed['prior_capital'])
            observations.append(CapitalObservation(
                company_code=row['company_code'], disclosure_id=row['disclosure_id'],
                published_at=published,
                registration_date=parsed['registration_date'], prior_capital=parsed['prior_capital'],
                registered_capital=parsed['target_capital'], source_url=row['source_url'], sha256=digest,
                group_count=len(groups), group_capital_reconciled=reconciled,
                rights_start_date=parsed['rights_start_date'], capital_increase_date=parsed['capital_increase_date'],
            ))
    return tuple(observations)


def select_capital_observation(
    observations: Iterable[CapitalObservation], *, company_code: str, as_of: datetime,
) -> CapitalObservation | None:
    if as_of.tzinfo is None:
        raise ValueError('as_of must be timezone aware')
    as_of = as_of.astimezone(ISTANBUL)
    return max((o for o in observations if o.company_code == company_code
                and o.published_at <= as_of and o.registration_date <= as_of.date()),
               key=lambda o: (o.registration_date, o.published_at, int(o.disclosure_id)), default=None)
