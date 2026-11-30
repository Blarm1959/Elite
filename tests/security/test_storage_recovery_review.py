import importlib.util
from pathlib import Path
import tempfile
import unittest
import json

MODULE = Path(__file__).resolve().parents[2] / 'tools/security/storage_recovery_review.py'
spec = importlib.util.spec_from_file_location('storage_recovery_review', MODULE)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class StorageRecoveryTests(unittest.TestCase):
    def fixture(self, root):
        for name in m.REQUIRED: (root/name).write_text('')
        (root/'data.js').write_text("sb.storage.from('photos').createSignedUrl(path, 3600);\n")
        (root/'config.js').write_text('SUPABASE_ANON_KEY = "SECRET_TEST_VALUE";')

    def test_references_and_redaction(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.fixture(root); r=m.review(root)
            self.assertEqual(next(x for x in r['observations'] if x['reference']=='STO-004')['lines'], [1])
            self.assertNotIn('SECRET_TEST_VALUE',json.dumps(r))

    def test_recovery_unverified(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.fixture(root); r=m.review(root)
            self.assertEqual(len(r['recovery']),4)
            self.assertTrue(all(x['status']=='NOT VERIFIED' for x in r['recovery']))

    def test_missing_source(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): m.review(d)

    def test_private_report(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.fixture(root); p=root/'out'/'report.json'
            m.write_report(m.review(root),p)
            self.assertEqual(p.stat().st_mode & 0o777,0o600)
            self.assertEqual(json.loads(p.read_text())['mode'],'offline only')
