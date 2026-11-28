import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from core.browser_backup_format import allowed, validate
spec = importlib.util.spec_from_file_location('extractor', Path(__file__).resolve().parent.parent / 'scripts/extract_core_browser_backup.py')
extractor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extractor)


def snapshot():
    return dict(format='legion-browser-backup', version=1, app='bblife', account='1', profile='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', tab='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', origin='http://127.0.0.1:18763', capturedAt='2026-11-28T02:06:00Z', localStorage={'bblife:blackboard-draft:1': 'synthetic board', 'bblife:blackboard-size:v2': '400', 'bblife:review-height:daily-completed': '220', 'bblife:review-height:fat-loss-diet': '250', 'bb-smoking.v1.user.1': '{}', 'xiaobei-history': '[]'}, sessionStorage={'bb-life.notes-draft.1': 'synthetic notes'}, indexedDB=None)


class BrowserExtractionTests(unittest.TestCase):
    def test_legacy_wrapper_extracts_core_and_keeps_source(self):
        s = snapshot(); before = copy.deepcopy(s)
        out, counts = extractor.extract({'snapshot': s}, '1', s['origin'], s['profile'])
        self.assertEqual(s, before)
        self.assertEqual(counts, {'retained_local': 3, 'discarded_local': 3, 'discarded_session': 1})
        self.assertEqual(out['localStorage']['bblife:blackboard-draft:1'], s['localStorage']['bblife:blackboard-draft:1'])
        self.assertEqual(out['sessionStorage'], {})
        self.assertEqual(out['version'], 1)
        validate(out, '1')

    def test_rejects_wrong_account_profile_origin_and_unknown_keys(self):
        s = snapshot()
        for args in [('2', s['origin'], s['profile']), ('1', 'http://elsewhere', s['profile']), ('1', s['origin'], 'bad')]:
            with self.subTest(args=args), self.assertRaises(ValueError): extractor.extract(s, *args)
        for key in ['token', 'bblife:blackboard-draft:2', 'bb-smoking.v1.user.2']:
            bad = copy.deepcopy(s); bad['localStorage'][key] = 'secret-like synthetic'
            with self.subTest(key=key), self.assertRaises(ValueError): extractor.extract(bad, '1', s['origin'], s['profile'])

    def test_rejects_invalid_identity_format_values_and_database(self):
        s = snapshot()
        for key, value in [('profile', 'bad'), ('tab', ''), ('version', True), ('app', 'other'), ('capturedAt', '2026-01-01'), ('origin', 'http://a/user'), ('indexedDB', {})]:
            bad = copy.deepcopy(s); bad[key] = value
            with self.subTest(key=key), self.assertRaises((ValueError, TypeError)): extractor.extract(bad, '1', bad['origin'], bad['profile'])
        bad = copy.deepcopy(s); bad['localStorage']['xiaobei-history'] = []
        with self.assertRaises(ValueError): extractor.extract(bad, '1', s['origin'], s['profile'])

    def test_core_roundtrip_rejects_legacy_and_unrecognized_review_keys(self):
        s=snapshot()
        with self.assertRaises(ValueError): validate(s,'1')
        out,_=extractor.extract(s,'1',s['origin'],s['profile'])
        validate(json.loads(json.dumps(out)), '1')
        self.assertFalse(allowed('bblife:review-height:fat-loss-diet', '1'))
        self.assertFalse(allowed('bb-life.notes-draft.1','1',True))

    def test_cli_writes_new_file_and_receipt_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'mixed.json'; output=Path(tmp)/'core.json'
            s=snapshot(); source.write_text(json.dumps(s),'utf-8'); raw=source.read_bytes()
            args=['--source',str(source),'--output',str(output),'--account','1','--origin',s['origin'],'--profile',s['profile']]
            self.assertEqual(extractor.main(args),0)
            payload=output.read_bytes()
            self.assertEqual(extractor.main(args),1)
            self.assertEqual(output.read_bytes(),payload)
            self.assertEqual(source.read_bytes(),raw)
            receipt=json.loads(Path(str(output)+'.receipt.json').read_text())
            self.assertNotIn('synthetic board',json.dumps(receipt))

    def test_duplicate_json_keys_refused(self):
        with self.assertRaises(ValueError): json.loads('{"account":"1","account":"2"}',object_pairs_hook=extractor.unique_object)
