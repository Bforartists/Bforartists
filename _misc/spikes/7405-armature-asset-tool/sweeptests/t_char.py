# SPDX-License-Identifier: GPL-2.0-or-later
"""Drop Arm.L then Leg.L on chosen characters through the tool's own path (drop state, waiting asset, Build) and report what follows: binding on by default, the objects
bound, and every loose piece that lies along a built limb with how much of it follows a bone. run_bfa.sh - sweeptests/t_char.py <ids>"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
from mathutils import Vector

exec(open(os.path.join(HERE, "sweep_lib.py")).read())
tool = importlib.import_module(ADDON + ".tool")
AD = importlib.import_module(ADDON + ".adjust")
entry = importlib.import_module(ADDON + ".entry")


def pieces(me):
    n = len(me.vertices)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for e in me.edges:
        a, b = find(e.vertices[0]), find(e.vertices[1])
        if a != b:
            parent[a] = b
    out = {}
    for i in range(n):
        out.setdefault(find(i), []).append(i)
    return list(out.values())


def follow_report(rig, names_by_part):
    """[(object, piece size, share of the piece along the limb, share of those vertices that have weight)] of pieces mostly along a built limb"""
    out = []
    M = rig.matrix_world
    segs = []
    for label, names in names_by_part.items():
        for n in names:
            b = rig.data.bones.get(n)
            if b is not None and b.use_deform:
                segs.append((np.array(M @ b.head_local), np.array(M @ b.tail_local), label))
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or not o.visible_get():
            continue
        me = o.data
        co = coords(o)
        deform = {g.index for g in o.vertex_groups if g.name in rig.data.bones}
        for comp in pieces(me):
            if len(comp) < 4:
                continue
            P = co[comp]
            size = float(np.linalg.norm(P.max(0) - P.min(0)))
            for label in names_by_part:
                S_ = [s for s in segs if s[2] == label]
                if not S_:
                    continue
                length = sum(np.linalg.norm(b - a) for a, b, _l in S_)
                d = np.full(len(P), 1e9)
                for a, b, _l in S_:
                    ab = b - a
                    t = np.clip((P - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
                    d = np.minimum(d, np.linalg.norm(P - a - t[:, None] * ab, axis=1))
                near = float((d < 0.14 * length).mean())
                if near > 0.7 and size < 1.3 * length:
                    w = np.array([sum(g.weight for g in me.vertices[i].groups if g.group in deform) for i in comp])
                    rigid = o.parent == rig and o.parent_type == 'BONE'
                    out.append(dict(obj=o.name[-28:], limb=label, n=len(comp), near=round(near, 2), follows=1.0 if rigid else round(float((w > 0.01).mean()), 2)))
    return out


for sid in args()[0].split(","):
    fresh(sid)
    S = next(s for s in SUBS if s["id"] == sid)
    P = coords(body_of(S))
    T = targets_of(S, P)
    S["_T"] = T
    def state_():
        return sorted((o.name, len(o.vertex_groups), tuple(m.type for m in o.modifiers), o.parent.name if o.parent else None, o.parent_type,
                       tuple(round(v, 4) for r in o.matrix_world for v in r)) for o in bpy.context.scene.objects if o.type == 'MESH')
    rig = add_armature()
    tool.activate(bpy.context); tool.sync(force=True)
    before = state_()
    rec = dict(id=sid, drops=[])
    for key in ("arm.L", "leg.L"):
        if key not in T:
            continue
        drop.DropSession().end(); drop._guess_memo.clear()
        t0 = time.perf_counter()
        rig.update_from_editmode()
        socks = [s for s in drop.find_sockets(bpy.context.scene, defn_of(T[key]["part"])["plug"]) if s["armature"] == rig.name]
        st, d_ = make(S, key, "upper", "front", socks)
        if st.get("kind") != "ok" or st.get("flat") is not None:
            rec["drops"].append((key, st.get("kind"), st.get("flat") is not None, (st.get("reason") or "")[:80]))
            continue
        st["attach"] = None
        drop.prepare_build(bpy.context, st)
        AD.add_new(bpy.context, st, d_)
        p = AD.current()
        rec["drops"].append((key, (st.get("guess") or {}).get("kind"), dict(skin=p.get("skin"), mesh=p.get("mesh"), objs={k_: v for k_, v in p.get("objs", {}).items()}, targets=st.get("targets")), round((time.perf_counter() - t0) * 1000)))
    t0 = time.perf_counter()
    try:
        words = AD.apply(bpy.context)
        rec["build_ms"] = round((time.perf_counter() - t0) * 1000)
        rec["words"] = str(words)[:200]
    except Exception as ex:
        rec["error"] = repr(ex)[:300]
    rig = bpy.context.edit_object
    bpy.ops.object.mode_set(mode='OBJECT')
    names = {c.name: json.loads(c.get("bfa_rigging_bones", "[]")) for c in AD.asset_colls(rig)}
    rec["assets"] = list(names)
    rec["bound"] = {o.name[-28:]: sum(1 for g in o.vertex_groups if g.name.startswith("DEF-")) for o in bpy.context.scene.objects
                    if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)}
    f = follow_report(rig, names)
    rec["pieces"] = len(f)
    rec["stay"] = [x for x in f if x["follows"] < 0.5]
    # per object: how many of its vertices lie along a built limb (within a tenth of its length), and whether the object follows the rig there
    M = rig.matrix_world
    near_of = {}
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or not o.visible_get():
            continue
        co = coords(o)
        hit = np.zeros(len(co), bool)
        for label, ns in names.items():
            segs = [(np.array(M @ rig.data.bones[n].head_local), np.array(M @ rig.data.bones[n].tail_local)) for n in ns if rig.data.bones.get(n) and rig.data.bones[n].use_deform]
            length = sum(np.linalg.norm(b - a) for a, b in segs)
            for a, b in segs:
                ab = b - a
                t = np.clip((co - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
                hit |= np.linalg.norm(co - a - t[:, None] * ab, axis=1) < 0.06 * length
        if hit.sum():
            deform = {g.index for g in o.vertex_groups if g.name in rig.data.bones}
            w = [any(g.group in deform and g.weight > 0.01 for g in o.data.vertices[int(i)].groups) for i in np.nonzero(hit)[0]]
            rec.setdefault("along", {})[o.name[-28:]] = (int(hit.sum()), len(co), 1.0 if (o.parent == rig and o.parent_type == 'BONE') else round(float(np.mean(w)), 2), o.parent_type if o.parent else None)
    print("CHAR", json.dumps(rec), flush=True)
    # Remove of every asset: the meshes as before
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    tool.sync(force=True)
    for _n in range(4):
        built = [p for p in AD.parts() if p["kind"] == "built"]
        if not built:
            break
        AD.select(built[-1]["uid"])
        bpy.ops.bfa_rig.asset_remove()
        tool.sync(force=True)
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    after = state_()
    print("REMOVE", sid, "same" if after == before else "DIFFERS", [x for x in zip(before, after) if x[0] != x[1]][:3], flush=True)
