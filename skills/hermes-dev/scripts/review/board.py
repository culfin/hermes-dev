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
                      'workspace_kind,workspace_path,project_id,model_override,provider_override,reasoning_effort FROM tasks WHERE id=?', (task,)).fetchone()
        g.require(t is not None, 'Unknown task.')
        if routing.SKILL not in json.loads(t['skills'] or '[]'):
            return None
        g.require(name in routing.BOARDS,'Workflow disabled. Check the profile policy.')
        run = t['current_run_id']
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
        key = g.sha(g.encode([dict(t) | {'claim_expires': None}, role, owner, [dict(r) for r in rows]]))
        finding = (rows[-1]['summary'] or '') if role=='fix' else ''
        return Card(home,task,run,owner,root,t['title']+'\n'+(t['body'] or ''),finding,role,returns,
                    prior['id'] if prior else 0,writer,meta,key,messages)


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
