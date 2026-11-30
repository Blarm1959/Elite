import json
import tempfile
import unittest
from pathlib import Path
from tools.security.anonymous_review import review, write_report

class AnonymousTests(unittest.TestCase):
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            r = review(d)
            self.assertEqual(len(r['cases']), 11)
            self.assertTrue(all(c['server_enforcement']=='NOT VERIFIED' for c in r['cases']))
            self.assertEqual(r['hosted_requests_by_tool'], 0)
    def test_browser_is_not_server_proof(self):
        with tempfile.TemporaryDirectory() as d:
            r = review(d, 'LOGIN REQUIRED', 'LOGIN REQUIRED')
            self.assertEqual(r['cases'][0]['browser_observation'], 'LOGIN REQUIRED')
            self.assertEqual(r['cases'][0]['server_enforcement'], 'NOT VERIFIED')
    def test_redaction(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'data.js').write_text('const seed = SECRET_VALUE;')
            r = review(d)
            self.assertNotIn('SECRET_VALUE', json.dumps(r))
            self.assertIn([1], [x.get('lines') for x in r['source_references']])
    def test_private_report(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, 'report.json'); write_report(review(d), p)
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(p.read_text())['hosted_requests_by_tool'], 0)
