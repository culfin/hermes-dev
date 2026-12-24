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
from review import evidence as gate
from review import routing


class FactoryTests(unittest.TestCase):
    def test_invalid_policy_disables_workflow(self):
        from review import settings
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve() / "demo"
            home.mkdir()
            config = home / "policy.json"
            valid = dict(json.loads(settings.TEMPLATE.read_text()), boards=["demo"],
                         review_enabled=True, claude_bin=str(home / "review"))
            with unittest.mock.patch.multiple(settings, HOME=home, CONFIG=config):
                config.write_text(json.dumps(valid))
                self.assertEqual(settings.load(), valid)
                for key, value in [("quota_stop", 101), ("quota_stop", True),
                                   ("quota_stop", 0), ("quota_probe", False),
                                   ("quota_probe", "relative"), ("claude_bin", ""),
                                   ("claude_bin", "relative"), ("second", "unknown")]:
                    with self.subTest(key=key, value=value):
                        config.write_text(json.dumps({**valid, key: value}))
                        self.assertEqual(settings.load()["boards"], [])
                        self.assertFalse(settings.load()["review_enabled"])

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
        import review
        from types import SimpleNamespace
        ctx = SimpleNamespace(services=SimpleNamespace(profile='demo'),
                              session=SimpleNamespace(kanban_task_id='synthetic'))
        with unittest.mock.patch.object(review.board, 'read', side_effect=ValueError("No current claim")):
            with self.assertRaises(ValueError):
                review.authorize(ctx, "kanban_complete", {})

    def test_disabled_defaults(self):
        self.assertFalse(routing.BOARDS)
        self.assertIs(routing.POLICY['review_enabled'], False)
        self.assertFalse(routing.POLICY['claude_bin'])

    def test_review_effort(self):
        self.assertEqual(routing.decision('typo','review')['effort'], 'medium')
        self.assertEqual(routing.decision('SQL','review')['effort'], 'high')

    def test_security_paths(self):
        import runpy
        triggers=runpy.run_path(str(SCRIPTS/'gate-tier.py'))['slim_triggers']
        for path,expected in [('.env',True), ('config/.ENV.dev',True), ('config/.env.local',True),
                              ('oauth.py',True), ('src/password.js',True), ('src/menu.py',False),
                              ('src/my.environment',False)]:
            self.assertEqual(any(t.startswith('+ security:') for t in triggers([(path,1)],'feat')), expected)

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
        self.check_adapter("review")

    def test_catalog_adapter(self):
        self.check_adapter("hermes-dev")

    def check_adapter(self, dirname):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = root/dirname
            shutil.copytree(SCRIPTS/"review",module)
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
 print(json.dumps(dict(result='PASS\\nAcceptance: Spelling checked.\\nCorrectness: No regression.',modelUsage={'claude-sonnet-5-6':{}})))
""")
            fake.chmod(0o700)
            self.assertEqual(call(data).returncode,2)
            policy["review_enabled"] = True
            response = call(data)
            self.assertEqual(response.returncode,0,response.stderr)
            self.assertEqual(json.loads(response.stdout)["packet"],gate.sha(data))
            approved=fake.read_text()
            for field in ("Acceptance:", "Correctness:"):
                fake.write_text(approved.replace(field,"Other:"))
                self.assertEqual(call(data).returncode,2)
            fake.write_text(approved)
            self.assertEqual(call(data.replace(b"demo",b"unknown")).returncode,2)
            self.assertEqual(call(data.replace(b"Test",b"private key")).returncode,2)


if __name__ == "__main__":
    unittest.main()
