from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
import unittest

from src.providers.capital_timeline import CapitalTimelineEvent, select_capital_event
from src.providers.kap_capital import ISTANBUL


class CapitalTimelineTests(unittest.TestCase):
    def event(self, **changes):
        original = CapitalTimelineEvent('SASA', '1610042', date(2026, 5, 13),
            datetime(2026, 5, 21, 18, 12, 38, tzinfo=ISTANBUL), Decimal('46255615356.8'),
            'COMPLETED_ISSUE', 'https://www.kap.org.tr/tr/Bildirim/1610042', 'hash', date(2026, 6, 3))
        return replace(original, **changes)

    def test_late_publication_does_not_backdate_knowledge_to_market_effective_date(self):
        event = self.event()
        self.assertIsNone(select_capital_event([event], company_code='SASA',
                          as_of=datetime(2026, 5, 13, 23, 59, tzinfo=ISTANBUL)))
        self.assertEqual(select_capital_event([event], company_code='SASA', as_of=event.available_at), event)

    def test_registration_is_not_used_as_market_effective_date(self):
        event = self.event()
        self.assertEqual(select_capital_event([event], company_code='SASA',
                         as_of=datetime(2026, 5, 23, tzinfo=ISTANBUL)), event)

    def test_future_event_is_ineligible_even_if_announced_beforehand(self):
        event = self.event(effective_date=date(2026, 7, 6))
        self.assertIsNone(select_capital_event([event], company_code='SASA', as_of=event.available_at))

    def test_latest_effective_event_wins_over_republication_of_old_event(self):
        current = self.event()
        republished = self.event(disclosure_id='1650000', effective_date=date(2025, 1, 1),
                                available_at=datetime(2026, 6, 1, tzinfo=ISTANBUL))
        self.assertEqual(select_capital_event([republished, current], company_code='SASA',
                         as_of=datetime(2026, 6, 2, tzinfo=ISTANBUL)), current)

    def test_proposals_and_future_sessions_are_rejected(self):
        with self.assertRaises(ValueError):
            self.event(kind='PROPOSAL')
        with self.assertRaises(ValueError):
            select_capital_event([self.event()], company_code='SASA',
                                 as_of=datetime(2026, 5, 23, tzinfo=ISTANBUL), session_date=date(2026, 5, 24))
