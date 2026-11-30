import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import os

spec = importlib.util.spec_from_file_location('consolidated_report', Path(__file__).resolve().parents[2] / 'tools/security/consolidated_report.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class ConsolidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for e in ('original','managed'):
            for k, d in {
                'inventory': {'files':[{}], 'references':[{'name':'SECRET_MARKER'}]},
                'assessment': {'observations':[{}]},
                'authorisation': {'policy_status':'NOT VERIFIED','operations':[{'kind':'relation','server_enforcement':'NOT VERIFIED'}]},
                'cross-user': {'matrix':[{'status':'NOT VERIFIED'}]},
                'storage-recovery': {'observations':[{}],'recovery':[{'status':'NOT VERIFIED'}]}
            }.items(): self.put(e+'-'+k,d)
        self.put('integrity-baseline', {'comparison':{'file':'IDENTICAL'}})
    def put(self,n,d): (self.root/(n+'.json')).write_text(json.dumps(d))
    def test_counts_and_redaction(self):
        r=m.aggregate(self.root)
        self.assertEqual(r['input_reports'],11)
        self.assertEqual(r['environments']['original']['relation_references'],1)
        self.assertEqual(r['hosted_security'],'NOT VERIFIED')
        self.assertNotIn('SECRET_MARKER',json.dumps(r))
    def test_missing(self):
        (self.root/'original-inventory.json').unlink()
        with self.assertRaises(ValueError): m.aggregate(self.root)
    def test_unexpected_status(self):
        self.put('original-cross-user',{'matrix':[{'status':'PASS'}]})
        with self.assertRaises(ValueError): m.aggregate(self.root)
    def test_private_output(self):
        p=self.root/'result.json'; m.write_report(m.aggregate(self.root),p)
        if os.name=='posix': self.assertEqual(p.stat().st_mode & 0o777,0o600)
