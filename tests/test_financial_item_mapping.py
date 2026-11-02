import unittest

from src.normalization.financial_items import FinancialItemMapper, normalize_item_name


class FinancialItemMappingTests(unittest.TestCase):
    def test_reported_total_aliases_are_balance_sheet_only(self):
        mapper = FinancialItemMapper.from_csv()
        for label, expected in (
            ('TOPLAM DÖNEN VARLIKLAR', 'TOTAL_CURRENT_ASSETS'),
            ('TOPLAM DURAN VARLIKLAR', 'TOTAL_NON_CURRENT_ASSETS'),
            ('VARLIKLAR TOPLAMI', 'TOTAL_ASSETS'),
            ('TOPLAM KISA VADELİ YÜKÜMLÜLÜKLER', 'TOTAL_CURRENT_LIABILITIES'),
            ('TOPLAM UZUN VADELİ YÜKÜMLÜLÜKLER', 'TOTAL_NON_CURRENT_LIABILITIES'),
        ):
            with self.subTest(label=label):
                self.assertEqual(mapper.standard_code('balance_sheet', label), expected)
                self.assertIsNone(mapper.standard_code('income_statement', label))

    def test_turkish_characters_and_punctuation_are_normalized(self) -> None:
        self.assertEqual(
            normalize_item_name("  DÖNEN VARLIKLAR (Toplam) "),
            "donen varliklar toplam",
        )

    def test_known_alias_is_mapped_by_statement_type(self) -> None:
        mapper = FinancialItemMapper.from_csv()

        self.assertEqual(
            mapper.standard_code("income_statement", "Hasılat"),
            "REVENUE",
        )
        self.assertIsNone(mapper.standard_code("balance_sheet", "Hasılat"))

    def test_unknown_item_is_not_invented(self) -> None:
        mapper = FinancialItemMapper.from_csv()

        self.assertIsNone(
            mapper.standard_code("balance_sheet", "Şirkete Özel Bilinmeyen Kalem")
        )


if __name__ == "__main__":
    unittest.main()
