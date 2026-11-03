import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.providers.peer_universe import load_peer_data
from src.sectors import load_sector_catalog


class PeerSourceGateTests(unittest.TestCase):
    def setUp(self):
        self.temp_root = Path(__file__).resolve().parents[1] / 'outputs/test_tmp'
        self.temp_root.mkdir(parents=True, exist_ok=True)

    def test_changed_archive_is_rejected_before_loading_reports(self):
        with tempfile.TemporaryDirectory(dir=self.temp_root) as directory:
            root = Path(directory)
            (root / 'manifest.csv').write_text('changed', encoding='utf-8')
            review = root / 'review.toml'
            review.write_text('schema_version=1\n[archive]\nmanifest_sha256="wrong"\n', encoding='utf-8')
            with patch('src.providers.peer_universe.load_financial_reports') as loader:
                with self.assertRaisesRegex(ValueError, 'reviewed snapshot'):
                    load_peer_data(load_sector_catalog(), reviews_path=review, dataset=root)
                loader.assert_not_called()

    def test_pending_company_cannot_extend_catalog(self):
        with tempfile.TemporaryDirectory(dir=self.temp_root) as directory:
            root = Path(directory)
            manifest = b'company_code,raw_file,raw_sha256\n'
            metadata = json.dumps([]).encode()
            (root / 'manifest.csv').write_bytes(manifest)
            (root / 'disclosures.json').write_bytes(metadata)
            review = root / 'review.toml'
            review.write_text(
                'schema_version=1\n[archive]\n'
                f'manifest_sha256="{hashlib.sha256(manifest).hexdigest()}"\n'
                f'disclosures_sha256="{hashlib.sha256(metadata).hexdigest()}"\n'
                '[[companies]]\ncompany_code="GARFA"\nstatus="PENDING_TARGET_PERIMETER"\n',
                encoding='utf-8',
            )
            base = load_sector_catalog()
            with patch('src.providers.peer_universe.load_financial_reports', return_value=()):
                catalog, approved, reports = load_peer_data(base, reviews_path=review, dataset=root)
            self.assertEqual(approved, ())
            self.assertEqual(catalog.company_codes, base.company_codes)
            self.assertNotIn('GARFA', catalog.company_codes)
            self.assertEqual(reports, ())
