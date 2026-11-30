import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

p=Path(__file__).resolve().parents[2]/'tools/security/cross_user_review.py'
spec=importlib.util.spec_from_file_location('cross_user_review',p)
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class CrossUserTests(unittest.TestCase):
    def test_unverified_and_redacted(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'app.js').write_text("const isAdmin = 'private-value'; DB.allItems();")
            (p/'data.js').write_text("sb.rpc('my_payments');")
            r=m.review(p)
            self.assertEqual(len(r['matrix']),16)
            self.assertTrue(all(x['status']=='NOT VERIFIED' for x in r['matrix']))
            self.assertNotIn('private-value',json.dumps(r))
            self.assertEqual(r['observations'][0]['lines'],[1])
    def test_missing_source(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError): m.review(d)
    def test_private_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'nested/report.json'; m.write_report({'ok':True},p)
            self.assertEqual(json.loads(p.read_text()),{'ok':True})
            self.assertEqual(p.stat().st_mode & 0o777,0o600)
