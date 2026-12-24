"""Profile-controlled checks. No shell command, credentials or command path from the card."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from . import evidence as g, routing, contract

_PR = re.compile(r'https://github[.]com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/pull/([1-9][0-9]*)')
_UI = re.compile(r'(?im)^diff --git .*\.(?:html?|css|scss|less|jsx?|tsx?|vue|svelte|swift|xib|storyboard|dart|qml|astro|svg)$')
_ENV = ('PATH', 'LANG', 'TMPDIR', 'HOME')


def executable(key, root):
    name = routing.POLICY.get(key)
    g.require(name and Path(name).is_absolute(), 'Configure '+key+' in the profile first.')
    path = Path(name).resolve(strict=True)
    g.require(path.is_file() and os.access(path, os.X_OK) and not path.is_relative_to(root),
              'Only a trusted external executable is allowed.')
    return str(path)


def git(root, *args):
    return subprocess.check_output(['/usr/bin/git','--no-optional-locks','-c','core.hooksPath=/dev/null',*args],
        cwd=root, env={k:os.environ[k] for k in _ENV if k in os.environ},
        timeout=10, stderr=subprocess.DEVNULL).decode().strip()


def preflight(card):
    root, head, branch = git(card.root,'rev-parse','--show-toplevel','HEAD','--abbrev-ref','HEAD').splitlines()
    g.require(Path(root).resolve()==card.root and branch!='HEAD' and len(head)==40,
              'Repair the assigned Git worktree before dispatch.')
    read_only=('/dev check' in card.brief.lower() and any(
        flag in card.brief.lower() for flag in ('read-only','nur lesend','keine änderungen')))
    if card.role=='review' or not read_only:
        executable('verify_bin',card.root)
    if card.contract!='local-only':
        executable('gh_bin',card.root)
        for key in ('user.name','user.email'):
            g.require(git(card.root,'config','--get',key), 'Configure the worker Git identity.')


def invoke(argv, payload, timeout):
    with tempfile.TemporaryDirectory() as cwd:
        result = subprocess.run(argv, cwd=cwd, input=g.encode(payload) if payload else b'',
            capture_output=True, timeout=timeout, env={k:os.environ[k] for k in _ENV if k in os.environ})
    g.require(result.returncode==0 and len(result.stdout)<=65536, 'Check failed or output too large.')
    value=json.loads(result.stdout,object_pairs_hook=contract.unique)
    g.require(type(value) is dict, 'Expected one JSON object.')
    return value


def remote(card, state, url):
    if card.contract=='local-only':
        g.require(not url, 'A local card cannot certify a PR.')
        return
    match=_PR.fullmatch(url or '')
    g.require(match and card.contract in (url, match[1]) and all(x not in ('.','..') for x in match[1].split('/')),
              'Use the PR from the completion contract.')
    g.require(state['index']==g.sha(b'') and git(card.root,'rev-parse','HEAD^{tree}')==state['tree']
              and not git(card.root,'status','--porcelain','--untracked-files=all'),
              'Commit the reviewed candidate in a clean worktree before PR verification.')
    path='repos/'+match[1]+'/pulls/'+match[2]
    pr=invoke([executable('gh_bin',card.root),'api','--hostname','github.com',path,
               '--jq','{url:.html_url,head:.head.sha,base:.base.sha,state:.state,draft:.draft}'],None,20)
    g.require(pr.get('url')==url and pr.get('head')==state['head'] and pr.get('base')==state['base']
              and pr.get('state')=='open' and pr.get('draft') is False, 'PR or base changed. Reconcile this card before retrying.')


def execute(card, state, diff, url):
    ui=bool(routing.POLICY['ui_required'] or _UI.search(diff)
            or re.search(r'(?i)\b(ui|frontend|browser|oberfläche|layout)\b',card.brief))
    expected=contract.current(card)
    request=dict(criteria=expected,worktree=str(card.root), state=state, published_pr=url, browser_required=ui)
    runner=executable('verify_bin',card.root)
    runner_hash=g.sha(Path(runner).read_bytes())
    response=invoke([runner],request,120)
    g.require(response.get('ok') is True and response.get('tree')==state['tree']
              and type(response.get('passed')) is int and response['passed']>0,
              'Require positive test count for the current tree.')
    g.require(g.sha(Path(runner).read_bytes())==runner_hash, 'Verifier changed during execution.')
    refs=contract.results(response,expected)
    proof=dict(**refs,tree=state['tree'],passed=response['passed'],published_pr=url,
               runner=runner_hash,report=g.sha(g.encode(response)))
    if ui:
        if url:
            g.require(response.get('local_ok') is True and response.get('local_tree')==state['tree'],
                      'Require a local browser check on the same revision before preview.')
            proof['local_ok']=True
        expected='preview' if url else 'local'
        g.require(response.get('browser')==expected and response.get('browser_ok') is True
                  and response.get('browser_tree')==state['tree']
                  and (not url or response.get('preview_head')==state['head']),
                  'Run browser checks on the matching local build or PR preview.')
        proof['browser']=expected
    return proof
