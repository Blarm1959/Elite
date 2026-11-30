#!/usr/bin/env python3
"""Offline inventory of Elite's Supabase adapter; no network or database access."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

# Proposed minimum controls, not assertions about deployed policies.
RULES = {
    'profiles': 'Restrict profile fields and identity changes; role assignment administrator only.',
    'jobs': 'Clients see assigned jobs only; staff access follows approved business roles.',
    'items': 'Restrict internal costing fields and production changes to permitted staff.',
    'client_items': 'Enforce job membership and exclude internal costing fields in the relation itself.',
    'hours': 'Restrict employee ownership and approved reporting roles; prevent identity spoofing.',
    'materials': 'Limit catalogue access and maintenance to approved roles.',
    'orders': 'Restrict job and requester scope; approval and status changes require authorised roles.',
    'order_lines': 'Inherit parent order access; validate parent and material references.',
    'issues': 'Restrict job access and internal details; enforce client visibility.',
    'updates': 'Restrict job access and client visibility; derive author from authenticated identity.',
    'payments': 'Restrict internal financial fields and mutations to approved finance roles.',
    'queries': 'Restrict to assigned jobs; clients may answer only authorised questions.',
    'documents': 'Enforce job membership and client visibility on metadata and file access.',
    'time_off': 'Restrict personal records and approval changes; confirm calendar visibility rules.',
    'tasks': 'Restrict assignment, status and risk changes to permitted roles and jobs.',
    'my_payments': 'Return only authorised client payment fields for assigned jobs.',
    'answer_query': 'Validate caller, job membership and allowed answer fields; review side effects.',
    'photos': 'Enforce object-level access and upload permissions; signed URLs require authorised access.',
}
TABLE = re.compile(r"\bsb\.from\(\s*(['\"])([a-zA-Z_][a-zA-Z_0-9]*)\1\s*\)\s*\.(select|insert|update|delete|upsert)\s*\(")
RPC = re.compile(r"\bsb\.rpc\(\s*(['\"])([a-zA-Z_][a-zA-Z_0-9]*)\1")
STORAGE = re.compile(r"\bsb\.storage\.from\(\s*(['\"])([a-zA-Z_][a-zA-Z_0-9]*)\1\s*\)\s*\.(upload|createSignedUrl|download|remove|list)\s*\(")

def review(source):
    p = Path(source) / 'data.js'
    raw = p.read_text(encoding='utf-8-sig')
    start = re.search(r'\bfunction\s+makeSupabaseDB\s*\(', raw)
    end = re.search(r'\bfunction\s+makeDemoDB\s*\(', raw)
    if not start or not end or end.start() <= start.start():
        raise ValueError('Expected live and demo adapter boundaries not found; review manually')
    rows = []
    adapter = raw[start.start():end.start()]
    for kind, pattern in [('relation', TABLE), ('rpc', RPC), ('storage', STORAGE)]:
        for m in pattern.finditer(adapter):
            name = m.group(2)
            op = m.group(3) if kind != 'rpc' else 'execute'
            rows.append({'kind': kind, 'name': name, 'operation': op,
                         'line': raw.count('\n', 0, start.start()+m.start())+1,
                         'required_control': RULES.get(name, 'Owner policy review required.'),
                         'anonymous': 'DENY unless explicitly public',
                         'server_enforcement': 'NOT VERIFIED',
                         'evidence_needed': 'Owner-provided grants, policies and relevant function/view definitions; authorised test evidence.'})
    rows.sort(key=lambda r: r['line'])
    if not rows:
        raise ValueError('No literal operations found; review manually')
    # Nested order_lines is an additional read relationship, not a direct call.
    nested = [raw.count('\n', 0, start.start()+m.start())+1 for m in re.finditer(r"order_lines\(\*\)", adapter)]
    return {'mode': 'offline static review; no hosted requests', 'source_file': 'data.js',
            'operations': rows, 'nested_order_line_read_lines': nested,
            'limitations': ['Literal pattern matching only; not a JavaScript parser or complete endpoint inventory.',
                            'No SQL definitions, grants, RLS or hosted authorisation evidence were inspected.',
                            'Client-side filters and demo behaviour do not establish server enforcement.',
                            'No hosted reads, writes or RPC calls performed.'],
            'unverified_related_entities': ['job_access', 'auth.users'],
            'policy_status': 'NOT VERIFIED'}

def write_report(report, output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.authorisation-', dir=output.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2)
            f.write('\n')
        os.replace(name, output)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    report = review(args.source)
    write_report(report, args.output)
    rows = report['operations']
    for kind in ('relation', 'rpc', 'storage'):
        subset = [r for r in rows if r['kind'] == kind]
        print(f'{kind}: {len(subset)} references, {len(set(r["name"] for r in subset))} distinct names')
    print(f'Nested order-line read references: {len(report["nested_order_line_read_lines"])}')
    print('[OK] Offline report saved; server enforcement NOT VERIFIED; no hosted requests made')

if __name__ == '__main__':
    main()
