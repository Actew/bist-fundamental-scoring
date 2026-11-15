import csv
import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from src.providers.datastore import DataStoreValidationError
from src.providers.datastore_identity import load_datastore_ticker_history
from src.services.import_datastore import import_datastore_sources
from tests.test_datastore_import import daily_fixture


class DataStoreIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.evidence = self.root / 'evidence.pdf'
        self.evidence.write_bytes(b'%PDF-test-official-evidence-fixture')
        self.policy = self.root / 'history.toml'
        self.rule = f'''[[aliases]]
source_code="TRALT"
company_code="KOZAL"
valid_from=2025-11-24
announcement_date=2025-11-12
source_url="https://www.borsaistanbul.com/files/example.pdf"
evidence_path={json.dumps(self.evidence.as_posix())}
evidence_sha256="{hashlib.sha256(self.evidence.read_bytes()).hexdigest()}"
confirmation_url="https://www.kap.org.tr/tr/Bildirim/example"
confirmation_published_at="2025-11-21T09:31:07+03:00"
'''
        self.policy.write_text('version="test-1"\n'+self.rule,encoding='utf-8')

    def test_effective_date_boundary_original_fields_and_no_verification_promotion(self):
        history = load_datastore_ticker_history(self.policy)
        original = {'company_code':'TRALT','instrument_code':'TRALT.E','raw_fields_json':'original',
                    'verification_status':'SOURCE_REPORTED','available_at':None}
        self.assertIs(history.apply(original,date(2025,11,23)),original)
        mapped = history.apply(original,date(2025,11,24))
        self.assertEqual(mapped['company_code'],'KOZAL')
        self.assertEqual(mapped['instrument_code'],'TRALT.E')
        self.assertEqual(mapped['raw_fields_json'],'original')
        self.assertEqual(mapped['verification_status'],'SOURCE_REPORTED')
        self.assertIsNone(mapped['available_at'])
        self.assertEqual(original['company_code'],'TRALT')
        self.assertEqual(json.loads(mapped['identity_mapping_json'])['valid_from'],'2025-11-24')
        unrelated = {'company_code':'TRMET'}
        self.assertIs(history.apply(unrelated,date(2026,1,1)),unrelated)

    def test_old_code_payload_does_not_change(self):
        original = {'company_code':'KOZAL','instrument_code':'KOZAL.E'}
        self.assertIs(load_datastore_ticker_history(self.policy).apply(original,date(2025,11,21)),original)

    def test_relative_identity_evidence_respects_explicit_archive_root_without_fallback(self):
        archive = self.root / 'separate_archive'
        archive.mkdir()
        (archive/'identity.pdf').write_bytes(self.evidence.read_bytes())
        self.policy.write_text(('version="test-1"\n'+self.rule).replace(
            json.dumps(self.evidence.as_posix()), '"identity.pdf"'), encoding='utf-8')
        history = load_datastore_ticker_history(self.policy, archive_root=archive)
        self.assertEqual(history.apply({'company_code':'TRALT'}, date(2026,1,1))['company_code'], 'KOZAL')
        with self.assertRaisesRegex(DataStoreValidationError, 'unavailable'):
            load_datastore_ticker_history(self.policy, archive_root=self.root/'missing_archive').apply(
                {'company_code':'TRALT'}, date(2026,1,1))

    def test_missing_changed_evidence_and_overlapping_rules_fail(self):
        for content in (b'changed',None):
            if content is None:
                self.evidence.unlink()
            else:
                self.evidence.write_bytes(content)
            with self.assertRaises(DataStoreValidationError):
                load_datastore_ticker_history(self.policy).apply({'company_code':'TRALT'},date(2026,1,1))
        self.policy.write_text('version="test-1"\n'+self.rule+self.rule,encoding='utf-8')
        with self.assertRaisesRegex(DataStoreValidationError,'Overlapping'):
            load_datastore_ticker_history(self.policy)

    def test_future_confirmation_cannot_authorize_mapping(self):
        self.policy.write_text(('version="test-1"\n'+self.rule).replace(
            '2025-11-21T09:31:07','2025-11-25T09:31:07'),encoding='utf-8')
        with self.assertRaises(DataStoreValidationError):
            load_datastore_ticker_history(self.policy)

    def make_prices(self, *, collision=False):
        path = self.root/'prices.csv'
        daily_fixture(path,day='2025-11-21')
        with path.open(encoding='utf-8-sig',newline='') as stream:
            rows = list(csv.reader(stream,delimiter=';'))
        rows[2][1] = 'KOZAL.E'
        rows[3][0], rows[3][1] = '2025-11-24','TRALT.E'
        if collision:
            extra = list(rows[3])
            extra[1] = 'KOZAL.E'
            rows.append(extra)
        with path.open('w',encoding='utf-8-sig',newline='') as stream:
            csv.writer(stream,delimiter=';').writerows(rows)
        return path

    def test_mapping_happens_before_universe_filter_and_preserves_raw_code(self):
        dataset = import_datastore_sources(price_paths=[self.make_prices()],company_codes=['KOZAL'],
            ticker_history_path=self.policy)
        self.assertEqual(len(dataset.daily_prices),2)
        old,new = dataset.daily_prices
        self.assertEqual(old['instrument_code'],'KOZAL.E')
        self.assertNotIn('identity_mapping_json',old)
        self.assertEqual(new['instrument_code'],'TRALT.E')
        self.assertEqual(new['company_code'],'KOZAL')
        self.assertEqual(json.loads(new['raw_fields_json'])['ISLEM KODU'],'TRALT.E')
        self.assertEqual(dataset.manifest['sources'][0]['missing_company_codes'],[])
        self.assertEqual(dataset.manifest['sources'][0]['identity_mapped_records'],1)

    def test_two_source_codes_cannot_duplicate_the_same_company_day(self):
        with self.assertRaisesRegex(DataStoreValidationError,'Overlapping'):
            import_datastore_sources(price_paths=[self.make_prices(collision=True)],company_codes=['KOZAL'],
                ticker_history_path=self.policy)


if __name__=='__main__':
    unittest.main()
