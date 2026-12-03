"""Accept a tool hash recorded in older evidence only through the dated revision ledger.

Render receipts and review manifests record the exact tool hashes at run time and
are never rewritten. When a tool later changes without affecting the outputs it
produced (e.g. a guard or a validation message), tool-revisions.json records the
old and new hash, date and reason. Validators accept a recorded hash if it equals
the current one, or if ledger entries chain it forward to the current one.
"""
from pathlib import Path
import hashlib
import json

MOD = Path(__file__).resolve().parents[1]
LEDGER = MOD / 'tools/tool-revisions.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _key(name):
    name = str(name)
    return name if name.startswith('tools/') else 'tools/' + name


def _revisions(name):
    entries = json.loads(LEDGER.read_text())['revisions'] if LEDGER.is_file() else []
    return {e['from']: e['to'] for e in entries if e['file'] == _key(name)}


def forward(name, recorded):
    """Return every hash reachable from `recorded` through the ledger, including itself."""
    step, seen = _revisions(name), [recorded]
    while seen[-1] in step and step[seen[-1]] not in seen:
        seen.append(step[seen[-1]])
    return seen


def accepted(name, recorded):
    """True if the current tool is `recorded`, or a ledger-recorded successor of it."""
    return sha(MOD / _key(name)) in forward(name, recorded)


def same_tool(name, a, b):
    """True if two recorded hashes are equal or linked by the ledger in either direction."""
    return b in forward(name, a) or a in forward(name, b)


def isolated(path, art):
    """True unless `path` resolves to the reviewed art directory or inside it."""
    path, art = Path(path).resolve(), Path(art).resolve()
    return path != art and art not in path.parents
