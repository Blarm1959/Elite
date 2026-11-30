#!/usr/bin/env python3
"""Unified local Phase 2 evidence register and report. No network operations."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

# Evidence categories are intentionally distinct; UI observations cannot verify API policy.
CASES = [
('ANON-001','Fresh private browser displays login only','UI'),
('ANON-002','Protected navigation unavailable before login','UI'),
('ANON-003','Owner confirms public configuration contains no privileged credentials','POLICY'),
('ANON-004','Anonymous grants and row policies deny protected reads','POLICY'),
('ANON-005','Anonymous grants deny protected writes and administrative changes','POLICY'),
('ANON-011','Owner confirms public demo data contains no confidential information','POLICY'),
('SESSION-01','Normal authorised login and logout return to sign-in','UI'),
('SESSION-02','Preview-link logout does not silently reauthenticate','UI'),
('SESSION-03','Refresh after logout does not restore signed-out identity','UI'),
('SESSION-04','Separate private sessions do not inherit identity','UI'),
('SESSION-05','Switching authorised accounts does not show previous account data','UI'),
('SESSION-06','Session expiry, revocation and recovery configuration reviewed','POLICY'),
('SESSION-07','Password-bearing URL, browser storage and shortcut risks removed','SOURCE'),
('CLIENT-01','Client A sees assigned synthetic job and not unrelated client job','UI'),
('CLIENT-02','Client B sees assigned synthetic job and not unrelated client job','UI'),
('CLIENT-03','Internal-only updates and costs absent from client view','UI'),
('CLIENT-04','Client financial and document views match approved scope','UI'),
('CLIENT-05','Server policies enforce client job, field and document isolation','POLICY'),
('STAFF-01','Workshop/design views match approved role matrix','UI'),
('STAFF-02','Employee views match approved ownership and shared-read rules','UI'),
('STAFF-03','Finance and administrator navigation match approved role matrix','UI'),
('STAFF-04','Server policies enforce staff ownership, field and role restrictions','POLICY'),
('API-01','Owner reviews grants and RLS for all 15 relations and job_access','POLICY'),
('API-02','Owner reviews field protections, views and nested order lines','POLICY'),
('API-03','Owner reviews my_payments and answer_query definitions and grants','POLICY'),
('API-04','Owner reviews report/export access and server-bound actor identity','POLICY'),
('API-05','Owner reviews invalid/expired identity rejection and audit controls','POLICY'),
('API-06','Disposable replica verifies create/update/delete and role restrictions','REPLICA'),
('API-07','Owner supplies bounded synthetic read evidence for anonymous and authenticated isolation','READ'),
('INT-01','Owner reviews Netlify/Git deployment permissions and audit history','POLICY'),
('INT-02','Offline rendering review and isolated synthetic injection tests','REPLICA'),
('INT-03','Owner reviews photo storage policies and signed URL scope','POLICY'),
('INT-04','Owner reviews confidential drawing, video and document hosting','POLICY'),
('INT-05','Owner reviews upload validation, replacement and deletion policy','POLICY'),
('INT-06','Owner reviews spreadsheet sharing and notification controls','POLICY'),
('INT-07','Owner supplies isolated restore evidence for code, data, files and policies','REPLICA'),
('INT-08','Disposable replica verifies duplicate submission and atomicity protections','REPLICA'),
]
STATUS = ('NOT TESTED','OBSERVED EXPECTED','OBSERVED UNEXPECTED','BLOCKED','NOT APPLICABLE')
KNOWN = {i:(title,kind) for i,title,kind in CASES}

def load(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 5_000_000:
        raise ValueError('Missing or invalid evidence file: '+path.name)
    data=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict): raise ValueError('Invalid evidence object')
    return data

def write(path, content):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.phase2-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: f.write(content)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def initial(root):
    rows={i:{'status':'NOT TESTED','utc':None} for i in KNOWN}
    p=root/'anonymous-assessment.json'
    if p.exists():
        for r in load(p).get('cases',[]):
            i=r.get('id'); s=r.get('browser_observation')
            if i in ('ANON-001','ANON-002') and s in ('LOGIN REQUIRED','UNEXPECTED CONTENT'):
                rows[i]={'status':'OBSERVED EXPECTED' if s=='LOGIN REQUIRED' else 'OBSERVED UNEXPECTED','utc':None}
    return rows

def register(root):
    p=root/'phase2-register.json'
    if not p.exists(): return initial(root)
    data=load(p)
    if set(data)!=set(KNOWN): raise ValueError('Unexpected register cases')
    clean={}
    for i,r in data.items():
        if r.get('status') not in STATUS: raise ValueError('Invalid register status')
        # Only fixed identifiers and verdicts are carried into report; never free text.
        clean[i]={'status':r['status'],'utc':None}
        stamp=r.get('utc')
        if stamp is not None:
            dt=datetime.fromisoformat(stamp)
            if dt.tzinfo is None: raise ValueError('Invalid observation time')
            clean[i]['utc']=dt.astimezone(timezone.utc).isoformat()
    return clean

def hosted(root):
    p=root/'hosted-assessment.json'
    if not p.exists(): return None
    d=load(p); allowed=('index.html','app.js','data.js','config.js','styles.css','manifest.webmanifest','logo.png','icon-192.png','icon-512.png','sw.js')
    rows=d.get('results',[])
    if not isinstance(rows,list) or len(rows)>10: raise ValueError('Invalid hosted results')
    seen=set(); result=[]; headers={}
    for r in rows:
        name=r.get('file')
        if name not in allowed or name in seen: raise ValueError('Invalid hosted resource')
        seen.add(name)
        http=r.get('http_status'); http=http if type(http) is int and 100<=http<=599 else None
        comparison=r.get('comparison')
        result.append({'file':name,'http_status':http,'comparison':comparison if comparison in ('IDENTICAL','CHANGED','NO BASELINE') else 'NOT VERIFIED'})
        if name=='index.html':
            for h in ('strict-transport-security','content-security-policy','x-frame-options','x-content-type-options','referrer-policy','permissions-policy','cache-control'):
                val=r.get('header_present',{}).get(h)
                headers[h]='PRESENT' if val is True else 'NOT OBSERVED' if val is False else 'NOT VERIFIED'
    return {'resources':result,'homepage_headers':headers}

def report(root, rows):
    entries=[{'id':i,'requirement':title,'evidence_type':kind,**rows[i]} for i,title,kind in CASES]
    return {'utc':datetime.now(timezone.utc).isoformat(),'status':'INTERIM — NOT A SECURITY CERTIFICATION', 'hosted_static':hosted(root),'counts':dict(Counter(r['status'] for r in entries)), 'cases':entries,'limitations':['Operator supplied observations; evidence is not independently authenticated by this tool.','UI and source findings do not verify server enforcement. Policy review is not runtime testing. Replica findings apply only to the replica.','No hosted requests or modifications by this tool. No raw evidence, credentials or personal data retained.','NOT APPLICABLE requires owner agreement; retain supporting evidence privately.']}

def markdown(d):
    lines=['# Elite — Phase 2 interim security report','',d['status'],'','Generated UTC: '+d['utc'],'','## Prior findings (historical; not automatically retested)','', '- BUG-001: preview-link logout reauthentication; credential-bearing links and storage require remediation.','- BUG-003: earlier duplicate progress submission; do not repeat hosted writes.','- Dynamic HTML/URL handling, non-atomic order insertion and orphan photo handling remain source-based concerns.','', '## Hosted static evidence','']
    h=d['hosted_static']
    if h is None: lines+=['No hosted evidence supplied.']
    else:
        lines+=['| File | HTTP | Comparison |','|---|---|---|']
        lines += [f"| {r['file']} | {r['http_status'] or 'N/A'} | {r['comparison']} |" for r in h['resources']]
        lines+=['','Homepage headers:']+[f'- {k}: {v}' for k,v in h['homepage_headers'].items()]
    lines+=['','## Verification register','','| ID | Requirement | Evidence type | Observation | UTC |','|---|---|---|---|---|']
    lines += [f"| {r['id']} | {r['requirement']} | {r['evidence_type']} | {r['status']} | {r['utc'] or 'Not recorded'} |" for r in d['cases']]
    lines+=['','## Counts','']+[f'- {k}: {v}' for k,v in d['counts'].items()]
    lines+=['','## Limitations','']+['- '+s for s in d['limitations']]
    return '\n'.join(lines)+'\n'

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--evidence',required=True); p.add_argument('--record',action='store_true',help='Prompt for operator observations; Enter preserves existing result'); a=p.parse_args(); root=Path(a.evidence)
    try:
        rows=register(root)
        if a.record:
            print('Record only completed checks with supporting private evidence. UI is not server proof. Enter retains status; q saves and stops.')
            for i,title,kind in CASES:
                print(f'{i} [{kind}] {title} — {rows[i]["status"]}')
                while True:
                    choice=input('0 not tested, 1 expected, 2 unexpected, 3 blocked, 4 N/A, Enter keep, q stop: ').strip()
                    if choice in ('','q','0','1','2','3','4'): break
                    print('Invalid choice')
                if choice=='q': break
                if choice:
                    rows[i]={'status':STATUS[int(choice)],'utc':datetime.now(timezone.utc).isoformat()}
                    write(root/'phase2-register.json',json.dumps(rows,indent=2)+'\n')
        d=report(root,rows)
        write(root/'phase2-register.json',json.dumps(rows,indent=2)+'\n')
        write(root/'phase2-assessment.json',json.dumps(d,indent=2)+'\n')
        write(root/'phase2-assessment.md',markdown(d))
        print(f'[OK] {len(CASES)} cases; {d["counts"]}; interim report saved; no hosted requests made')
    except (ValueError,KeyError,TypeError,OSError,EOFError) as exc:
        p.exit(1,'Evidence missing, invalid or input interrupted; review local files. Previously saved observations retained.\n')
if __name__=='__main__': main()
