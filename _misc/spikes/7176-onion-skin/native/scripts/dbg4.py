import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
for sz in "SML":
    info, rig, targets, keyed = load_standin(sz)
    d = bpy.context.evaluated_depsgraph_get(); o = targets[0]
    print("DBG", sz, "base", len(o.data.vertices), "eval", len(o.evaluated_get(d).data.vertices), [(m.type, getattr(m, "levels", None)) for m in o.modifiers])
