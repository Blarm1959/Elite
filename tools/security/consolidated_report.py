#!/usr/bin/env python3
"""Summarise existing offline evidence; never contacts a server or copies raw values."""
import argparse
import json
import os
from pathlib import Path
import tempfile
from collections import Counter

KINDS = ('inventory', 'assessment', 'authorisation', 'cross-user', 'storage-recovery')
ALLOWED = ('IDENTICAL', 'CHANGED', 'MISSING IN COMPARISON', 'ABSENT BOTH', 'ADDED')

def load(root, name):
    p = root / (name + '.json')
    if p.is_symlink() or not p.is_file():
        raise ValueError('Missing or symlinked evidence: ' + name)
    if p.stat().st_size > 5_000_000:
        raise ValueError('Evidence exceeds size limit: ' + name)
    with p.open(encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError('Invalid evidence object: ' + name)
    return data

def rows(data, key):
    val = data[key]
    if not isinstance(val, list) or any(not isinstance(r, dict) for r in val):
        raise ValueError('Invalid evidence rows: ' + key)
    return val

def aggregate(root):
    root = Path(root)
    result = {'scope': 'offline evidence consolidation only', 'environments': {},
              'hosted_security': 'NOT VERIFIED', 'limitations': [
              'Counts reflect existing reports, not independent validation of their provenance.',
              'Source references and tool tests are not successful penetration tests.',
              'No hosted access, writes, policy inspection or recovery performed by this tool.',
              'Earlier manually reported defects are documented separately; not automatically reproduced.']}
    for env in ('original', 'managed'):
        d = {kind: load(root, env + '-' + kind) for kind in KINDS}
        inv, ass, auth, cross, storage = (d[k] for k in KINDS)
        ops = rows(auth, 'operations')
        cases = rows(cross, 'matrix')
        recovery = rows(storage, 'recovery')
        # These inputs were produced by offline tools. Do not silently accept claimed verification.
        if auth['policy_status'] != 'NOT VERIFIED' or any(r['server_enforcement'] != 'NOT VERIFIED' for r in ops) or any(r['status'] != 'NOT VERIFIED' for r in cases + recovery):
            raise ValueError('Unexpected verification status; manual review required')
        result['environments'][env] = {
            'inventory_files': len(rows(inv, 'files')), 'literal_references': len(rows(inv, 'references')),
            'source_observations': len(rows(ass, 'observations')),
            'relation_references': sum(r['kind'] == 'relation' for r in ops),
            'rpc_references': sum(r['kind'] == 'rpc' for r in ops),
            'storage_references': sum(r['kind'] == 'storage' for r in ops),
            'cross_user_cases_unverified': len(cases), 'recovery_cases_unverified': len(recovery),
            'storage_integration_categories': len(rows(storage, 'observations'))}
    integrity = load(root, 'integrity-baseline')['comparison']
    if not isinstance(integrity, dict) or any(v not in ALLOWED for v in integrity.values()):
        raise ValueError('Unexpected integrity comparison')
    result['integrity_counts'] = dict(Counter(integrity.values()))
    result['input_reports'] = 11
    return result

def write_report(data, output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.consolidated-', dir=output.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2); f.write('\n')
        os.replace(tmp, output)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence', required=True); p.add_argument('--output', required=True)
    a = p.parse_args()
    try:
        report = aggregate(a.evidence)
        output = Path(a.output).resolve()
        if output == Path(a.evidence).resolve() / 'integrity-baseline.json' or output in {Path(a.evidence).resolve() / (e+'-'+k+'.json') for e in ('original','managed') for k in KINDS}:
            raise ValueError('Output must not replace input evidence')
        write_report(report, output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(1, 'Evidence incomplete or invalid; review inputs. No report written.\n')
    for env, summary in report['environments'].items():
        print(env + ': ' + ', '.join(f'{k}={v}' for k,v in summary.items()))
    print('Integrity:', report['integrity_counts'])
    print('[OK] 11 evidence reports consolidated; hosted security NOT VERIFIED; no hosted requests made')

if __name__ == '__main__':
    main()
