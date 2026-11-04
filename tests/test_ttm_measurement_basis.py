from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from src.providers.measurement_basis import resolve_measurement_basis, policy_proves_nominal_date, header_proves_restated_date
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.metrics import build_metric_snapshot
from src.ratios.results import RatioStatus
from tests.test_ratio_metric_snapshots import make_report, complete_fy_values

CUT = datetime(2026, 5, 23, tzinfo=timezone.utc)


class TtmMeasurementBasisTests(unittest.TestCase):
    def test_purchasing_power_caption_synonym_and_split_day_do_not_imply_nominal_units(self):
        caption='Tutarlar bin Türk Lirasının 3 1 Aralık 2025 tarihindeki alım gücü ile ifade edilmiştir.'
        self.assertTrue(header_proves_restated_date(caption,date(2025,12,31)))
        self.assertFalse(header_proves_restated_date(caption,date(2024,12,31)))
        self.assertFalse(header_proves_restated_date(caption.replace('Türk Lirasının','Euro tutarları'),date(2025,12,31)))
        self.assertTrue(header_proves_restated_date(caption.replace('Türk Lirasının','TürkLirasının')
                        .replace('alım gücü','satın almagücü'),date(2025,12,31)))
        after='Tutarlar 31 Aralık 2025 tarihi itibarıyla satın alma gücü esasına göre bin Türk Lirası olarak ifade edilmiştir.'
        self.assertTrue(header_proves_restated_date(after,date(2025,12,31)))

    def test_nominal_policy_must_refer_to_the_current_period_and_explicitly_disapply_inflation(self):
        statement = ('31 Mart 2026 tarihli finansal tablolarda TMS 29 uygulanmamış '
                     've enflasyon düzeltmesi yapılmamıştır.')
        self.assertTrue(policy_proves_nominal_date(statement, date(2026, 3, 31)))
        self.assertFalse(policy_proves_nominal_date(statement, date(2025, 3, 31)))
        self.assertFalse(policy_proves_nominal_date('Bankalarda TMS 29 uygulanmamıştır.', date(2026, 3, 31)))
        numeric = statement.replace('31 Mart 2026', '31.03.2026')
        self.assertTrue(policy_proves_nominal_date(numeric, date(2026,3,31)))
        bank = ('31 Aralık 2024 konsolide finansal tablolar. Ana Ortaklık Banka. '
                '2023, 2024 ve 2025 yıllarında bankaların TMS 29 kapsamında enflasyon düzeltmesine tabi tutulmamasına karar verilmiştir.')
        self.assertTrue(policy_proves_nominal_date(bank,date(2024,12,31)))
        self.assertFalse(policy_proves_nominal_date(bank.replace('2024 konsolide','2026 konsolide'),date(2026,12,31)))
        self.assertFalse(policy_proves_nominal_date(bank.replace('Ana Ortaklık Banka.','Holding iştirakleri.'),date(2024,12,31)))
        current=('31 Mart 2026 konsolide finansal tablolar. Ana Ortaklık Banka. '
                 'BDDK 11340 sayılı karar uyarınca TMS 29 kapsamında enflasyon düzeltmesine tabi tutulmamasına karar verilmiştir.')
        self.assertTrue(policy_proves_nominal_date(current,date(2026,3,31)))
        self.assertFalse(policy_proves_nominal_date(current,date(2025,3,31)))

    def test_own_period_consolidation_policy_is_not_a_generic_exemption(self):
        policy=('31 Aralık 2024 konsolide finansal tablolar. '
                'Konsolide finansal tablolar hazırlanırken, Ana Ortaklık Şirket ve bağlı ortaklığının '
                'TMS 29’a göre enflasyon muhasebesi uygulanmamış finansal tabloları kullanmıştır.')
        self.assertTrue(policy_proves_nominal_date(policy,date(2024,12,31)))
        self.assertFalse(policy_proves_nominal_date(policy,date(2025,12,31)))
        self.assertFalse(policy_proves_nominal_date(policy.replace('kullanmıştır','kullanılması önerilmektedir'),date(2024,12,31)))

    def reports(self):
        return [make_report(period=p, period_end=end, available_at=pub,
                            values=complete_fy_values()) for p, end, pub in (
            ('Q1', date(2026, 3, 31), datetime(2026, 5, 1, tzinfo=timezone.utc)),
            ('FY', date(2025, 12, 31), datetime(2026, 3, 1, tzinfo=timezone.utc)),
            ('Q1', date(2025, 3, 31), datetime(2025, 5, 1, tzinfo=timezone.utc)))]

    def snapshot(self, reports):
        return build_metric_snapshot(reports, company_code='ASELS', as_of=CUT)

    def test_verified_nominal_units_allow_ttm_and_propagate_nested_warning(self):
        snapshot = self.snapshot(self.reports())
        self.assertEqual(snapshot.metrics['EBITDA_TTM'].value, Decimal(250))
        result = RawRatioEngine().calculate(snapshot, 'NET_DEBT_TO_EBITDA')
        self.assertEqual(result.status, RatioStatus.OK)
        self.assertIn('APPROXIMATE_EBITDA', result.flags)
        self.assertIn('CROSS_RELEASE_TTM', result.flags)
        self.assertIn('MEASUREMENT_BASIS_VERIFIED', result.flags)

    def test_different_purchasing_power_dates_block_both_leaf_and_ebitda(self):
        reports = [replace(r, measurement_regime='restated', measurement_date=r.period_end)
                   for r in self.reports()]
        snapshot = self.snapshot(reports)
        self.assertNotIn('NET_INCOME_TTM', snapshot.metrics)
        self.assertNotIn('EBITDA_TTM', snapshot.metrics)
        self.assertEqual(snapshot.issues['EBITDA_TTM'].status, RatioStatus.UNVERIFIED_INPUT)
        result = RawRatioEngine().calculate(snapshot, 'NET_DEBT_TO_EBITDA')
        self.assertEqual(result.status, RatioStatus.UNVERIFIED_INPUT)
        self.assertIsNone(result.value)
        self.assertTrue({'CROSS_RELEASE_TTM', 'APPROXIMATE_EBITDA', 'MEASUREMENT_BASIS_MISMATCH'} <= set(result.flags))
        self.assertTrue({r.source_report_id for r in reports} <= set(result.source_report_ids))

    def test_unknown_basis_cannot_be_assumed_nominal(self):
        reports = [replace(r, measurement_regime='unknown', measurement_evidence=()) for r in self.reports()]
        snapshot = self.snapshot(reports)
        self.assertNotIn('EBITDA_TTM', snapshot.metrics)
        self.assertIn('UNVERIFIED_MEASUREMENT_BASIS', snapshot.issues['EBITDA_TTM'].flags)
        # One verified restated source does not establish the other sources' bases.
        reports[0] = replace(self.reports()[0], measurement_regime='restated',
                             measurement_date=date(2026, 3, 31))
        self.assertNotIn('REVENUE_TTM', self.snapshot(reports).metrics)

    def test_identical_verified_restated_unit_is_allowed(self):
        reports = [replace(r, measurement_regime='restated', measurement_date=date(2025, 3, 31))
                   for r in self.reports()]
        self.assertEqual(self.snapshot(reports).metrics['REVENUE_TTM'].value, Decimal(1000))

    def test_single_filing_fy_does_not_inherit_unrelated_old_report_warning(self):
        annual = self.reports()[1]
        snapshot = build_metric_snapshot([annual], company_code='ASELS', as_of=CUT)
        result = RawRatioEngine().calculate(snapshot, 'NET_DEBT_TO_EBITDA')
        self.assertEqual(result.status, RatioStatus.OK)
        self.assertIn('SINGLE_FILING_TTM', result.flags)
        self.assertNotIn('CROSS_RELEASE_TTM', result.flags)

    def test_kap_review_is_source_locked_and_supplied_metadata_cannot_bypass_it(self):
        scratch = Path(__file__).resolve().parents[1]/'outputs/test_tmp'
        scratch.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            root = Path(directory)
            report = replace(self.reports()[0], source_name='KAP', source_url='https://kap.org.tr/10')
            pdf, parent = root/'source.pdf', root/'notice.html'
            pdf.write_bytes(b'%PDF-independent-fixture');parent.write_bytes(b'official notice fixture')
            pages = root/'pages.json'
            pages.write_text(json.dumps([dict(page=1, text='Tutarlar Türk Lirasının 31 Mart 2026 tarihi itibarıyla satın alma gücü esasına göre bin TL olarak belirtilmiştir.')]), encoding='utf-8')
            row = dict(company_code='ASELS', report_id=report.source_report_id, period_end='2026-03-31',
                scope='consolidated', currency='TRY', unit_multiplier=1,
                published_at=report.published_at.isoformat(), parent_url=report.source_url,
                source_url='https://kap.org.tr/pdf', pdf_path='source.pdf', parent_path='notice.html',
                pages_path='pages.json', basis_page=1, regime='restated', measurement_date='2026-03-31',
                sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),
                pages_sha256=hashlib.sha256(pages.read_bytes()).hexdigest())
            review = root/'review.toml'
            original = 'schema_version=1\n[[reviews]]\n'+'\n'.join(f'{k}={json.dumps(v)}' for k,v in row.items())
            review.write_text(original, encoding='utf-8')
            resolve = lambda r=report: resolve_measurement_basis(r, reviews_path=review, archive_root=root)
            self.assertEqual(resolve().measurement_date, date(2026, 3, 31))
            for path in (pdf, parent, pages):
                content = path.read_bytes();path.write_bytes(content+b'changed')
                self.assertEqual(resolve().regime, 'unknown')
                path.write_bytes(content)
            for changes in ({'unit_multiplier': 1000}, {'is_consolidated': False}, {'currency': 'USD'}):
                self.assertEqual(resolve(replace(report, **changes)).regime, 'unknown')
            review.write_text('schema_version=1\n', encoding='utf-8')
            self.assertEqual(resolve().regime, 'unknown')
