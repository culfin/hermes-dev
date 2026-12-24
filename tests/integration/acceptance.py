"""Additional isolated acceptance cases. Run with the same sandbox as handoff.py."""
import json
import subprocess
import unittest
from unittest.mock import patch
from handoff import Lab, k, review, routing


class Acceptance(Lab):
    def start_review(self):
        stamp = self.guard('kanban_request_review', dict(self.args, metadata={'base':self.base}))
        self.assertEqual(stamp['action'], 'modify')
        self.assertTrue(k.request_review(self.c, self.t, summary='checked',
            metadata=stamp['args']['metadata'], expected_run_id=self.r))
        self.admit(k.claim_review_task(self.c, self.t).current_run_id, 'reviewer')

    def test_manual_delivery(self):
        plan=review.operator_gate.delivery_plan
        url='https://github.com/demo/app/pull/42'
        accepted=dict(status='done',published_pr=url,head='a'*40,base='b'*40,
                      packet_sha256='c'*64,claude_receipt='e'*64,rollback='Restore prior version')
        live=dict(url=url,head='a'*40,base='b'*40,state='open',draft=False,required_checks='passed')
        self.assertFalse(plan(accepted,live)['dispatch'])
        for change in (dict(draft=True),dict(required_checks='pending'),dict(head='d'*40),
                       dict(base='e'*40),dict(url=url+'1')):
            with self.assertRaises(ValueError):
                plan(accepted,dict(live,**change))

    def test_strict_contract(self):
        parse = review.contract.criteria
        self.assertEqual(parse('acceptance={"A1":"Check time"}'), {'A1':'Check time'})
        for value in ('', '{}', '{"A1":"a","A1":"b"}','{"A1":true}', '{"A2":"TBD"}',
                      '{"A1":"a"}\nacceptance={"A1":"b"}'):
            with self.assertRaises(ValueError):
                parse('acceptance='+value)

    def test_incomplete_coverage(self):
        expected={'A1':'day', 'A2':'night'}
        for results in ({'A1':'case.day'}, {'A1':'case.day','A2':'SKIPPED'},
                        {'A1':'case.day','A2':'case.night','A3':'case.extra'}):
            with self.assertRaises(ValueError):
                review.contract.results(dict(suite='clock',results=results),expected)

    def test_brief_change_requires_new_handoff(self):
        self.start_review()
        self.c.execute("update tasks set body=body || ' extra'")
        self.assertIn('blocked',json.loads(review.verify(self.ctx,self.base)))

    def test_mandatory_operator_and_criteria(self):
        self.start_review()
        self.assertIn('verified',json.loads(review.verify(self.ctx,self.base)))
        with patch.object(review.g,'call') as provider:
            self.assertIn('blocked',json.loads(review.review(self.ctx,dict(base=self.base,criteria='other'))))
            preview=json.loads(review.review(self.ctx,dict(base=self.base)))
            self.assertEqual(preview['criteria'],{'A1':'Elapsed minutes'})
            request=dict(base=self.base,approved_sha256=preview['packet'])
            self.assertIn('blocked',json.loads(review.review(self.ctx,request)))
            review.operator_gate.receipt(self.ctx.services.profile_home,self.t,preview['run']+1,preview['packet'],issue=True)
            self.assertIn('blocked',json.loads(review.review(self.ctx,request)))
            provider.assert_not_called()

    def test_expired_consent(self):
        args=(self.ctx.services.profile_home,self.t,12,'a'*64)
        with patch.object(review.operator_gate.time,'time',return_value=1):
            review.operator_gate.receipt(*args,issue=True)
        with self.assertRaises(ValueError):
            review.operator_gate.receipt(*args)

    def test_issue_selection(self):
        row=dict(number=4,html_url='https://github.com/demo/app/issues/4',
                 labels=[dict(name='factory')],state='open',body='ignored')
        select=review.operator_gate.select_issue
        self.assertEqual(select('demo','demo/app',[],[]),{'dispatch':False})
        self.assertEqual(select('demo','demo/app',[dict(row,pull_request={})],[]),{'dispatch':False})
        self.assertEqual(select('demo','other/app',[row],[]),{'dispatch':False})
        pick=select('demo','demo/app',[row],[])
        self.assertFalse(pick['dispatch'])
        self.assertNotIn('body',pick)
        self.assertEqual(select('demo','demo/app',[row],[pick['idempotency_key']]),{'dispatch':False})

    def test_routing_boundaries(self):
        for phrase in ('Fix typo. No deployment.', 'Fix typo. Authorized for local tests only.', 'Correct a spelling error'):
            self.assertEqual(routing.decision(phrase,'build')['model'],routing.POLICY['routine'])
        self.assertEqual(routing.decision('Fix typo. No deployment. Change authentication','build')['risk'],'high')
        self.assertEqual(routing.decision('Fix typo','fix',diff='deployment script')['risk'],'high')

    def test_unblock_incomplete(self):
        args=dict(board=self.board,task_id=self.t)
        self.c.execute("update tasks set body='missing criteria'")
        with self.assertRaises(ValueError):
            review.contract.release(self.ctx.services.profile_home,args,{routing.SKILL})

    def test_text_is_not_execution(self):
        self.start_review()
        result = json.loads(review.review(self.ctx, dict(base=self.base, criteria='ok', tests='green')))
        self.assertIn('blocked', result)

    def test_status_is_read_only(self):
        self.ctx.session.kanban_task_id = None
        before = self.c.total_changes
        status = json.loads(review.board.status(self.ctx, self.t))
        self.assertEqual(status['status'], 'running')
        self.assertTrue(status['details_required_for_action'])
        self.assertNotIn('worker_context', status)
        self.assertEqual(self.c.total_changes, before)
        self.c.execute("update tasks set skills='[]'")
        self.assertIn('blocked',json.loads(review.board.status(self.ctx,self.t)))

    def test_same_failure(self):
        self.start_review()
        with patch.object(review.verification, 'execute', side_effect=ValueError('failed')) as run:
            for _ in range(2):
                self.assertIn('blocked',json.loads(review.verify(self.ctx,self.base)))
            self.assertEqual(run.call_count,1)

    def test_stale_tests(self):
        self.start_review()
        self.assertIn('verified',json.loads(review.verify(self.ctx,self.base)))
        (self.w/'extra').write_text('drift')
        self.assertIn('blocked',json.loads(review.review(self.ctx,dict(base=self.base,criteria='test',tests='ok'))))

    def test_ui_needs_browser(self):
        (self.w/'view.html').write_text('<button>Test</button>')
        self.start_review()
        self.assertIn('blocked',json.loads(review.verify(self.ctx,self.base)))

    def test_wrong_contract(self):
        self.c.execute("update tasks set completion_contract='example/demo'")
        self.start_review()
        self.assertIn('blocked',json.loads(review.verify(self.ctx,self.base,'https://github.com/other/demo/pull/1')))

    def test_dirty_pr(self):
        self.c.execute("update tasks set completion_contract='example/demo'")
        self.start_review()
        self.assertIn('blocked',json.loads(review.verify(self.ctx,self.base,'https://github.com/example/demo/pull/1')))

    def test_correct_pr_and_native_checks(self):
        from hermes_cli import kanban_pr_acceptance as native
        url = 'https://github.com/example/demo/pull/42'
        def git(*args):
            return subprocess.check_output(['git', '-c', 'user.name=Demo', '-c',
                'user.email=test@example.invalid','-c','core.hooksPath=/dev/null',*args],
                cwd=self.w, text=True).strip()
        git('add','-A')
        git('commit','-qm','candidate')
        head=git('rev-parse','HEAD')
        self.c.execute("update tasks set completion_contract='example/demo'")
        cli=self.root/'read-pr'
        cli.write_text("""#!/usr/bin/env python3
import sys
from pathlib import Path
assert sys.argv[1:5]==['api','--hostname','github.com','repos/example/demo/pulls/42']
print(Path(__file__).with_suffix('.json').read_text())
""")
        cli.chmod(0o700)
        routing.POLICY['gh_bin']=str(cli)
        def publish(rev, base):
            cli.with_suffix('.json').write_text(json.dumps(dict(url=url,head=rev,base=base,state='open',draft=False)))
        publish(head,self.base)
        self.issue(self.enter(url))
        value=json.loads(cli.with_suffix('.json').read_text())
        cli.with_suffix('.json').write_text(json.dumps(dict(value,draft=True)))
        self.args['metadata']['published_pr']=url
        self.assertTrue(self.blocked())
        cli.with_suffix('.json').write_text(json.dumps(value))
        self.args['metadata'].pop('published_pr')
        self.assertTrue(self.blocked())
        self.args['metadata']['published_pr']=url+'1'
        self.assertTrue(self.blocked())
        self.args['metadata']['published_pr']=url
        publish('b'*40,self.base)
        self.assertTrue(self.blocked())
        publish(head,'c'*40)
        self.assertTrue(self.blocked())
        publish(head,self.base)
        self.assertFalse(self.blocked())

        def api(path, **kw):
            if path=='graphql':
                checks=dict(requiredStatusChecks=[dict(context='check')])
                pr=dict(headRefOid=head,baseRefName='main',state='OPEN',baseRef=dict(branchProtectionRule=checks))
                return dict(data=dict(repository=dict(pullRequest=pr)))
            if '/rules/' in path or '/statuses?' in path:
                return [[]]
            if 'check-runs?' in path:
                run=dict(id=1,name='check',head_sha=head,status='completed',conclusion=outcome)
                return [dict(check_runs=[run],total_count=1)]
            if '/pulls/' in path:
                return dict(head=dict(sha=head),base=dict(ref='main'),state='open')
            raise AssertionError(path)
        with patch.object(native,'_api',api):
            for outcome in ('failure','success'):
                self.assertFalse(self.blocked())
                ok=k.complete_task(self.c,self.t,summary='checked',metadata=self.args['metadata'],
                    expected_run_id=k.get_task(self.c,self.t).current_run_id,fire_lifecycle_hook=False)
                self.assertEqual(ok,outcome=='success')
        self.assertEqual(k.get_task(self.c,self.t).status,'done')
        self.assertEqual(self.calls,1)

    def test_preview_binding(self):
        self.start_review()
        card=review.board.read(self.ctx,{})
        state=card.metadata['factory_state']
        test=dict(ok=True,suite='clock',results={'A1':'clock.duration'},passed=1,tree=state['tree'],browser='preview',browser_ok=True,
                  browser_tree=state['tree'],preview_head='stale')
        url='https://github.com/example/demo/pull/42'
        with patch.object(review.verification,'invoke',return_value=test):
            diff='diff --git a/app.tsx b/app.tsx'
            with self.assertRaises(ValueError):
                review.verification.execute(card,state,diff,url)
            test['preview_head']=state['head']
            with self.assertRaises(ValueError):
                review.verification.execute(card,state,diff,url)
            test.update(local_ok=True,local_tree=state['tree'])
            self.assertEqual(review.verification.execute(card,state,diff,url)['browser'],'preview')

    def test_repeated_rejected_state(self):
        self.start_review()
        rid=k.get_task(self.c,self.t).current_run_id
        self.assertTrue(k.request_changes(self.c,self.t,reason='missing',expected_run_id=rid)[0])
        self.admit(k.claim_task(self.c,self.t).current_run_id,'fixer')
        self.assertEqual(self.guard('kanban_request_review',dict(self.args,metadata={'base':self.base}))['action'],'block')

    def test_usage_is_optional_and_redacted(self):
        from types import SimpleNamespace
        event=SimpleNamespace(session_id='builder',api_request_id='id',api_duration=0.25,
            provider='openai-codex',response_model='example',assistant_message='private-content',
            usage=dict(input_tokens=42,output_tokens=9,debug='private-content'))
        folder=self.ctx.services.data_dir/'usage'
        review.metrics.observe(self.ctx,event,False)
        self.assertFalse(folder.exists())
        routing.POLICY['measure_usage']=True
        for _ in range(2):
            review.metrics.observe(self.ctx,event,False)
        event.api_request_id='next'
        review.metrics.observe(self.ctx,event,True)
        rows=[f.read_text() for f in folder.rglob('*') if f.is_file()]
        self.assertEqual(len(rows),2)
        self.assertNotIn('private-content',str(rows))
        self.assertEqual(sum(json.loads(r)['failed'] for r in rows),1)
        self.assertEqual(json.loads(rows[0])['usage']['input_tokens'],42)

    def test_disabled_runner_stops_before_model(self):
        routing.POLICY['verify_bin']=''
        with self.assertRaises(ValueError):
            review.model_route(self.ctx)

    def test_status_scope(self):
        self.assertIn('blocked',json.loads(review.board.status(self.ctx,self.t)))
        self.ctx.session.kanban_task_id=None
        self.c.execute("update tasks set tenant='another'")
        self.assertIn('blocked',json.loads(review.board.status(self.ctx,self.t)))

    def test_repeat_verification_and_recovery(self):
        self.start_review()
        with patch.object(review.verification, 'execute',wraps=review.verification.execute) as run:
            first=json.loads(review.verify(self.ctx,self.base))
            self.assertIn('verified',first)
            self.assertEqual(first,json.loads(review.verify(self.ctx,self.base)))
            self.assertEqual(run.call_count,1)

    def test_retry_after_operator_reconciliation(self):
        self.start_review()
        with patch.object(review.verification, 'execute',side_effect=TimeoutError()):
            self.assertIn('blocked',json.loads(review.verify(self.ctx,self.base)))
        self.assertIn('blocked',json.loads(review.verify(self.ctx,self.base)))
        routing.POLICY['retry_epoch']+=1
        self.assertIn('verified',json.loads(review.verify(self.ctx,self.base)))

    def test_preflight(self):
        (self.w/'.git').write_text('invalid')
        with self.assertRaises((ValueError,subprocess.CalledProcessError)):
            review.model_route(self.ctx)


if __name__ == '__main__':
    unittest.main()
