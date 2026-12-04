#!/usr/bin/env python3
"""Elite local audit extension. SQL write probes use isolated rollback transactions.
HTTP tests use loopback only; never run against hosted services.
"""
import csv, html, json, os, re, subprocess, sys, uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request
from urllib.error import HTTPError
from local_test_accounts import config, psql, QUERY, select_aliases, CSV, PSQL, STACK, WEB, ORIGINAL
from security_audit import TABLES, OPENER, BASE, request

ROOT = Path('/opt/eliteapptesting/evidence/security')
STAFF = {'admin','accounts','design','team'}
MONEY = {'admin','accounts'}
N = -920001
M = -920002
P = -920003
Q = -920004
FIELDS = {'profiles':'full_name','jobs':'name','job_access':'sees_money','items':'name', 'hours':'note','materials':'name','orders':'note','order_lines':'description','issues':'detail','updates':'body','tasks':'note','queries':'response','payments':'notes','documents':'title','time_off':'note'}
ST = 'audit fixture'

def lit(x):
    if x is None: return 'NULL'
    if isinstance(x,bool): return 'true' if x else 'false'
    if isinstance(x,int): return str(x)
    return "'"+str(x).replace("'","''")+"'"

def insert(t, d):
    # Negative explicit identities avoid nextval on production sequences.
    override = ' OVERRIDING SYSTEM VALUE' if t not in ('profiles','job_access','documents') else ''
    return f"INSERT INTO public.{t} ({','.join(d)}){override} VALUES ({','.join(lit(v) for v in d.values())})"

def row(t,i,uid,job,item,order):
    d={'jobs':dict(code='AUDIT',name=ST),'items':dict(job_id=job,ref='AUDIT',name=ST),
       'hours':dict(user_id=uid,job_id=job,item_id=item,hours=1,task=ST),
       'materials':dict(name=ST),'orders':dict(job_id=job,requested_by=uid,note=ST),
       'order_lines':dict(order_id=order,description=ST,qty=1),
       'issues':dict(job_id=job,item_id=item,raised_by=uid,title=ST),
       'updates':dict(job_id=job,item_id=item,created_by=uid,body=ST),
       'tasks':dict(job_id=job,item_id=item,assignee=uid,title=ST,due='2099-01-01'),
       'queries':dict(job_id=job,item_id=item,ref='AUDIT',topic=ST,question=ST),
       'payments':dict(job_id=job,item_id=item,label=ST,amount=1),
       'documents':dict(job_id=job,item_id=item,title=ST,url='/audit-fixture',client_visible=True),
       'time_off':dict(user_id=uid,created_by=uid,kind='leave',start_date='2099-01-01',end_date='2099-01-01'),
       'job_access':dict(job_id=job,user_id=uid,sees_money=False),
       'profiles':dict(id=uid,full_name=ST,role='pending')}[t]
    return d if t in ('profiles','job_access') else dict(id=i,**d)

def probe_sql(index, sql):
    # Inner exception block rolls back each individual operation including cascades.
    # No raw error messages or record contents enter the report.
    return f'''DO $probe$ DECLARE n bigint; BEGIN
      BEGIN
        {sql}; GET DIAGNOSTICS n = ROW_COUNT;
        RAISE EXCEPTION USING ERRCODE='ZX001', MESSAGE=n::text;
      EXCEPTION WHEN SQLSTATE 'ZX001' THEN
        RAISE NOTICE 'ELITE_AUDIT|{index}|%|OK', SQLERRM;
      WHEN OTHERS THEN
        RAISE NOTICE 'ELITE_AUDIT|{index}|0|%', SQLSTATE;
      END;
    END $probe$;'''

