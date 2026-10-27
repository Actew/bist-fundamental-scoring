from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


DEFAULT_MAPPING_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "financial_item_mappings.csv"
)
REQUIRED_MAPPING_COLUMNS = {"statement_type", "item_name", "standard_code"}


def normalize_item_name(value: str) -> str:
    """Türkçe finansal kalem adını eşleştirmeye uygun kararlı metne dönüştür."""
    text = value.casefold().translate(str.maketrans({"ı": "i", "ş": "s"}))
    text = unicodedata.normalize("NFKD", text)
    text = "".join(character for character in text if not unicodedata.combining(character))
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


@dataclass(frozen=True)
class FinancialItemMapper:
    mappings: dict[tuple[str, str], str]

    @classmethod
    def from_csv(cls, path: str | Path = DEFAULT_MAPPING_PATH) -> "FinancialItemMapper":
        mapping_path = Path(path)
        if not mapping_path.is_file():
            raise FileNotFoundError(f"Finansal kalem eşleştirme dosyası bulunamadı: {mapping_path}")

        mappings: dict[tuple[str, str], str] = {}
        with mapping_path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            missing = REQUIRED_MAPPING_COLUMNS - set(reader.fieldnames or ())
            if missing:
                raise ValueError(
                    "Eşleştirme dosyasında eksik kolonlar var: " + ", ".join(sorted(missing))
                )

            for row_number, row in enumerate(reader, start=2):
                statement_type = row["statement_type"].strip().lower()
                item_name = normalize_item_name(row["item_name"])
                standard_code = row["standard_code"].strip().upper()
                if not statement_type or not item_name or not standard_code:
                    raise ValueError(f"Eşleştirme dosyasında boş alan var; satır {row_number}")

                key = (statement_type, item_name)
                previous = mappings.get(key)
                if previous is not None and previous != standard_code:
                    raise ValueError(
                        f"Aynı finansal kalem birden fazla koda eşlenmiş; satır {row_number}"
                    )
                mappings[key] = standard_code

        return cls(mappings=mappings)

    def standard_code(self, statement_type: str, item_name: str) -> str | None:
        key = (statement_type.strip().lower(), normalize_item_name(item_name))
        return self.mappings.get(key)
