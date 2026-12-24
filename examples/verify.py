#!/usr/bin/env python3
"""Example for trusted Python worktrees. Install as verify next to a private cases.json."""
import json
from pathlib import Path
import re
import subprocess
import sys


def main():
    request = json.load(sys.stdin)
    root = Path(request['worktree']).resolve(strict=True)
    config = Path(__file__).resolve().with_name('cases.json')
    if (request['browser_required'] or not (root/'.git').is_file() or config.is_symlink()
            or config.is_relative_to(root) or config.stat().st_mode & 0o022):
        sys.exit('Require a trusted non-UI test mapping outside the worktree.')
    mapping = json.loads(config.read_bytes())
    suite = mapping['suite']
    cases = mapping['cases']
    refs = {}
    for key, outcome in request['criteria'].items():
        name = cases.get(outcome, '')
        if not re.fullmatch(r'tests(?:\.[A-Za-z_]\w*){2,}', name):
            sys.exit('No approved test for this outcome.')
        refs[key] = name
    names = sorted(set(refs.values()))
    if not names:
        sys.exit('No approved tests.')
    result = subprocess.run([sys.executable, '-B', '-m', 'unittest', *names],
                            cwd=root, capture_output=True, timeout=90, text=True)
    count = re.search(r'^Ran (\d+) tests? in ', result.stderr, re.MULTILINE)
    if result.returncode or not count or int(count[1]) < len(names) or not result.stderr.strip().endswith('OK'):
        sys.exit('Missing, skipped or failing tests.')
    print(json.dumps(dict(ok=True, tree=request['state']['tree'], passed=int(count[1]),
                          suite=suite, results=refs)))


if __name__ == '__main__':
    main()
