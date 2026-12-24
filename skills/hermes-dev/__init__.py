"""One SDK activation owns the workflow, review tool and safety hooks."""
from collections.abc import Mapping
from hermes_sdk import Plugin, ToolCall, middleware, tool
from hermes_sdk.hooks import ModifyArgs, ToolBlock, ReplaceResult

from .scripts import review as gate
from .scripts.review import routing

def thaw(value):
    """Make an editable copy of an SDK snapshot without touching the original."""
    if isinstance(value, Mapping):
        return {key: thaw(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [thaw(item) for item in value]
    return value


plugin = Plugin()
plugin.skill("workflow", "SKILL.md")


@plugin.tool(toolset="hermes_review")
def hermes_review(ctx: ToolCall, base: str, criteria: str, tests: str,
                  approved_sha256: str = "") -> str:
    """Preview a review packet locally. Repeat with its explicitly approved digest to ask Claude."""
    return gate.review(ctx, dict(base=base, criteria=criteria, tests=tests, approved_sha256=approved_sha256))


@plugin.on(tool.edit_args)
def prepare(ctx, event):
    if event.tool_name not in ("kanban_create", "kanban_request_review"):
        return None
    try:
        patch = gate.prepare(ctx, event.tool_name, thaw(event.args))
        return ModifyArgs(patch) if patch else None
    except Exception:
        # The decision hook independently repeats all checks on effective arguments.
        return None


@plugin.on(tool.before_call)
def authorize(ctx, event):
    if event.tool_name not in gate.GUARDED:
        return None
    try:
        gate.authorize(ctx, event.tool_name, thaw(event.args))
    except Exception as exc:
        return ToolBlock(str(exc) if type(exc) is ValueError else "Cannot verify the active work item.")


@plugin.on(tool.transform_result)
def compact(ctx, event):
    if event.tool_name == "kanban_show":
        text = routing.compact(event.tool_name, thaw(event.args), event.result)
        if text:
            return ReplaceResult(text)


@plugin.middleware(middleware.llm_request)
def route(ctx, event):
    try:
        selected = gate.model_route(ctx)
        if not selected:
            return None
        if event.provider != selected["provider"]:
            return middleware.BlockRequest("Wrong provider for this workflow.")
        request = thaw(event.request)
        request["model"] = selected["model"]
        return middleware.ReplaceRequest(request, reasoning=middleware.EffortEdit(selected["effort"]))
    except Exception:
        return middleware.BlockRequest("Cannot verify worker route. Check the card and profile.")
