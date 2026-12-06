"""Review 2: for each joint of the spike's final rig description, what is the control like? (pivot offset to the deform joint,
locked channels, rotation mode, constraints on the control, parent). Also the hierarchy of the hips/translation controls.
Run: bforartists.exe -b --factory-startup --python rv_probe.py -- <key> <blend path or ''>"""
import bpy, sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); SP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SP, "p2")); sys.path.insert(0, SP)
from rigio import open_rig, find_armature
a = sys.argv[sys.argv.index("--") + 1:]
key, src = a[0], (a[1] if len(a) > 1 and a[1] else None)
info = open_rig(key, src); print("OPEN", info.get("opened_via") or info.get("fbx_operator"), info.get("open_mainfile_error", ""))
rig = find_armature(); pb = rig.pose.bones; bones = rig.data.bones
run = json.load(open(os.path.join(SP, "p2", "results", "run_%s.json" % key)))
fb, fc, tr = run["final"]["bone"], run["final"]["ctrl"], run["final"]["translate"]
def chain(n):
    out = []; b = bones[n].parent
    while b: out.append(b.name); b = b.parent
    return out
print("translate control", tr, "lock_loc", tuple(pb[tr].lock_location) if tr else None, "parents", chain(tr)[:4] if tr else None)
for j, c in fc.items():
    bn, end = fb[j]
    jp = np.array(bones[bn].head_local) if end == "head" else (np.array(bones[bn].head_local) + np.array(bones[bn].tail_local)) / 2
    if not c:
        print("%-8s deform %-18s ctrl None" % (j, bn)); continue
    p = pb[c]; d = np.linalg.norm(np.array(bones[c].head_local) - jp) * 1e3
    cons = [(k.type, getattr(k, "subtarget", ""), round(k.influence, 2), k.mute) for k in p.constraints]
    db = pb[bn]
    print("%-8s deform %-18s ctrl %-18s pivot-offset %6.1f mm lockloc %s lockrot %s mode %-10s inh_rot %d par %-18s cons %s | deform bbone segs %d cons %s" % (
        j, bn, c, d, "".join("x" if v else "." for v in p.lock_location), "".join("x" if v else "." for v in p.lock_rotation), p.rotation_mode,
        bones[c].use_inherit_rotation, bones[c].parent.name if bones[c].parent else None, cons, bones[bn].bbone_segments,
        [(k.type, getattr(k, "subtarget", ""), round(k.influence, 2)) for k in db.constraints][:4]))
# which body bones hang under which controls
for n in ("hips", "spine1", "thigh_L", "clav_L"):
    bn = fb[n][0]; print("deform", n, bn, "ancestors", chain(bn)[:8])
for n in sys.argv[sys.argv.index("--") + 3:]:
    if n in pb:
        p = pb[n]; print("EXTRA", n, "par", bones[n].parent.name if bones[n].parent else None, "head", tuple(round(x, 3) for x in bones[n].head_local), "lockloc", tuple(p.lock_location),
                         "cons", [(k.type, getattr(k, "subtarget", ""), round(k.influence, 2)) for k in p.constraints], "shape", p.custom_shape is not None)
