#!/usr/bin/env python3
"""Offline inventory of storage and integration references; no network operations."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

MARKERS = (
    ('STO-001', 'data.js', r"\.storage\.from\(", 'Storage access calls; review bucket and object policies'),
    ('STO-002', 'app.js', r'\bDB\.documents\(', 'Document metadata retrieval; verify independent file access rules'),
    ('STO-003', 'app.js', r'<video\b', 'Video rendering; verify file access restrictions'),
    ('STO-004', 'data.js', r'\.createSignedUrl\(', 'Signed URL issuance; review entitlement and expiration'),
    ('STO-005', 'data.js', r'\.upload\(', 'Upload references; inspect server-side validation and quotas'),
    ('STO-006', 'data.js', r'\bcontentType\s*:\s*file\.type', 'Browser-supplied MIME type is not independent validation'),
    ('STO-007', 'data.js', r'\bphoto_path\s*=\s*await\s+this\.upload', 'Upload before record insertion; review cleanup on failure'),
    ('STO-008', 'app.js', r'\bDB\.photoUrl\(', 'Photo URL consumers; verify object-level isolation'),
    ('EXT-001', 'app.js', r'\bORDER_SHEET_ID\b', 'Spreadsheet configuration; review sharing and data sensitivity'),
    ('EXT-002', 'app.js', r'\b__sheetCb\b', 'Script callback integration; review trust boundary'),
    ('EXT-003', 'app.js', r"localStorage\.(?:getItem|setItem)\(['\"]elite-sheet['\"]", 'Spreadsheet cache; review retention and separation'),
    ('EXT-004', 'app.js', r'\bfetch\s*\(', 'Network call reference; review notification controls'),
    ('EXT-005', 'index.html', r'<script\b[^>]*\bsrc\s*=\s*[\x22\x27]https?://', 'External script; review dependency integrity'),
    ('EXT-006', 'config.js', r'\b(?:SUPABASE_URL|SUPABASE_ANON_KEY|ORDER_SHEET_ID)\b', 'Configuration names only; values deliberately omitted'),
)
REQUIRED = ('app.js', 'data.js', 'config.js', 'index.html')
RECOVERY = (
    ('REC-001', 'Source and deployment backup', 'Owner-provided backup inventory and isolated restore evidence'),
    ('REC-002', 'Database backup', 'Schema, data, policies, functions and recovery point evidence'),
    ('REC-003', 'Storage backup', 'Separate object backup and restored metadata-to-object consistency'),
    ('REC-004', 'Recovery after compromise', 'Isolated restore drill, credential rotation plan and recovery times'),
)

def review(root):
    root = Path(root)
    sources = {}
    for name in REQUIRED:
        p = root / name
        if p.is_symlink() or not p.is_file():
            raise ValueError('Missing or symlinked source: ' + name)
        sources[name] = p.read_text(encoding='utf-8-sig', errors='replace')
    observations = []
    for ref, name, pattern, description in MARKERS:
        s = sources[name]
        lines = sorted({s.count('\n', 0, m.start()) + 1 for m in re.finditer(pattern, s, re.I)})
        observations.append(dict(reference=ref, file=name, lines=lines, description=description,
                                 status='SOURCE REFERENCE' if lines else 'NOT FOUND BY PATTERN'))
    return dict(mode='offline only', observations=observations,
                recovery=[dict(reference=r, control=c, evidence=e, status='NOT VERIFIED') for r,c,e in RECOVERY],
                limitations=['Pattern matches are not proof of vulnerability or safety.',
                             'Hosted storage policies, sharing settings and deployment permissions are not verified.',
                             'Backup existence, completeness and restore success are not verified.',
                             'No hosted requests, uploads, deletions or recovery actions are performed.'])

def write_report(report, output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.storage-review-', dir=output.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2); f.write('\n')
        os.replace(tmp, output)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    report = review(args.source)
    write_report(report, args.output)
    for row in report['observations']:
        print(f"{row['reference']}: {len(row['lines'])} matching lines; {row['status']}")
    for row in report['recovery']:
        print(f"{row['reference']}: {row['status']}")
    print('[OK] Offline report saved; hosted controls NOT VERIFIED; no hosted requests made')

if __name__ == '__main__': main()
