import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('local_test_accounts',Path(__file__).resolve().parents[2]/'tools/security/local_test_accounts.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
    def users(self):
        return [{'id':f'{role}-{i}', 'email':(m.PREVIEW[role] if i==0 else f'{role}{i}')+'@example.invalid','role':role,'jobs':[i+1] if role=='client' else []} for role,n in m.COUNTS.items() for i in range(n)]
    def test_aliases(self):
        a=m.select_aliases(self.users());self.assertEqual(set(a),{'admin','accounts','design1','design2','team1','team2','client1','client2'});self.assertEqual(len({u['id'] for u in a.values()}),8)
        self.assertFalse(set(a['client1']['jobs']) & set(a['client2']['jobs']))
    def test_shared_jobs_rejected(self):
        u=self.users()
        for x in u:
            if x['role']=='client':x['jobs']=[1]
        with self.assertRaises(ValueError):m.select_aliases(u)
    def test_missing_user(self):
        with self.assertRaises(ValueError):m.select_aliases(self.users()[:-1])
    def test_patch(self):
        s='<label for="em">Email</label><input id="em" name="email" type="email" autocomplete="username" required>\nDB.signIn(d.get(\'email\'), d.get(\'password\'))'
        p=m.patch_app(s);self.assertIn('type="text"',p);self.assertIn('hasOwnProperty',p)
        with self.assertRaises(ValueError):m.patch_app(p)
    def test_sql(self):
        s=m.password_sql(self.users(),"test'\\value");self.assertIn('BEGIN;',s);self.assertIn('COMMIT;',s);self.assertIn('\\copy',s);self.assertIn('count(*) FROM auth.users',s)
if __name__=='__main__':unittest.main()
