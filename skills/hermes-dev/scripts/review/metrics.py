"""Optional per-run measurements. Never persist prompts, paths or model replies."""
import json
import re
from pathlib import Path
from . import board, routing
from .evidence import encode, sha

_BUCKETS = ('input_tokens','output_tokens','prompt_tokens','completion_tokens',
            'cache_read_tokens','cache_write_tokens','cache_creation_input_tokens',
            'cache_read_input_tokens','reasoning_tokens','total_tokens')


def record(ctx, card, key, provider, model, duration, usage, failed, role):
    if not routing.POLICY['measure_usage']:
        return
    try:
        scope=sha(encode([card.home.name,card.task]))
        folder=Path(ctx.services.data_dir)/'usage'/scope
        folder.mkdir(parents=True,mode=0o700,exist_ok=True)
        target=folder/sha(encode([card.run,role,key]))
        def label(value):
            if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9._:/-]{1,100}',value):
                return value
            return None
        values={k:usage[k] for k in _BUCKETS if usage and type(usage.get(k)) is int and usage[k]>=0}
        row=dict(role=role,run=card.run,provider=label(provider),response_model=label(model),
                 duration_seconds=round(duration,4),failed=failed,usage=values)
        with target.open('x') as out:
            json.dump(row,out,allow_nan=False)
    except (OSError,ValueError,TypeError):
        return


def observe(ctx, event, failed):
    if not routing.POLICY['measure_usage'] or not ctx.session.kanban_task_id:
        return
    try:
        card=board.read(ctx,{})
        if card and event.session_id==card.session:
            key=str(event.api_request_id or (event.started_at,event.api_call_count))
            record(ctx,card,key,event.provider,getattr(event,'response_model',None),
                   event.api_duration,getattr(event,'usage',None),failed,card.role)
    except Exception:
        # Observability must never influence model requests or the review decision.
        return
