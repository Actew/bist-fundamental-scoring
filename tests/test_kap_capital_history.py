import csv
import hashlib
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

from scripts.build_bist30_kap_dataset import pdf_payload
from src.providers.kap_capital import ISTANBUL, parse_capital_html
from src.providers.kap_capital_history import (
    CapitalObservation, load_capital_observations, select_capital_observation,
)
from src.providers.share_counts import ShareCountValidationError


class CapitalHistoryTests(unittest.TestCase):
    def observation(self, **changes):
        original = CapitalObservation(
            'SASA', '1643990', datetime(2026, 8, 5, 21, 53, 53, tzinfo=ISTANBUL),
            date(2026, 8, 5), Decimal('47040878514.69'), Decimal('52501931146.27'),
            'https://www.kap.org.tr/tr/Bildirim/1643990', 'hash', 1, True,
            capital_increase_date=date(2026, 7, 6),
        )
        return replace(original, **changes)

    def test_registration_and_event_date_never_leak_later_publication(self):
        event = self.observation()
        for cutoff in [datetime(2026, 7, 23, tzinfo=ISTANBUL),
                       datetime(2026, 8, 5, 21, 53, 52, tzinfo=ISTANBUL)]:
            self.assertIsNone(select_capital_observation([event], company_code='SASA', as_of=cutoff))
        self.assertEqual(select_capital_observation([event], company_code='SASA',
                         as_of=event.published_at), event)

    def test_future_registration_cannot_be_selected(self):
        event = self.observation(registration_date=date(2026, 9, 1))
        self.assertIsNone(select_capital_observation([event], company_code='SASA', as_of=event.published_at))

    def test_registration_day_uses_istanbul_calendar_for_utc_cutoff(self):
        event = self.observation(registration_date=date(2026, 8, 5),
                                 published_at=datetime(2026, 8, 5, tzinfo=ISTANBUL))
        self.assertEqual(select_capital_observation([event], company_code='SASA',
                         as_of=datetime(2026, 8, 4, 21, tzinfo=timezone.utc)), event)

    def test_republication_of_old_event_does_not_override_newer_registration(self):
        current = self.observation()
        old_republished = self.observation(disclosure_id='1650000', registration_date=date(2024, 12, 23),
                                          published_at=datetime(2026, 8, 10, tzinfo=ISTANBUL))
        chosen = select_capital_observation([current, old_republished], company_code='SASA',
                                           as_of=datetime(2026, 8, 23, tzinfo=ISTANBUL))
        self.assertEqual(chosen, current)

    def test_single_group_record_is_still_unverified_and_keeps_decimal_precision(self):
        event = self.observation()
        record = event.as_unverified_share_record(fetched_at=event.published_at)
        self.assertEqual(record.shares_outstanding, Decimal('52501931146.27'))
        self.assertEqual(record.validation_status, 'KAP_REPORTED')
        self.assertIsNone(record.verified_through)
        self.assertFalse(record.nominal_value_verified)
        with self.assertRaises(ShareCountValidationError):
            replace(record, validation_status='VERIFIED')

    def test_isctr_is_not_promoted_to_single_price_issuer(self):
        event = self.observation(company_code='ISCTR', group_count=3,
                                 registered_capital=Decimal('25000000000'))
        record = event.as_unverified_share_record(fetched_at=event.published_at)
        self.assertEqual(record.valuation_scope, 'MULTI_PRICE_ISSUER')
        self.assertFalse(record.share_class_verified)
        self.assertEqual(record.paid_in_capital, Decimal('25000000000'))

    def test_group_amounts_are_scoped_to_first_isin_and_actual_headers(self):
        html = '''<table><tr><td>Pay Grup Bilgileri</td><td>Mevcut Sermaye (TL)</td>
        <td>Verilecek Menkul</td></tr><tr><td>A Grubu, ISATR, TRAISATR91N6</td><td>1.000</td>
        <td>C Grubu, ISCTR, TRAISCTR91N2</td></tr>
        <tr><td>B Grubu, ISBTR, TRAISBTR91N4</td><td>29.000</td><td></td></tr>
        <tr><td>C Grubu, ISCTR, TRAISCTR91N2</td><td>24.999.970.000</td><td></td></tr></table>'''
        groups = parse_capital_html(html.encode())['capital_groups']
        self.assertEqual(len(groups), 3)
        self.assertEqual(groups[0]['isin'], 'TRAISATR91N6')
        self.assertEqual(sum(g['current_capital'] for g in groups), Decimal('25000000000'))
        self.assertEqual(Decimal('25000000000') - groups[2]['current_capital'], Decimal('30000'))
        self.assertEqual(parse_capital_html(html.replace('Mevcut Sermaye (TL)', 'Aktifler').encode())['capital_groups'], [])

    def test_loader_ignores_proposals_and_rejects_tampered_raw_documents(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            root = Path(directory)
            folder = root / 'notices' / 'SASA' / '1'
            folder.mkdir(parents=True)
            html = '''<table><tr><td>Mevcut Sermaye (TL)</td><td>100</td></tr>
            <tr><td>Ulaşılacak Sermaye (TL)</td><td>200</td></tr></table>'''.encode()
            path = folder / 'notice.html'
            path.write_bytes(html)
            row = {'company_code': 'SASA', 'disclosure_id': '1', 'download_status': 'DOWNLOADED',
                   'published_at': '2026-08-05T21:53:53+03:00', 'source_url': 'https://www.kap.org.tr/tr/Bildirim/1',
                   'sha256': hashlib.sha256(html).hexdigest()}
            with (root / 'notice_manifest.csv').open('w', newline='', encoding='utf-8-sig') as file:
                writer = csv.DictWriter(file, fieldnames=list(row))
                writer.writeheader()
                writer.writerow(row)
            self.assertEqual(load_capital_observations(root, {'SASA'}), ())
            path.write_bytes(html + b'changed')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                load_capital_observations(root, {'SASA'})

    def test_pdf_envelope_is_validated_without_deserializing_objects(self):
        content = b'%PDF-1.5\nexample'
        prefix = bytes.fromhex('aced0005757200025b42acf317f8060854e00200007870')
        wrapped = prefix + len(content).to_bytes(4, 'big') + content
        self.assertEqual(pdf_payload(wrapped), content)
        self.assertEqual(pdf_payload(content), content)
        for invalid in [wrapped[:-1], b'html' + content, prefix + b'\0\0\0\0' + content]:
            with self.assertRaises(ValueError):
                pdf_payload(invalid)
