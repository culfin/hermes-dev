"""Offline smoke tests. Uses a fake executable inside a private temporary directory."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/hermes-dev/scripts"
sys.path.insert(0, str(SCRIPTS))
from abnahme import abnahme as gate
from abnahme import routing


class FactoryTests(unittest.TestCase):
    def test_routes(self):
        for prompt, role, retries, expected in [
            ("Tippfehler", "build", 0, "routine"),
            ("Tippfehler SQL Migration", "build", 0, "standard"),
            ("Tippfehler", "review", 0, "review"),
            ("Fix", "fix", 1, "routine"),
            ("Fix", "fix", 2, "standard"),
        ]:
            route = routing.decision(prompt, role, retries)
            self.assertEqual(route["model"], routing.POLICY[expected])
        self.assertEqual(routing.decision("Fix", "fix", 1, prior_high=True)["effort"], "high")

    def test_second(self):
        packet = {"criteria": "spelling", "diff": "+Test"}
        self.assertEqual(routing.second(gate.encode(packet)), "sonnet")
        packet["diff"] = "+migration.sql"
        self.assertEqual(routing.second(gate.encode(packet)), "opus")

    def test_missing_proof(self):
        import abnahme
        with unittest.mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(abnahme.guard("kanban_complete", {})["action"], "block")

    def test_new_file_invalidates_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            tree = Path(tmp) / "tree"
            repo.mkdir()
            env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_CONFIG_NOSYSTEM="1")
            def git(*args):
                return subprocess.check_output(
                    ["git","-c","core.hooksPath=/dev/null","-c","user.name=Example",
                     "-c","user.email=user@example.invalid",*args], cwd=repo,env=env)
            git("init","-q")
            git("commit","-qm","fixture","--allow-empty")
            base = git("rev-parse","HEAD").decode().strip()
            git("worktree","add","-q","-b","test",str(tree))
            (tree/"alpha").write_text("first")
            first = gate.snapshot(tree,base)[0]
            (tree/"beta").write_text("second")
            final = gate.snapshot(tree,base)[0]
            self.assertEqual(first["head"],final["head"])
            self.assertNotEqual(first["tree"],final["tree"])

    def test_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = root/"abnahme"
            shutil.copytree(SCRIPTS/"abnahme",module)
            policy = dict(routing.POLICY, boards=["demo"], review_enabled=False,
                          claude_bin=str(root/"fake"), quota_probe="")
            data = gate.encode({"board":"demo","criteria":"Doku","diff":"+Test"})
            def call(payload):
                (module/"policy.json").write_text(json.dumps(policy))
                return subprocess.run([sys.executable,"-I","-B",str(module/"review_adapter.py"),
                                       "--review"],input=payload,capture_output=True,
                                      env=dict(HOME=tmp,PATH=os.environ["PATH"]))
            fake = root/"fake"
            fake.write_text("""#!/usr/bin/env python3
import json,sys
if sys.argv[1]=='auth':
 print(json.dumps(dict(loggedIn=True,authMethod='claude.ai',subscriptionType='pro',apiProvider='firstParty')))
else:
 assert '--tools' in sys.argv and sys.argv[sys.argv.index('--tools')+1]==''
 assert json.load(sys.stdin)['board']=='demo'
 print(json.dumps(dict(result='PASS\\nSpelling checked.',modelUsage={'claude-sonnet-5-6':{}})))
""")
            fake.chmod(0o700)
            self.assertEqual(call(data).returncode,2)
            policy["review_enabled"] = True
            response = call(data)
            self.assertEqual(response.returncode,0,response.stderr)
            self.assertEqual(json.loads(response.stdout)["packet"],gate.sha(data))
            self.assertEqual(call(data.replace(b"demo",b"unknown")).returncode,2)
            self.assertEqual(call(data.replace(b"Test",b"private key")).returncode,2)


if __name__ == "__main__":
    unittest.main()
