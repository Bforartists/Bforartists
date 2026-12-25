# What it is: shared start of the review scripts: picks the delivered or the patched method, then the prototype's shapes (issue #7356).
# Must never: write outside the review folder (the prototype's save_json is not used).
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REV = os.path.dirname(HERE); WALLS = os.path.dirname(REV)
sys.path.insert(0, os.path.join(WALLS, "tests"))
WHICH = os.environ.get("VH", "orig")
sys.path.insert(0, os.path.join(WALLS, "methods"))
import volume_heat                      # first import wins over the one in common.py
from common import *
CORE = {"solid_rule": "centre", "core": 0.5, "tie": 100.0}
SURF = dict(CORE, surface_walls=True)
def args(): return sys.argv[sys.argv.index("--") + 1:]
def say(**k): print("R", json.dumps({a: (round(b, 3) if isinstance(b, float) else b) for a, b in k.items()}, default=float), flush=True)
GATE = dict(SURF, gate=1, orient=True)                       # patched only: walls only between parts led by different bones
FULL = dict(GATE, overlap=1.5)                               # patched only: also through shallow overlaps
FIX = dict(SURF)                                             # patched only: the air bug fixed, nothing else
