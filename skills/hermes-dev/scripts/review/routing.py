"""Factory policy. No LLM, account switching or content classification service."""
from pathlib import Path
import json, os, re, subprocess
from .evidence import require

from .settings import POLICY, BOARDS, RISK, second, HOME
COMPLEX=re.compile(r'architektur|refactor|architecture|database|feature|schnittstelle|api\b|berechnung|rechenkern|abrechnung|medizin|mehrere module|komplex|concurren|designsystem',re.I)
SIMPLE=re.compile(r'\b(?:typo|small fix|tippfehler|doku|docs|klein\w*|regressionstest|testabdeckung|lokaler fix|textkorrektur)\b',re.I)

def decision(brief,role,returns=0,diff='',prior_high=False):
    text=brief+'\n'+diff
    high=bool(prior_high or RISK.search(text) or COMPLEX.search(text) or returns>=2 or len(diff)>12000)
    simple=role!="review" and not high and (role=='fix' or SIMPLE.search(brief))
    lane='review' if role=='review' else 'routine' if simple else 'standard'
    return dict(provider=POLICY['provider'],model=POLICY[lane],effort='high' if high else 'low' if simple else 'medium',
                role=role,risk='high' if high else 'normal',returns=returns)

def quota(home):
    probe=POLICY.get("quota_probe")
    if not probe:
        return
    require(Path(probe).is_absolute(), "Quota probe requires an absolute path")
    r=subprocess.run([probe,home.name],capture_output=True,timeout=6,check=True,
                     env={k:os.environ[k] for k in ('HOME','PATH','LANG','TMPDIR') if k in os.environ})
    windows=json.loads(r.stdout)["windows"]
    require(windows and all(type(w["percent"]) in (int,float) and
        0<=w["percent"]<POLICY["quota_stop"] for w in windows),
        "Quota unavailable or exhausted. Keep this card blocked.")

def available(home,route,*,check_quota=True):
    require(route['provider']=='openai-codex','Expected Codex subscription')
    try:
        cache=json.loads((home/'provider_models_cache.json').read_text())['openai-codex']['models']
    except (OSError,ValueError,KeyError,TypeError):
        cache=[]
    if route['model']==POLICY['routine'] and route['model'] not in cache:
        route['model']=POLICY['standard']
    require(not cache or route['model'] in cache,'Model missing from profile catalog')
    if check_quota:
        quota(home)
    return route

SKILL = "hermes-dev:workflow"

def creation(args,home,*,check_quota=True):
    if SKILL not in (args.get('skills') or []):
        return
    require(home==HOME and home.name in BOARDS and args.get('board')==home.name==args.get('assignee'),'Check policy, profile and board')
    require(args.get('project') in (home.name,''),'Set the project explicitly')
    require(args.get('workspace_kind')=='worktree','An isolated worktree is required')
    if args.get('project')=='':
        require(args.get('initial_status')=='blocked' and Path(args.get('workspace_path','')).is_absolute(),
                'Create lab tasks blocked with an absolute path')
    route=available(home,decision(args.get('title','')+' '+(args.get('body') or ''),'build'),check_quota=check_quota)
    return {k:route[k] for k in ('model','provider')}

def compact(tool_name,args,result,**kwargs):
    if tool_name!='kanban_show' or not isinstance(result,str):
        return
    try:
        row=json.loads(result)
        task=row['task']
        if not isinstance(task,dict) or not all(k in row for k in ('events','comments','runs','worker_context')):
            return
        if SKILL not in (task.get('skills') or []):
            return
        if task.get('id')!=(args.get('task_id') or os.environ.get('HERMES_KANBAN_TASK')):
            return
        if row.get('error') or row.get('parents') or row.get('children') or row.get('unsatisfied_parents'):
            return
        row.pop('worker_context')
        return json.dumps(row,ensure_ascii=False,separators=(',',':'))
    except (ValueError,KeyError,TypeError):
        return