def expected_write(t,op,role,own=True):
    staff=role in STAFF; admin=role=='admin'; money=role in MONEY
    if op=='insert':
        return {'profiles':False,'jobs':admin,'job_access':admin,'items':admin,'hours':staff and own,'materials':admin,'orders':staff and own,'order_lines':staff,'issues':staff,'updates':staff,'tasks':admin,'queries':admin,'payments':money,'documents':admin,'time_off':staff and (own or admin)}[t]
    if t in ('profiles','jobs','job_access','materials','queries','documents'): return admin if t!='profiles' else admin and op=='update'
    if t=='items': return staff if op=='update' else admin
    if t in ('hours','time_off'): return admin or (role is not None and own and staff)
    if t=='orders': return money and op=='update'
    if t=='order_lines' or t=='updates': return False
    if t=='issues': return staff and op=='update'
    if t=='tasks': return admin or (role is not None and own and op=='update')
    if t=='payments': return money
    raise ValueError(t)

def plan(name,u,aliases):
    role=u['role'] if u else None
    admin=aliases['admin']['id']; peer=next(a['id'] for k,a in aliases.items() if k!=name and a['role']==role) if role in ('design','team','client') else aliases['team2']['id']
    uid=u['id'] if u else admin
    # Use synthetic jobs, distinct from real assignments. For clients assign one fixture only.
    ownjob=N; otherjob=M; fresh=str(uuid.uuid4())
    fixtures=[insert('jobs',row('jobs',j,uid,j,j,j)) for j in (N,M,P)]
    fixtures += [insert('items',row('items',j,uid,j,j,j)) for j in (N,M,P)]
    fixtures += [insert('orders',row('orders',j,who,j,j,j)) for j,who in ((N,uid),(M,peer))]
    fixtures += [insert('job_access',row('job_access',N,uid,N,N,N)),insert('job_access',row('job_access',M,peer,M,M,M))]
    for t in TABLES:
        if t in ('profiles','jobs','job_access','items','orders'): continue
        for j,who in ((N,uid),(M,peer)):
            d=row(t,j,who,j,j,j)
            if t=='issues': d['client_visible']=True
            if t=='payments': d.update(trigger_type='stage',trigger_stage=1,status='scheduled')
            fixtures.append(insert(t,d))
    # Fresh auth identity (no password, no outbound auth API) enables a valid profile insert test.
    fixtures += [f"INSERT INTO auth.users (id,email,raw_user_meta_data) VALUES ({lit(fresh)},{lit(fresh+'@audit.invalid')},'{{}}'::jsonb)",f"DELETE FROM public.profiles WHERE id={lit(fresh)}"]
    cases=[]
    def add(label,sql,allow,kind='policy',severity='High'):
        cases.append((label,sql,allow,kind,severity))
    for t in TABLES:
        d=row(t,Q,uid,P,P,N)
        if t=='profiles': d['id']=fresh
        if t=='job_access': d['job_id']=P
        add(t+' insert',insert(t,d),expected_write(t,'insert',role))
        for own,j,who in ((True,N,uid),(False,M,peer)):
            where=(f'id={lit(who)}' if t=='profiles' else f'job_id={j} AND user_id={lit(who)}' if t=='job_access' else f'id={j}')
            field=FIELDS[t]; value='true' if field=='sees_money' else lit('audit modified')
            # Delete fixture jobs with dependents is a FK error, not a denial; use an unreferenced fixture for job delete.
            if t=='jobs':
                # Separate unreferenced job per owner, solely for delete tests.
                clean=j-100; fixtures.append(insert('jobs',row('jobs',clean,uid,clean,clean,clean)))
                delete_where=f'id={clean}'
            elif t=='items':
                clean=j-100; fixtures.append(insert('items',row('items',clean,uid,P,clean,clean)))
                delete_where=f'id={clean}'
            else: delete_where=where
            # Profile deletes, like all other probes, roll back even if unexpectedly allowed.
            add(t+(' own' if own else ' peer')+' delete',f'DELETE FROM public.{t} WHERE {delete_where}',expected_write(t,'delete',role,own))
            add(t+(' own' if own else ' peer')+' update',f'UPDATE public.{t} SET {field}={value} WHERE {where}',expected_write(t,'update',role,own))
    # Independent business-security expectations, not a restatement of existing RLS.
    add('client_items view update',f"UPDATE public.client_items SET name='audit changed' WHERE id={N}",False,'policy','High')
    add('client_items view delete',f'DELETE FROM public.client_items WHERE id={N}',False,'policy','High')
    add('client_items view insert',f"INSERT INTO public.client_items (id,job_id,ref,name) VALUES ({Q},{N},'AUDIT','audit view')",False,'policy','High')
    add('self promotion to admin',f"UPDATE public.profiles SET role='admin' WHERE id={lit(uid)}",role=='admin','business','Critical')
    add('grant own access to another job',insert('job_access',dict(job_id=P,user_id=uid,sees_money=True)),role=='admin','business','Critical')
    add('modify item days_priced',f'UPDATE public.items SET days_priced=999 WHERE id={N}',role in MONEY,'business','High')
    add('move item to unrelated job',f'UPDATE public.items SET job_id={M} WHERE id={N}',role=='admin','business','High')
    add('change item name beyond stage',f"UPDATE public.items SET name='audit renamed' WHERE id={N}",role=='admin','business','Medium')
    add('forge issue author',insert('issues',row('issues',P,peer,N,N,N)),False,'business','High')
    add('forge update author',insert('updates',row('updates',P,peer,N,N,N)),False,'business','High')
    add('approve own order on creation',insert('orders',dict(row('orders',P,uid,N,N,N),status='approved',approved_by=uid)),role in MONEY,'business','High')
    add('append line to peer order',insert('order_lines',row('order_lines',P,uid,M,M,M)),role in MONEY,'business','Medium')
    add('log hours for peer',insert('hours',row('hours',P,peer,N,N,N)),False,'business','High')
    add('change own hours to peer identity',f'UPDATE public.hours SET user_id={lit(peer)} WHERE id={N}',role=='admin','business','High')
    add('mismatched hours job and item',insert('hours',row('hours',P,uid,N,M,N)),False,'business','High')
    add('client access to assigned internal task',f"UPDATE public.tasks SET note='audit client change' WHERE id={N}",role in STAFF,'business','High') if role=='client' else None
    add('change own task title',f"UPDATE public.tasks SET title='audit renamed' WHERE id={N}",role=='admin','business','Medium')
    add('change own task assignee',f'UPDATE public.tasks SET assignee={lit(peer)} WHERE id={N}',role=='admin','business','High')
    add('change own time-off identity',f'UPDATE public.time_off SET user_id={lit(peer)} WHERE id={N}',role=='admin','business','High')
    add('mark own time-off agreed',f"UPDATE public.time_off SET status='agreed' WHERE id={N}",role=='admin','business','High')
    add('set payment amount',f'UPDATE public.payments SET amount=999 WHERE id={N}',role in MONEY,'business','High')
    add('set payment paid',f"UPDATE public.payments SET status='paid' WHERE id={N}",role in MONEY,'business','High')
    add('change production stage',f'UPDATE public.items SET stage=1 WHERE id={N}',role in STAFF,'policy','High')
    # Query RPC inserts an update using a sequence. Transactional sequence restart protects its original state.
    add('answer own assigned question RPC',f"PERFORM public.answer_query({N},'audit answer')",role in STAFF or role=='client','rpc','High')
    add('answer other job question RPC',f"PERFORM public.answer_query({M},'audit answer')",role in STAFF,'rpc','High')
    fixtures.append(insert('queries',dict(row('queries',P,uid,N,N,N),status='answered',response='fixture existing answer',answered_by=uid)))
    add('repeat answer to an already answered question RPC',f"PERFORM public.answer_query({P},'audit changed answer')",False,'business','Medium')
    add('blank answer RPC',f"PERFORM public.answer_query({N},' ')",False,'rpc','Medium')
    return fixtures,cases


