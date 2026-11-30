import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

p = Path(__file__).resolve().parents[2] / 'tools/security/authorisation_review.py'
spec = importlib.util.spec_from_file_location('authorisation_review', p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class AuthorisationTests(unittest.TestCase):
    def test_inventory_and_no_values(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'data.js').write_text('''function makeSupabaseDB() {
 sb.from('jobs').select('*'); sb.from('orders').select('*, order_lines(*)');
 sb.from('hours').delete().eq('id', 'SECRET_TEST_VALUE');
 sb.rpc('answer_query', {}); sb.storage.from('photos').upload('SECRET_TEST_VALUE');
 } function makeDemoDB() { sb.from('demo_only').select('*'); }''')
            r = mod.review(d)
            self.assertEqual(len(r['operations']), 5)
            self.assertEqual(len(r['nested_order_line_read_lines']), 1)
            self.assertNotIn('SECRET_TEST_VALUE', json.dumps(r))
            self.assertNotIn('demo_only', json.dumps(r))
            self.assertTrue(all(x['server_enforcement']=='NOT VERIFIED' for x in r['operations']))
    def test_missing_adapter(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,'data.js').write_text('nothing')
            with self.assertRaises(ValueError): mod.review(d)
    def test_private_output(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d,'nested','report.json')
            mod.write_report({'status':'NOT VERIFIED'},p)
            self.assertEqual(json.loads(p.read_text())['status'],'NOT VERIFIED')
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
