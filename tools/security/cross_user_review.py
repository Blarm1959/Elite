#!/usr/bin/env python3
"""Offline cross-user control requirements and evidence register. No network or database access."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

# Proposed requirements; owner must approve business-specific permissions.
CASES = [
 ('CROSS-001','client','Other client job','read','Deny','jobs, client_items, documents, queries','Job membership and relation policies'),
 ('CROSS-002','team/design','Other employee hours','read/update/delete','Owner approval required; deny unauthorised access','hours','Ownership, approved reporting and mutation policies'),
 ('CROSS-003','client/team/design','Internal financial fields','read/update','Deny unless expressly permitted','payments, my_payments, items','Column exposure, finance grants and function definition'),
 ('CROSS-004','non-admin','Identity and ownership fields','create/update','Deny impersonation','profiles, hours, orders, updates, issues','Server-derived actor and immutable ownership rules'),
 ('CROSS-005','non-admin','Role and access grants','update','Deny','profiles, job_access','Role assignment and access grant policies'),
 ('CROSS-006','client','Unassigned job records','read/create/update/delete','Deny','jobs, items, queries, documents, updates, issues','Job membership enforcement on every relation'),
 ('CROSS-007','client','Internal progress and issue details','read','Deny','updates, issues, documents','Visibility flags and field restrictions'),
 ('CROSS-008','non-finance','Restricted reports and exports','read','Deny unless explicitly approved','hours, payments, items','Underlying query permissions and aggregate scope'),
 ('CROSS-009','all roles','Equivalent UI and API operation','all','Same effective authorised scope','all protected operations','Server policy independent of UI'),
 ('CROSS-010','non-admin','Protected fields','read/update','Deny unauthorised fields','profiles, items, payments, orders','Column grants, safe views and validated functions'),
 ('CROSS-011','client/team/design','Unrelated parent and child records','read/create/update/delete','Deny unauthorised parent access','orders, order_lines, items, documents','Parent membership, referential constraints and policies'),
 ('CROSS-012','client','Another client question or payment','execute','Deny','answer_query, my_payments','Function grants, caller checks and job membership'),
 ('CROSS-013','team/design','Other employee leave or task','read/update/delete','Owner approval required; deny unauthorised access','time_off, tasks','Calendar visibility, ownership and assignment rules'),
 ('CROSS-014','client','Other job photographs','read/upload','Deny','photos','Object policies and signed URL authorisation'),
 ('CROSS-015','anonymous','Protected business records','all','Deny','all protected operations','Anonymous grants and policies'),
 ('CROSS-016','admin','Administrative actions','all','Explicitly approved admin scope only','all protected operations','Admin role checks and audit controls'),
]
# Fixed descriptions; matched source text is never copied into evidence.
MARKERS = [
 ('UI-01','app.js',r'const\s+isAdmin\s*=','Browser role helpers; not server enforcement'),
 ('UI-02','app.js',r"ME\.role\s*===\s*['\"]client['\"]",'Client-specific UI routing or logic'),
 ('UI-03','app.js',r'!isMoney\(\)','Browser finance navigation guard'),
 ('UI-04','app.js',r'\bDB\.allItems\(','Broad item retrieval call; inspect server filtering'),
 ('UI-05','app.js',r'\bDB\.hours\(','Hours retrieval call; inspect reporting scope'),
 ('UI-06','data.js',r"sb\.from\(['\"]client_items['\"]\)",'Client-specific relation; definition not supplied'),
 ('UI-07','data.js',r"sb\.rpc\(['\"]my_payments['\"]\)",'Payment function reference; definition not supplied'),
 ('UI-08','data.js',r"sb\.rpc\(['\"]answer_query['\"]",'Answer function reference; definition not supplied'),
 ('UI-09','data.js',r'\bconst\s+canSee\s*=','Demo-only job visibility logic'),
 ('UI-10','data.js',r'\bclient_visible\b','Visibility flag reference; context requires manual review'),
]

def review(source):
    source=Path(source)
    files={name:(source/name).read_bytes() for name in ('app.js','data.js')}
    strings={name:raw.decode('utf-8-sig') for name,raw in files.items()}
    if not all(strings.values()):
        raise ValueError('Empty source file')
    observations=[]
    for ref,name,pattern,description in MARKERS:
        lines=sorted({strings[name].count('\n',0,m.start())+1 for m in re.finditer(pattern,strings[name])})
        observations.append(dict(reference=ref,file=name,lines=lines,description=description,status='SOURCE REFERENCE' if lines else 'NOT FOUND BY PATTERN'))
    matrix=[dict(zip(('reference','actor','target','operation','expected','components','evidence_required'),row),status='NOT VERIFIED') for row in CASES]
    return {'mode':'offline source review only','source_sha256':{name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()},'matrix':matrix,'observations':observations,'limitations':['Proposed requirements, not owner-approved permissions.','No hosted requests, credentials, SQL policies or records inspected.','Source markers and UI restrictions do not establish server enforcement.','No write or delete permissions verified.','Pattern matching is not a complete code analysis.']}

def write_report(report,output):
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.cross-user-',dir=output.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(report,f,indent=2); f.write('\n')
        os.replace(tmp,output)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--source',required=True); p.add_argument('--output',required=True); a=p.parse_args()
    report=review(a.source); write_report(report,a.output)
    print(f'[OK] {len(report["matrix"])} proposed permission cases; all NOT VERIFIED')
    for row in report['observations']:
        print(f'{row["reference"]}: {row["file"]}: {len(row["lines"])} matching lines; {row["status"]}')
    print('[OK] Offline report saved; no hosted requests made')
if __name__=='__main__': main()
