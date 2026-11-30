#!/usr/bin/env python3
"""Offline evidence register. No network access or credential collection."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime, timezone

CASES = {
    'ANON-001': 'Fresh browser without credentials displays sign-in rather than private data',
    'ANON-002': 'Protected navigation requires a session',
    'ANON-003': 'Public configuration contains only intended public credentials and identifiers',
    'ANON-004': 'Anonymous database reads restricted by grants and row policies',
    'ANON-005': 'Anonymous financial information access denied',
    'ANON-006': 'Anonymous employee information access denied',
    'ANON-007': 'Anonymous client information access denied',
    'ANON-008': 'Anonymous confidential document and photograph access denied',
    'ANON-009': 'Anonymous database writes denied by grants and policies',
    'ANON-010': 'Anonymous administrative privileges denied',
    'ANON-011': 'Public static bundle reviewed for embedded business data',
}
BROWSER = {'ANON-001', 'ANON-002'}

def review(source, login='NOT TESTED', navigation='NOT TESTED'):
    source = Path(source)
    refs = []
    for name, markers in {'app.js': {'session_guard': 'if (!ME)', 'preview_storage': "localStorage.setItem('elite-link'"}, 'data.js': {'demo_seed': 'const seed =', 'demo_documents': 'documents:', 'session_read': 'sb.auth.getSession()', 'demo_jobs': 'jobs: ['}}.items():
        p = source / name
        if not p.is_file() or p.is_symlink():
            refs.append({'file': name, 'status': 'MISSING'}); continue
        lines = p.read_text(encoding='utf-8').splitlines()
        for marker, needle in markers.items():
            refs.append({'file': name, 'marker': marker, 'lines': [i for i, line in enumerate(lines, 1) if needle in line]})
    rows = []
    for key, description in CASES.items():
        result = {'ANON-001': login, 'ANON-002': navigation}.get(key, 'NOT TESTED')
        if result not in ('NOT TESTED', 'LOGIN REQUIRED', 'UNEXPECTED CONTENT'):
            raise ValueError('Invalid browser observation')
        rows.append({'id': key, 'requirement': description, 'browser_observation': result, 'server_enforcement': 'NOT VERIFIED'})
    return {'utc': datetime.now(timezone.utc).isoformat(), 'scope': 'offline evidence register', 'hosted_requests_by_tool': 0, 'cases': rows, 'source_references': refs, 'limitations': ['Browser observations are operator supplied, not independently verified.', 'A login screen does not establish API access restrictions.', 'Embedded demo data may be visible in public source; owner must classify its sensitivity.', 'No database requests or writes performed.']}

def write_report(report, output):
    p = Path(output); p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.anonymous-', dir=p.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2); f.write('\n')
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True); parser.add_argument('--output', required=True)
    for name in ('login', 'navigation'):
        parser.add_argument('--'+name, choices=('NOT TESTED', 'LOGIN REQUIRED', 'UNEXPECTED CONTENT'), default='NOT TESTED')
    a = parser.parse_args(); report = review(a.source, a.login, a.navigation); write_report(report, a.output)
    for row in report['cases']:
        print(f"{row['id']}: {row['browser_observation']}; server enforcement {row['server_enforcement']}")
    for ref in report['source_references']:
        print(ref['file'], ref.get('marker', 'MISSING'), ref.get('lines', []))
    print('[OK] Offline evidence saved; no hosted requests made by tool')

if __name__ == '__main__': main()
