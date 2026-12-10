"""Reviewer: every constraint with an influence between 0 and 1 (and every constraint of bones whose name matches a filter), with type, target, spaces, mix; plus the chain each bone hangs from.
Also: turn each named control 0.3 rad about local X and print which DEF bones turn by how much (to see fractional couplings). usage: -- <armature> <name filter regex> <controls comma list> <out json>"""
import bpy, sys, json, re, math
import numpy as np
from mathutils import Quaternion, Euler
A = sys.argv[sys.argv.index("--") + 1:]
ob = bpy.data.objects[A[0]]; flt = re.compile(A[1]); ctrls = [c for c in A[2].split(",") if c]; pb = ob.pose.bones
out = dict(partial=[], matched=[], probe={})
def chain(n):
    c = []; b = ob.data.bones[n].parent
    while b is not None: c.append(b.name); b = b.parent
    return c
for p in pb:
    for k in p.constraints:
        d = dict(bone=p.name, type=k.type, name=k.name, infl=round(k.influence, 4), mute=k.mute, target=getattr(getattr(k, "target", None), "name", None), sub=getattr(k, "subtarget", ""),
                 owner_space=getattr(k, "owner_space", None), target_space=getattr(k, "target_space", None), mix=getattr(k, "mix_mode", None))
        if k.type == "ARMATURE": d["targets"] = [(t.subtarget, round(t.weight, 3)) for t in k.targets]
        if 0.0 < k.influence < 0.999 and not k.mute: out["partial"].append(d)
        if flt.search(p.name): out["matched"].append(d)
    if ob.animation_data:
        pass
drv = []
if ob.animation_data:
    for fc in ob.animation_data.drivers:
        if "constraints" in fc.data_path and flt.search(fc.data_path): drv.append(dict(path=fc.data_path, expr=fc.driver.expression, vars=[(v.name, [t.data_path for t in v.targets]) for v in fc.driver.variables]))
out["drivers"] = drv
DEF = [b.name for b in ob.data.bones if b.use_deform]
def state():
    bpy.context.view_layer.update(); return {n: np.array(pb[n].matrix)[:3, :3] for n in DEF}
def ang(Ra, Rb): R = Ra.T @ Rb; return math.degrees(math.acos(max(-1, min(1, (np.trace(R) - 1) / 2))))
base = state()
for c in ctrls:
    p = pb[c]; old = (p.rotation_quaternion.copy(), p.rotation_euler.copy())
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion((1, 0, 0), 0.3)
    else: e = Euler((0, 0, 0), p.rotation_mode); e[0] = 0.3; p.rotation_euler = e
    s = state(); out["probe"][c] = {n: round(ang(base[n], s[n]), 2) for n in DEF if ang(base[n], s[n]) > 0.5}
    p.rotation_quaternion = old[0]; p.rotation_euler = old[1]
    print("PROBE", c, "(17.19 deg turn) ->", out["probe"][c])
for d in out["partial"]: print("PARTIAL", d)
for d in out["matched"]: print("MATCH", d)
for d in drv: print("DRIVER", d)
json.dump(out, open(A[3], "w"), indent=1)
