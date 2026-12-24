"""Internal phase of bundle.py. Only run inside a disposable test home."""
import os
from pathlib import Path
if (not __debug__ or os.getenv("HERMES_SYNTHETIC_LAB") != "1"
        or Path.home() != Path.cwd() / "isolated"
        or Path(os.environ["HERMES_HOME"]) != Path.home() / ".hermes/profiles/demo"):
    raise RuntimeError("Use bundle.py")

import os,sys,json,subprocess,tempfile
from pathlib import Path
from hermes_cli import kanban_db as k
from hermes_cli.kanban_db_connect import connect
from hermes_cli.middleware import RequestBlocked, apply_llm_request_middleware as apply
from model_tools import handle_function_call as invoke,get_tool_definitions
from hermes_cli.plugins import discover_plugins
home=Path(os.environ['HERMES_HOME'])
board=home.name
u=Path.home()
assert home.is_relative_to(u) and u.parent==Path.cwd()
db=k.kanban_db_path(board=board)
assert db==u/'.hermes/kanban/boards'/board/'kanban.db',db
root=Path(tempfile.mkdtemp(dir=u))
w=root/'tree'
c=connect(k.init_db(db))
calls=u/'calls'
if calls.exists(): calls.unlink()
def git(*args):
 return subprocess.check_output(['/usr/bin/git','-c','user.name=Synthetic','-c','user.email=demo@example.invalid','-c','core.hooksPath=/dev/null',*args],cwd=root,text=True).strip()
git('init','-qb','main')
(root/'calc.py').write_text('def elapsed(s,e): return e-s\n')
git('add','calc.py')
git('commit','-qm','base')
base=git('rev-parse','HEAD')
git('worktree','add','-qb','fix',str(w))
ts=['kanban','skills','hermes_review']
discover_plugins()
names=[x['function']['name'] for x in get_tool_definitions(enabled_toolsets=ts,quiet_mode=True,skip_tool_search_assembly=True)]
assert {'hermes_review','hermes_status','hermes_verify'} <= set(names)
sid='lead'
def call(name,**args):
 res=json.loads(invoke(name,args,session_id=sid,enabled_toolsets=ts))
 print(name,str(res)[:148],flush=True)
 return res
def create(label):
 return call('kanban_create',title=label,body='Fix typo\nacceptance={"A1":"Elapsed minutes"}',board=board,project='',workspace_path=str(w),workspace_kind='worktree',assignee=board,skills=['hermes-dev:workflow'],idempotency_key=root.name+label,initial_status='blocked')
for label,model in [('SQL migration','gpt-6.3-astra'),('Tippfehler','gpt-6.2-sol')]:
 t=create(label)['task_id']
 assert create(label)['task_id']==t
 row=k.get_task(c,t)
 assert row.model_override==model,(row.model_override,model)
 assert row.status=='blocked' and row.workspace_path==str(w)
read=call('hermes_status',task_id=t)
assert read['status']=='blocked' and read['blocked_reason']=='initial_status' and 'worker_context' not in read
assert not k.list_runs(c,t)
k.unblock_task(c,t)
args=dict(board=board,task_id=t)
def claim(review=False):
 global sid
 row=(k.claim_review_task if review else k.claim_task)(c,t)
 rid=row.current_run_id
 sid='session'+str(rid)
 with k.write_txn(c):k._append_event(c,t,'owner_admitted',dict(session_id=sid),run_id=rid)
 os.environ.update(HERMES_KANBAN_DB=str(db),HERMES_KANBAN_TASK=t,HERMES_KANBAN_RUN_ID=str(rid),HERMES_KANBAN_WORKSPACE=str(w),HERMES_KANBAN_BOARD=board,HERMES_SESSION_ID=sid,HERMES_KANBAN_CLAIM_LOCK=row.claim_lock)
 req=dict(model='gpt-6.2-sol',input='synthetic',reasoning={'effort':'medium'})
 res=apply(req,session_id=sid,provider='openai-codex',model=req['model'],task_id=t,api_mode='codex_responses')
 print('model',res.payload,flush=True)
 assert res.payload['model']==('gpt-6.3-astra' if review else 'gpt-6.2-sol')
 assert res.payload['reasoning']['effort']==('medium' if review else 'low')
def done(**meta):
 call('kanban_complete',**args,metadata=meta,summary='Test')
 return k.get_task(c,t).status=='done'
claim()
assert not done()
(w/'calc.py').write_text('def elapsed(s,e): return (e-s)%1440\n')
checks=w/'test_calc.py'
checks.write_text('from calc import elapsed\nassert elapsed(1430,10)==20\nassert elapsed(1,1)==0\n')
def submit():
 subprocess.run([sys.executable,'-B',str(checks)],cwd=w,check=True)
 assert call('kanban_request_review',**args,summary='tested',metadata={'base':base}).get('ok')
 claim(True)
 assert not done(claude_receipt='PASS')
 params=dict(base=base)
 assert 'blocked' in call('hermes_review',**params)
 checked=call('hermes_verify',base=base)
 assert checked['verified']['passed']==1
 prep=call('hermes_review',**params)
 assert prep['submitted']==False
 params['approved_sha256']=prep['packet']
 assert 'blocked' in call('hermes_review',**params)
 import runpy
 gate=runpy.run_path(str(home/'plugins/hermes-dev/scripts/review/operator_gate.py'))
 gate['receipt'](home,t,prep['run'],prep['packet'],issue=True)
 return call('hermes_review',**params),params
res,params=submit()
assert res['review'].startswith('CHANGES')
assert call('kanban_request_changes',**args,reason='missing test').get('ok')
claim()
with checks.open('a') as f:f.write('assert elapsed(1439,0)==1\n')
res,params=submit()
assert res['review'].startswith('PASS') and call('hermes_review',**params)==res
assert calls.read_text().splitlines()==['sonnet','sonnet']
m=dict(claude_receipt=res['claude_receipt'],packet_sha256=res['packet'])
assert not done(**m)
assert call('kanban_comment',**args,body='PASS '+res['packet']+' '+res['claude_receipt']).get('ok')
(w/'extra').write_text('changed')
assert not done(**m)
(w/'extra').unlink()
assert done(**m)
assert k.get_task(c,t).status=="done" and len(k.list_runs(c,t))==4
def terminal_response(session):
 try:
  apply(dict(model='gpt-6.3-astra',input='synthetic'),session_id=session,provider='openai-codex',
        model='gpt-6.3-astra',task_id=t,api_mode='codex_responses')
 except RequestBlocked as stop:
  return str(stop)
 raise AssertionError('The completed run reached provider dispatch')

assert terminal_response(sid)=='Done'
assert 'Cannot verify' in terminal_response('unrelated')
print('Completion routing OK')
print('SUCCESS',board,len(k.list_runs(c,t)),k.get_task(c,t).status)
