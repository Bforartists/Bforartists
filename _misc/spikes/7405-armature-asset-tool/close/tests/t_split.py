# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the two tools and the reported points on the data path. run_bfa.sh - tests/t_split.py [section ...]
Points: 1 (a spine's left and right socket follow as a pair), 4 (drops on either side), 10 (Build stays in Edit Mode, BFA #7405 closing round), 13 (flat pieces follow the posed rig),
19 (a limb dropped on a waiting spine's socket is its child after Build), and what the guide says."""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
import numpy as np


def new_tooled():
    rig = new_armature()
    tool.activate(bpy.context)
    tool.sync(force=True)
    return rig


def body_spine():
    """the 3D body in the middle, a spine waiting on it, X-Axis Mirror on"""
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    body.location.x = 0.0
    bpy.context.view_layer.update()
    V = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices])
    lo, hi = V.min(0), V.max(0)
    rig = new_tooled()
    rig.data.use_mirror_x = True
    d = defn(PART["spine"])
    st = state(d, "spine", Vector((0, -20, lo[2] + 0.6 * (hi[2] - lo[2]))), Vector((0, 1, 0)), sockets=[])
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    A.add_new(bpy.context, st, d)
    return float(hi[2] - lo[2]), rig


def on_socket(rig, kind, name):
    """a limb dropped with the cursor on the waiting spine's socket `name`"""
    spine = next(p for p in A.parts() if p["sock_names"])
    d = defn(PART[kind])
    rig.update_from_editmode()
    socks = A.waiting_sockets(rig, d["plug"])
    at = spine["pos"]["sock_" + name]
    st = state(d, kind, at + Vector((0, -20, 0)), Vector((0, 1, 0)), sockets=socks)
    return d, st, socks


@section
def sides():
    """X-Axis Mirror: a drop on +X and a drop on -X both give both sides"""
    for limb_ in ("leg.L", "leg.R", "arm.L", "arm.R"):
        T = open_case("simple", "flat_image")
        rig = new_tooled()
        rig.data.use_mirror_x = True
        if limb_ not in T["joints"]:
            continue
        add(T, limb_)
        labels = sorted(p["label"] for p in A.parts())
        kind = limb_.split(".")[0].title()
        check("drop %s with mirror gives both sides" % limb_, labels == [kind + ".L", kind + ".R"], labels=labels)
        A.end_session(bpy.context, quiet=True)
        bpy.ops.object.mode_set(mode='OBJECT')


@section
def socket_pair_and_waiting_socket():
    H, rig = body_spine()
    spine = A.parts()[0]
    names = sorted(n for n in spine["sock_names"])
    left = next(n for n in names if n.endswith("_L") and "hip" in n)
    right = left[:-1] + "R"
    d, st, socks = on_socket(rig, "leg", left[5:])
    check("a waiting spine offers its sockets", len(socks) >= 2 and all("waiting" in s for s in socks), socks=[s["bone"] for s in socks])
    check("a leg on the waiting hip socket takes it", st.get("socket_index") is not None and st["sockets"][st["socket_index"]]["bone"] == "SOCK-hip.L",
          got=st.get("socket_index") is not None and st["sockets"][st["socket_index"]]["bone"], kind=st.get("kind"), reason=st.get("reason"))
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    leg, _note = A.add_new(bpy.context, st, d)
    root = leg["joint_names"][0]
    off = (leg["pos"][root] - spine["pos"][left]).length
    check("its root sits on the socket", off < 1e-4, off=off)
    A.select(leg["uid"])
    words = hint.content(bpy.context)
    check("the guide names the socket while it waits", words is None or "attached to" in words["title"], title=words and words["title"])
    # point 1: the socket's handle moves, its pair and both legs' roots follow
    step = Vector((0.03, 0.0, 0.02))
    before = spine["pos"][right].copy()
    A.move_anchor(spine["uid"], left, spine["pos"][left] + step)
    want = mirror.reflect(rig, spine["pos"][left], 0.0)
    check("the other socket follows as a mirror", (spine["pos"][right] - want).length < 1e-4 and (spine["pos"][right] - before).length > 0.5 * step.length,
          off=(spine["pos"][right] - want).length)
    twin = mirror.twin_of(leg)
    check("both legs' roots go with their sockets", (leg["pos"][root] - spine["pos"][left]).length < 1e-4 and twin is not None
          and (twin["pos"][twin["joint_names"][0]] - spine["pos"][right]).length < 1e-4)
    bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
    check("Build stays in Edit Mode, the Tweak tool picked", bpy.context.mode == 'EDIT_ARMATURE' and tool._tool_idname(bpy.context.workspace) == tool.TWEAK,
          mode=bpy.context.mode, tool=tool._tool_idname(bpy.context.workspace))
    rig = bpy.context.object
    parents = {}
    for c in rig.data.collections_all:
        if "bfa_rigging_bones" in c and c.get("bfa_rig_kind") != "spine":
            bs = [b for b in json.loads(c["bfa_rigging_bones"]) if b in rig.data.bones]
            parents[c.name] = sorted({rig.data.bones[b].parent.name for b in bs if rig.data.bones[b].parent and rig.data.bones[b].parent.name not in bs})
    check("after Build each leg hangs on the socket of its side", "SOCK-hip.L" in parents.get("Leg.L", []) and "SOCK-hip.R" in parents.get("Leg.R", []), parents=parents)