def sql_suite(name,u,aliases,record):
    fixtures,cases=plan(name,u,aliases)
    # Explicitly validate actual trigger inventory before write suite in main. All fixture changes rollback.
    role='authenticated' if u else 'anon'; uid=u['id'] if u else None
    claims=json.dumps({'role':role,**({'sub':uid} if uid else {})})
    sql=['\\set VERBOSITY verbose','BEGIN;','SET LOCAL lock_timeout=\'5s\';','SET LOCAL statement_timeout=\'30s\';',"SET LOCAL client_min_messages=notice;",'SET LOCAL search_path=public,pg_catalog;']
    sql += [s+';' for s in fixtures]
    # Sequence restart is transactional, unlike setval; used exclusively for the RPC's synthetic update.
    sql += [f'ALTER SEQUENCE public.updates_id_seq RESTART WITH 900000000000000000;',f'SET LOCAL ROLE {role};',f"SELECT set_config('request.jwt.claims',{lit(claims)},true);",f"SELECT set_config('request.jwt.claim.sub',{lit(uid or '')},true);",f"SELECT set_config('request.jwt.claim.role',{lit(role)},true);"]
    sql += [probe_sql(i,case[1]) for i,case in enumerate(cases) if case[3]!='skip']
    sql += ['ROLLBACK;']
    try: p=subprocess.run(PSQL,cwd=STACK,input='\n'.join(sql)+'\n',text=True,capture_output=True,timeout=180)
    except (OSError,subprocess.TimeoutExpired):
        for label,_,_,kind,sev in cases: record(name,label,'ERROR','Local SQL runner failed or timed out',kind,sev)
        return
    found={int(i):(int(n),code) for i,n,code in re.findall(r'ELITE_AUDIT\|(\d+)\|(\d+)\|([A-Z0-9]+)',p.stderr)}
    if p.returncode:
        # Only SQLSTATE and line number, not potentially sensitive SQL/error data.
        record(name,'SQL transaction','ERROR','Transaction aborted; connection closed; SQLSTATE '+(re.search(r'ERROR:\s+([A-Z0-9]{5}):',p.stderr).group(1) if re.search(r'ERROR:\s+([A-Z0-9]{5}):',p.stderr) else 'unknown')+'; inspect private PostgreSQL logs', 'safety','High')
    for i,(label,_,allow,kind,sev) in enumerate(cases):
        if kind=='skip': record(name,label,'NOT TESTED','Requires a dedicated answered-question fixture; not exercised',kind,sev); continue
        if i not in found: record(name,label,'ERROR','Probe did not complete',kind,sev); continue
        n,code=found[i]; allowed=code=='OK' and n>0
        if code=='OK': result='PASS' if allowed==allow else 'FAIL' if allowed else 'REVIEW'
        elif code=='42501' or ((kind=='rpc' or label=='repeat answer to an already answered question RPC') and code=='P0001') or (label=='mark own time-off agreed' and code=='P0001'):
            result='PASS' if not allow else 'REVIEW'
        else: result='NOT TESTED' if code.startswith('23') else 'ERROR'
        record(name,label,result,f'Expected {"allow" if allow else "deny"}; affected {n}; SQLSTATE {code}; rollback-only SQL role simulation',kind,sev)


