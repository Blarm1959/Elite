import sys, tempfile, unittest, json, stat
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/security'))
import phase2_review as p
class Phase2Tests(unittest.TestCase):
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            r=p.report(Path(d),p.initial(Path(d)))
            self.assertEqual(r['counts'],{'NOT TESTED':len(p.CASES)})
            self.assertIsNone(r['hosted_static'])
    def test_browser_import_not_policy(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'anonymous-assessment.json').write_text(json.dumps({'cases':[{'id':'ANON-001','browser_observation':'LOGIN REQUIRED'},{'id':'ANON-004','browser_observation':'LOGIN REQUIRED'}]}))
            r=p.initial(root); self.assertEqual(r['ANON-001']['status'],'OBSERVED EXPECTED'); self.assertEqual(r['ANON-004']['status'],'NOT TESTED')
    def test_hosted_redaction(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'hosted-assessment.json').write_text(json.dumps({'results':[{'file':'index.html','http_status':200,'comparison':'IDENTICAL','secret':'DO-NOT-COPY','header_present':{'content-security-policy':False}}]}))
            r=p.report(root,p.initial(root)); self.assertNotIn('DO-NOT-COPY',json.dumps(r)); self.assertEqual(r['hosted_static']['homepage_headers']['content-security-policy'],'NOT OBSERVED')
    def test_private_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/'phase2-register.json'; rows=p.initial(root); rows['SESSION-02']['status']='OBSERVED UNEXPECTED'; p.write(path,json.dumps(rows)); self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o600); self.assertEqual(p.register(root)['SESSION-02']['status'],'OBSERVED UNEXPECTED')
    def test_invalid_status(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); rows=p.initial(root); rows['API-01']['status']='PASS ALL'; p.write(root/'phase2-register.json',json.dumps(rows)); self.assertRaises(ValueError,p.register,root)
