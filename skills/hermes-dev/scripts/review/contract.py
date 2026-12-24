"""Small, deterministic contracts shared by intake, handoff and review."""
import json
import re
import sqlite3
from contextlib import closing

from . import evidence as g


def unique(items):
    g.require(len(dict(items)) == len(items), 'Duplicate criterion or result ID.')
    return dict(items)


def criteria(brief):
    lines = [line.strip()[11:] for line in brief.splitlines()
             if line.strip().startswith('acceptance=')]
    g.require(len(lines) == 1 and len(lines[0].encode()) <= 4096,
              'Supply one acceptance={"A1":"observable outcome"} line.')
    try:
        data = json.loads(lines[0], object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise ValueError('Invalid or duplicate acceptance entries.') from exc
    g.require(type(data) is dict and 1 <= len(data) <= 24 and all(
        re.fullmatch(r'A[1-9][0-9]{0,2}', key) and type(value) is str
        and value.isprintable() and 0 < len(value.strip()) <= 400
        and value.strip().casefold() not in ('tbd', 'unknown', '?')
        for key, value in data.items()), 'Invalid acceptance IDs or outcomes.')
    return data


def scope(card):
    return g.sha(g.encode([card.home.name, card.task, card.brief]))


def current(card):
    g.require(card.metadata.get('scope_sha256') == scope(card),
              'The brief changed. Request a fresh handoff.')
    return criteria(card.brief)


def results(response, expected):
    actual = response.get('results')
    suite = response.get('suite')
    g.require(isinstance(suite, str) and re.fullmatch(r'[A-Za-z0-9_.:/-]{1,120}', suite)
              and type(actual) is dict and actual.keys() == expected.keys()
              and all(isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9_.:/-]{1,160}', v)
                      and v.lower() not in ('pass','ok','true','skipped','unknown','failed')
                      for v in actual.values()), 'Require a suite and passing test reference per ID.')
    return dict(suite=suite, results=actual)


def key(value):
    g.require(type(value) is str and value.isprintable() and 0 < len(value.strip()) <= 240
              and value.strip() == value, 'Use a stable idempotency_key even for blocked cards.')


def release(home, args, skills):
    path = home.parent.parent/'kanban/boards'/home.name/'kanban.db'
    g.require(path.resolve(strict=True) == path, 'Invalid board path.')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=2)) as db:
        row = db.execute('SELECT title,body,skills,idempotency_key FROM tasks WHERE id=?',
                         (args.get('task_id'),)).fetchone()
    if row and skills.intersection(json.loads(row[2] or '[]')):
        key(row[3])
        criteria(row[0]+'\n'+(row[1] or ''))
