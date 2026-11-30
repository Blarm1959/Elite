#!/usr/bin/env python3
"""Offline integrity baseline and content-rendering inventory; never contacts a server."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

FILES = ('index.html','app.js','data.js','config.js','styles.css','manifest.webmanifest','logo.png','icon-192.png','icon-512.png','sw.js')
MARKERS = (
    ('INT-007','app.js',r'\binnerHTML\s*=','HTML rendering sink; review data origin and context'),
    ('INT-008','app.js',r'\binsertAdjacentHTML\s*\(','HTML insertion; review input provenance'),
    ('INT-009','app.js',r'\besc\s*\(','Escaping helper use; does not prove context safety'),
    ('INT-010','index.html',r'<(?:script|link)\b[^>]*(?:src|href)\s*=\s*[\x22\x27]https?://','External dependency; review integrity and trust'),
    ('INT-011','app.js',r'\bserviceWorker\b','Service worker reference; review cache lifecycle'),
    ('INT-015','app.js',r'\b(?:href|src)\s*=\s*[\x22\x27]\$\{','Dynamic URL attribute; review scheme and origin validation'),
    ('INT-016','app.js',r'\b(?:eval|Function)\s*\(|\bdocument\.write\s*\(','Dynamic execution or document write reference'),
)

def inventory(root):
    root=Path(root)
    if not root.is_dir(): raise FileNotFoundError(root)
    result={}
    for name in FILES:
        p=root/name
        if p.is_symlink(): raise ValueError('Unexpected symlink: '+name)
        if not p.is_file(): result[name]={'status':'ABSENT'}; continue
        raw=p.read_bytes()
        result[name]={'status':'PRESENT','bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    if not any(v['status']=='PRESENT' for v in result.values()): raise ValueError('No recognised application files')
    return result

def compare(a,b):
    return {n: ('ABSENT BOTH' if a[n]['status']==b[n]['status']=='ABSENT' else 'MISSING IN COMPARISON' if b[n]['status']=='ABSENT' else 'ADDED' if a[n]['status']=='ABSENT' else 'IDENTICAL' if a[n]['sha256']==b[n]['sha256'] else 'CHANGED') for n in FILES}

def review(original,managed):
    a,b=inventory(original),inventory(managed)
    observations={}
    for label,root in [('original',original),('managed',managed)]:
        rows=[]
        for ref,name,pattern,description in MARKERS:
            p=Path(root)/name
            s=p.read_text(encoding='utf-8-sig',errors='replace') if p.is_file() else ''
            lines=sorted({s.count('\n',0,m.start())+1 for m in re.finditer(pattern,s,re.I)})
            rows.append(dict(reference=ref,file=name,lines=lines,description=description,status='SOURCE REFERENCE' if lines else 'NOT FOUND BY PATTERN'))
        observations[label]=rows
    return {'mode':'offline only','original':a,'managed':b,'comparison':compare(a,b),'observations':observations,'limitations':['Hashes identify byte differences, not the cause or author of a change.','Original is a local snapshot, not a signed upstream baseline.','Pattern matches do not establish exploitability or safety.','Hosted deployment and storage write permissions not verified.','Missing service worker is expected in managed deployment.']}

def write_report(report,output):
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.integrity-',dir=output.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(report,f,indent=2); f.write('\n')
        os.replace(tmp,output)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--original',required=True); p.add_argument('--managed',required=True); p.add_argument('--output',required=True); p.add_argument('--baseline',help='Earlier report: compare current original and managed hashes against it'); a=p.parse_args()
    r=review(a.original,a.managed)
    if a.baseline:
        previous=json.loads(Path(a.baseline).read_text()); r['baseline_comparison']={k:compare(previous[k],r[k]) for k in ('original','managed')}
    write_report(r,a.output)
    for n,state in r['comparison'].items(): print(f'{n}: {state}')
    for label,rows in r['observations'].items():
        for row in rows: print(f'{label} {row["reference"]}: {len(row["lines"])} matching lines')
    if 'baseline_comparison' in r:
        for label,rows in r['baseline_comparison'].items():
            for n,state in rows.items(): print(f'baseline {label} {n}: {state}')
    print('[OK] Offline integrity report saved; hosted integrity NOT VERIFIED; no hosted requests made')
if __name__=='__main__': main()