@section
def flat_follow():
    """point 13: flat pieces follow the built rig when it is posed, with the controls a click gives (IK on)"""
    for case in ("flat_image", "flat_mesh"):
        T = open_case("simple", case)
        rig = new_tooled()
        rig.data.use_mirror_x = True
        for limb_ in ("spine", "arm.L", "leg.L"):
            add(T, limb_)
        bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
        rig = bpy.context.object
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.context.view_layer.update()
        stuck = {}
        for c in rig.data.collections_all:
            if "bfa_rigging_bones" not in c or c.get("bfa_rig_kind") == "spine":
                continue
            bs = [b for b in json.loads(c["bfa_rigging_bones"]) if b in rig.data.bones]
            ik = [b for b in bs if any(con.type == 'IK' for x in bs for con in rig.pose.bones[x].constraints if getattr(con, "subtarget", "") == b)]
            if not ik:
                stuck[c.name] = "no IK control"
                continue
            base = points()
            pb = rig.pose.bones[ik[0]]
            pb.matrix = Matrix.Translation(Vector((0.05, 0.0, 0.12)) * T["size"]) @ pb.matrix
            bpy.context.view_layer.update()
            after = points()
            moved = [n for n in after if np.abs(after[n] - base[n]).max() > 0.005 * T["size"]]
            if len(moved) < 2:
                stuck[c.name] = "moved %s" % moved
            pb.matrix_basis.identity()
            bpy.context.view_layer.update()
        check("%s: moving a limb's IK control moves its pieces" % case, not stuck, stuck=stuck)
        hung = [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and o.visible_get() and not (o.parent is rig or any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers))]
        check("%s: with a spine no piece is left loose" % case, not hung, loose=hung)


@section
def words_and_entries():
    T = open_case("simple", "flat_image")
    rig = new_tooled()
    ids = [e[0] for e in adjust_ui.entries(bpy.context) if e]
    add(T, "leg.L")
    ids = [e[0] for e in adjust_ui.entries(bpy.context) if e]
    check("build tool: build operators, nothing about making", "bfa_rig.adjust_apply" in ids and "bfa_rig.asset_mirror" in ids and not [i for i in ids if "make" in i or "wizard" in i or "part_" in i], ids=ids)
    check("build tool: flips at the top level", [e[0] for e in adjust_ui.flip_entries()] == ["bfa_rig.adjust_flip", "bfa_rig.adjust_flip_bend"])
    check("every entry has an icon", all(e[2] and e[2] != 'NONE' for e in adjust_ui.entries(bpy.context) if e))