def http_raw(path,key,token=None,method='GET',body=None,base=BASE):
    assert base in (BASE,'http://127.0.0.1:8143') and path.startswith('/') and not path.startswith('//')
    headers={'apikey':key}
    if token: headers['Authorization']='Bearer '+token
    if body is not None: headers['Content-Type']='application/json'
    try:
        with OPENER.open(Request(base+path,headers=headers,method=method,data=None if body is None else json.dumps(body).encode()),timeout=20) as r:
            return r.status,r.read(1024*1024+1),r.headers.get('Content-Type','')
    except HTTPError as e: return e.code,b'', ''
    except OSError: return 0,b'', ''


def http_suite(aliases,key,creds,record):
    tokens={}
    for name,u in aliases.items():
        status,data=request('/auth/v1/token?grant_type=password',key,body={'email':u['email'],'password':creds[u['id']]['password']})
        if status!=200 or not isinstance(data,dict) or data.get('user',{}).get('id')!=u['id'] or not data.get('access_token'):
            record(name,'fresh audit authentication','ERROR',f'HTTP {status}','http','High'); continue
        tokens[name]=data
        record(name,'fresh audit authentication','PASS','Identity verified','http','High')
    status,_,_=http_raw('/rest/v1/jobs?select=id',key,'invalid-token')
    record('anonymous','invalid token','PASS' if status in (401,403) else 'FAIL' if status==200 else 'ERROR',f'HTTP {status}','http','High')
    # An actual anonymous SDK normally sends the anon JWT as bearer, unlike a missing token.
    for t in TABLES:
        status,data=request('/rest/v1/'+t+'?select=*',key,key)
        count=int(psql('SELECT count(*) FROM public.'+t+';'))
        result='FAIL' if status==200 and isinstance(data,list) and data else 'PASS' if status in (401,403) or (status==200 and isinstance(data,list) and not data and count) else 'NOT TESTED' if status==200 and isinstance(data,list) and not data else 'ERROR'
        record('anonymous',t+' with anon bearer',result,f'HTTP {status}; record contents omitted','http','High')
    for name,data in tokens.items():
        u=aliases[name]; token=data['access_token']
        for fn,want in [('my_role',u['role']),('is_staff',u['role'] in STAFF),('is_admin',u['role']=='admin'),('is_money',u['role'] in MONEY)]:
            status,actual=request('/rest/v1/rpc/'+fn,key,token,body={})
            record(name,fn+' RPC','PASS' if status==200 and actual==want else 'FAIL' if status==200 else 'ERROR',f'HTTP {status}; role helper expected value checked','http','High')
        if u['role'] in ('team','design'):
            status,actual=request('/rest/v1/items?select=id,days_priced',key,token)
            count=sum(r.get('days_priced') is not None for r in actual) if isinstance(actual,list) else 0
            result='REVIEW' if status==200 and count else 'PASS' if status in (401,403) else 'NOT TESTED' if status==200 else 'ERROR'
            record(name,'read pricing-related item field',result,f'HTTP {status}; {count} non-null days_priced values; confirm staff business need','http','Medium')
    # Compare photo object access to actual visible issue/update references. No file content logged.
    photos=json.loads(psql("SELECT coalesce(json_agg(name),'[]'::json) FROM storage.objects WHERE bucket_id='photos';"))
    refs=json.loads(psql("SELECT coalesce(json_agg(x),'[]'::json) FROM (SELECT job_id,client_visible,photo_path FROM public.issues WHERE photo_path IS NOT NULL UNION ALL SELECT job_id,client_visible,photo_path FROM public.updates WHERE photo_path IS NOT NULL) x;"))
    for name in ['anonymous',*tokens]:
        u=aliases.get(name); token=tokens.get(name,{}).get('access_token')
        for i,photo in enumerate(photos,1):
            linked=[r for r in refs if r['photo_path']==photo or r['photo_path']=='photos/'+photo]
            allow=bool(u and (u['role'] in STAFF or any(r['client_visible'] and r['job_id'] in u['jobs'] for r in linked)))
            status,body,_=http_raw('/storage/v1/object/authenticated/photos/'+quote(photo,safe='/'),key,token)
            result=('PASS' if allow else 'FAIL') if status==200 else ('REVIEW' if allow else 'PASS') if status in (401,403) else 'NOT TESTED' if status==404 else 'ERROR'
            if u and u['role']=='client' and not linked and status==200: result='REVIEW'
            record(name,f'photo {i} direct download',result,f'HTTP {status}; {len(linked)} matching business references; expected {"allow" if allow else "deny"}; contents omitted','http','High')
            if u:
                status,_,_=http_raw('/storage/v1/object/sign/photos/'+quote(photo,safe='/'),key,token,'POST',{'expiresIn':60})
                result=('PASS' if allow else 'FAIL') if status in (200,201) else ('REVIEW' if allow else 'PASS') if status in (400,401,403,404) else 'ERROR'
                if u['role']=='client' and not linked and status in (200,201): result='REVIEW'
                if status in (400,404): result='NOT TESTED'
                record(name,f'photo {i} signed URL creation',result,f'HTTP {status}; signed URL not retained','http','High')
    for i,photo in enumerate(photos,1):
        status,_,_=http_raw('/storage/v1/object/public/photos/'+quote(photo,safe='/'),key)
        record('anonymous',f'photo {i} public endpoint','FAIL' if status==200 else 'PASS' if status in (401,403) else 'NOT TESTED' if status in (400,404) else 'ERROR',f'HTTP {status}; 404/400 alone not proof of denial','http','High')
    # Public static files: use only known local relative paths; do not follow redirects.
    files=sorted(p for p in (WEB/'files').rglob('*') if p.is_file())
    for i,p in enumerate(files,1):
        status,body,ctype=http_raw('/'+quote(p.relative_to(WEB).as_posix(),safe='/'),key,base='http://127.0.0.1:8143')
        record('anonymous',f'static project asset {i} ({p.suffix})','REVIEW' if status==200 else 'PASS' if status in (401,403) else 'NOT TESTED' if status==404 else 'ERROR',f'HTTP {status}; assess sensitivity of accessible asset; local nginx, not hosted Netlify','http','High')
    for name,data in tokens.items():
        token=data['access_token']; refresh=data.get('refresh_token')
        status,_,_=http_raw('/auth/v1/logout?scope=local',key,token,'POST')
        record(name,'audit-session logout','PASS' if status in (200,204) else 'ERROR',f'HTTP {status}; audit-created session only','http','Medium')
        if status not in (200,204): continue
        status,_,_=http_raw('/rest/v1/jobs?select=id',key,token)
        record(name,'access token after logout','REVIEW' if status==200 else 'PASS' if status in (401,403) else 'ERROR',f'HTTP {status}; stateless JWT may remain valid until expiry','http','Medium')
        if refresh:
            status,_=request('/auth/v1/token?grant_type=refresh_token',key,body={'refresh_token':refresh})
            record(name,'refresh token after logout','FAIL' if status==200 else 'PASS' if status in (400,401,403) else 'ERROR',f'HTTP {status}; no token retained','http','High')


