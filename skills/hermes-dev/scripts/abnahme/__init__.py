"""Hermes backend only. A receipt is authoritative only inside the live reviewer process."""
import json, os, sqlite3, threading
from contextlib import closing
from pathlib import Path
from . import abnahme as g
from .abnahme import require
from .routing import compact, creation, transition

_lock=threading.Lock()
_proof=None
from .routing import BOARDS as _boards

def context(args,handoff=False):
    from hermes_cli import kanban_db as k
    from agent.delegation_context import is_dispatcher_owned_worker_context
    require(is_dispatcher_owned_worker_context(),'Nur der zuständige Worker darf prüfen')
    e=os.environ
    board=e['HERMES_KANBAN_BOARD']
    task=e['HERMES_KANBAN_TASK']
    run=int(e['HERMES_KANBAN_RUN_ID'])
    require(board in _boards and board==e['HERMES_PROFILE']==Path(e['HERMES_HOME']).name
            and args.get('board',board)==board and args.get('task_id',task)==task,'Falsche Karte oder Profil')
    with closing(sqlite3.connect(Path(e['HERMES_KANBAN_DB']).resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.row_factory=sqlite3.Row
        t=k.get_task(c,task)
        require(t.status=='running' and t.current_run_id==run and t.assignee==board,'Kein eigener aktiver Lauf')
        code=('hermes-dev' in (t.skills or []) or '/dev ' in (t.body or '') or '/dev ' in t.title)
        if t.workspace_kind=='scratch' and not t.project_id and not code:
            return None
        root=Path(e['HERMES_KANBAN_WORKSPACE']).resolve()
        require(t.workspace_kind=='worktree' and root==Path(t.workspace_path).resolve(),'Worktree nicht bestätigt')
        brief=(t.title+' '+(t.body or '')).lower()
        if (not handoff and '/dev check' in brief and any(t in brief for t in ('nur lesend','read-only','keine änderungen'))
                and not any(x.outcome=='review_requested' for x in k.list_runs(c,task)) and g.unchanged(root)):
            return None
        if handoff:
            require(k._retry_status_for_run(c,task,run)=='ready','Keine Selbstübergabe aus Review')
            return root
        require(k._retry_status_for_run(c,task,run)=='review','Nur frischer Review darf abschließen')
        prior=next(x for x in reversed(k.list_runs(c,task)) if x.outcome=='review_requested')
        writer=(prior.metadata or {}).get('worker_session_id')
        if not writer:
            writer=next(((x.payload or {}).get('session_id') for x in reversed(k.list_events(c,task))
                         if x.kind=='owner_admitted' and x.run_id==prior.id),None)
        reviewer=e.get('HERMES_SESSION_ID')
        admitted=next(((x.payload or {}).get('session_id') for x in reversed(k.list_events(c,task))
                        if x.kind=='owner_admitted' and x.run_id==run),None)
        reviewer=reviewer or admitted
        require(not admitted or admitted!=writer,'Keine unabhängige Sitzung')
        require(writer and reviewer and writer!=reviewer,'Getrennte Sitzungen nicht belegt')
        bound=(prior.metadata or {}).get('factory_state')
        require(isinstance(bound,dict),'Übergabe ohne Prüfstand, erneut übergeben')
        return (root,board,task,prior.id,run,reviewer,g.sha(g.encode([t.title,t.body,prior.summary,prior.metadata])),bound)

def review(args,**kw):
    global _proof
    try:
        require(_lock.acquire(False),'Prüfung läuft bereits')
    except ValueError as ex:
        return json.dumps({'blocked':str(ex)})
    try:
        ctx=context(args)
        require(ctx,'Keine Codekarte')
        data=g.package(*ctx[:4],args['base'],args['criteria'],args['tests'])
        require(json.loads(data)['state']==ctx[-1],'Stand weicht von Übergabe ab, zurückgeben')
        digest=g.sha(data)
        if _proof and _proof[:2]==(ctx,digest):
            return json.dumps(_proof[3],ensure_ascii=False)
        _proof=None
        if not args.get('approved_sha256'):
            return json.dumps(dict(packet=digest,submitted=False,state=json.loads(data)['state']))
        require(args['approved_sha256']==digest,'Paket geändert, keine Übermittlung')
        result=g.call(data)
        require(ctx==context(args) and data==g.package(*ctx[:4],args['base'],args['criteria'],args['tests']),
                'Stand während Review geändert')
        if result['review'].splitlines()[0]=='PASS':
            result['claude_receipt']=g.sha(g.encode([digest,ctx[4],result]))
            _proof=(ctx,digest,json.loads(data)['state'],dict(result))
        return json.dumps(result,ensure_ascii=False)
    except Exception as ex:
        _proof=None
        return json.dumps({'blocked':str(ex) if type(ex)==ValueError else 'Prüfung nicht bestätigt, Karte offen lassen'})
    finally:
        _lock.release()

def guard(tool_name,args,**kw):
    if tool_name not in ('kanban_create','kanban_complete','kanban_request_review','kanban_request_changes'):
        return
    try:
        if tool_name=='kanban_create':
            return creation(args)
        if tool_name=='kanban_request_changes':
            if context(args) is None:
                return
            require(str(args.get('reason') or '').strip(),'Befund fehlt')
            transition('fix',args.get('reason',''))
            return
        if tool_name=='kanban_request_review':
            require(not args.get('reviewer') or args['reviewer']==os.environ.get('HERMES_PROFILE'),'Projektwechsel verboten')
            root=context(args,True)
            if root is None:
                return
            meta=dict(args.get('metadata') or {})
            require(meta.get('base'),'metadata.base benötigt den vollständigen Basis-Commit')
            meta['factory_state'],diff=g.snapshot(root,meta['base'])
            meta['factory_route']=transition('review',diff)
            return {'action':'modify','args':{'metadata':meta}}
        ctx=context(args)
        if ctx is None:
            return
        proof=_proof
        require(not _lock.locked() and proof and proof[0]==ctx,'Kein unabhängiges Claude-PASS im aktuellen Review')
        state,result=proof[2:]
        receipt=result['claude_receipt']
        require((args.get('metadata') or {}).get('claude_receipt')==receipt,'metadata.claude_receipt fehlt oder falsch')
        require(args['metadata'].get('packet_sha256')==proof[1],'Falscher Paket-Hash')
        require(g.snapshot(ctx[0],state['base'])[0]==state,'Änderung seit PASS, erneut prüfen')
        from hermes_cli import kanban_db as k
        with closing(sqlite3.connect(Path(os.environ['HERMES_KANBAN_DB']).resolve().as_uri()+'?mode=ro',uri=True)) as c:
            c.row_factory=sqlite3.Row
            require(any(receipt in x.body and proof[1] in x.body and 'PASS' in x.body
                        for x in k.list_comments(c,ctx[2])),'PASS, Paket-Hash und Beleg auf Karte sichern')
    except Exception as ex:
        return {'action':'block','message':str(ex) if type(ex)==ValueError else 'Claude-Abnahme nicht verifizierbar'}

def register(ctx):
    ctx.register_hook('pre_tool_call',guard)
    ctx.register_hook('transform_tool_result',compact)
    ctx.register_tool(name='hermes_abnahme',toolset='hermes_abnahme',handler=review,check_fn=lambda: bool(os.environ.get('HERMES_KANBAN_TASK')),schema={
      'name':'hermes_abnahme','description':'Nur Code-Reviewer. Ohne approved_sha256 lokale Paket-ID. Erst nach Freigabe mit identischen Eingaben und Hash vollständigen Diff über Abo an Claude senden.',
      'parameters':{'type':'object','required':['base','criteria','tests'],'properties':{
        k:{'type':'string'} for k in ('base','criteria','tests','approved_sha256')}}})
