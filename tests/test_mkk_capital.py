from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
import unittest

from src.providers.capital_timeline import CapitalTimelineEvent, select_capital_event
from src.providers.kap_capital import ISTANBUL
from src.providers.mkk_capital import parse_bist_index_capital_change, parse_mkk_book_entry_issue
from scripts.build_bist30_kap_dataset import retry_not_before


class MkkCapitalTests(unittest.TestCase):
    def text(self, verb='edilmiştir'):
        return f'''<div>SASA POLYESTER SANAYİ A.Ş.'nin gerçekleştireceğini bildirdiği
        şarta bağlı tahsisli sermaye artırım işleminde 785.263.157,89 TL nominal değerli
        kaydi bakiye (ISIN Kod: TRASASAW91E4), şirketin talebi üzerine
        09.06.2026 tarihinde borsada işlem gören statüde ihraç {verb}.</div>'''

    def test_completed_book_entry_date_and_exact_increment_are_preserved(self):
        result = parse_mkk_book_entry_issue(self.text().replace(' ', '\xa0').encode())
        self.assertEqual(result['issued_nominal'], Decimal('785263157.89'))
        self.assertEqual(result['book_entry_date'], date(2026, 6, 9))
        self.assertEqual(result['isin'], 'TRASASAW91E4')

    def test_future_plan_and_script_text_do_not_certify_completed_issue(self):
        for text in (self.text('edilecektir'), '<script>' + self.text() + '</script>',
                     self.text() + self.text()):
            self.assertIsNone(parse_mkk_book_entry_issue(text.encode()))

    def test_index_effective_day_is_a_separate_clock_and_quantity_must_reconcile(self):
        text = '''<p>SASA POLYESTER'in çıkarılmış sermayesinin 47.040.878.514,69 TL'den
        52.501.931.146,27 TL'ye yükseltilmesi işlemleri gerçekleştirilmiş olduğundan
        9.07.2026 tarihinden itibaren BIST Pay Endekslerinin hesaplanmasında,
        şirketin paylarının sayısı 52.501.931.146,27, fiili dolaşımdaki pay oranı %53 olacaktır.</p>'''
        parsed = parse_bist_index_capital_change(text.encode())
        self.assertEqual(parsed['index_effective_date'], date(2026, 7, 9))
        self.assertEqual(parsed['target_capital'], Decimal('52501931146.27'))
        self.assertIsNone(parse_mkk_book_entry_issue(text.encode()))
        self.assertIsNone(parse_bist_index_capital_change(text.replace('sayısı 52.501.931.146,27',
                                                                     'sayısı 1.000').encode()))

    def test_new_mkk_knowledge_is_usable_only_at_its_publication_instant(self):
        known = datetime(2026, 6, 9, 17, 13, 18, tzinfo=ISTANBUL)
        event = CapitalTimelineEvent('SASA', '1615470', date(2026, 6, 9), known,
                                     Decimal('47040878514.69'), 'COMPLETED_ISSUE',
                                     'https://www.kap.org.tr/tr/Bildirim/1615470', 'hash', None,
                                     'MKK_BOOK_ENTRY_ISSUE')
        old = replace(event, disclosure_id='1606173', effective_date=date(2026, 5, 12),
                      available_at=datetime(2026, 5, 12, tzinfo=ISTANBUL), capital=Decimal('46255615356.8'))
        self.assertEqual(select_capital_event([old, event], company_code='SASA',
                         as_of=known - timedelta(seconds=1)), old)
        self.assertEqual(select_capital_event([old, event], company_code='SASA', as_of=known), event)

    def test_retry_after_accepts_http_date_as_well_as_seconds(self):
        now = datetime(2026, 11, 2, 12, tzinfo=ISTANBUL)
        self.assertEqual(retry_not_before('3600', now), now + timedelta(hours=1))
        self.assertEqual(retry_not_before('Mon, 02 Nov 2026 10:00:00 GMT', now), now + timedelta(hours=1))
        self.assertEqual(retry_not_before('bad-header', now), now + timedelta(minutes=30))
