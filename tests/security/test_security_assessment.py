import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location('assessment',Path(__file__).resolve().parents[2]/'tools/security/security_assessment.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class AssessmentTests(unittest.TestCase):
    def test_observation_without_values(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/'app.js').write_text("localStorage.setItem('elite-link', 'SENSITIVE_TEST_VALUE');\n")
            r=m.assess(p)
            self.assertEqual(r['observations'][0]['id'],'AUTH-003')
            self.assertNotIn('SENSITIVE_TEST_VALUE',json.dumps(r))
    def test_header_names_only(self):
        with tempfile.TemporaryDirectory() as d:
            r=m.assess(d, {'Content-Security-Policy':'SENSITIVE_TEST_VALUE'})
            self.assertEqual(r['header_presence']['content-security-policy'],'present')
            self.assertEqual(r['header_presence']['referrer-policy'],'not observed')
            self.assertNotIn('SENSITIVE_TEST_VALUE',json.dumps(r))
    def test_operation_counts(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'data.js').write_text('x.select(); x.insert(); x.update(); x.delete(); x.rpc();')
            r=m.assess(d)
            for k in ('read','create','update','delete','rpc'): self.assertEqual(r['operation_reference_counts'][k],1)
    def test_missing_files(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(len(m.assess(d)['missing_files']),4)
