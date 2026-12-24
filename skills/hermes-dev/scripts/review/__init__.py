"""SDK workflow. Review receipts never leave the reviewing process as authority."""
import json
import threading
from . import board, routing
from . import evidence as g

GUARDED = {'kanban_create','kanban_request_review','kanban_request_changes','kanban_complete'}
_lock = threading.Lock()
_proof = None


def model_route(ctx):
    if not ctx.session.kanban_task_id or ctx.services.profile not in routing.BOARDS:
        return None
    card = board.read(ctx, {})
    if not card:
        return None
    prior = card.metadata.get('factory_route', {})
    route = routing.decision(card.brief, card.role, card.returns, card.finding, prior_high=prior.get('risk')=='high')
    return routing.available(card.home, route)


def handoff(card, args):
    g.require(card.role!='review', 'A reviewer cannot request self-review.')
    g.require(args.get('reviewer') in (None, '', card.home.name), 'Cross-profile review refused.')
    meta = dict(args.get('metadata') or {})
    state, diff = g.snapshot(card.root,meta.get('base',''))
    meta.update(factory_state=state, factory_route=routing.decision(card.brief,'review',card.returns,diff),
                worker_session_id=card.session)
    return {'metadata':meta}


def prepare(ctx, name, args, *, check_quota=False):
    if name=='kanban_create':
        if routing.SKILL not in (args.get('skills') or []):
            return None
        home = ctx.services.profile_home
        g.require(home.name==ctx.services.profile, 'Wrong project profile.')
        return routing.creation(args,home,check_quota=check_quota)
    card = board.read(ctx, args)
    return handoff(card,args) if card else None


def authorize(ctx, name, args):
    if name=='kanban_create':
        patch = prepare(ctx,name,args,check_quota=True)
        if patch:
            g.require(all(args.get(k)==v for k,v in patch.items()),'Unverified model selection.')
        return
    if ctx.services.profile not in routing.BOARDS and not ctx.session.kanban_task_id:
        return
    card = board.read(ctx,args,comments=name=='kanban_complete')
    if not card:
        return
    if name=='kanban_request_review':
        meta = handoff(card,args)['metadata']
        g.require(args.get('metadata')==meta,'Missing or stale handoff snapshot.')
        routing.available(card.home,meta['factory_route'])
        board.marker(ctx,card,'handoff',[name,meta,args.get('summary'),args.get('reviewer')])
        return
    if (name=='kanban_complete' and card.role=='build' and not card.prior
            and '/dev check' in card.brief.lower()
            and any(word in card.brief.lower() for word in ('read-only','nur lesend','keine änderungen'))
            and not board.marker(ctx,card,'handoff') and g.unchanged(card.root)):
        return
    g.require(card.role=='review','Only an independent reviewer may return or close a task.')
    if name=='kanban_request_changes':
        reason = str(args.get('reason') or '').strip()
        g.require(reason,'Provide a finding.')
        state,_ = g.snapshot(card.root,card.metadata['factory_state']['base'])
        routing.available(card.home,routing.decision(card.brief,'fix',card.returns+1,reason,
            prior_high=card.metadata['factory_route']['risk']=='high'))
        board.marker(ctx,card,'handoff',[name,reason,state])
        return
    proof = _proof
    g.require(not _lock.locked() and proof and proof[0]==card.identity(),'No current independent Claude PASS.')
    _,digest,state,result = proof
    receipt = result['claude_receipt']
    meta = args.get('metadata') or {}
    g.require(meta.get('claude_receipt')==receipt and meta.get('packet_sha256')==digest,
              'Missing receipt or package digest.')
    g.require(not board.marker(ctx,card,'handoff'),'Pending change request.')
    g.require(any(receipt in text and digest in text and 'PASS' in text for text in card.comments),
              'Record PASS, receipt and digest on this card.')
    g.require(g.snapshot(card.root,state['base'])[0]==state,'Files changed since review.')


def review(ctx,args):
    global _proof
    if not _lock.acquire(False):
        return json.dumps({'blocked':'Review in progress.'})
    try:
        card = board.read(ctx,args)
        g.require(card and card.role=='review','No active review.')
        g.require(not board.marker(ctx,card,'handoff'),'Pending handoff.')
        def package():
            return g.package(card.root,card.home.name,card.task,card.prior,args['base'],args['criteria'],args['tests'])
        data = package()
        state = json.loads(data)['state']
        g.require(state==card.metadata['factory_state'],'Worktree differs from the submitted state.')
        digest = g.sha(data)
        if _proof and _proof[:2]==(card.identity(),digest):
            return json.dumps(_proof[3])
        _proof = None
        if not args.get('approved_sha256'):
            return json.dumps(dict(packet=digest,submitted=False,state=state))
        g.require(args['approved_sha256']==digest,'The approved packet has changed.')
        g.require(routing.POLICY['review_enabled'] is True,'Review is disabled.')
        g.require(card.identity()==board.read(ctx,args).identity(),'Worker claim changed.')
        board.marker(ctx,card,'attempt',digest)
        result = g.call(data)
        g.require(card.identity()==board.read(ctx,args).identity() and package()==data,'Review state changed.')
        if result['review'].splitlines()[0]=='PASS':
            result['claude_receipt']=g.sha(g.encode([digest,card.key,result]))
            _proof=(card.identity(),digest,state,dict(result))
        return json.dumps(result)
    except Exception as exc:
        _proof=None
        return json.dumps({'blocked':str(exc) if type(exc) is ValueError else 'Review unavailable. Keep card open.'})
    finally:
        _lock.release()
