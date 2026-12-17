from datetime import date, datetime
import hashlib
import json
from zoneinfo import ZoneInfo

import pytest

from scripts.research import bist50_measurement_reviews as reviews

IST = ZoneInfo('Europe/Istanbul')
HEADER = ('ABC A.S. 31 Mart 2025 tarihinde sona eren ara doneme ait konsolide finansal tablolar '
          '(Tutarlar, aksi belirtilmedikce 31 Mart 2025 tarihindeki satin alma gucu cinsinden Turk Lirasi olarak)')


def report(report_id='100', code='ABC'):
    from src.providers.data import FinancialReportData
    when = datetime(2025, 5, 10, 18, 5, tzinfo=IST)
    return FinancialReportData(code, 2025, 'Q1', date(2025, 3, 31), 1, when, when, True, 'TRY', 1000,
                               'KAP', report_id, f'https://www.kap.org.tr/tr/Bildirim/{report_id}', ())


def archive(folder, report_obj, text=HEADER):
    folder.mkdir(parents=True)
    (folder / 'financial_report.pdf').write_bytes(b'%PDF-1.4 test')
    (folder / 'notice.html').write_bytes(b'<html>notice</html>')
    (folder / 'pages.json').write_text(json.dumps([{'page': 1, 'text': 'kapak'}, {'page': 2, 'text': text}]),
                                       encoding='utf-8')
    digest = lambda name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
    (folder / 'evidence.json').write_text(json.dumps(dict(
        company_code=report_obj.company_ticker, report_id=report_obj.source_report_id, scope='consolidated',
        source_url='https://www.kap.org.tr/tr/api/file/download/x', parent_url=report_obj.source_url,
        sha256=digest('financial_report.pdf'), parent_sha256=digest('notice.html'))), encoding='utf-8')


@pytest.fixture
def in_root(tmp_path, monkeypatch):
    monkeypatch.setattr(reviews, 'ROOT', tmp_path)
    return tmp_path


def test_notice_attachments_lists_kap_download_links():
    text, links = reviews.notice_attachments(
        b'<html><script>x</script><p>10.05.2025 18:05:00</p>'
        b'<a href="https://www.kap.org.tr/tr/api/file/download/abc">ABC - SPK - TR.pdf</a>'
        b'<a href="https://example.com/other">other</a></html>')
    assert '10.05.2025 18:05:00' in text and 'x' not in text.split()
    assert links == [dict(url='https://www.kap.org.tr/tr/api/file/download/abc', label='ABC - SPK - TR.pdf')]


def test_review_finds_dated_purchasing_power_header(in_root):
    rep = report()
    archive(in_root / 'notes' / 'ABC' / '100', rep)
    status, row = reviews.review_report(rep, in_root / 'notes' / 'ABC' / '100')
    assert status == 'RESTATED' and row['basis_page'] == 2
    assert row['measurement_date'] == '2025-03-31' and row['pdf_path'] == 'notes/ABC/100/financial_report.pdf'


def test_review_without_dated_evidence_or_with_changed_pdf_adds_no_row(in_root):
    rep = report()
    folder = in_root / 'notes' / 'ABC' / '100'
    archive(folder, rep, text='TMS 29 genel aciklama')
    assert reviews.review_report(rep, folder) == ('NO_DATED_EVIDENCE', None)
    (folder / 'financial_report.pdf').write_bytes(b'%PDF-changed')
    assert reviews.review_report(rep, folder) == ('EVIDENCE_IDENTITY_MISMATCH', None)
    assert reviews.review_report(rep, in_root / 'missing') == ('NOT_ARCHIVED', None)


def test_append_keeps_existing_rows_and_skips_duplicates(tmp_path):
    path = tmp_path / 'reviews.toml'
    original = 'schema_version = 1\n# comment\n\n[[reviews]]\ncompany_code = "OLD"\nreport_id = "1"\nscope = "solo"\n'
    path.write_text(original, encoding='utf-8')
    rows = [dict(company_code='NEW', report_id='2', scope='consolidated'),
            dict(company_code='OLD', report_id='1', scope='solo')]
    assert reviews.append_reviews(rows, path) == 1
    text = path.read_text(encoding='utf-8')
    assert text.startswith(original) and text.count('[[reviews]]') == 2
    assert reviews.append_reviews(rows, path) == 0
    assert path.read_text(encoding='utf-8') == text


def test_turkish_report_fallback_picks_turkish_copy_only_when_unambiguous():
    tr = dict(url='u1', label='DOAS 30 06 2026 Finansal Rapor.pdf')
    en = dict(url='u2', label='DOAS 30 06 2026 Financial Report.pdf')
    assert reviews.turkish_report_fallback([tr, en, tr, en]) == tr
    with pytest.raises(ValueError):
        reviews.turkish_report_fallback([tr, dict(url='u3', label='Faaliyet Raporu.pdf')])
    with pytest.raises(ValueError):
        reviews.turkish_report_fallback([tr, dict(url='u4', label='Konsolide Finansal Rapor.pdf')])


def test_fallback_covers_statement_and_notes_labels():
    tr = dict(url='u1', label='OYAKC 31.03.2025 Finansal Tablo ve Dipnotlar.pdf')
    en = dict(url='u2', label='OYAKC 31.03.2025 Financial Statements and Notes.pdf')
    assert reviews.turkish_report_fallback([tr, en]) == tr
    notes = dict(url='u3', label='Kontrolmatik Notes to the Consolidated Financial Statements.pdf')
    assert reviews.turkish_report_fallback([dict(url='u4', label='Kontrolmatik Finansal Tablolar ve Dipnotlar.pdf'),
                                            notes])['url'] == 'u4'
    with pytest.raises(ValueError):
        reviews.turkish_report_fallback([tr])
    with pytest.raises(ValueError):
        reviews.turkish_report_fallback([tr, dict(url='u5', label='Finansal Tablolar Financial Statements.pdf')])


def test_turkish_copy_rule_detects_english_cover_and_single_other_pdf():
    from scripts.research.bist50_measurement_reviews import first_page_language, other_attachment
    assert first_page_language('CONVENIENCE TRANSLATION OF PUBLICLY ANNOUNCED CONSOLIDATED FINANCIAL STATEMENTS') == 'en'
    assert first_page_language('KONTROLMATİK CONSOLIDATED FINANCIAL STATEMENTS FOR THE INTERIM PERIOD') == 'en'
    assert first_page_language('TÜRKİYE VAKIFLAR BANKASI KONSOLİDE FİNANSAL TABLOLAR VE DİPNOTLAR') == 'tr'
    assert first_page_language('2025 FAALİYET RAPORU') == ''
    links = [dict(url='tr', label='VAKBN KONS-0925.pdf'), dict(url='en', label='Consolidated Financial Statements'),
             dict(url='en', label='Consolidated Financial Statements')]
    assert other_attachment(links, 'en')['url'] == 'tr'
    assert other_attachment(links + [dict(url='x', label='Annex')], 'en') is None
