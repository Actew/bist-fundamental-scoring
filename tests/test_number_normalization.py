import unittest
from decimal import Decimal

from src.normalization.numbers import parse_financial_number


class ParseFinancialNumberTests(unittest.TestCase):
    def test_turkish_and_international_formats(self) -> None:
        cases = {
            "1.234.567": Decimal("1234567"),
            "1.234.567,89": Decimal("1234567.89"),
            "1,234,567.89": Decimal("1234567.89"),
            "-1.234.567": Decimal("-1234567"),
            "(1.234.567)": Decimal("-1234567"),
            "0": Decimal("0"),
        }
        for raw_value, expected in cases.items():
            with self.subTest(raw_value=raw_value):
                self.assertEqual(parse_financial_number(raw_value), expected)

    def test_empty_values_are_none_but_zero_is_preserved(self) -> None:
        for raw_value in (None, "", "-", "—", "NaN"):
            with self.subTest(raw_value=raw_value):
                self.assertIsNone(parse_financial_number(raw_value))
        self.assertEqual(parse_financial_number("0"), Decimal("0"))

    def test_invalid_text_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            parse_financial_number("bir milyon")


if __name__ == "__main__":
    unittest.main()
