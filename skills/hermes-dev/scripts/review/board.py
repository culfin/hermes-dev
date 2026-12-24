"""Small read-only projection of the Hermes 1.1 Kanban schema.

The SDK supplies the worker and session identity, but not the lease deadline
or the previous run. Never infer those values from tool arguments.
"""
from contextlib import closing
from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import time

from . import evidence as g
from . import routing


class CompletedRun(ValueError):
    """Only the final session of a committed completion may end its model loop."""


@dataclass(frozen=True)
class Card:
    home: Path
    task: str
    run: int
    session: str
    root: Path
    brief: str
    finding: str
    role: str
    returns: int
    prior: int
    writer: str
    metadata: dict
    key: str
    comments: tuple
    contract: str

    def identity(self):
        return (self.home, self.task, self.run, self.session, self.key)


def _event(conn, task, run, kind):
    row = conn.execute(
        'SELECT payload FROM task_events WHERE task_id=? AND run_id=? AND kind=? ORDER BY id DESC LIMIT 1',
        (task, run, kind)).fetchone()
    return json.loads(row[0]) if row else {}


def read(ctx, args, *, comments=False):
    """Load one coherent snapshot from the profile's own board or fail closed."""
    session = ctx.session
    task = session.kanban_task_id
    name = ctx.services.profile
    home = Path(ctx.services.profile_home).resolve()
    g.require(task and not session.in_delegated_child(include_subprocesses=True),
              'Only the assigned worker can perform this operation.')
    g.require(home == routing.HOME and home.parent.name == 'profiles' and home.name == name,
              'A dedicated enabled project profile is required.')
    g.require(args.get('task_id', task) == task and args.get('board', name) == name,
              'Task or board mismatch.')
    db = home.parent.parent / 'kanban' / 'boards' / name / 'kanban.db'
    g.require(db.resolve(strict=True) == db, 'Board must be a regular local path.')
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True, timeout=2)) as c:
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN')
        t = c.execute('SELECT id,title,body,skills,status,current_run_id,assignee,claim_lock,claim_expires,'
                      'completion_contract,workspace_kind,workspace_path,project_id,model_override,provider_override,reasoning_effort FROM tasks WHERE id=?', (task,)).fetchone()
        g.require(t is not None, 'Unknown task.')
        if routing.SKILL not in json.loads(t['skills'] or '[]'):
            return None
        g.require(name in routing.BOARDS,'Workflow disabled. Check the profile policy.')
        run = t['current_run_id']
        # Hermes may request a final response after kanban_complete released the claim.
        # Check the durable finish and its owner in this same read transaction.
        if (t['status']=='done' and run is None and not t['claim_lock']
                and t['assignee']==name and session.session_id):
            last = c.execute('SELECT id,profile,status,outcome,ended_at FROM task_runs '
                             'WHERE task_id=? ORDER BY id DESC LIMIT 1', (task,)).fetchone()
            if (last and last['profile']==name and last['status']=='done'
                    and last['outcome']=='completed' and last['ended_at']
                    and _event(c,task,last['id'],'owner_admitted').get('session_id')==session.session_id
                    and c.execute("SELECT 1 FROM task_events WHERE task_id=? AND run_id=? "
                                  "AND kind='completed'", (task,last['id'])).fetchone()):
                raise CompletedRun('The assigned run has already completed.')
        active = c.execute('SELECT profile,status,claim_lock,claim_expires FROM task_runs '
                           'WHERE task_id=? AND id=?', (task, run)).fetchone()
        claim = _event(c, task, run, 'claimed')
        owner = _event(c, task, run, 'owner_admitted').get('session_id')
        g.require(t['status']=='running' and active and active['status']=='running'
                  and active['profile']==t['assignee']==name and t['claim_lock']
                  and active['claim_lock']==claim.get('lock')==t['claim_lock']
                  and min(active['claim_expires'] or 0, t['claim_expires'] or 0)>time.time(),
                  'The active claim has changed or expired.')
        g.require(owner and owner==session.session_id, 'Missing or stale worker session binding.')
        g.require(t['workspace_kind']=='worktree', 'A dedicated worktree is required.')
        g.require(Path(t['workspace_path']).is_absolute(),'Expected absolute workspace path.')
        root = Path(t['workspace_path']).resolve(strict=True)
        g.require((root/'.git').is_file(), 'Invalid worktree.')
        rows = c.execute("SELECT id,outcome,metadata,summary FROM task_runs WHERE task_id=? "
                         "AND outcome IN ('review_requested','changes_requested') ORDER BY id", (task,)).fetchall()
        returns = sum(r['outcome']=='changes_requested' for r in rows)
        prior = next((r for r in reversed(rows) if r['outcome']=='review_requested'), None)
        meta = json.loads(prior['metadata'] or '{}') if prior else {}
        writer = (_event(c, task, prior['id'], 'owner_admitted').get('session_id')
                  or meta.get('worker_session_id')) if prior else ''
        role = 'review' if claim.get('source_status')=='review' else 'fix' if returns else 'build'
        if role=='review':
            g.require(prior and rows[-1]['id']==prior['id'] and writer and writer!=owner
                      and meta.get('worker_session_id', writer)==writer and isinstance(meta.get('factory_state'), dict),
                      'No independent review handoff.')
        elif rows:
            g.require(rows[-1]['outcome']=='changes_requested','Unconfirmed role transition.')
        messages = tuple(r[0] for r in c.execute(
            "SELECT body FROM task_comments WHERE task_id=? AND body LIKE '%PASS%'", (task,))) if comments else ()
        # Native CI can bind OWNER/REPO to its first URL even when checks fail.
        # Keep the repository stable in the identity. Verification pins the exact URL separately.
        contract=t['completion_contract'] or 'local-only'
        repo=contract.removeprefix('https://github.com/').split('/pull/')[0]
        identity=dict(t,claim_expires=None,completion_contract=repo)
        key = g.sha(g.encode([identity, role, owner, [dict(r) for r in rows]]))
        finding = (rows[-1]['summary'] or '') if role=='fix' else ''
        return Card(home,task,run,owner,root,t['title']+'\n'+(t['body'] or ''),finding,role,returns,
                    prior['id'] if prior else 0,writer,meta,key,messages,contract)


