"""One SDK activation owns the workflow, review tool and safety hooks."""
from collections.abc import Mapping
from hermes_sdk import Plugin, ToolCall, middleware, tool
from hermes_sdk.hooks import ModifyArgs, ToolBlock, model

from .scripts import review as gate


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
def hermes_status(ctx: ToolCall, task_id: str) -> str:
    """Read one compact project card in chat. For work or unresolved decisions use kanban_show."""
    return gate.board.status(ctx, task_id)


@plugin.tool(toolset="hermes_review")
def hermes_verify(ctx: ToolCall, base: str, published_pr: str = "") -> str:
    """Run the operator-approved verifier as reviewer. PR work requires the exact published URL."""
    return gate.verify(ctx, base, published_pr)


@plugin.tool(toolset="hermes_review")
def hermes_review(ctx: ToolCall, base: str, criteria: str = "",
                  approved_sha256: str = "") -> str:
    """Omit criteria to use every card requirement. Preview first. An operator must approve this run and digest."""
    return gate.review(ctx, dict(base=base, criteria=criteria, approved_sha256=approved_sha256))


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
    except gate.board.CompletedRun:
        # The SDK returns this text locally without sending another model request.
        return middleware.BlockRequest("Done")
    except Exception:
        return middleware.BlockRequest("Cannot verify worker route. Check the card and profile.")


@plugin.on(model.request.finished)
def observed_response(ctx, event):
    gate.metrics.observe(ctx, event, False)


@plugin.on(model.request.failed)
def observed_failure(ctx, event):
    gate.metrics.observe(ctx, event, True)
