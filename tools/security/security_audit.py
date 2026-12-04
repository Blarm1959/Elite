#!/usr/bin/env python3
"""Local Elite audit. Read-only application-data HTTP checks."""
import csv, json, os, sys, urllib.request, urllib.error, html
from datetime import datetime, timezone
from pathlib import Path
from local_test_accounts import config, psql, QUERY, select_aliases, CSV, NoRedirect

TABLES = 'profiles jobs job_access items hours materials orders order_lines issues updates tasks queries payments documents time_off'.split()
KEYS = {'job_access': ('job_id','user_id')}
STAFF = {'admin','accounts','design','team'}
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
BASE = 'http://127.0.0.1:8000'

def request(path,key,token=None,body=None):
    headers={'apikey':key,'Accept':'application/json'}
    if token: headers['Authorization']='Bearer '+token
    if body is not None: headers['Content-Type']='application/json'
    req=urllib.request.Request(BASE+path,headers=headers,data=None if body is None else json.dumps(body).encode())
    try:
        with OPENER.open(req,timeout=20) as r: return r.status,json.load(r)
    except urllib.error.HTTPError as e: return e.code,None
    except (OSError,ValueError): return 0,None

def identity(table,row): return tuple(str(row[k]) for k in KEYS.get(table,('id',)))

def expected(table,row,u):
    if u is None: return False
    role=u['role']; uid=u['id']; staff=role in STAFF; assigned=row.get('job_id') in u['jobs']
    if table=='profiles': return staff or row['id']==uid
    if table=='jobs': return staff or row['id'] in u['jobs']
    if table=='job_access': return staff or row['user_id']==uid
    if table=='payments': return role in ('admin','accounts')
    if table=='tasks': return role=='admin' or row.get('assignee')==uid
    if table in ('issues','updates','documents'): return staff or (assigned and row.get('client_visible') is True)
    if table=='queries': return staff or assigned
    return staff

def classify(status,actual,wanted):
    if status in (401,403): actual=set()
    elif status!=200 or actual is None: return 'ERROR',0,0
    extra=len(actual-wanted); missing=len(wanted-actual)
    return ('FAIL' if extra else 'REVIEW' if missing else 'PASS'),extra,missing

def main():
    if os.geteuid()!=0 or os.uname().nodename!='eliteapptesting': raise SystemExit('Local LXC root only')
    os.umask(0o077)
    c=config(); key=c['SUPABASE_ANON_KEY']; users=json.loads(psql(QUERY)); aliases=select_aliases(users)
    if c.get('LOCAL_LOGIN_ALIASES')!={a:u['email'] for a,u in aliases.items()}: raise SystemExit('Alias mapping mismatch')
    with CSV.open() as f: creds={r['id']:r for r in csv.DictReader(f)}
    if set(creds)!={u['id'] for u in users}: raise SystemExit('Credential identity mismatch')
    baseline={t:json.loads(psql(f"SELECT coalesce(json_agg(t),'[]'::json) FROM public.{t} t;")) for t in TABLES}
    results=[]
    def record(actor,check,result,detail):
        results.append(dict(actor=actor,check=check,result=result,detail=detail)); print(actor,check,result,detail,flush=True)
    for name,u in [('anonymous',None),*aliases.items()]:
        token=None
        if u:
            status,data=request('/auth/v1/token?grant_type=password',key,body={'email':u['email'],'password':creds[u['id']]['password']})
            if status!=200 or not isinstance(data,dict) or data.get('user',{}).get('id')!=u['id'] or not data.get('access_token'):
                record(name,'authentication','ERROR',f'HTTP {status}'); continue
            token=data['access_token']; record(name,'authentication','PASS','Identity verified')
        for t in TABLES:
            rows=baseline[t]; wanted={identity(t,r) for r in rows if expected(t,r,u)}
            status,data=request('/rest/v1/'+t+'?select=*',key,token)
            actual={identity(t,r) for r in data} if isinstance(data,list) else None
            result,extra,missing=classify(status,actual,wanted)
            if result=='PASS' and not rows: result='NOT TESTED'
            record(name,t+' read',result,f'HTTP {status}; expected {len(wanted)}; returned {len(actual or [])}; unexpected {extra}; missing {missing}')
            if u and u['role']=='client' and t in ('jobs','job_access','issues','updates','queries','documents') and actual is not None:
                other={identity(t,r) for r in rows if (r.get('id') if t=='jobs' else r.get('job_id')) not in u['jobs']}
                record(name,t+' unassigned jobs','FAIL' if actual & other else 'PASS' if other else 'NOT TESTED',f'Unassigned records returned: {len(actual & other)}')
        status,data=request('/rest/v1/client_items?select=*',key,token)
        want={str(r['id']) for r in baseline['items'] if u and (u['role'] in STAFF or r['job_id'] in u['jobs'])}
        got={str(r['id']) for r in data} if isinstance(data,list) else None
        result,extra,missing=classify(status,got,want)
        if isinstance(data,list) and any('days_priced' in r for r in data): result='FAIL'
        record(name,'client_items view',result,f'HTTP {status}; unexpected {extra}; missing {missing}')
        if u and u['role']=='client':
            status,data=request('/rest/v1/rpc/my_payments',key,token,body={})
            jobs={r['job_id'] for r in baseline['job_access'] if r['user_id']==u['id'] and r['sees_money']}
            want={str(r['id']) for r in baseline['payments'] if r['job_id'] in jobs}
            got={str(r['id']) for r in data} if isinstance(data,list) else None
            result,extra,missing=classify(status,got,want)
            record(name,'my_payments RPC',result,f'HTTP {status}; unexpected {extra}; missing {missing}')
        if u:
            # Storage metadata is not proof of object access; flag policy for manual verification.
            record(name,'photo object isolation','NOT TESTED','Needs job-to-object authorization baseline')
    out=Path('/opt/eliteapptesting/evidence/security')/datetime.now(timezone.utc).strftime('audit-%Y%m%dT%H%M%S%fZ'); out.mkdir(parents=True,mode=0o700)
    (out/'results.json').write_text(json.dumps(results,indent=2))
    with (out/'results.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['actor','check','result','detail']); w.writeheader(); w.writerows(results)
    counts={s:sum(r['result']==s for r in results) for s in ('PASS','FAIL','REVIEW','ERROR','NOT TESTED')}
    rows=''.join('<tr>'+''.join('<td>'+html.escape(str(r[k]))+'</td>' for k in ('actor','check','result','detail'))+'</tr>' for r in results)
    (out/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>Elite local security audit</title><style>body{font:16px system-ui;margin:2em}td,th{padding:.5em;border:1px solid #aaa}table{border-collapse:collapse}</style><h1>Elite local security audit</h1><p>'+html.escape(str(counts))+'</p><p>Read-only application-data checks against restored RLS expectations; not a comprehensive security certification. Write tests, session replay, external integrations and file isolation remain untested.</p><table><tr><th>Actor</th><th>Check</th><th>Result</th><th>Evidence</th></tr>'+rows+'</table>')
    print('Summary:',json.dumps(counts)); print('Private report:',out)
    return 1 if counts['FAIL'] or counts['ERROR'] else 0

if __name__=='__main__': sys.exit(main())
