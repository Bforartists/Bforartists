# SPDX-License-Identifier: GPL-2.0-or-later
"""B: what the kit does today on the flat characters (headless, the drop's state functions, then Build, then the adjust mode's opt-in attach).
Usage: b_today.py -- <file name> [<file name> ...]   writes results/b_<file>.json"""
import sys, os, json, math, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flatlib import *
from bfa_rigging import drop, adjust as A, attach

ensure_addon()


def evaluated_points(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    co = [ob.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return co


def state_record(st, truth, limbname):
    t = st.get("tube") or {}
    g = st.get("guess") or {}
    joints = {n: list(p) for n, p, _s in t.get("joints", [])}
    return dict(kind=st.get("kind"), guess=g.get("kind"), guess_text=g.get("text"), reason=st.get("reason"), target=st.get("target"), targets=st.get("targets"),
                needs_adjust=st.get("needs_adjust"), finder=t.get("finder"), length=round(t.get("length", 0.0), 3), joints=joints,
                errors=joint_errors(joints, truth, limbname) if joints else {}, socket=st.get("socket_index"))


def run_one(fname, limbname, drop_name, a, b, f):
    open_file(fname)
    truth = truth_of(fname)
    part = "Part Arm" if limbname.startswith("arm") else "Part Leg"
    variant = "arm" if part == "Part Arm" else "leg"
    defn = definition(part)
    ja = {"wrist": "wrist", "hand_tip": "hand_tip"}
    if limbname not in truth["joints"] or a not in truth["joints"][limbname]:
        return None
    p = point_between(truth, limbname, a, b, f)
    o, d = front_ray(p)
    dg = bpy.context.evaluated_depsgraph_get()
    rec = dict(file=fname, limb=limbname, drop=drop_name, point=list(p))
    picked = drop.pick_target(dg, o, d, None)
    rec["hits"] = [h["obj"].name for h in picked[0]]
    rec["picked"] = picked[1].name if picked[1] is not None else None
    drop._caches.clear()
    drop._guess_memo.clear()
    try:
        st = drop.make_state(dg, bpy.context.scene, defn, variant, o, d)
    except Exception as ex:
        rec["state_error"] = repr(ex)
        rec["trace"] = traceback.format_exc()
        return rec
    rec["state"] = state_record(st, truth, limbname)
    meshes = [ob for ob in bpy.data.objects if ob.type == 'MESH']
    before = {ob.name: evaluated_points(ob) for ob in meshes}
    try:
        drop.prepare_build(bpy.context, st)
        if st.get("kind") != "ok":
            # what the release does with a doubtful state over a mesh: the part's default shape in the adjust mode
            st = drop.default_state(variant, defn, p, Vector((1, 0, 0)), Vector((0, 0, 1)), 0.7, st.get("sockets", []))
            rec["default_state"] = state_record(st, truth, limbname)
        if st.get("needs_adjust"):
            A.begin_drop(bpy.context, st, defn)
            wm = bpy.context.window_manager
            rec["adjust"] = dict(targets=list(A.ADJ["objs"]), parent_default=wm.bfa_rig_adj_parent, skin=dict(A.ADJ.get("skin_info") or {}), skin_default=wm.bfa_rig_adj_skin)
            report = A.apply_session(bpy.context)
            rep = A.ADJ["last_report"]
            A.end_session(bpy.context)
        else:
            rep = drop.build_from_state(bpy.context, st, defn)
            rec["adjust"] = None
        rig = bpy.data.objects[rep["armature"]]
        rec["build"] = dict(bones=len(rep["bones"]), deform=len(rep["deform_bones"]), bind=(rep.get("bind") or {}).get("mode") if rep.get("bind") else None,
                            parented=sorted(rep.get("parented", {}).get("assigned", {}).keys()) if rep.get("parented") else [])
        bpy.context.view_layer.update()
        after = {ob.name: evaluated_points(ob) for ob in meshes if ob.name in before}
        rec["build"]["moved_by_build_mm"] = round(max((max((x - y).length for x, y in zip(before[n], after[n])) for n in after), default=0.0) * 1000, 3)
        # what each mesh is bound to
        bound = {}
        for ob in meshes:
            b_ = []
            if ob.parent == rig:
                b_.append("parent %s %s" % (ob.parent_type, ob.parent_bone))
            if any(m.type == 'ARMATURE' and m.object == rig for m in ob.modifiers):
                b_.append("armature modifier, groups " + ",".join(sorted(g.name for g in ob.vertex_groups if g.name.startswith("DEF"))))
            if b_:
                bound[ob.name] = "; ".join(b_)
        rec["build"]["bound"] = bound
        rec["build"]["deform_names"] = rep["deform_bones"]
    except Exception as ex:
        rec["build_error"] = repr(ex)
        rec["trace"] = traceback.format_exc()
    return rec


if __name__ == "__main__":
    for fname in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []):
        out = []
        for limbname, kind in (("arm.L", "arm"), ("leg.L", "leg")):
            for dn, a, b, f in DROPS[kind]:
                if kind == "leg" and fname not in ("flat_image", "flat_mesh", "flat_gp"):
                    continue
                r = run_one(fname, limbname, dn, a, b, f)
                if r is None:
                    continue
                out.append(r)
                s = r.get("state") or {}
                print("RES", fname, limbname, dn, "| hits", r.get("hits"), "| picked", r.get("picked"), "| state", s.get("kind"), s.get("guess"), "adjust" if s.get("needs_adjust") else "build",
                      "| max err mm", max_err(s.get("errors", {})), "|", (s.get("reason") or r.get("state_error") or r.get("build_error") or ""), flush=True)
        save("b_%s.json" % fname, out)
