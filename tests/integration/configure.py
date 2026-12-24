"""Internal phase of bundle.py. Only run inside a disposable test home."""
import os
from pathlib import Path
if (not __debug__ or os.getenv("HERMES_SYNTHETIC_LAB") != "1"
        or Path.home() != Path.cwd() / "isolated"
        or Path(os.environ["HERMES_HOME"]) != Path.home() / ".hermes/profiles/demo"):
    raise RuntimeError("Use bundle.py")

from pathlib import Path
import os,json
home=Path(os.environ['HERMES_HOME'])
assert home.is_relative_to(Path.home()) and Path.home().parent==Path.cwd()
p=home/'plugins/hermes-dev/scripts/review/policy.json'
cfg=json.loads(p.read_bytes())
assert not cfg['review_enabled'] and not cfg['boards']
cli=Path.home()/'fake-claude'
cli.write_text("""#!/usr/bin/python3
import sys,json,pathlib
if sys.argv[1]=='auth':
 print(json.dumps(dict(loggedIn=True,authMethod='claude.ai',subscriptionType='pro',apiProvider='firstParty')))
else:
 assert '--tools' in sys.argv and sys.argv[sys.argv.index('--tools')+1]==''
 d=json.load(sys.stdin)
 model=sys.argv[sys.argv.index('--model')+1]
 path=pathlib.Path(__file__).parent/'calls'
 with path.open('a') as f:f.write(model+'\\n')
 text='PASS\\nAcceptance: Includes control.\\nCorrectness: Checked boundary.' if 'assert elapsed(1439,0)' in d['diff'] else 'CHANGES\\nMissing boundary test.'
 print(json.dumps(dict(result=text,modelUsage={'claude-'+model+'-5-6':{}})))
""")
cli.chmod(0o700)
from fixture import install_runner
cfg.update(verify_bin=install_runner(home),boards=[home.name],review_enabled=True,claude_bin=str(cli))
p=home/'hermes-dev'/'policy.json'
p.parent.mkdir(exist_ok=True)
p.write_text(json.dumps(cfg))
(home/'provider_models_cache.json').write_text(json.dumps({'openai-codex':{'models':[cfg['routine'],cfg['standard']]}}))
