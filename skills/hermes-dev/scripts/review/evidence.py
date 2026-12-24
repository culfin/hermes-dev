"""One trusted reviewer invocation per approved package. No data loaded from review comments."""
import sys, hashlib, json, os, re, subprocess, tempfile
from pathlib import Path

def sha(data):
    return hashlib.sha256(data).hexdigest()

def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',',':')).encode()

def require(condition,reason):
    if not condition:
        raise ValueError(reason)

def snapshot(root,base):
    require(re.fullmatch('[a-f0-9]{40}',base),'Basis-Commit fehlt')
    with tempfile.TemporaryDirectory() as tmp:
        env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
        env.update(GIT_INDEX_FILE=tmp+'/index',GIT_TERMINAL_PROMPT='0',LC_ALL='C')
        def git(*args):
            return subprocess.check_output(['/usr/bin/git','-c','core.hooksPath=/dev/null',*args],
                cwd=root,env=env,stderr=subprocess.DEVNULL,timeout=12)
        require(Path(git('rev-parse','--show-toplevel').decode().strip()).resolve()==root.resolve()
                and (root/'.git').is_file(),'Kein zugewiesener Git-Worktree')
        head=git('rev-parse','HEAD').decode().strip()
        git('merge-base','--is-ancestor',base,head)
        branch=git('symbolic-ref','--short','HEAD').decode().strip()
        index=subprocess.check_output(['/usr/bin/git','--no-optional-locks','diff','--cached','--no-ext-diff',
            '--no-textconv','--no-color','--no-renames','--binary',head,'--'],cwd=root,
            env={k:v for k,v in env.items() if k!='GIT_INDEX_FILE'},stderr=subprocess.DEVNULL,timeout=12)
        git('read-tree',head)
        git('add','-A')
        require(not re.search(rb'(?:^|\x00)160000 ',git('ls-files','-s','-z')),'Submodule separat prüfen')
        tree=git('write-tree').decode().strip()
        diff=git('diff','--no-ext-diff','--no-textconv','--no-color','--no-renames',base,tree,'--')
        require(diff.strip() and len(diff)<=47000 and b'Binary files ' not in diff,'Leerer, binärer oder zu großer Diff')
        return dict(base=base,head=head,branch=branch,tree=tree,index=sha(index),diff=sha(diff)),diff.decode()

def package(root,board,card,handoff,base,criteria,tests):
    state,diff=snapshot(root,base)
    require(criteria.strip() and tests.strip(),'Kriterien und lokale Testbelege fehlen')
    data=encode(dict(board=board,card=card,handoff=handoff,state=state,criteria=criteria,tests=tests,diff=diff))
    require(len(data)<=48000,'Paket zu groß')
    return data

def call(data):
    from .routing import second
    expected=second(data)
    require(expected in ('sonnet','opus'),'Kein zugelassenes Modell')
    proc=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve().with_name('review_adapter.py')),'--review'],input=data,
        capture_output=True,timeout=240,cwd=Path.home())
    require(proc.returncode in (0,1),'Kein Urteil, Abo oder Paket prüfen. Kein Ersatz.')
    result=json.loads(proc.stdout)
    text=result['review'].strip()
    models=result['models']
    require(result['packet']==sha(data) and isinstance(models,list) and models and
            all(re.fullmatch('claude-'+expected+r'-[0-9][-.0-9a-z]*',m) for m in models),'Modell oder Paket unbestätigt')
    require(len(text.splitlines())>1 and text.splitlines()[0]==('PASS' if proc.returncode==0 else 'CHANGES'),
            'Kein eindeutiges Urteil mit Belegen')
    return result

def unchanged(root):
    """Read-only check cards must still be at the original worktree revision."""
    def git(*args):
        return subprocess.check_output(['/usr/bin/git','--no-optional-locks','-c','core.hooksPath=/dev/null',*args],
            cwd=root,env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')},
            stderr=subprocess.DEVNULL,timeout=12)
    heads=git('reflog','show','--format=%H','HEAD').splitlines()
    return ((root/'.git').is_file() and heads and set(heads)=={git('rev-parse','HEAD').strip()} and
            not git('status','--porcelain','--untracked-files=all','--ignore-submodules=none'))
