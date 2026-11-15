import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.build_bist30_kap_dataset import CarefulClient


class PeerIdentityTests(unittest.TestCase):
    def test_alarko_carrier_fuzzy_match_and_cached_wrong_identity_are_rejected(self):
        root=Path(__file__).resolve().parents[1]/'outputs/test_tmp'
        root.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as folder:
            client=CarefulClient(Path(folder))
            cache=Path(folder)/'members/ALARK.json';cache.parent.mkdir()
            wrong=dict(companyCode='844',title='ALARKO CARRIER SANAYİ VE TİCARET A.Ş.',permaLink='844-alarko-carrier')
            right=dict(companyCode='846',title='ALARKO HOLDİNG A.Ş.',permaLink='846-alarko-holding')
            cache.write_text(json.dumps(wrong),encoding='utf-8')
            with patch.object(client,'request_json',return_value=[wrong,right]):
                self.assertEqual(client.get_company('ALARK')['companyCode'],'846')
            cache.write_text(json.dumps(wrong),encoding='utf-8')
            with patch.object(client,'request_json',return_value=[wrong]):
                with self.assertRaises(RuntimeError):client.get_company('ALARK')
