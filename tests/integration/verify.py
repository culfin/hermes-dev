"""Internal phase of bundle.py. Only run inside a disposable test home."""
import os
from pathlib import Path
if (not __debug__ or os.getenv("HERMES_SYNTHETIC_LAB") != "1"
        or Path.home() != Path.cwd() / "isolated"
        or Path(os.environ["HERMES_HOME"]) != Path.home() / ".hermes/profiles/demo"):
    raise RuntimeError("Use bundle.py")

import os,json
from pathlib import Path
from hermes_cli.plugins import discover_plugins, has_middleware
from tools.skills_tool import skill_view
from model_tools import get_tool_definitions
from tools.registry import registry
discover_plugins()
assert has_middleware("llm_request")
names=[n['function']['name'] for n in get_tool_definitions(enabled_toolsets=['hermes_review','kanban','skills'],quiet_mode=True,skip_tool_search_assembly=True)]
assert 'hermes_review' in names and 'kanban_complete' in names,names
for name,expect in [(None,'hermes-dev:workflow'),('project.md','Reuse check'),('edge-cases.md','Handoff recovery'),('gate.md','Gate Checklist')]:
 data=skill_view('hermes-dev:workflow',file_path=name,preprocess=False)
 print(name,str(data)[:118])
 assert expect in data and 'error' not in json.loads(data)
print('Bundle OK')
from agent.skill_commands import build_preloaded_skills_prompt
content,loaded,missing=build_preloaded_skills_prompt(['hermes-dev:workflow'],task_id='synthetic')
print('Preload',loaded,missing,len(content))
assert not missing and 'hermes_review' in content
