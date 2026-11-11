"""Archive a small, explicit set of official supporting documents, byte for byte.

Observed company pages are current snapshots, never historical PIT evidence.
No retry is attempted after an access denial or a rate-limit response.
"""
import hashlib
import json
import time
from datetime import datetime
from pathlib import Path

import requests

from src.providers.kap_capital import ISTANBUL

SOURCES = {
    'ISCTR_issuance_1254081.pdf': 'https://www.kap.org.tr/tr/api/file/download/4028328d8df5d28f018dfade18d8432a',
    'SASA_amendment_1643990.pdf': 'https://www.kap.org.tr/tr/api/file/download/4028328d9f52dddd019fd3395f833c2e',
    'SAHOL_2025_Q3_report.pdf': 'https://www.kap.org.tr/tr/api/file/download/4028328d998eebe8019a4e9ef3c418a5',
    'BIST_pay_procedure.pdf': 'https://www.borsaistanbul.com/files/pay-piyasasi-proseduru.pdf',
    'ISCTR_current_profile.html': 'https://www.kap.org.tr/tr/sirket-bilgileri/genel/2425-turkiye-is-bankasi-a-s',
    'SAHOL_current_profile.html': 'https://www.kap.org.tr/tr/sirket-bilgileri/genel/976-haci-omer-sabanci-holding-a-s',
    'SASA_current_profile.html': 'https://www.kap.org.tr/tr/sirket-bilgileri/genel/1068-sasa-polyester-sanayi-a-s',
    'ULKER_current_profile.html': 'https://www.kap.org.tr/tr/sirket-bilgileri/genel/859-ulker-biskuvi-sanayi-a-s',
}


def pdf_payload(content: bytes) -> bytes:
    """Accept a PDF or the exact Java byte-array envelope used by KAP.

    Do not deserialize objects or guess a PDF offset inside an arbitrary file.
    """
    if content.startswith(b'%PDF-'):
        return content
    prefix = bytes.fromhex('aced0005757200025b42acf317f8060854e00200007870')
    if content.startswith(prefix) and len(content) >= len(prefix) + 4:
        size = int.from_bytes(content[len(prefix):len(prefix) + 4], 'big')
        payload = content[len(prefix) + 4:]
        if len(payload) == size and payload.startswith(b'%PDF-'):
            return payload
    raise ValueError('Response is neither PDF nor a valid KAP byte-array envelope')


def main():
    root = Path('outputs/kap_capital_evidence/support')
    root.mkdir(parents=True, exist_ok=True)
    status_path = root / 'manifest.json'
    status = json.loads(status_path.read_text(encoding='utf-8')) if status_path.exists() else {}
    session = requests.Session()
    session.headers['User-Agent'] = 'BIST-Scoring-research/1.1'
    for name, url in SOURCES.items():
        path = root / name
        if not path.exists():
            response = session.get(url, timeout=(10, 60))
            if response.status_code in {403, 429}:
                print(f'HTTP {response.status_code}; stopped, no retries')
                break
            response.raise_for_status()
            content = pdf_payload(response.content) if name.endswith('.pdf') else response.content
            # Keep original HTTP bytes as well when KAP wraps the PDF.
            (root / (name + '.response.bin')).write_bytes(response.content)
            path.write_bytes(content)
            status[name] = {'source_url': url, 'fetched_at': datetime.now(ISTANBUL).isoformat(),
                            'historical_available_at': None,
                            'sha256': hashlib.sha256(content).hexdigest(),
                            'response_sha256': hashlib.sha256(response.content).hexdigest()}
            status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
            time.sleep(2)
        if name.endswith('.pdf'):
            from pypdf import PdfReader
            pages = PdfReader(path).pages
            (root / (name + '.txt')).write_text('\n\n'.join(
                f'PAGE {i + 1}\n{page.extract_text() or ""}' for i, page in enumerate(pages)), encoding='utf-8')
        if name not in status or hashlib.sha256(path.read_bytes()).hexdigest() != status[name]['sha256']:
            raise ValueError(f'Support manifest/hash mismatch: {name}')
        parents = {'ISCTR_issuance_1254081.pdf': ('ISCTR', '1254081'),
                   'SASA_amendment_1643990.pdf': ('SASA', '1643990')}
        if name in parents:
            ticker, disclosure_id = parents[name]
            parent = root.parent / 'notices' / ticker / disclosure_id
            # Bind an attachment's knowledge time only after checking the
            # archived official parent really links to this exact file URL.
            if url in (parent / 'notice.html').read_text(encoding='utf-8'):
                evidence = json.loads((parent / 'extracted.json').read_text(encoding='utf-8'))
                status[name]['historical_available_at'] = evidence['published_at']
                status[name]['parent_disclosure_id'] = disclosure_id
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
        print(name, flush=True)


if __name__ == '__main__':
    main()
