import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('inventory',Path(__file__).resolve().parents[2]/'tools/security/source_inventory.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class InventoryTests(unittest.TestCase):
    def test_literals_and_no_secret_values(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'data.js').write_text("sb.from('jobs').select('*'); sb.rpc('my_payments'); sb.storage.from('photos');\nconst secret='NOT_FOR_REPORT';")
            (root/'config.js').write_text('SECRET_CONFIG_VALUE')
            r=m.inventory(root)
            self.assertIn('jobs',[x['name'] for x in r['references']])
            self.assertIn('my_payments',[x['name'] for x in r['references']])
            self.assertIn('photos',[x['name'] for x in r['references']])
            self.assertNotIn('NOT_FOR_REPORT',json.dumps(r))
            self.assertNotIn('SECRET_CONFIG_VALUE',json.dumps(r))
            self.assertIn('index.html',r['missing'])
    def test_write_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'private'/'report.json'
            m.write_report({'test':True},p)
            self.assertEqual(json.loads(p.read_text()),{'test':True})
            self.assertEqual(p.stat().st_mode & 0o777,0o600)

if __name__=='__main__': unittest.main()
