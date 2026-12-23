# Reviewer's helpers (#7179 keyed switch). Loads either the builder's operators or the reviewer's patched copy.
# Never writes outside keys/review. arg 1 after --: builder | patched
import sys, os, json, time, math, random
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHICH = (sys.argv[sys.argv.index("--") + 1:] + ["builder"])[0]
ROOT = os.path.dirname(REV) if WHICH == "builder" else os.path.join(REV, "bench")
sys.path.insert(0, os.path.join(ROOT, "tests"))
import common as C
from common import *
O = C.load_ops("bfa_rig_ops")
R = {}


def save(name):
    p = os.path.join(REV, "results", "%s_%s.json" % (name, WHICH))
    json.dump(R, open(p, "w"), indent=1, default=str)
    print("SAVED", p)


def show(k, v):
    R[k] = v
    print("##", k, json.dumps(v, default=str))


def guarded(k, fn):
    """a crash in one case is a result, not the end of the test"""
    try:
        show(k, fn())
    except Exception as e:
        import traceback
        tb = traceback.extract_tb(e.__traceback__)[-1]
        show(k, "TEST EXCEPTION %s: %s (%s:%d)" % (type(e).__name__, e, os.path.basename(tb.filename), tb.lineno))


def nkeys():
    return sum(len(f.keyframe_points) for f in curves())


def brief(o):
    f = o["frames"]
    i = o["info"]
    return {"result": o["result"], "before": f["before_F-1"]["mm"], "F-1": f["F-1"]["mm"], "F": f["F"]["mm"], "F_deg": f["F"]["deg"],
            "drift": o["curve_drift_protected"], "from_end": f.get("from_next_key", {}).get("mm"), "end": i.get("end") if isinstance(i, dict) else None,
            "frames": i.get("frames") if isinstance(i, dict) else i, "keys": i.get("keys") if isinstance(i, dict) else None}
