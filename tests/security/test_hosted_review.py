import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from email.message import Message
from urllib.error import HTTPError

spec = importlib.util.spec_from_file_location('hosted_review', Path(__file__).resolve().parents[2] / 'tools/security/hosted_review.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

class Response:
    status = 200
    def __init__(self):
        self.headers = Message(); self.headers['Content-Security-Policy'] = "default-src 'self'"; self.headers['Set-Cookie'] = 'secret=value'
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, n): return b'fixture-secret'

class Client:
    def __init__(self): self.requests = []
    def open(self, request, timeout):
        self.requests.append(request); return Response()

class HostedTests(unittest.TestCase):
    def test_allowlist_and_redaction(self):
        c = Client(); h = hashlib.sha256(b'fixture-secret').hexdigest()
        report = m.review(dict.fromkeys(m.FILES, h), c, lambda _: None)
        self.assertEqual(len(c.requests), 10)
        self.assertTrue(all(r.get_method() == 'GET' and r.full_url.startswith(m.ORIGIN + '/') and '?' not in r.full_url for r in c.requests))
        self.assertTrue(all(r['comparison'] == 'IDENTICAL' for r in report['results']))
        self.assertNotIn('secret', json.dumps(report)); self.assertTrue(report['results'][0]['header_present']['content-security-policy'])
        with self.assertRaises(ValueError): m.fetch(c, '../other', h)
    def test_redirect_not_followed(self):
        self.assertIsNone(m.NoRedirect().redirect_request(None,None,302,'',{},'https://example.com'))
    def test_stop_on_rate_limit(self):
        class Limited:
            def open(self, req, timeout): raise HTTPError(req.full_url,429,'',Message(),None)
        result = m.review(dict.fromkeys(m.FILES, None), Limited(), lambda _: None)
        self.assertEqual(result['requests_attempted'], 1); self.assertEqual(result['results'][0]['http_status'],429)
    def test_baseline_and_private_report(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'baseline.json'; p.write_text(json.dumps({'original': dict.fromkeys(m.FILES, {'status':'PRESENT','sha256':'a'*64})}))
            self.assertEqual(m.load_baseline(p)['app.js'], 'a'*64)
            out = Path(d)/'report.json'; m.write_report({'test':True},out)
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
