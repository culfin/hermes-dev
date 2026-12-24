#!/usr/bin/env python3
"""Example only for trusted Python repositories. Install outside the checkout."""
import json
from pathlib import Path
import re
import subprocess
import sys

request = json.load(sys.stdin)
root = Path(request['worktree']).resolve(strict=True)
if request['browser_required'] or not (root/'.git').is_file():
    sys.exit('This example only verifies non-UI worktrees.')
result = subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests'],
                        cwd=root, capture_output=True, timeout=90, text=True)
count = re.search(r'^Ran (\d+) tests? in ', result.stderr, re.MULTILINE)
if result.returncode or not count or not result.stderr.strip().endswith('OK'):
    sys.exit('Run the failing tests locally and reconcile the failure.')
print(json.dumps(dict(ok=True, tree=request['state']['tree'], passed=int(count[1]),
                      suite='unittest-discover')))
