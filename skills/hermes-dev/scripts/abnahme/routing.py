"""Factory policy. No LLM, account switching or content classification service."""
from pathlib import Path
from contextlib import closing
import json, os, re, sqlite3, subprocess, sys
from .abnahme import require

POLICY=json.loads(Path(__file__).with_name('policy.json').read_text())
BOARDS=frozenset(POLICY['boards']) if isinstance(POLICY.get('boards'),list) else frozenset()
RISK=re.compile(r'auth|berechtigung|zugriff|permission|security|sicherheit|zahlung|payment|secret|migration|schema|\.sql\b|\bsql\b|datenschutz|patient|(?:daten|data)bank|deployment|infrastruktur|\.github/|docker|tokenization|krypt|privatdaten',re.I)
COMPLEX=re.compile(r'architektur|refactor|schnittstelle|api\b|berechnung|rechenkern|abrechnung|medizin|mehrere module|komplex|concurren|designsystem',re.I)
SIMPLE=re.compile(r'\b(?:typo|tippfehler|doku|docs|klein\w*|regressionstest|testabdeckung|lokaler fix|textkorrektur)\b',re.I)

def decision(brief,role,returns=0,diff='',prior_high=False):
    text=brief+'\n'+diff
    high=bool(prior_high or RISK.search(text) or COMPLEX.search(text) or returns>=2 or len(diff)>12000)
    simple=not high and (role=='fix' or SIMPLE.search(brief))
    lane='review' if role=='review' else 'routine' if simple else 'standard'
    return dict(provider=POLICY['provider'],model=POLICY[lane],effort='high' if high else 'low' if simple else 'medium',
                role=role,risk='high' if high else 'normal',returns=returns)

def second(packet):
    doc=json.loads(packet)
    text=doc['criteria']+'\n'+doc['diff']
    return POLICY['critical_second'] if RISK.search(text) or len(doc['diff'])>24000 else POLICY['second']

def quota(home):
    probe=POLICY.get("quota_probe")
    if not probe:
        return
    require(Path(probe).is_absolute(), "Quota probe requires an absolute path")
    r=subprocess.run([probe,home.name],capture_output=True,timeout=6,check=True)
    windows=json.loads(r.stdout)["windows"]
    require(windows and all(type(w["percent"]) in (int,float) and
        0<=w["percent"]<POLICY["quota_stop"] for w in windows),
        "Quota unavailable or exhausted. Keep this card blocked.")

def available(home,route):
    require(route['provider']=='openai-codex','Nur Codex-Abo für Workspace')
    try:
        cache=json.loads((home/'provider_models_cache.json').read_text())['openai-codex']['models']
    except (OSError,ValueError,KeyError,TypeError):
        cache=[]
    if route['model']==POLICY['routine'] and route['model'] not in cache:
        route['model']=POLICY['standard']
    require(not cache or route['model'] in cache,'Modell nicht im Profilkatalog')
    quota(home)
    return route

def creation(args):
    if 'hermes-dev' not in (args.get('skills') or []):
        return
    from hermes_constants import get_hermes_home
    home=Path(get_hermes_home())
    require(home.name in BOARDS and args.get('board')==home.name==args.get('assignee'),'Kartenprofil und Board prüfen')
    require(args.get('project') in (home.name,''),'Projekt explizit binden')
    require(args.get('workspace_kind')=='worktree','Isolierter Worktree erforderlich')
    if args.get('project')=='':
        require(args.get('initial_status')=='blocked' and Path(args.get('workspace_path','')).is_absolute(),
                'Labor zuerst gesperrt mit absolutem Pfad anlegen')
    route=available(home,decision(args.get('title','')+' '+(args.get('body') or ''),'build'))
    return {'action':'modify','args':{k:route[k] for k in ('model','provider')}}

def transition(role,diff=''):
    """Pin only the next worker, on the pinned database and the still-owned claim."""
    from hermes_cli import kanban_db as k
    e=os.environ
    tid,run,board=e['HERMES_KANBAN_TASK'],int(e['HERMES_KANBAN_RUN_ID']),e['HERMES_KANBAN_BOARD']
    home=Path(e['HERMES_HOME'])
    require(home.name==board==e['HERMES_PROFILE'] and board in BOARDS,'Profilwechsel verweigert')
    path=Path(e['HERMES_KANBAN_DB']).resolve()
    with closing(sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=3,isolation_level=None)) as c:
        c.row_factory=sqlite3.Row
        t=k.get_task(c,tid)
        runs=k.list_runs(c,tid)
        count=sum(x.outcome=='changes_requested' for x in runs)+(role=='fix')
        prior_high=role=='fix' and any(((x.metadata or {}).get('factory_route') or {}).get('risk')=='high' for x in runs)
        route=available(home,decision(t.title+' '+(t.body or ''),role,count,diff,prior_high))
        with k.write_txn(c):
            active=k.get_task(c,tid)
            require(active.status=='running' and active.assignee==board and active.current_run_id==run
                    and (t.body,t.title)==(active.body,active.title),'Übergabe inzwischen verändert')
            require(k._retry_status_for_run(c,tid,run)==('ready' if role=='review' else 'review'),'Falsche Rolle')
            old=(t.model_override,t.provider_override,t.reasoning_effort)
            require(old==(active.model_override,active.provider_override,active.reasoning_effort),'Route verändert')
            new=(route['model'],route['provider'],k.normalize_reasoning_effort(route['effort']))
            if new!=old:
                c.execute('UPDATE tasks SET model_override=?,provider_override=?,reasoning_effort=? WHERE id=? AND current_run_id=?',(*new,tid,run))
                k._append_event(c,tid,'factory_route',route,run_id=run)
        return route

def compact(tool_name,args,result,**kwargs):
    if tool_name!='kanban_show' or not isinstance(result,str):
        return
    try:
        row=json.loads(result)
        task=row['task']
        if not isinstance(task,dict) or not all(k in row for k in ('events','comments','runs','worker_context')):
            return
        if 'hermes-dev' not in (task.get('skills') or []) and not (task.get('workspace_kind')=='worktree' and '/dev ' in (task.get('body') or '')):
            return
        if task.get('id')!=(args.get('task_id') or os.environ.get('HERMES_KANBAN_TASK')):
            return
        if row.get('error') or row.get('parents') or row.get('children') or row.get('unsatisfied_parents'):
            return
        row.pop('worker_context')
        return json.dumps(row,ensure_ascii=False,separators=(',',':'))
    except (ValueError,KeyError,TypeError):
        return
