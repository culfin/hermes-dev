"""Read-only local catalog projection and card-bound planning checks. No network."""
import datetime
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import time

REPORT = Path.home() / 'Library/HermesMarketplace/report.gz'
PREFIX = 'reuse_review='
HIGH = re.compile(r'architectur|architektur|orchestrat|orchestrier|security|sicherheit|infrastruktur|infrastructure|ci/cd|new system|neues system|neuer agent|new agent|großes modul|large module|zahlung|payment|ablösung|replace system|authenticat|authentifiz',re.I)
STANDARD = re.compile(r'feature|neue[rs]? (?:funktion|fähigkeit|integration|abhängigkeit|komponente|dienst|modul|plugin|oberfläche)|new (?:function|capability|dependency|integration|service|component|plugin|module)|automati[sz]|automation|ui[- ](?:component|komponente)|prüfauftrag ·',re.I)
SLUG = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}')
REPO = re.compile(SLUG.pattern+'/'+SLUG.pattern)
DECISIONS = {'reuse','adapt','integrate','replace','improve','retain','build'}

def ensure(ok, message):
    if not ok:
        raise ValueError(message)

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def key(board, target, scope):
    fields = [' '.join(x.casefold().split()) for x in (board,target,scope)]
    ensure(all(fields) and SLUG.fullmatch(fields[0]),'Check board, component and capability.')
    return 'market-'+digest(fields)[:32]

def unique(pairs):
    ensure(len(dict(pairs)) == len(pairs),'Duplicate fields.')
    return dict(pairs)

def level(brief):
    text = '\n'.join(x for x in brief.splitlines() if not x.strip().startswith(PREFIX))
    return 'C' if HIGH.search(text) else 'B' if STANDARD.search(text) else 'A'

def require_plan(brief):
    lines = [x.strip()[len(PREFIX):] for x in brief.splitlines() if x.strip().startswith(PREFIX)]
    minimum = level(brief)
    if not lines and minimum == 'A':
        return None
    ensure(len(lines)==1 and len(lines[0])<=4096,'Provide one reuse_review JSON line before dispatch.')
    try:
        p = json.loads(lines[0],object_pairs_hook=unique)
        ensure(isinstance(p,dict) and p.get('level') in ('B','C') and p['level']>=minimum,
               'Check reuse level and scope.')
        def text(x):
            return isinstance(x,str) and x.strip().lower() not in ('','unknown','tbd','?','-','noassertion','unclear','unresolved','denied','pending','unbekannt','unklar','offen','incompatible')
        for field in ('scope','selected','rationale','remaining','risks','checked_at'):
            ensure(text(p.get(field)),'Missing reuse field '+field)
        ensure(datetime.date.fromisoformat(p['checked_at'])<=datetime.date.today(),'Future reuse date.')
        for field in ('sources','candidates'):
            rows=p.get(field)
            ensure(isinstance(rows,list) and rows and all(map(text,rows)),'Missing reuse '+field)
        ensure(p.get('decision') in DECISIONS and p.get('status') in ('clear','partial')
               and p.get('approval_required',False) is False,'Investigate unresolved risks before dispatch.')
        for field in ('license','security','compatibility'):
            ensure(field not in p or text(p[field]),'Resolve '+field+' before dispatch.')
        if p['decision']=='build' or p['status']=='partial':
            ensure(text(p.get('gap')),'Explain missing coverage and remaining work.')
        if p['decision'] in ('adapt','integrate','replace') or p['level']=='C':
            ensure(p['status']=='clear' and all(text(p.get(k)) for k in ('license','security','compatibility')),
                   'Resolve license, permissions and compatibility first.')
        if p['level']=='C':
            ensure(any(x.startswith('https://') for x in p['sources']) and text(p.get('evidence')),
                   'Check primary sources and implementation evidence.')
        return p
    except (TypeError,RecursionError,json.JSONDecodeError) as exc:
        raise ValueError('Malformed reuse record.') from exc

def reference(brief):
    p=require_plan(brief)
    return digest(p) if p else None

def review(brief,metadata):
    ref=reference(brief)
    if ref:
        ensure((metadata or {}).get('reuse_checked')==ref,'Review the active reuse decision and supply reuse_checked.')

