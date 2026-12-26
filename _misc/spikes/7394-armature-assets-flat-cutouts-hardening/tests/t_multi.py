# SPDX-License-Identifier: GPL-2.0-or-later
"""Several drops, one Build (headless): every limb of a character dropped into one adjust session and built at once, against the same limbs built one by one; the per-limb
FK / IK collections; Remove Last Armature Asset in turn.  run_bfa.sh - tests/t_multi.py  -> results/t_multi.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
from bfa_rigging import adjust_ui
register()
FU, FC = sys.modules["bfa_rigging.flat_ui"], sys.modules["bfa_rigging.flat_chain"]
CASES = [("simple", c) for c in ("flat_image", "flat_image_bent", "flat_mesh", "flat_image_onepiece")] + [("new", c) for c in ("front_clothes", "side_walk", "one_mesh", "quadruped", "tilted_parented")]
if ARGS:
    CASES = [(f, c) for f, c in CASES if c in ARGS]
PART = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")
CHECKS = []


def check(case, name, ok, **kw):
    CHECKS.append(dict(case=case, name=name, ok=bool(ok), **kw))
    print("RES", "PASS" if ok else "FAIL", case, name, kw or "", flush=True)


def scene_state():
    bpy.context.view_layer.update()
    return {o.name: (o.parent.name if o.parent else None, o.parent_type, o.parent_bone, o.data.name, tuple(g.name for g in o.vertex_groups), tuple(m.name for m in o.modifiers))
            for o in bpy.context.scene.objects if o.type == 'MESH'}, points()


def moved(a, b):
    out = 0.0
    for n in a:
        if len(a[n]) == len(b[n]):
            out = max(out, float(np.linalg.norm(a[n] - b[n], axis=1).max()))
    return out


def drop(T, limb):
    kind = limb[:3] if limb != "spine" else "spine"
    d = defn(PART[kind])
    if limb == "spine":
        polys = [o for o in bpy.context.scene.objects if o.type == 'MESH' and "torso" in o.name.lower()]
        if not polys:
            return d, None
        c = sum((polys[0].matrix_world @ Vector(v) for v in polys[0].bound_box), Vector()) / 8
        return d, state(d, "spine", *ray(c, T["normal"], T))
    names = list(T["joints"][limb])
    st = None
    for i, f in ((0, 0.6), (1, 0.5), (1, 0.8), (2, 0.5), (0, 0.85)):
        p = Vector(T["joints"][limb][names[i]]).lerp(Vector(T["joints"][limb][names[i + 1]]), f)
        st = state(d, kind, *ray(p, T["normal"], T))
        if st.get("flat") is not None:
            break
    return d, st


def answer(T, limbs_order):
    for k, part in enumerate(A.ADJ["parts"]):
        FU.select(k)
        tr = list(T["joints"].get(limbs_order[k], {}).values())
        for j in FU.pending():
            FC.click_joint(part["model"], j, part["model"]["F"].q_of(tr[j]))
            FU.update_part()


def bones_of(rig):
    return {b.name: [list(b.head_local), list(b.tail_local)] + [list(r) for r in b.matrix_local] for b in rig.data.bones}


def visible(rig, bone):
    b = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.bones[bone]
    return any(c.is_visible_effectively for c in b.collections)


for folder, case in CASES:
    T = open_case(folder, case)
    before_par, before_pts = scene_state()
    order = (["spine"] if case in ("front_clothes", "quadruped", "flat_image") else []) + list(T["joints"])
    order = order[1:] + order[:1] if order[0] == "spine" else order          # the spine dropped LAST: the Build must still make it first
    done = []
    refused = {}
    for limb in order:
        d, st = drop(T, limb)
        if st is None or st.get("flat") is None:
            refused[limb] = None if st is None else (st.get("flat_refused") or st.get("reason"))
            continue
        A.begin_drop(bpy.context, st, d)
        done.append(limb)
    if not done:
        check(case, "dropped", False, refused=refused)
        continue
    check(case, "one session", len(A.ADJ["parts"]) == len(done), limbs=len(A.ADJ["parts"]), labels=[p["label"] for p in A.ADJ["parts"]], refused=refused)
    held = [i for p in A.ADJ["parts"] for i in p["model"]["chosen"]]
    check(case, "one piece one limb", len(held) == len(set(held)), shared=sorted({i for i in held if held.count(i) > 1}))
    answer(T, done)
    check(case, "nothing blocked", FU.blocked() is None, why=FU.blocked())
    A.ADJ["replace_parents"] = True
    try:
        A.apply_session(bpy.context)
    except Exception as ex:
        traceback.print_exc()
        check(case, "build", False, err=repr(ex))
        A.end_session(bpy.context)
        continue
    reps = A.ADJ["last_reports"] if len(done) > 1 else [A.ADJ["last_report"]]
    A.end_session(bpy.context)
    rigs = sorted({r["armature"] for r in reps})
    after_par, after_pts = scene_state()
    check(case, "one armature", len(rigs) == 1, rigs=rigs, parts=[r["part_collection"] for r in reps])
    check(case, "nothing moved at build", moved(before_pts, after_pts) < 2e-5, mm=round(moved(before_pts, after_pts) * 1000, 5))
    rig = bpy.data.objects[rigs[0]]
    # per-limb chain in use
    limbs_ = [c for c in rig.data.collections_all if "bfa_rig_switch_bone" in c]
    ok, detail = True, []
    for c in limbs_:
        kids = {k.name.rsplit(" ", 1)[1]: k for k in c.children}
        sw = next(pb for pb in rig.pose.bones if int(pb.bone.get("bfa_rig_id", -1)) == int(c["bfa_rig_switch_bone"]))
        fk = [b.name for b in kids["FK"].bones]
        ik = [b.name for b in kids["IK"].bones]
        for v, want in ((1.0, (False, True)), (0.0, (True, False)), (0.5, (True, True)), (1.0, (False, True))):
            sw["ik"] = v
            rig.update_tag(); bpy.context.view_layer.update()
            got = (all(visible(rig, n) for n in fk), all(visible(rig, n) for n in ik))
            ok &= got == want
            detail.append((c.name, v, got))
    check(case, "chain in use per limb", ok and bool(limbs_) == any(l != "spine" for l in done), limbs=len(limbs_), bad=[x for x in detail if not ok][:4])
    check(case, "no control hide driver", not [f for f in (rig.animation_data.drivers if rig.animation_data else []) if f.data_path.endswith(".hide")],
          data_drivers=len(rig.data.animation_data.drivers) if rig.data.animation_data else 0, valid=all(f.driver.is_valid for f in (rig.data.animation_data.drivers if rig.data.animation_data else [])))
    # H on one control stays
    if limbs_:
        n = next(k for k in limbs_[0].children if k.name.endswith("IK")).bones[0].name
        rig.pose.bones[n].hide = True
        rig.update_tag(); bpy.context.scene.frame_set(2); bpy.context.view_layer.update()
        check(case, "H stays", rig.pose.bones[n].hide, bone=n)
        rig.pose.bones[n].hide = False
    # Remove Last Armature Asset, in turn
    n = 0
    while drop_mod_valid() if False else sys.modules["bfa_rigging.drop"].last_built_valid():
        sys.modules["bfa_rigging.drop"].remove_last_built()
        n += 1
        if n > 12:
            break
    end_par, end_pts = scene_state()
    check(case, "removed one by one", n == len(done) and end_par == before_par and moved(before_pts, end_pts) < 2e-5, removals=n,
          diff=[k for k in before_par if end_par.get(k) != before_par[k]][:4], left=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'],
          drivers=sum(len(a.animation_data.drivers) for a in bpy.data.armatures if a.animation_data))
dump("t_multi%s.json" % ("_part" if ARGS else ""), CHECKS)
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
