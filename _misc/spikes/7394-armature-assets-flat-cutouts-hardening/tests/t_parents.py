# SPDX-License-Identifier: GPL-2.0-or-later
"""F4 parents and F5 one armature: spine and four limbs on one character, Replace and Keep, Remove Last Armature Asset, save for the plain Blender check.
-> results/t_parents.json, results/posed/<case>.blend and .npz"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
FU, FC = sys.modules["bfa_rigging.flat_ui"], sys.modules["bfa_rigging.flat_chain"]
PART = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")
CASES = [("hard", "plane_empties"), ("new", "tilted_parented"), ("new", "front_clothes"), ("new", "one_mesh"), ("new", "quadruped"), ("hard", "base"), ("hard", "rigged")]
POSED = os.path.join(RES, "posed")
os.makedirs(POSED, exist_ok=True)


def snap():
    bpy.context.view_layer.update()
    par = {o.name: (o.parent.name if o.parent else None, o.parent_type, o.parent_bone, [round(float(x), 7) for r in o.matrix_parent_inverse for x in r], o.data.name if o.data else None,
                    [g.name for g in o.vertex_groups], [m.name for m in o.modifiers]) for o in bpy.context.scene.objects if o.type == 'MESH'}
    return points(), par


def diff(a, b):
    def one(x, y):          # a drawing cut into a grid has more points: its outer box must be where it was
        return float(np.linalg.norm(x - y, axis=1).max()) if len(x) == len(y) else float(max(np.abs(x.min(0) - y.min(0)).max(), np.abs(x.max(0) - y.max(0)).max()))
    mm = max(one(a[0][n], b[0][n]) for n in a[0]) * 1000
    return dict(mm=round(mm, 4), parents_changed=sorted(n for n in a[1] if a[1][n] != b[1][n]))


def drop_on(T, limb):
    if limb == "spine":
        t = Vector(T["joints"]["leg.L"]["hip"]).lerp(Vector(T["joints"]["arm.L"]["shoulder"]), 0.5)
        n = Vector(T["normal"]); up = Vector(T.get("up", (0, 0, 1)))
        side = up.cross(n).normalized()
        a, b = Vector(T["joints"]["arm.L"]["shoulder"]), Vector(T["joints"]["arm.R"]["shoulder"])
        c = (a + b) / 2
        h = (Vector(T["joints"]["leg.L"]["hip"]) + Vector(T["joints"]["leg.R"]["hip"])) / 2
        p = h.lerp(c, 0.5)
        d = defn("Part Spine")
        st = state(d, "spine", *ray(p, T["normal"], T))
        return d, st
    kind = limb[:3]
    names = list(T["joints"][limb])
    d = defn(PART[kind])
    for i, f in ((0, 0.6), (1, 0.5), (1, 0.8), (2, 0.5), (0, 0.85)):
        p = Vector(T["joints"][limb][names[i]]).lerp(Vector(T["joints"][limb][names[i + 1]]), f)
        st = state(d, kind, *ray(p, T["normal"], T))
        if st.get("flat") is not None:
            break
    return d, st


def build_one(T, limb, mode):
    d, st = drop_on(T, limb)
    if st.get("flat") is None:
        return dict(refused=st.get("flat_refused") or st.get("reason"))
    A.begin_drop(bpy.context, st, d)
    A.ADJ["replace_parents"] = mode == "REPLACE"
    m = FU.model()
    q = FU.parent_questions()
    if limb != "spine":
        tr = list(T["joints"][limb].values())
        for k in FU.pending():
            FC.click_joint(m, k, m["F"].q_of(tr[k]))
            FU.update_part()
    A.apply_session(bpy.context)
    rep = A.ADJ["last_report"]
    A.end_session(bpy.context)
    fa = rep["flat_attach"] or {}
    rig = bpy.data.objects[rep["armature"]]
    own = set(json.loads(rig.data.collections_all[rep["part_collection"]]["bfa_rigging_bones"]))
    hangs = sorted({rig.data.bones[n].parent.name for n in own if n in rig.data.bones and rig.data.bones[n].parent and rig.data.bones[n].parent.name not in own})
    return dict(hangs_from=hangs, asked_parents=q, pieces={k: v[0] for k, v in fa.get("pieces", {}).items()}, kept=fa.get("kept", []), armature=rep["armature"], socket=rep.get("socket") or rep.get("attached"), bones=len(rep["bones"]))


rows = []
for folder, case in CASES:
    for mode in ("REPLACE", "KEEP"):
        T = open_case(folder, case)
        r = dict(case=case, mode=mode, parts={})
        order = (["spine"] if case != "quadruped" else []) + list(T["joints"])
        try:
            start = snap()
            steps = []
            for limb in order:
                before = snap()
                arms0 = [o.name for o in bpy.context.scene.objects if o.type == 'ARMATURE']
                res = build_one(T, limb, mode)
                r["parts"][limb] = res
                if "refused" in res:
                    continue
                res["moved_by_build"] = diff(before, snap())["mm"]
                # Remove Last gives everything back, then build it again
                drop.remove_last_built()
                back = diff(before, snap())
                res["remove_last"] = back
                res["armatures_after_remove"] = len([o for o in bpy.context.scene.objects if o.type == 'ARMATURE']) - len(arms0)
                res.update(again=build_one(T, limb, mode).get("armature"))
                steps.append(limb)
            r["armatures"] = sorted(o.name for o in bpy.context.scene.objects if o.type == 'ARMATURE' and not o.name.startswith("Old rig"))
            if mode == "REPLACE":
                rig = bpy.data.objects[r["armatures"][0]]
                set_ik(rig, 0.0)
                rest = points()
                n = Vector(T["normal"])
                fk = [pb.name for pb in rig.pose.bones if "fk" in pb.name.lower() and ("upper" in pb.name.lower() or "thigh" in pb.name.lower() or "forearm" in pb.name.lower() or "shin" in pb.name.lower())]
                for i, name in enumerate(fk):
                    turn(rig, name, 25.0 if i % 2 else -20.0, n)
                posed = points()
                r["posed_controls"] = len(fk)
                r["posed_max_mm"] = round(max(float(np.linalg.norm(rest[k] - posed[k], axis=1).max()) for k in rest) * 1000)
                np.savez(os.path.join(POSED, case + ".npz"), **posed)
                bpy.ops.wm.save_as_mainfile(filepath=os.path.join(POSED, case + ".blend"), compress=True, copy=True)
        except Exception:
            r["exception"] = traceback.format_exc()
        rows.append(r)
        P = r["parts"].values()
        print("RES %-16s %-7s armatures %s parts %d refused %s asked-parents %d kept %d build moved %s remove-last mm %s changed %s posed %s" % (case, mode, r.get("armatures"),
              sum("refused" not in p for p in P), [(k, p["refused"]) for k, p in r["parts"].items() if "refused" in p], sum(len(p.get("asked_parents", [])) for p in P),
              sum(len(p.get("kept", [])) for p in P), max((p.get("moved_by_build", 0) for p in P), default=0), max((p["remove_last"]["mm"] for p in P if "remove_last" in p), default=None),
              sum((p["remove_last"]["parents_changed"] for p in P if "remove_last" in p), []), (r.get("posed_controls"), r.get("posed_max_mm"))), flush=True)
        if mode == "REPLACE":
            print("RESH %-16s %s" % (case, {k: p.get("hangs_from") for k, p in r["parts"].items()}), flush=True)
        if "exception" in r:
            print(r["exception"])
dump("t_parents.json", rows)
