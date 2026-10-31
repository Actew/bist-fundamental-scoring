import json
import tempfile
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from src.providers.kap_capital import ISTANBUL, index_capital_notices, parse_capital_html, presentation_comparison


class KapCapitalTests(unittest.TestCase):
    def test_merger_totals_require_headers_and_consistent_arithmetic(self):
        html = '''<table><tr><td></td><td>Mevcut Sermaye</td>
        <td>Birleşme Nedeniyle Artırılacak Sermaye Tutarı (TL)</td>
        <td>Azaltılacak Sermaye Tutarı (TL)</td><td>Ulaşılacak Sermaye</td></tr>
        <tr><td>TOPLAM</td><td>100 TL</td><td>20 TL</td><td>0 TL</td><td>120 TL</td></tr></table>
        <table><tr><td>Kolaylaştırılmış Usulde Birleşmeye İlişkin Tescil Tarihi</td>
        <td>31.12.2025</td></tr></table>'''
        result = parse_capital_html(html.encode())
        self.assertEqual(result['target_capital'], Decimal('120'))
        self.assertEqual(result['capital_basis'], 'MERGER_TOTAL_TABLE')
        self.assertEqual(result['merger_registration_date'], date(2025, 12, 31))
        self.assertIsNone(result['registration_date'])
        self.assertFalse(result['share_count_verified'])
        for broken in (html.replace('120 TL', '121 TL'), html.replace('Mevcut Sermaye', 'Aktifler')):
            self.assertIsNone(parse_capital_html(broken.encode())['target_capital'])

    def test_registered_notice_keeps_distinct_dates_and_exact_decimals(self):
        content = """<table>
        <tr><td>Mevcut Sermaye (TL)</td><td>592.105.263</td></tr>
        <tr><td>Ulaşılacak Sermaye (TL)</td><td>5.921.052.630</td></tr>
        <tr><td>Sermaye Tescil Tarihi</td><td>24.06.2025</td></tr>
        <tr><td>Bedelsiz Pay Alma Hakkı Kullanım Başlangıç Tarihi</td><td>26.06.2025</td></tr>
        <tr><td>AEFES, TRAAEFES91A9</td><td>592.105.263</td><td>900,00000</td></tr>
        </table>""".encode()
        result = parse_capital_html(content)
        self.assertEqual(result["prior_capital"], Decimal("592105263"))
        self.assertEqual(result["target_capital"], Decimal("5921052630"))
        self.assertEqual(result["registration_date"], date(2025, 6, 24))
        self.assertEqual(result["rights_start_date"], date(2025, 6, 26))
        self.assertEqual(result["stage"], "REGISTERED")
        self.assertEqual(len(result["group_rows"]), 1)
        self.assertFalse(result["share_count_verified"])

    def test_proposal_does_not_activate_target_or_verify_share_count(self):
        result = parse_capital_html("""<table>
        <tr><td>Mevcut Sermaye (TL)</td><td>47.040.878.514,69</td></tr>
        <tr><td>Ulaşılacak Sermaye (TL)</td><td>52.501.931.146,27</td></tr>
        <tr><td>SPK Onay Tarihi</td><td>01.07.2026</td></tr>
        </table>""".encode())
        self.assertEqual(result["prior_capital"], Decimal("47040878514.69"))
        self.assertEqual(result["stage"], "PROPOSAL_OR_APPROVAL")
        self.assertFalse(result["share_count_verified"])

    def test_script_content_and_ambiguous_fields_are_not_evidence(self):
        result = parse_capital_html("""<script>Mevcut Sermaye (TL) 100</script><table>
        <tr><td>Ulaşılacak Sermaye (TL)</td><td>200</td></tr>
        <tr><td>Ulaşılacak Sermaye (TL)</td><td>300</td></tr>
        </table>""".encode())
        self.assertIsNone(result["prior_capital"])
        self.assertIsNone(result["target_capital"])
        self.assertEqual(result["parse_status"], "MISSING_FIELDS")

    def test_precision_review_never_changes_amount(self):
        exact = Decimal("5921052630")
        self.assertEqual(presentation_comparison(exact, Decimal("5921052000"), 1000),
                         "PRESENTATION_PRECISION_REVIEW")
        self.assertEqual(exact, Decimal("5921052630"))
        self.assertEqual(presentation_comparison(Decimal(100), Decimal(200), 1),
                         "CAPITAL_MISMATCH_REQUIRES_EVENT_REVIEW")

    def test_cache_deduplication_and_future_disclosures(self):
        row = {"subject": "Sermaye Artırımı - Azaltımı İşlemlerine İlişkin Bildirim",
               "publishDate": "19.06.2025 16:38:27", "disclosureIndex": 1450255,
               "stockCodes": "AEFES", "summary": "Başlangıç tarihi"}
        future = dict(row, publishDate="01.11.2026 12:00:00", disclosureIndex=9999999)
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder)
            for name in ("a.json", "b.json"):
                (path / name).write_text(json.dumps([row, future]), encoding="utf-8")
            notices = index_capital_notices(path, {"AEFES"},
                       as_of=datetime(2026, 10, 23, tzinfo=ISTANBUL))
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0].disclosure_id, "1450255")
        self.assertEqual(notices[0].published_at.hour, 16)

    def test_mergers_are_discovered_but_unrelated_fund_reports_are_not(self):
        rows = [
            {"subject": "Birleşme İşlemlerine İlişkin Bildirim", "stockCodes": "SAHOL",
             "publishDate": "01.04.2024 10:00:00", "disclosureIndex": 1, "summary": "Birleşme"},
            {"subject": "Portföy Dağılım Raporu", "stockCodes": "SAHOL",
             "publishDate": "01.04.2024 10:00:00", "disclosureIndex": 2, "summary": "Sermaye"},
        ]
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            root = Path(folder)
            (root / "a.json").write_text(json.dumps(rows), encoding="utf-8")
            notices = index_capital_notices(root, {"SAHOL"},
                       as_of=datetime(2026, 10, 23, tzinfo=ISTANBUL))
        self.assertEqual([notice.disclosure_id for notice in notices], ["1"])


if __name__ == "__main__":
    unittest.main()
