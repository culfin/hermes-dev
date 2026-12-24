"""Install a committed bundle in a disposable profile using the current Hermes interpreter."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    repo = Path(__file__).resolve().parents[2]
    ref = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        user = root / "isolated"
        profile = user / ".hermes/profiles/demo"
        profile.mkdir(parents=True)
        (user / ".hermes/kanban/boards/demo").mkdir(parents=True)
        env = dict(HOME=str(user), HERMES_HOME=str(profile), HERMES_PROFILE="demo",
                   HERMES_KANBAN_HOME=str(user / ".hermes"), HERMES_SYNTHETIC_LAB="1",
                   TMPDIR=str(root), LANG="en_US.UTF-8", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_CONFIG_NOSYSTEM="1", PYTHONPATH=os.getenv("PYTHONPATH", ""),
                   PATH=f"{Path(sys.executable).parent}:/usr/bin:/bin:/usr/sbin:/sbin")

        def run(*args):
            subprocess.run([sys.executable, "-B", *args], env=env, cwd=root, check=True)

        cli = ("-m", "hermes_cli.main", "plugins")
        run(*cli, "install", f"file://{repo}#skills/hermes-dev", "--ref", ref, "--enable")
        assert (profile / "plugins/hermes-dev/SKILL.md").is_file()
        assert not (profile / "skills/hermes-dev").exists()
        for phase in ("verify", "configure", "flow"):
            run(Path(__file__).with_name(phase + ".py"))
        run(*cli, "disable", "hermes-dev")
        run("-c", "from model_tools import get_tool_definitions as tools\n"
            "assert not any(t['function']['name']=='hermes_review' for t in "
            "tools(enabled_toolsets=['hermes_review'],quiet_mode=True))")


if __name__ == "__main__":
    main()
