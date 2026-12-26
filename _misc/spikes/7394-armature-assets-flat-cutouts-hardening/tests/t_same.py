# SPDX-License-Identifier: GPL-2.0-or-later
"""The rigs built by the baseline add-on and by this one, bone by bone: rest matrices and posed matrices with IK and with FK, on flat and 3D characters.
run_bfa.sh - tests/t_same.py <tag>   (RV_ADDON picks the add-on); the second run also compares with results/same_base.json."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
TAG = ARGS[0]
out = {}


def mats(rig):
    r = {"rest " + b.name: [round(x, 6) for row in b.matrix_local for x in row] for b in rig.data.bones}
    for ik in (1.0, 0.0):
        set_ik(rig, ik)
        r.update({"pose%d %s" % (ik, pb.name): [round(x, 5) for row in pb.matrix for x in row] for pb in rig.pose.bones})
    return r


for case in ("flat_image", "flat_mesh", "flat_image_bent"):
    for limb in ("arm.L", "leg.L", "arm.R", "leg.R"):
        T = open_case("simple", case)
        kind = limb[:3]
        v = [Vector(p) for p in T["joints"][limb].values()]
        d = defn("Part Arm" if kind == "arm" else "Part Leg")
        o, dr = ray(v[0].lerp(v[1], 0.6), T["normal"], T)
        st = state(d, kind, o, dr)
        if st.get("flat") is None:
            continue
        rep, rig = build(st, d)
        out["%s %s" % (case, limb)] = mats(rig)
B = os.path.join(W, "reg3d", "base", "blend")
for f in ("mesh__biped_light", "mesh__body_female_stylized"):
    for v, part in (("arm", "Part Arm"), ("leg", "Part Leg"), ("spine", "Part Spine")):
        open_blend(os.path.join(B, f + ".blend"))
        ms = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.visible_get()]
        P = np.array([tuple(o.matrix_world @ Vector(c)) for o in ms for c in o.bound_box])
        lo, hi = P.min(0), P.max(0)
        d, done = defn(part), False
        for fz in (0.75, 0.3, 0.55, 0.65, 0.4):
            for fx in (0.8, 0.62, 0.5, 0.7):
                if done:
                    break
                o = Vector((lo[0] + (hi[0] - lo[0]) * fx, lo[1] - 20.0, lo[2] + (hi[2] - lo[2]) * fz))
                st = state(d, v, o, Vector((0, 1, 0)))
                if st["kind"] == "ok":
                    rep, rig = build(st, d)
                    out["%s %s" % (f, v)] = mats(rig)
                    done = True
dump("same_%s.json" % TAG, out)
print("RES %s built %d rigs: %s" % (TAG, len(out), sorted(out)))
base = os.path.join(RES, "same_base.json")
if TAG != "base" and os.path.exists(base):
    a = json.load(open(base))
    b = json.loads(json.dumps(out))
    keys = sorted(set(a) | set(b))
    diff = [k for k in keys if a.get(k) != b.get(k)]
    bones = sum(len(x) for x in b.values())
    worst = max((abs(p - q) for k in keys if k in a and k in b for n in a[k] if n in b[k] for p, q in zip(a[k][n], b[k][n])), default=0.0)
    print("RES compare: %d rigs, %d matrices, rigs that differ %d %s, largest difference %.7f" % (len(keys), bones, len(diff), diff, worst))