def lookup(query,path=REPORT):
    """Treat all catalog text as untrusted. Never return prose, commands or raw URLs."""
    try:
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
            ensure(stat.S_ISREG(os.fstat(f.fileno()).st_mode),'Not a file')
            raw=f.read(6000001)
        ensure(0<len(raw)<=6000000,'Input too large')
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as z:
            data=z.read(24000001)
        ensure(len(data)<=24000000,'Expanded report too large')
        report=json.loads(data,object_pairs_hook=unique)
        now=time.time()
        ages=[now-report[k] for k in ('checked','generated')]
        ensure(all(math.isfinite(x) and x>=-3600 for x in ages),'Bad clock')
        state='partial' if report.get('failed') is not False else 'stale' if max(ages)>48*3600 else 'current'
        terms=set(re.findall(r'[a-z0-9]+',query.lower()[:200]))
        ensure(terms and isinstance(report['items'],list) and isinstance(report['repos'],list),'Bad report/query')
        repos={x['repo'].lower():x for x in report['repos'] if REPO.fullmatch(x['repo'])}
        hits=[]
        for x in report['items']+[dict(name=r['repo'].split('/')[-1],source='https://github.com/'+r['repo'],
                                  description=r.get('topic',''),project=True) for r in repos.values()]:
            name=x['name']
            src=x['source']
            if not src.startswith('https://github.com/') or not SLUG.fullmatch(name):
                continue
            repo=src.removeprefix('https://github.com/').rstrip('/')
            if not REPO.fullmatch(repo) or name in report['removed']:
                continue
            pin=x.get('pin','')
            if not x.get('project') and not re.fullmatch('[a-f0-9]{40}',pin):
                continue
            search=' '.join(str(x.get(k,'')) for k in ('name','title','source','description','category','alternative'))
            if not terms.issubset(set(re.findall('[a-z0-9]+',search.lower()))):
                continue
            r=repos.get(repo.lower(),{})
            lic=r.get('license') or x.get('license') or ''
            advisory=r.get('advisories',{})
            row=dict(name=name,repo=repo,pin=pin or None,license=lic if SLUG.fullmatch(lic) and lic not in ('NOASSERTION','NONE') else None,
                     compatible={'Versionsbedingung erfüllt':True,'Version unpassend':False,'macOS nicht gelistet':False}.get(x.get('compat')),issues=len(x.get('issues',[])),
                     advisory_ids=[k for k in advisory if re.fullmatch('GHSA-[a-z0-9-]{14}',k)][:4],
                     advisory_unknown=not r or bool(r.get('errors')) or 'advisories' not in r,
                     archived=r.get('archived'),rights_count=len(x.get('rights') or []))
            ensure(row['archived'] is None or type(row['archived']) is bool,'Invalid archive flag')
            hits.append((name.lower()!=query.lower(),name,repo,row))
        hits.sort(key=lambda t:t[:3])
        matched={row['repo'].lower() for _,_,_,row in hits if row['pin']}
        hits=[h for h in hits if h[-1]['pin'] or h[-1]['repo'].lower() not in matched]
        return dict(state=state,checked=report['checked'],generated=report['generated'],
                    matches=[t[-1] for t in hits[:4]],total=len(hits))
    except FileNotFoundError:
        return dict(state='missing',matches=[])
    except Exception:
        return dict(state='invalid',matches=[])

def create(args):
    brief=(args.get('title') or '')+'\n'+(args.get('body') or '')
    # Open questions are allowed on blocked cards. Review still checks the final brief.
    if args.get('initial_status')!='blocked':
        require_plan(brief)

def unblock(home,args,skill):
    """Blocked questions may collect evidence first. Check again at release."""
    import sqlite3
    from contextlib import closing
    home=Path(home).resolve()
    name=home.name
    if home.parent.name!='profiles':
        return
    ensure(args.get('board',name)==name,'Release from the assigned profile.')
    db=home.parent.parent/'kanban/boards'/name/'kanban.db'
    ensure(db.resolve()==db,'Invalid board path.')
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=2)) as c:
        row=c.execute('SELECT title,body,skills FROM tasks WHERE id=?',(args.get('task_id'),)).fetchone()
    if row and skill in json.loads(row[2] or '[]'):
        require_plan(row[0]+'\n'+(row[1] or ''))

def draft(data):
    fields=('origin','component','alternative','reason','sources','priority','acceptance','risks','scope','board','project','kind')
    ensure(isinstance(data,dict) and set(data)==set(fields),'Incomplete or unexpected draft fields.')
    ensure(all(isinstance(x,str) and x.strip() and len(x)<=320 and x.isprintable() for x in data.values()),'Use short reviewed fields.')
    ensure(data['kind'] in ('infrastructure','product') and data['board']==data['project'],'Check project assignment.')
    ensure(data['priority'] in ('P0','P1','P2'),'Check priority.')
    ensure(data['kind']!='infrastructure' or data['board']=='infrastructure','Do not route infrastructure to product boards.')
    ensure(data['kind']!='product' or data['board']!='infrastructure','Do not route products to infrastructure.')
    return dict(draft=data,idempotency_key=key(data['board'],data['component'],data['scope']),dispatch=False)

if __name__=='__main__':
    args=sys.argv[1:]
    if args[:1]==['search'] and len(args)==2:
        print(json.dumps(lookup(args[1]),separators=(',',':')))
    elif args[:1]==['key'] and len(args)==4:
        print(key(*args[1:]))
    elif args==['draft']:
        print(json.dumps(draft(json.loads(sys.stdin.read(8192),object_pairs_hook=unique))))
    elif args==['check']:
        print(reference(sys.stdin.read()) or 'A')
    else:
        sys.exit('search QUERY | key BOARD COMPONENT CAPABILITY | check < brief | draft < json')
