"""Parse completed MKK book-entry issues, without promoting planned issues."""
from datetime import datetime
import re

from bs4 import BeautifulSoup

from src.normalization.numbers import parse_financial_number


def parse_mkk_book_entry_issue(content: bytes) -> dict | None:
    soup = BeautifulSoup(content, 'html.parser')
    for node in soup(['script', 'style']):
        node.decompose()
    text = ' '.join(soup.get_text(' ', strip=True).replace('\xa0', ' ').split())
    # The future-tense introduction describes the issuer's request. Only the
    # MKK's own completed issue clause below establishes a book-entry date.
    amounts = re.findall(r'(\d[\d.,]*)\s+TL nominal de[ğg]erli kaydi bakiye', text, flags=re.I)
    isins = re.findall(r'ISIN Kod\s*:\s*(TR[A-Z0-9]{10})', text)
    dates = re.findall(r'(\d{2}\.\d{2}\.\d{4}) tarihinde borsada i[şs]lem g[öo]ren stat[üu]de ihra[çc] edilmi[şs]tir', text, flags=re.I)
    if len(amounts) != 1 or len(isins) != 1 or len(dates) != 1:
        return None
    amount = parse_financial_number(amounts[0])
    if amount is None or amount <= 0:
        return None
    return {'issued_nominal': amount, 'isin': isins[0],
            'book_entry_date': datetime.strptime(dates[0], '%d.%m.%Y').date()}


def parse_bist_index_capital_change(content: bytes) -> dict | None:
    soup = BeautifulSoup(content, 'html.parser')
    for node in soup(['script', 'style']):
        node.decompose()
    text = ' '.join(soup.get_text(' ', strip=True).replace('\xa0', ' ').split())
    capital = re.findall(r"sermayesinin\s+(\d[\d.,]*)\s+TL.?den\s+(\d[\d.,]*)\s+TL.?ye", text, flags=re.I)
    dates = re.findall(r'(\d{1,2}\.\d{2}\.\d{4}) tarihinden itibaren BIST Pay Endekslerinin', text)
    quantities = re.findall(r'paylar[ıi]n[ıi]n say[ıi]s[ıi]\s+(\d[\d.,]*)', text, flags=re.I)
    if len(capital) != 1 or len(dates) != 1 or len(quantities) != 1:
        return None
    try:
        prior, target = map(parse_financial_number, capital[0])
        quantity = parse_financial_number(quantities[0].rstrip('.,'))
    except ValueError:
        return None
    if prior is None or target is None or prior <= 0 or target <= 0 or target != quantity:
        return None
    return {'prior_capital': prior, 'target_capital': target,
            'index_effective_date': datetime.strptime(dates[0], '%d.%m.%Y').date()}
