import unittest

from src.normalization.financial_items import FinancialItemMapper, normalize_item_name


class FinancialItemMappingTests(unittest.TestCase):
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
