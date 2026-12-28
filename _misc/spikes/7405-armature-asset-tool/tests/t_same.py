# SPDX-License-Identifier: GPL-2.0-or-later
"""The rigs built by the previous add-on (baseline_bfa_rigging) and by this one, bone by bone: rest and posed matrices with IK and FK, on flat and 3D characters; this
one's posed files are saved for plain_check.py.  RV_ADDON=<folder> run_bfa.sh - tests/t_same.py <tag>; the second run compares with results/same_base.json."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
TAG = ARGS[0]
out = {}


def build_any(st, d):
    st_ = st
    if hasattr(A, "begin_drop"):
        return build(st_, d)
    drop.prepare_build(bpy.context, st_)
    A.add_new(bpy.context, st_, d)
    A.ADJ["replace_parents"] = True
    A.apply(bpy.context)
    rep = A.ADJ["last_report"]
    A.end_session(bpy.context)
    return rep, bpy.data.objects[rep["armature"]]


def mats(rig, name):
    r = {"rest " + b.name: [round(x, 6) for row in b.matrix_local for x in row] for b in rig.data.bones}
    for ik in (1.0, 0.0):
        set_ik(rig, ik)
        r.update({"pose%d %s" % (ik, pb.name): [round(x, 5) for row in pb.matrix for x in row] for pb in rig.pose.bones})
    if TAG != "base":
        set_ik(rig, 1.0)
        c = next((pb for pb in rig.pose.bones if pb.name.startswith("ik_") and "pole" not in pb.name), None)
        if c is not None:
            c.location = (0.05, 0.02, 0.04)
        bpy.context.view_layer.update()
        path = os.path.join(W, "results", "posed", name.replace(" ", "_"))
        np.savez(path + ".npz", **points())
        bpy.ops.wm.save_as_mainfile(filepath=path + ".blend", copy=True, compress=True)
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
        rep, rig = build_any(st, d)
        out["%s %s" % (case, limb)] = mats(rig, "%s %s" % (case, limb))
for f in ("mesh__biped_light", "mesh__body_female_stylized", "mesh__biped_heavy"):
    for v, part in (("arm", "Part Arm"), ("leg", "Part Leg"), ("spine", "Part Spine")):
        open_blend(os.path.join(W, "blend", "reg3d", f + ".blend"))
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
                    rep, rig = build_any(st, d)
                    out["%s %s" % (f, v)] = mats(rig, "%s %s" % (f, v))
                    done = True
dump("same_%s.json" % TAG, out)
print("RES %s built %d rigs" % (TAG, len(out)))
base = os.path.join(RES, "same_base.json")
if TAG != "base" and os.path.exists(base):
    a = json.load(open(base))
    b = json.loads(json.dumps(out))
    keys = sorted(set(a) | set(b))
    diff = [k for k in keys if a.get(k) != b.get(k)]
    bones = sum(len(x) for x in b.values())
    worst = max((abs(p - q) for k in keys if k in a and k in b for n in a[k] if n in b[k] for p, q in zip(a[k][n], b[k][n])), default=0.0)
    print("RES compare: %d rigs, %d matrices, rigs that differ %d %s, largest difference %.7f" % (len(keys), bones, len(diff), diff, worst))
