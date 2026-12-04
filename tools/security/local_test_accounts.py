#!/usr/bin/env python3
"""Local-only Elite alias setup and password reset. Never run against production."""
import argparse
import collections
import csv
import getpass
import grp
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timezone

BASE = Path('/opt/eliteapptesting')
STACK = BASE / 'supabase'
PRIVATE = BASE / 'database/live-export'
CSV = PRIVATE / 'local-test-logins-v2.csv'
WEB = Path('/var/www/elite-full-test')
ORIGINAL = BASE / 'netlify/deployed/app.js'
COUNTS = {'admin': 2, 'accounts': 2, 'design': 3, 'team': 4, 'client': 5}
PREVIEW = {'admin':'preview-admin','accounts':'preview-accounts','design':'preview-design','team':'preview-team','client':'ba-preview'}
PSQL = ['docker','compose','exec','-T','db','psql','-X','-U','postgres','-d','postgres','-v','ON_ERROR_STOP=1','-qAt']
QUERY = """SELECT coalesce(json_agg(x ORDER BY x.id),'[]'::json) FROM (SELECT u.id,u.email,p.role,ARRAY(SELECT j.job_id FROM public.job_access j WHERE j.user_id=u.id ORDER BY j.job_id) AS jobs FROM auth.users u JOIN public.profiles p ON p.id=u.id) x;"""


def psql(sql):
    r = subprocess.run(PSQL, cwd=STACK, input=sql, text=True, capture_output=True)
    if r.returncode:
        raise RuntimeError('Local PostgreSQL command failed; no SQL or secrets printed. Check local service and transaction state.')
    return r.stdout.strip()


def select_aliases(users):
    if collections.Counter(u['role'] for u in users) != COUNTS:
        raise ValueError('Expected original 16-user role distribution')
    if len({u['id'] for u in users}) != 16 or len({u['email'].lower() for u in users}) != 16:
        raise ValueError('Duplicate identity')
    aliases = {}
    for role, prefix in PREVIEW.items():
        group = sorted((u for u in users if u['role']==role), key=lambda u:u['id'])
        first = [u for u in group if u['email'].lower().split('@')[0]==prefix]
        if len(first)!=1:
            raise ValueError('Missing or ambiguous preview account: '+role)
        first = first[0]
        if role in ('admin','accounts'):
            aliases[role] = first
            continue
        aliases[role+'1'] = first
        others = [u for u in group if u['id']!=first['id']]
        if role=='client':
            others = [u for u in others if u['jobs'] and first['jobs'] and not set(u['jobs']) & set(first['jobs'])]
            if not others:
                raise ValueError('No disjoint assigned client pair; inspect job access')
        aliases[role+'2'] = others[0]
    return aliases


def patch_app(source):
    old = '<label for="em">Email</label><input id="em" name="email" type="email" autocomplete="username" required>'
    new = '<label for="em">Username or email</label><input id="em" name="email" type="text" autocomplete="username" required>'
    call = "DB.signIn(d.get('email'), d.get('password'))"
    # Own-property lookup prevents inherited object names from being resolved.
    replacement = "DB.signIn(Object.prototype.hasOwnProperty.call(window.ELITE_CONFIG.LOCAL_LOGIN_ALIASES || {}, String(d.get('email')).trim().toLowerCase()) ? window.ELITE_CONFIG.LOCAL_LOGIN_ALIASES[String(d.get('email')).trim().toLowerCase()] : String(d.get('email')).trim(), d.get('password'))"
    if source.count(old)!=1 or source.count(call)!=1:
        raise ValueError('Unexpected deployed login form; no automatic patch applied')
    return source.replace(old,new,1).replace(call,replacement,1)


def atomic_write(path, content, mode, gid=0):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.'+path.name+'.')
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='') as f:
            os.fchmod(f.fileno(),mode)
            os.fchown(f.fileno(),0,gid)
            f.write(content); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)


def config():
    raw=(WEB/'config.js').read_text()
    m=re.fullmatch(r'\s*window\.ELITE_CONFIG\s*=\s*(\{.*\})\s*;\s*',raw,re.S)
    if not m: raise ValueError('Expected local JSON config')
    c=json.loads(m.group(1))
    if c.get('SUPABASE_URL')!='http://localhost:8143' or c.get('ORDER_SHEET_ID')!='':
        raise ValueError('Not isolated frontend configuration')
    env=(STACK/'.env').read_text().splitlines()
    key=next((l.split('=',1)[1].strip().strip('"\'') for l in env if l.startswith('ANON_KEY=')),None)
    if not key or key!=c.get('SUPABASE_ANON_KEY'):
        raise ValueError('Local anonymous key mismatch')
    return c


def install_aliases(users, aliases, c):
    source=ORIGINAL.read_text(); patched=patch_app(source)
    if (WEB/'app.js').read_text() not in (source,patched):
        raise ValueError('Working app differs from captured source and expected alias patch')
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'app.js'; path.write_text(patched)
        subprocess.run(['node','--check',str(path)],check=True)
    c['LOCAL_LOGIN_ALIASES']={a:u['email'] for a,u in aliases.items()}
    gid=grp.getgrnam('www-data').gr_gid
    atomic_write(WEB/'config.js','window.ELITE_CONFIG = '+json.dumps(c,ensure_ascii=True)+';\n',0o640,gid)
    atomic_write(WEB/'app.js',patched,0o640,gid)
    print('Installed eight aliases in local working copy only.')


