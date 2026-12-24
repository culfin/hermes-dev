"""Configuration is profile-local. Never import from a worker checkout."""
from pathlib import Path
import json
import re

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / 'policy.json'
HOME = HERE.parents[3] if HERE.parents[2].name == 'plugins' else None
CONFIG = HOME / 'hermes-dev/policy.json' if HOME else TEMPLATE


def load():
    defaults = json.loads(TEMPLATE.read_bytes())
    if not HOME or not CONFIG.exists():
        return defaults
    try:
        if CONFIG.resolve() != CONFIG:
            raise ValueError('Refusing a linked policy')
        policy = json.loads(CONFIG.read_bytes())
        if not isinstance(policy, dict) or set(policy)!=set(defaults):
            raise ValueError('Check policy fields')
        if policy['boards'] not in ([], [HOME.name]) or type(policy['review_enabled']) is not bool:
            raise ValueError('Check profile')
        if not all(isinstance(policy[key],str) and policy[key].strip() for key in
                   ('routine','standard','review','second','critical_second','provider')):
            raise ValueError('Check model settings')
        limit = policy['quota_stop']
        if type(limit) not in (int, float) or not 0 < limit <= 100:
            raise ValueError('Check quota threshold')
        if type(policy['retry_epoch']) is not int or policy['retry_epoch']<0 or any(
                type(policy[k]) is not bool for k in ('ui_required','measure_usage')):
            raise ValueError('Check retry and browser policy')
        for key in ('quota_probe', 'claude_bin', 'verify_bin', 'gh_bin'):
            path = policy[key]
            if not isinstance(path, str) or (path and not Path(path).is_absolute()):
                raise ValueError('Expected an absolute executable path')
        if policy['review_enabled'] and not policy['claude_bin']:
            raise ValueError('Missing review executable')
        if any(policy[k] not in ('sonnet', 'opus') for k in ('second', 'critical_second')):
            raise ValueError('Check review aliases')
        return policy
    except (OSError,ValueError,TypeError):
        return defaults


POLICY = load()
BOARDS = frozenset(POLICY['boards'])
RISK=re.compile(r'auth|berechtigung|zugriff|permission|security|sicherheit|zahlung|payment|secret|migration|schema|\.sql\b|\bsql\b|datenschutz|patient|(?:daten|data)bank|deployment|infrastruktur|\.github/|docker|tokenization|krypt|privatdaten',re.I)

def second(packet):
    doc=json.loads(packet)
    text=doc['criteria']+'\n'+doc['diff']
    return POLICY['critical_second'] if RISK.search(text) or len(doc['diff'])>24000 else POLICY['second']
