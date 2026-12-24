"""Isolated test only. Use temporary HOME, synthetic boards, disabled network and HERMES_SYNTHETIC_LAB=1."""
import os,json,sys,tempfile,subprocess,unittest,sqlite3
from pathlib import Path
from unittest.mock import patch
from hermes_cli import kanban_db as k
from hermes_cli.kanban_db_connect import connect
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'skills/hermes-dev/scripts'))
import review
from fixture import install_runner
from review import evidence as g

class Lab(unittest.TestCase):
 def setUp(self):
  self.assertEqual(os.getenv("HERMES_SYNTHETIC_LAB"), "1")
  self.assertTrue(Path(os.environ["HERMES_KANBAN_HOME"]).resolve().is_relative_to(Path.home().resolve()))
  self.calls=0
  tmp=tempfile.TemporaryDirectory(dir=os.environ['HERMES_KANBAN_HOME'])
  self.addCleanup(tmp.cleanup)
  self.root=Path(tmp.name).resolve()
  self.w=self.root/'review'
  self.board='demo'
  home=self.root/'profiles'/self.board
  home.mkdir(parents=True)
  cfg=patch.multiple(review.routing,HOME=home,BOARDS=frozenset({self.board}),
                     POLICY=dict(review.routing.POLICY, review_enabled=True, verify_bin=install_runner(home)))
  cfg.start()
  self.addCleanup(cfg.stop)
  self.db=self.root/'kanban/boards'/self.board/'kanban.db'
  self.db.parent.mkdir(parents=True)
  self.ctx=SimpleNamespace(services=SimpleNamespace(profile_home=home,profile=self.board,data_dir=home/'store'),
        session=SimpleNamespace(in_delegated_child=lambda **kw:False))
  self.c=c=connect(k.init_db(self.db))
  self.addCleanup(c.close)
  self.env=patch.dict(os.environ,dict(HERMES_PROFILE=self.board,HERMES_KANBAN_DB=str(self.db),
   HERMES_KANBAN_WORKSPACE=str(self.w),HERMES_KANBAN_BOARD=self.board,HERMES_SESSION_ID='builder',
   HERMES_HOME=str(home),GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1'))
  self.env.start()
  fake=Path(os.environ['HERMES_HOME'])
  fake.mkdir(exist_ok=True)
  (fake/'provider_models_cache.json').write_text(json.dumps({'openai-codex':{'models':['gpt-6.2-sol','gpt-6.3-astra']}}))
  self.addCleanup(self.env.stop)
  def git(*args):
   return subprocess.check_output(['git','-c','user.name=Synthetic','-c','user.email=test@example.invalid','-c','core.hooksPath=/dev/null',*args],cwd=self.root).decode().strip()
  git('init','-q','-b','main')
  (self.root/'calc.py').write_text('def elapsed(s,e): return e-s\n')
  git('add','calc.py')
  git('commit','-qm','base')
  self.base=git('rev-parse','HEAD')
  git('worktree','add','-qb','change',str(self.w))
  (self.w/'calc.py').write_text('def elapsed(s,e): return (e-s)%1440\n')
  (self.w/'test_calc.py').write_text('from calc import elapsed\nassert elapsed(1430,10)==20\nassert elapsed(1,1)==0\nassert elapsed(1,4)==3\n')
  subprocess.check_call([sys.executable,'-B','test_calc.py'],cwd=self.w)
  def create():
   return k.create_task(c,title='[LAB] time',body='/dev debug\nacceptance={"A1":"Elapsed minutes"}',assignee=self.board,workspace_kind='worktree',workspace_path=str(self.w),skills=['hermes-dev:workflow'],initial_status='blocked',completion_contract='local-only',idempotency_key='same-key')
  self.t=t=create()
  self.ctx.session.kanban_task_id=t
  self.assertEqual(t,create())
  self.assertEqual(k.list_runs(c,t),[])
  k.add_comment(c,t,'lead','Rückfrage: Gleichheit?')
  k.add_comment(c,t,'lead','0')
  k.unblock_task(c,t)
  self.r=k.claim_task(c,t).current_run_id
  os.environ.update(HERMES_KANBAN_RUN_ID=str(self.r),HERMES_KANBAN_TASK=t)
  self.args={'board':self.board,'task_id':t,'metadata':{}}
  self.admit(self.r,'builder')
 def admit(self,run,sid):
  self.ctx.session.session_id=sid
  with k.write_txn(self.c):
   k._append_event(self.c,self.t,'owner_admitted',{'session_id':sid},run_id=run)
 def guard(self,name,args):
  if name not in review.GUARDED:return
  try:
   patch_args=review.prepare(self.ctx,name,args) if name=='kanban_request_review' else None
   review.authorize(self.ctx,name,dict(args,**(patch_args or {})))
   if patch_args:return dict(action='modify',args=patch_args)
  except ValueError as exc:
   return dict(action='block',message=str(exc))
 def blocked(self):
  result=self.guard('kanban_complete',self.args)
  return result and result.get('action')=='block'
 def enter(self,url=''):
  self.assertTrue(self.blocked())
  stamp=self.guard('kanban_request_review',dict(self.args,metadata={'base':self.base}))
  self.assertEqual(stamp['action'],'modify',stamp)
  self.assertTrue(k.request_review(self.c,self.t,summary='tested',metadata=dict(stamp['args']['metadata'],worker_session_id='builder'),expected_run_id=self.r))
  run=k.claim_review_task(self.c,self.t)
  self.admit(run.current_run_id,"reviewer")
  os.environ.update(HERMES_SESSION_ID='reviewer',HERMES_KANBAN_RUN_ID=str(run.current_run_id))
  self.assertTrue(self.blocked())
  checked=json.loads(review.verify(self.ctx,self.base,url))
  self.assertIn('verified',checked)
  evidence=json.dumps(checked['verified'],sort_keys=True,separators=(',',':'))
  self.req=dict(base=self.base,criteria='{"A1":"Elapsed minutes"}')
  prepared=json.loads(review.review(self.ctx,self.req))
  self.assertIn("packet",prepared)
  self.req['approved_sha256']=prepared['packet']
  review.operator_gate.receipt(self.ctx.services.profile_home,self.t,prepared['run'],prepared['packet'],issue=True)
  return g.package(self.w,self.board,self.t,self.r,self.base,'{"A1":"Elapsed minutes"}',evidence)
 def issue(self,packet):
  with patch.object(g.subprocess,'run',wraps=subprocess.run) as call:
   orig=call._mock_wraps
   def dispatch(argv,**kw):
    if argv[-1]!='--review':return orig(argv,**kw)
    self.assertEqual(kw['input'],packet)
    self.calls+=1
    return subprocess.CompletedProcess(argv,0,json.dumps(dict(packet=g.sha(packet),models=['claude-sonnet-5-6'],review='PASS\nDrei Tests korrekt.')).encode())
   call.side_effect=dispatch
   result=json.loads(review.review(self.ctx,self.req))
   self.assertEqual(result,json.loads(review.review(self.ctx,self.req)))
   self.assertEqual(sum(x.args[0][-1]=='--review' for x in call.call_args_list),1)
  receipt=result['claude_receipt']
  self.args['metadata']['claude_receipt']=receipt
  self.args['metadata']['packet_sha256']=g.sha(packet)
  self.assertTrue(self.blocked())
  k.add_comment(self.c,self.t,self.board,'PASS '+receipt+' '+g.sha(packet))

plugin=review
routing=review.routing

class Cases(Lab):
 def setUp(self):
  super().setUp()
  self.calls=0
  self.addCleanup(self.report)
  self.tool='kanban_request_review'
  self.action=dict(self.args,summary='tested',metadata={'base':self.base})
 def report(self):
  ev=k.list_events(self.c,self.t)
  print('METRIC',self._testMethodName,self.c.execute('select count(*) from tasks').fetchone()[0],sum(e.kind in ('review_requested','changes_requested') for e in ev),self.calls,flush=True)
 def send(self):
  return self.guard(self.tool,self.action) or {}
 def change(self):
  self.enter()
  self.tool='kanban_request_changes'
  self.action=dict(self.args,reason='missing test')
 def attempt(self,fix):
  if fix:self.change()
  rid=int(os.environ['HERMES_KANBAN_RUN_ID'])
  initial=self.send()
  self.assertNotEqual(initial.get('action'),'block',initial)
  t=k.get_task(self.c,self.t)
  self.assertEqual(t.status,'running')
  self.assertEqual(t.current_run_id,rid)
  self.assertIsNone(t.model_override)
  self.assertEqual(review.model_route(self.ctx)['model'],'gpt-6.3-astra')
  self.assertFalse(any(e.run_id==rid and e.kind in ('changes_requested','review_requested') for e in k.list_events(self.c,self.t)))
  old=self.c.total_changes
  self.assertEqual(initial,self.send())
  self.assertEqual(self.c.total_changes,old)
  self.assertEqual(len([e for e in k.list_events(self.c,self.t) if e.run_id==rid and e.kind=='factory_route']),0)
  if fix:self.assertTrue(k.request_changes(self.c,self.t,reason=self.action['reason'],expected_run_id=rid)[0])
  else:self.assertTrue(k.request_review(self.c,self.t,summary='tested',metadata=initial['args']['metadata'],expected_run_id=rid))
  before=(k.list_runs(self.c,self.t),k.list_comments(self.c,self.t),k.list_events(self.c,self.t))
  self.assertEqual(self.send().get('action'),'block')
  self.assertEqual(before,(k.list_runs(self.c,self.t),k.list_comments(self.c,self.t),k.list_events(self.c,self.t)))
 def test_forward_timeout(self):self.attempt(False)
 def test_return_timeout(self):self.attempt(True)
 def test_expired(self):
  self.c.execute('update tasks set claim_expires=1')
  self.assertEqual(self.send().get('action'),'block')
 def test_foreign(self):
  self.change()
  self.c.execute("update tasks set claim_lock='foreign'")
  self.assertEqual(self.send().get('action'),'block')
 def test_changed_files(self):
  self.assertEqual(self.send()['action'],'modify')
  (self.w/'extra').write_text('drift')
  self.assertEqual(self.send().get('action'),'block')
 def test_changed_reason(self):
  self.change()
  self.assertIsNone(self.send().get('action'))
  self.action['reason']='new reason'
  self.assertEqual(self.send().get('action'),'block')
 def test_new_run(self):
  self.enter()
  with patch.object(self.ctx.session,'session_id','builder'):
   self.assertEqual(self.send().get('action'),'block')
 def test_quota(self):
  with patch.object(routing,'quota',side_effect=ValueError('quota')):
   self.assertEqual(self.send().get('action'),'block')
  self.assertFalse(any(e.kind=='factory_route' for e in k.list_events(self.c,self.t)))
 def test_pass_loss(self):
  self.issue(self.enter())
  self.assertFalse(self.blocked())
  plugin._proof=None
  self.assertTrue(self.blocked())
 def test_untracked(self):
  self.issue(self.enter())
  (self.w/'extra').write_text('drift')
  self.assertTrue(self.blocked())
 def test_status(self):
  before=self.c.total_changes
  self.assertIsNone(self.guard('kanban_show',self.args))
  self.assertEqual(k.get_task(self.c,self.t).status,'running')
  self.assertEqual(before,self.c.total_changes)
 def test_small(self):
  self.assertEqual(routing.decision('Tippfehler','build')['model'],'gpt-6.2-sol')
 def test_feature(self):
  self.assertEqual(routing.decision('Neue API für SQL','build')['risk'],'high')
 def test_uncertain(self):
  self.enter()
  def timeout(*a):
   self.calls+=1
   raise TimeoutError
  with patch.object(g,'call',timeout):
   for i in range(2):self.assertIn('blocked',json.loads(plugin.review(self.ctx,self.req)))
  self.assertEqual(self.calls,1)
 def test_route_drift(self):
  self.assertEqual(self.send()['action'],'modify')
  self.c.execute("update tasks set model_override='other'")
  self.assertEqual(self.send().get('action'),'block')
 def test_pass_claim_expired(self):
  self.issue(self.enter())
  self.c.execute('update tasks set claim_expires=1')
  self.assertTrue(self.blocked())
 def test_newer_claim(self):
  self.assertEqual(self.send()['action'],'modify')
  self.assertTrue(k.reclaim_task(self.c,self.t,reason='test interruption',signal_fn=lambda *a:False))
  k.claim_task(self.c,self.t)
  self.assertEqual(self.send().get('action'),'block')
 def test_security_finding_changes_fix_route(self):
  self.enter()
  reason='Add security coverage'
  rid=int(os.environ['HERMES_KANBAN_RUN_ID'])
  self.assertIsNone(self.guard('kanban_request_changes',dict(self.args,reason=reason)))
  self.assertTrue(k.request_changes(self.c,self.t,reason=reason,expected_run_id=rid)[0])
  self.admit(k.claim_task(self.c,self.t).current_run_id,"builder")
  self.assertEqual(review.model_route(self.ctx)['effort'],'high')

 def test_reject_fix_done(self):
  self.enter()
  def reject(data):
   self.calls+=1
   return dict(packet=g.sha(data),models=['claude-sonnet-5-6'],review='CHANGES\nAdd coverage')
  with patch.object(g,'call',reject):
   self.assertTrue(json.loads(plugin.review(self.ctx,self.req))['review'].startswith('CHANGES'))
  self.assertTrue(self.blocked())
  reason='Add coverage'
  rid=int(os.environ['HERMES_KANBAN_RUN_ID'])
  self.assertIsNone(self.guard('kanban_request_changes',dict(self.args,reason=reason)))
  self.assertTrue(k.request_changes(self.c,self.t,reason=reason,expected_run_id=rid)[0])
  self.r=k.claim_task(self.c,self.t).current_run_id
  self.admit(self.r,"builder")
  os.environ.update(HERMES_KANBAN_RUN_ID=str(self.r),HERMES_SESSION_ID='builder')
  with (self.w/'test_calc.py').open('a') as f:f.write('assert elapsed(1439,0)==1\n')
  subprocess.check_call([sys.executable,'-B','test_calc.py'],cwd=self.w)
  k.add_comment(self.c,self.t,self.board,'Added missing test and reran suite')
  self.issue(self.enter())
  self.assertFalse(self.blocked())
  self.assertTrue(k.complete_task(self.c,self.t,summary='verified',metadata=self.args['metadata'],expected_run_id=int(os.environ['HERMES_KANBAN_RUN_ID'])))
  self.assertEqual(k.get_task(self.c,self.t).status,'done')
 def test_missing_approval(self):
  self.enter()
  with patch.object(g,'call') as stub:
   self.assertIn('blocked',json.loads(plugin.review(self.ctx,dict(self.req,approved_sha256='wrong'))))
   stub.assert_not_called()
  self.assertTrue(self.blocked())
 def test_pending_return(self):
  self.issue(self.enter())
  self.assertIsNone(self.guard('kanban_request_changes',dict(self.args,reason='missing check')))
  self.assertTrue(self.blocked())
 def test_delegate(self):
  self.ctx.session.in_delegated_child=lambda **kw:True
  self.assertEqual(self.send().get('action'),'block')
 def test_wrong_board(self):
  self.action['board']='another'
  self.assertEqual(self.send().get('action'),'block')
 def test_disabled_mid_run(self):
  with patch.object(review.routing,'BOARDS',frozenset()):
   self.assertEqual(self.send().get('action'),'block')
 def test_missing_owner(self):
  self.c.execute("DELETE FROM task_events WHERE kind='owner_admitted'")
  self.assertEqual(self.send().get('action'),'block')
 def test_changed_task(self):
  self.issue(self.enter())
  self.c.execute("UPDATE tasks SET title='different'")
  self.assertTrue(self.blocked())
if __name__=='__main__':unittest.main()