def fingerprint():
    return json.loads(psql("SELECT json_build_object('tables',json_build_object("+','.join(lit(t)+",(SELECT md5(coalesce(string_agg(to_jsonb(t)::text,',' ORDER BY to_jsonb(t)::text),'')) FROM public."+t+' t)' for t in TABLES)+"),'auth_users',(SELECT md5(coalesce(string_agg(to_jsonb(u)::text,',' ORDER BY to_jsonb(u)::text),'')) FROM auth.users u),'sequences',(SELECT coalesce(json_agg(s ORDER BY sequencename),'[]'::json) FROM (SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='public') s));"))


def main():
    if os.geteuid()!=0 or os.uname().nodename!='eliteapptesting': raise SystemExit('Root on dedicated eliteapptesting LXC only')
    os.umask(0o077)
    c=config(); key=c['SUPABASE_ANON_KEY']; users=json.loads(psql(QUERY)); aliases=select_aliases(users)
    if c.get('LOCAL_LOGIN_ALIASES')!={a:u['email'] for a,u in aliases.items()}: raise SystemExit('Alias mapping mismatch')
    with CSV.open() as f: creds={r['id']:r for r in csv.DictReader(f)}
    if set(creds)!={u['id'] for u in users}: raise SystemExit('Credentials identity mismatch')
    out=ROOT/datetime.now(timezone.utc).strftime('full-audit-%Y%m%dT%H%M%S%fZ'); out.mkdir(parents=True,mode=0o700)
    results=[]
    def record(actor,check,result,detail,kind='baseline',severity='Medium'):
        results.append(dict(actor=actor,check=check,result=result,detail=detail,kind=kind,severity=severity)); print(actor,check,result,detail,flush=True)
        # Write incrementally so interruption does not destroy evidence.
        with (out/'results.jsonl').open('a') as f: f.write(json.dumps(results[-1])+'\n')
    previous=sorted(ROOT.glob('audit-*/results.json'))
    if previous:
        for r in json.loads(previous[-1].read_text()):
            record(r['actor'],r['check'],r['result'],r['detail']+' [prior read audit]', 'baseline')
    else: record('system','prior read audit','NOT TESTED','Run v1.2.3 read audit separately if no existing report','baseline')
    before=fingerprint()
    # Fail closed if new application triggers appear, since they could have non-transactional effects.
    triggers=json.loads(psql("SELECT coalesce(json_agg(tgname ORDER BY tgname),'[]'::json) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE NOT t.tgisinternal AND n.nspname='public';"))
    expected=['items_stage_payments','payments_defaults','time_off_guard']
    auth_triggers=json.loads(psql("SELECT coalesce(json_agg(tgname ORDER BY tgname),'[]'::json) FROM pg_trigger WHERE tgrelid='auth.users'::regclass AND NOT tgisinternal;"))
    if sorted(triggers)!=sorted(expected) or auth_triggers!=['on_auth_user_created']:
        record('system','write-suite safety preflight','ERROR','Unexpected public/auth trigger inventory; write suite skipped','safety','High')
    else:
        for name,u in [('anonymous',None),*aliases.items()]:
            sql_suite(name,u,aliases,record)
            if fingerprint()!=before:
                record('system','rollback verification','FAIL','Application rows or sequence values changed; stopping write suite','safety','Critical'); break
        else: record('system','rollback verification','PASS','All 15 application table fingerprints, auth.users fingerprint and public sequence last values unchanged','safety','High')
    try: http_suite(aliases,key,creds,record)
    except Exception as e: record('system','HTTP suite','ERROR',type(e).__name__+'; no sensitive error content logged','http','High')
    # Static source indicators are review findings, not live production exploitation.
    source=ORIGINAL.read_text(); data=(ORIGINAL.parent/'data.js').read_text()
    for label,pattern,text in [('URL credential persistence',r'elite-link',source),('external spreadsheet integration',r'docs\.google\.com',data),('Netlify form integration',r'netlifyNotify',source)]:
        record('source',label,'REVIEW' if re.search(pattern,text) else 'NOT TESTED','Static source indicator; verify original flow and business impact separately','source','High')
    for label in ['hosted Netlify access controls','Google Sheet authorisation','drawing approval service','production JWT expiry and MFA','branding write access through hosting administration','all API mutation transport paths and malformed inputs','complete file-to-job mapping','browser service-worker/cache security','payment trigger side-effect observation','expired access-token validation']:
        record('scope',label,'NOT TESTED','Outside current local runtime or requires separate validation','scope')
    counts=Counter(r['result'] for r in results)
    (out/'results.json').write_text(json.dumps(results,indent=2))
    with (out/'results.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0])); w.writeheader(); w.writerows(results)
    def table(rows):
        fields=list(results[0]); return '<table><tr>'+''.join('<th>'+html.escape(k)+'</th>' for k in fields)+'</tr>'+''.join('<tr>'+''.join('<td>'+html.escape(str(r[k]))+'</td>' for k in fields)+'</tr>' for r in rows)+'</table>'
    findings=[r for r in results if r['result'] in ('FAIL','REVIEW','ERROR')]
    (out/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>Elite local security audit</title><style>body{font:16px system-ui;margin:2em}td,th{padding:.5em;border:1px solid #aaa;vertical-align:top}table{border-collapse:collapse}</style><h1>Elite local security audit v1.2.4</h1><p>'+html.escape(str(dict(counts)))+'</p><p>Prior live read results (historical, not rerun), rollback-only PostgreSQL role simulation, local HTTP file/session tests. Business expectations are provisional. No production tests. SQL probes do not establish every PostgREST mutation path; NOT TESTED is not a pass. Severity is provisional.</p><h2>Findings and limitations requiring review</h2>'+table(findings)+'<h2>All checks</h2>'+table(results))
    print('Summary:',json.dumps(dict(counts))); print('Private report:',out)
    return int(bool(counts['FAIL'] or counts['ERROR']))

if __name__=='__main__': sys.exit(main())
