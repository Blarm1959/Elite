#!/usr/bin/env python3
"""Offline, metadata-only inventory of the Elite frontend. No network operations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

FILES = ('index.html','app.js','data.js','config.js','styles.css','sw.js','manifest.webmanifest','logo.png','icon-192.png','icon-512.png')
PATTERNS = {
    'table_reference': r"\bsb\.from\(\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]",
    'rpc_reference': r"\bsb\.rpc\(\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]",
    'storage_bucket': r"\bsb\.storage\.from\(\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]",
    'database_method': r'\bDB\.([A-Za-z_][A-Za-z0-9_]*)\s*\(',
    'operation_marker': r'\.(select|insert|update|delete|upsert|upload|createSignedUrl)\s*\(',
    'auth_marker': r'\bsb\.auth\.([A-Za-z_][A-Za-z0-9_]*)\s*\(',
    'browser_storage': r'\blocalStorage\.(getItem|setItem|removeItem|clear)\s*\(',
    'network_marker': r'\b(fetch|XMLHttpRequest|loadSheet|netlifyNotify)\s*\(',
    'render_marker': r'\b(innerHTML|outerHTML|insertAdjacentHTML)\b',
}
# Restrict names to known syntax categories; resource identifiers are expected to be schema names.

def inventory(root):
    root = Path(root).resolve(strict=True)
    report = {'format_version':1,'scope':'offline literal source inventory; not verified backend permissions','files':[],'references':[],'missing':[]}
    for name in FILES:
        p = root / name
        if not p.is_file() or p.is_symlink():
            report['missing'].append(name)
            continue
        raw = p.read_bytes()
        report['files'].append({'file':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
        # Never inspect or emit config contents; hash only.
        if name not in ('app.js','data.js','index.html','sw.js'):
            continue
        for i,line in enumerate(raw.decode('utf-8-sig',errors='replace').splitlines(),1):
            for category,pattern in PATTERNS.items():
                for m in re.finditer(pattern,line):
                    value=m.group(1)
                    # Avoid accidental high-entropy/credential-like identifiers.
                    if len(value)>64 or value.lower().startswith(('github_pat_','ghp_','eyj')):
                        value='[redacted]'
                    report['references'].append({'file':name,'line':i,'category':category,'name':value})
    return report

def write_report(report, path):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,tmp=tempfile.mkstemp(prefix='.inventory-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(report,f,indent=2,ensure_ascii=False); f.write('\n')
        os.chmod(tmp,0o600)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    if a.output.resolve().is_relative_to(a.source.resolve()):
        p.error('Output must be outside the source directory')
    report=inventory(a.source)
    if not any(f['file']=='data.js' for f in report['files']):
        p.error('data.js missing: source directory is not an Elite snapshot')
    write_report(report,a.output)
    print(f"[OK] {len(report['files'])} files, {len(report['references'])} literal references, {len(report['missing'])} absent files")
    for cat in ('table_reference','rpc_reference','storage_bucket'):
        names=sorted({r['name'] for r in report['references'] if r['category']==cat})
        print(f'{cat}: {", ".join(names)}')
    print('[OK] Offline inventory saved; no hosted requests made')

if __name__=='__main__': main()
