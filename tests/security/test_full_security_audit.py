import sys
import unittest
import uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools/security'))
import full_security_audit as a

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.aliases={name:{'role':name.rstrip('12'),'id':str(uuid.uuid4()),'jobs':[]} for name in ('admin','accounts','design1','design2','team1','team2','client1','client2')}
    def test_all_tables_and_operations(self):
        total=0
        for name,u in [('anonymous',None),*self.aliases.items()]:
            fixtures,cases=a.plan(name,u,self.aliases); total+=len(cases)
            labels={x[0] for x in cases}
            self.assertEqual(len(labels),len(cases))
            for table in a.TABLES:
                for suffix in (' insert',' own update',' peer update',' own delete',' peer delete'):
                    self.assertIn(table+suffix,labels)
            self.assertEqual(len(fixtures),len(set(fixtures)))
        self.assertEqual(total,911)
    def test_sql_escaping(self):
        self.assertEqual(a.lit("a'b"),"'a''b'")
        self.assertEqual(a.lit(None),'NULL')
    def test_explicit_identities(self):
        self.assertIn('OVERRIDING SYSTEM VALUE',a.insert('jobs',{'id':-1,'code':'a'}))
        self.assertNotIn('OVERRIDING SYSTEM VALUE',a.insert('documents',{'id':-1}))
    def test_rollback_probe(self):
        sql=a.probe_sql(0,'UPDATE public.items SET stage=1 WHERE id=-1')
        self.assertIn("ERRCODE='ZX001'",sql)
        self.assertIn("EXCEPTION WHEN SQLSTATE 'ZX001'",sql)
        self.assertNotIn('COMMIT',sql)
    def test_expected_permissions(self):
        self.assertFalse(a.expected_write('payments','update','team'))
        self.assertTrue(a.expected_write('payments','update','accounts'))
        self.assertFalse(a.expected_write('hours','update','team',False))
        self.assertTrue(a.expected_write('hours','update','team',True))
        self.assertFalse(a.expected_write('profiles','update','client'))

if __name__=='__main__': unittest.main()