def password_sql(users,password):
    payload=json.dumps({'ids':[u['id'] for u in users],'password':password},ensure_ascii=True).replace('\\','\\\\')
    return r'''\set ON_ERROR_STOP on
BEGIN;
SET LOCAL log_statement = none;
SET LOCAL log_min_error_statement = panic;
CREATE TEMP TABLE elite_password_input (data jsonb) ON COMMIT DROP;
\copy elite_password_input(data) FROM STDIN
'''+payload+'\n'+r'''\.
LOCK TABLE auth.users IN SHARE ROW EXCLUSIVE MODE;
DO $$ BEGIN
 IF (SELECT count(*) FROM auth.users) <> 16 OR EXISTS (
 SELECT id FROM auth.users EXCEPT SELECT value::uuid FROM elite_password_input CROSS JOIN LATERAL jsonb_array_elements_text(data->'ids')
 ) THEN RAISE EXCEPTION 'Unexpected local auth users'; END IF;
END $$;
UPDATE auth.users SET encrypted_password=extensions.crypt((SELECT data->>'password' FROM elite_password_input),extensions.gen_salt('bf',10)),updated_at=now();
DO $$ BEGIN
 IF EXISTS (SELECT 1 FROM auth.users WHERE encrypted_password IS NULL OR encrypted_password<>extensions.crypt((SELECT data->>'password' FROM elite_password_input),encrypted_password)) THEN RAISE EXCEPTION 'Password verification failed'; END IF;
END $$;
COMMIT;
'''


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None


def verify(users,password,key):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    passed=0
    for u in users:
        try:
            req=urllib.request.Request('http://127.0.0.1:8000/auth/v1/token?grant_type=password',data=json.dumps({'email':u['email'],'password':password}).encode(),headers={'apikey':key,'Content-Type':'application/json'},method='POST')
            with opener.open(req,timeout=20) as r: result=json.load(r)
            if result.get('user',{}).get('id')==u['id'] and result.get('access_token'): passed+=1
        except Exception: pass
    print(f'Local authentication verified: {passed}/{len(users)}')
    return passed==len(users)


def reset(users,c):
    with CSV.open(newline='',encoding='utf-8') as f: old=list(csv.DictReader(f))
    if sorted((r['id'],r['email']) for r in old)!=sorted((u['id'],u['email']) for u in users):
        raise ValueError('Credentials CSV does not match restored identities')
    password=getpass.getpass('New common LOCAL password (minimum 8 characters): ')
    if password!=getpass.getpass('Confirm password: '): raise ValueError('Passwords differ')
    if len(password)<8 or len(password.encode())>72 or any(ord(c)<32 for c in password): raise ValueError('Use 8+ characters, at most 72 UTF-8 bytes, no control characters')
    import io
    out=io.StringIO(newline=''); w=csv.DictWriter(out,fieldnames=['id','email','password']); w.writeheader()
    w.writerows({'id':u['id'],'email':u['email'],'password':password} for u in users)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(3)
    backup=PRIVATE/('local-test-logins-before-'+stamp+'.csv'); pending=PRIVATE/('local-test-logins-pending-'+stamp+'.csv')
    atomic_write(backup,CSV.read_text(),0o600); atomic_write(pending,out.getvalue(),0o600)
    try: psql(password_sql(users,password))
    except Exception:
        print('Reset not confirmed. Original CSV and root-only pending CSV retained; inspect local database before retrying.')
        raise
    os.replace(pending,CSV)
    print('All 16 local password hashes updated transactionally; root-only CSV updated. Old CSV backup retained privately.')
    if not verify(users,password,c['SUPABASE_ANON_KEY']): raise RuntimeError('Password update committed, but not all API checks passed; investigate local auth/rate limits. Do not rerun blindly.')


def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['list','install-aliases','reset-passwords']); a=p.parse_args()
    if os.geteuid()!=0 or os.uname().nodename!='eliteapptesting': raise SystemExit('Run only as root on eliteapptesting LXC 142')
    os.umask(0o077)
    c=config(); users=json.loads(psql(QUERY)); aliases=select_aliases(users)
    for name,u in aliases.items(): print(f'{name:10} {u["email"]}  jobs={u["jobs"]}')
    if a.action=='install-aliases': install_aliases(users,aliases,c)
    elif a.action=='reset-passwords': reset(users,c)

if __name__=='__main__':
    try: main()
    except (ValueError,RuntimeError,OSError,subprocess.CalledProcessError) as e:
        # Avoid leaking arbitrary subprocess/config error text.
        if isinstance(e,(ValueError,RuntimeError)): print('Stopped:',e)
        else: print('Stopped: local file or command failure; inspect privately.')
        raise SystemExit(1)
