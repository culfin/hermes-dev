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
