#!/usr/bin/env python3
"""Offline-only assessment of supplied Elite source and captured header names."""
import argparse
import json
import os
import re
from pathlib import Path


def assess(source, headers=None):
    source = Path(source)
    files = {name: (source / name).read_text(encoding='utf-8-sig') for name in ('app.js', 'data.js', 'index.html', 'config.js') if (source / name).is_file()}
    findings = []
    def flag(code, name, pattern, description):
        lines = [i for i, line in enumerate(files.get(name, '').splitlines(), 1) if re.search(pattern, line, re.I)]
        if lines:
            findings.append(dict(id=code, file=name, lines=lines, observation=description, status='source observation'))
    flag('AUTH-002', 'app.js', r"(?:qp|sp)\.get\(['\"]k['\"]\)", 'Credential parameter consumed by preview sign-in logic; assess exposure and remove password-bearing URLs.')
    flag('AUTH-003', 'app.js', r"localStorage\.setItem\(['\"]elite-link", 'Preview query string retained in browser storage; assess credential retention.')
    flag('AUTH-004', 'app.js', r'who\.onclick.*signOut.*start\(', 'Sign-out restarts application; verify preview-link reauthentication finding.')
    flag('AUTH-005', 'data.js', r'resetPasswordForEmail|PASSWORD_RECOVERY|updateUser', 'Password recovery and password update use provider SDK; provider settings not verified.')
    flag('AUTH-006', 'app.js', r'location\.pathname\s*\+\s*location\.search', 'Query string included in application start URL; inspect credential-bearing shortcut risk.')
    flag('API-003', 'app.js', r'const isAdmin|const isStaff|const isMoney|ME\.role\s*===', 'Client-side role logic exists; server-side enforcement must be verified independently.')
    flag('API-014', 'config.js', r'SERVICE_ROLE|SECRET_KEY|sb_secret_', 'Possible privileged configuration identifier; inspect privately, no value emitted.')
    flag('WEB-004', 'config.js', r'SUPABASE_ANON_KEY|SUPABASE_URL|ORDER_SHEET_ID', 'Frontend configuration references external services; anonymous key is not inherently a secret.')
    flag('WEB-002', 'index.html', r'<script[^>]*src=[\"\']https?://', 'External script dependency present; review origin pinning and integrity.')
    flag('WEB-003', 'app.js', r'serviceWorker\.register', 'Service worker registration exists; review update and caching behaviour.')
    # Record capability categories only, not request URLs, payloads or credentials.
    data = files.get('data.js', '')
    counts = {k: len(re.findall(p, data)) for k,p in {'read':r'\.select\(', 'create':r'\.insert\(', 'update':r'\.update\(', 'delete':r'\.delete\(', 'rpc':r'\.rpc\(', 'storage_upload':r'\.upload\(', 'signed_url':r'\.createSignedUrl\('}.items()}
    header_review = None
    if headers is not None:
        if not isinstance(headers, dict):
            raise ValueError('Header capture must be a JSON object')
        names = {str(k).lower() for k in headers}
        expected = ['strict-transport-security','content-security-policy','x-frame-options','x-content-type-options','referrer-policy','permissions-policy']
        header_review = {h: 'present' if h in names else 'not observed' for h in expected}
    return {'mode':'offline only', 'files_reviewed':sorted(files), 'missing_files':sorted({'app.js','data.js','index.html','config.js'}-files.keys()), 'observations':findings, 'operation_reference_counts':counts, 'header_presence':header_review, 'limitations':['Pattern matching is not a complete parser; counts are source references, not endpoint counts.','Header presence does not prove effective protection; absent X-Frame-Options may be covered by CSP.','No hosted requests made; database grants, RLS, RPC bodies, authentication settings and write permissions remain unverified.']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', required=True, type=Path)
    p.add_argument('--headers', type=Path, help='Existing captured header JSON; never fetched by this tool')
    p.add_argument('--output', required=True, type=Path)
    a=p.parse_args()
    if not a.source.is_dir(): p.error('Source directory does not exist')
    report=assess(a.source, json.loads(a.headers.read_text(encoding='utf-8-sig')) if a.headers else None)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    fd=os.open(a.output, os.O_WRONLY|os.O_CREAT|os.O_TRUNC, 0o600)
    with os.fdopen(fd,'w') as f:
        os.fchmod(f.fileno(),0o600)
        json.dump(report,f,indent=2); f.write('\n')
    print(f"[OK] {len(report['files_reviewed'])} files reviewed; {len(report['observations'])} source observations")
    for finding in report['observations']: print(f"{finding['id']}: {finding['file']} lines {','.join(map(str,finding['lines']))}")
    print('Operation references:', report['operation_reference_counts'])
    if report['header_presence'] is not None: print('Captured headers:',report['header_presence'])
    print('[OK] Offline assessment saved; no hosted requests made')

if __name__=='__main__': main()
