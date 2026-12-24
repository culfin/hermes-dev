"""Operator-only packet approvals and offline issue selection. No network or board writes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time


def check(ok):
    if not ok:
        raise ValueError('Missing or invalid scoped operator approval or input.')


def receipt(home, task, run, packet, *, issue=False):
    check(re.fullmatch(r'[A-Za-z0-9_-]+',task) and type(run) is int and run > 0
          and re.fullmatch('[0-9a-f]{64}',packet) and home.resolve() == home)
    record = dict(action='approve-review',profile=home.name,task=task,run=run,packet=packet)
    folder = home/'hermes-dev'/'approvals'
    if issue:
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    check(folder.resolve() == folder and folder.is_dir())
    path = folder / (hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()+'.json')
    if issue:
        with os.fdopen(os.open(path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600),'w') as f:
            json.dump(dict(record,issued=int(time.time())),f)
    else:
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)) as f:
            st=os.fstat(f.fileno())
            check(stat.S_ISREG(st.st_mode) and not st.st_mode & 0o077 and st.st_uid==os.getuid())
            data=json.loads(f.read(2049))
        issued=data.pop('issued')
        check(data==record and type(issued) is int and 0 <= time.time()-issued < 900)


def select_issue(profile, repo, issues, existing):
    check(re.fullmatch(r'[a-z0-9_-]+',profile) and
          re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo)
          and type(issues) is list and type(existing) is list and all(type(k) is str for k in existing))
    for item in issues:
        n=item.get('number')
        if type(n) is not int or n<1 or 'pull_request' in item or item.get('state')!='open':
            continue
        if item.get('html_url')!=f'https://github.com/{repo}/issues/{n}' or not any(
                l.get('name')=='factory' for l in item.get('labels',[])):
            continue
        key=f'issue:{profile}:{repo.lower()}:{n}'
        if key not in existing:
            return dict(dispatch=False,initial_status='blocked',idempotency_key=key,number=n)
    return dict(dispatch=False)


def delivery_plan(accepted, live):
    """Compare trusted observations. The result never authorizes or performs a write."""
    check(accepted.get('status')=='done' and live.get('state')=='open'
          and live.get('draft') is False and live.get('required_checks')=='passed')
    url=accepted.get('published_pr','')
    check(re.fullmatch(r'https://github\.com/[\w.-]+/[\w.-]+/pull/[1-9][0-9]*',url)
          and live.get('url')==url)
    for field in ('head','base'):
        check(re.fullmatch('[a-f0-9]{40}',accepted.get(field,'')) and live.get(field)==accepted[field])
    for field in ('packet_sha256','claude_receipt'):
        check(re.fullmatch('[a-f0-9]{64}',accepted.get(field,'')))
    check(isinstance(accepted.get('rollback'),str) and accepted['rollback'].strip())
    return dict(published_pr=url,head=live['head'],base=live['base'],dispatch=False,
                next_action='request-merge-approval',deployment='separate-approval-required')


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    commands=parser.add_subparsers(dest='command',required=True)
    approve=commands.add_parser('approve-review')
    approve.add_argument('task')
    approve.add_argument('run',type=int)
    approve.add_argument('packet')
    commands.add_parser('prepare-delivery')
    intake=commands.add_parser('select-issue')
    intake.add_argument('repo')
    args=parser.parse_args()
    home=Path(os.environ['HERMES_HOME'])
    check(home.is_absolute() and home.parent.name=='profiles')
    if args.command=='prepare-delivery':
        data=json.loads(sys.stdin.buffer.read(1000001))
        print(json.dumps(delivery_plan(data['accepted'],data['live'])))
    elif args.command=='select-issue':
        data=json.loads(sys.stdin.buffer.read(1000001))
        print(json.dumps(select_issue(home.name,args.repo,data['issues'],data['existing'])))
    else:
        check(sys.stdin.isatty() and not os.getenv('HERMES_KANBAN_TASK'))
        print('Send this exact packet to Claude using subscription quota?',home.name,args.task,args.run,args.packet)
        check(input('Type APPROVE after inspecting the packet: ')=='APPROVE')
        receipt(home,args.task,args.run,args.packet,issue=True)
