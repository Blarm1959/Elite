#!/usr/bin/env python3
"""Opt-in, bounded public static-file comparison. No authentication or database access."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import tempfile
import time
from datetime import datetime, timezone
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError

ORIGIN = 'https://elite-workshop.netlify.app'
FILES = ('index.html', 'app.js', 'data.js', 'config.js', 'styles.css', 'manifest.webmanifest', 'logo.png', 'icon-192.png', 'icon-512.png', 'sw.js')
HEADERS = ('strict-transport-security', 'content-security-policy', 'x-frame-options', 'x-content-type-options', 'referrer-policy', 'permissions-policy', 'cache-control')
MAX_BYTES = 4 * 1024 * 1024
TIMEOUT = 10

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def opener():
    return build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context()), NoRedirect())

def load_baseline(path):
    p = Path(path)
    if p.is_symlink() or p.stat().st_size > 2_000_000:
        raise ValueError('Invalid baseline file')
    original = json.loads(p.read_text(encoding='utf-8'))['original']
    hashes = {}
    for name in FILES:
        row = original[name]
        if row['status'] == 'ABSENT':
            hashes[name] = None
        elif row['status'] == 'PRESENT' and re.fullmatch(r'[a-f0-9]{64}', row['sha256']):
            hashes[name] = row['sha256']
        else:
            raise ValueError('Invalid baseline entry: ' + name)
    return hashes

def fetch(client, name, baseline):
    if name not in FILES:
        raise ValueError('Resource not allowlisted')
    # The root is the public application entry point; no query or credentials.
    url = ORIGIN + ('/' if name == 'index.html' else '/' + name)
    result = {'file': name, 'path': '/' if name == 'index.html' else '/' + name,
              'utc': datetime.now(timezone.utc).isoformat(), 'comparison': 'NOT VERIFIED'}
    req = Request(url, headers={'User-Agent': 'Elite-Authorised-Static-Review/1.1.0', 'Accept-Encoding': 'identity'}, method='GET')
    try:
        with client.open(req, timeout=TIMEOUT) as response:
            result['http_status'] = response.status
            result['header_present'] = {h: h in response.headers for h in HEADERS}
            result['tls_certificate_validation'] = 'PASSED FOR HTTPS RESPONSE'
            if response.status != 200:
                return result
            if response.headers.get('Content-Encoding', 'identity').lower() != 'identity':
                result['comparison'] = 'UNSUPPORTED CONTENT ENCODING'
                return result
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                result['comparison'] = 'SIZE LIMIT EXCEEDED'
                return result
            digest = hashlib.sha256(raw).hexdigest()
            result.update(bytes=len(raw), sha256=digest)
            result['comparison'] = ('NO BASELINE' if baseline is None else 'IDENTICAL' if digest == baseline else 'CHANGED')
    except HTTPError as e:
        result['http_status'] = e.code
        result['comparison'] = 'REDIRECT NOT FOLLOWED' if 300 <= e.code < 400 else 'HTTP ERROR'
        result['header_present'] = {h: h in e.headers for h in HEADERS} if e.headers else {}
        e.close()
    except (URLError, OSError, TimeoutError):
        result['comparison'] = 'NETWORK OR TLS ERROR'
    return result

def review(baseline, client, sleeper=time.sleep):
    rows = []
    for i, name in enumerate(FILES):
        if i:
            sleeper(1)
        row = fetch(client, name, baseline[name])
        rows.append(row)
        if row.get('http_status') in (401, 403, 429, 503) or row['comparison'] == 'NETWORK OR TLS ERROR':
            break
    return {'scope': 'public static files only', 'origin': ORIGIN, 'requests_attempted': len(rows),
            'results': rows, 'limitations': ['No database or authentication endpoints contacted.',
            'No raw response bodies, cookies, redirects or credential values retained.',
            'Header presence does not establish effective policy.',
            'Hash changes do not prove compromise; matching hashes do not prove deployment permissions.',
            'Root response compared with original index.html; routing or content negotiation may affect bytes.',
            'No privileged credential classification or server authorisation verification performed.']}

def write_report(report, output):
    p = Path(output)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.hosted-', dir=p.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2); f.write('\n')
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--execute', action='store_true', help='Explicitly authorise public HTTPS GET requests')
    a = p.parse_args()
    baseline = load_baseline(a.baseline)
    if not a.execute:
        print('[DRY RUN] No requests made. Add --execute to request the ten allowlisted public files.')
        return
    report = review(baseline, opener())
    write_report(report, a.output)
    for row in report['results']:
        print(f"{row['file']}: HTTP {row.get('http_status', 'N/A')} – {row['comparison']}")
        if row['file'] == 'index.html':
            for name, present in row.get('header_present', {}).items():
                print(f'  {name}: {"PRESENT" if present else "NOT OBSERVED"}')
    print(f"[OK] Evidence saved; {report['requests_attempted']} GET attempts; database authorisation NOT VERIFIED")

if __name__ == '__main__':
    main()