def marker(ctx, card, kind, value=None):
    """Exclusive insert in SDK-owned storage. Never write into a Hermes table."""
    folder = Path(ctx.services.data_dir) / 'receipts'
    key = g.sha(g.encode([card.home.name,card.task,card.run,kind]))
    path = folder / key
    if value is None:
        return path.exists()
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    token = g.sha(g.encode([card.key,value]))
    try:
        with path.open('x') as out:
            out.write(token)
    except FileExistsError:
        g.require(kind=='handoff' and path.read_text()==token,
                  'Prior review attempt or different handoff. Reconcile this card first.')


def status(ctx, task):
    """Read one assigned workflow task. Never claim, dispatch, or write a card."""
    try:
        name=ctx.services.profile
        home=Path(ctx.services.profile_home).resolve()
        g.require(name in routing.BOARDS and home==routing.HOME and home.name==name
                  and home.parent.name=='profiles' and not ctx.session.kanban_task_id
                  and not ctx.session.in_delegated_child(include_subprocesses=True),
                  'Use the project chat. Workers need kanban_show.')
        db=home.parent.parent/'kanban'/'boards'/name/'kanban.db'
        g.require(db.resolve(strict=True)==db,'Wrong board.')
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=2)) as c:
            c.row_factory=sqlite3.Row
            c.execute('PRAGMA query_only=ON')
            c.execute('BEGIN')
            row=c.execute('SELECT id,title,status,assignee,current_run_id,result,last_failure_error,skills '
                          'FROM tasks WHERE id=? AND assignee=? AND tenant IS NULL',(task,name)).fetchone()
            g.require(row and routing.SKILL in json.loads(row['skills'] or '[]'),'Check task and board.')
            data=dict(row)
            del data['skills']
            def rows(sql):
                return [dict(r) for r in c.execute(sql,(task,))]
            runs=rows('SELECT id,status,outcome,summary,error FROM task_runs WHERE task_id=? ORDER BY id DESC LIMIT 1')
            comments=rows('SELECT author,body FROM task_comments WHERE task_id=? ORDER BY id DESC LIMIT 1')
            blocks=rows("SELECT payload FROM task_events WHERE task_id=? AND kind='blocked' ORDER BY id DESC LIMIT 1")
            parents=rows('SELECT parent_id,status FROM task_links LEFT JOIN tasks ON tasks.id=parent_id WHERE child_id=?')
            reason=json.loads(blocks[0]['payload'] or '{}').get('reason') if blocks and row['status']=='blocked' else None
            data.update(board=name, last_run=runs[0] if runs else None, blocked_reason=reason,
                        parents=parents, last_comment=comments[0] if comments else None,
                        details_required_for_action=True)
            if row['status'] in ('blocked','triage') or parents:
                data['check_full_history']=True
            def limit(value):
                if isinstance(value,dict):
                    return {k:limit(v) for k,v in value.items()}
                if isinstance(value,str) and len(value)>320:
                    return value[:320]+'… [kanban_show]'
                return value
            return json.dumps(limit(data),ensure_ascii=False,separators=(',',':'))
    except Exception:
        return json.dumps({'blocked':'Status unavailable. Check assignment and use kanban_show with proper access.'})
