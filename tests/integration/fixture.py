"""Install an operator-owned executable for the synthetic calculator only."""
def install_runner(home):
    runner = home/'verify-calculator'
    runner.write_text("""#!/usr/bin/env python3
import json,sys,subprocess
r=json.load(sys.stdin)
subprocess.run([sys.executable,'-B','test_calc.py'],cwd=r['worktree'],check=True,stdout=sys.stderr)
print(json.dumps(dict(ok=True,suite='clock',results={'A1':'clock.duration'},passed=1,tree=r['state']['tree'])))
""")
    runner.chmod(0o700)
    return str(runner)
