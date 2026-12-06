"""Bone lines from the kept graph vs the real evaluated pose; armature-only graph vs full graph cost.
Run: bforartists.exe -b --factory-startup --python n4_bones.py -- <char>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
key = args()[0]
info, rig, targets, keyed = load_standin(key) if key in ("S", "M", "L") else load_real(key)
R = rig.name; frames = [CUR + o for o in GHOST_OFFSETS]
out = dict(key=key, bones=len(rig.data.bones))
for tag, kw in (("full_graph", {}), ("armature_graph", dict(armature_only=True))):
    op("BUILD", object=R, **kw)
    op("FILL", object=R, mode="BONES", **kw)
    base = os.path.join(TMP, "bones_%d_%s" % (os.getpid(), tag)); op("DUMP", object=R, filepath=base, **kw)
    truth = bones_truth(rig, frames)
    diffs = {}
    for f in frames:
        p = "%s.%d.bones.bin" % (base, f)
        g = np.fromfile(p, np.float32).reshape(-1, 3) if os.path.exists(p) else None
        diffs[f] = float(np.abs(g - truth[f]).max()) if g is not None and g.shape == truth[f].shape else "missing/shape"
    out[tag + "_max_diff_vs_real_pose"] = diffs
    ms = []
    for i in range(15):
        ms.append(op("FILL", object=R, mode="BONES", **kw)["total_ms"][0])
    out[tag + "_fill_5_ghosts_ms_median"] = med(ms[2:]); out[tag + "_fill_5_ghosts_ms_min"] = min(ms[2:])
save("bones_%s.json" % key, out); print("BONES_DONE", key, json.dumps(out))
