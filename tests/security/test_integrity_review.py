import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
p=Path(__file__).resolve().parents[2]/'tools/security/integrity_review.py'
spec=importlib.util.spec_from_file_location('integrity_review',p)
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class IntegrityTests(unittest.TestCase):
    def test_comparison(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'a'; b=Path(d)/'b'; a.mkdir(); b.mkdir()
            for root in (a,b): (root/'logo.png').write_bytes(b'same')
            (a/'app.js').write_text('old'); (b/'app.js').write_text('new'); (a/'sw.js').write_text('worker')
            r=m.review(a,b); self.assertEqual(r['comparison']['logo.png'],'IDENTICAL'); self.assertEqual(r['comparison']['app.js'],'CHANGED'); self.assertEqual(r['comparison']['sw.js'],'MISSING IN COMPARISON')
    def test_markers_without_values(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'app.js').write_text('node.innerHTML = "private-value";\n esc(value);')
            r=m.review(p,p); self.assertNotIn('private-value',json.dumps(r)); self.assertEqual(r['observations']['original'][0]['lines'],[1])
    def test_private_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'nested/report.json'; m.write_report({'ok':True},p); self.assertEqual(json.loads(p.read_text()),{'ok':True}); self.assertEqual(p.stat().st_mode & 0o777,0o600)
    def test_missing_source(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): m.inventory(d)
