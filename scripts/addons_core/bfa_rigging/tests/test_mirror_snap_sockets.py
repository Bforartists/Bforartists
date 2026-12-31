# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
X-Axis Mirror, Mirror to Other Side, snapping and sockets (#7201). Guards: a drop on either side gives both sides; the
other limb is fitted to the model when it stands beside the armature's middle or is turned against it, and nothing is
left in the air where the model has no limb; handles and sockets follow as pairs; the built bones match on both sides,
names and rolls as the program's own Symmetrize gives them, also on moved, turned and scaled bodies; the weights of one
side stay on it; a limb on a spine's socket becomes its child; a dragged handle snaps as the Snap toggle, Ctrl and the
program's snap settings say. The drags are made on a stand-in of a 3D view; the pointer itself needs a window.

    bforartists -b --factory-startup --python-exit-code 1 --python test_mirror_snap_sockets.py
"""

import contextlib
import io
import json
import math
import os
import sys
import types

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_test
import kit_tool as kit
from kit_tool import check, section
import rebend_kit as R

import bmesh
import bpy
import numpy as np
from bl_ui import space_view3d
from bpy_extras import view3d_utils
from mathutils import Euler, Matrix, Vector

from bfa_rigging import session as A
from bfa_rigging import tool_ui, drop, editor, entry, keep, limb, mirror


def put(kind, origin, direction=Vector((0, 1, 0)), sockets=()):
    d = kit.definition(kind)
    st = kit.state(d, kind, origin, direction, sockets=list(sockets))
    if st.get("kind") != "ok":
        return None, st.get("reason")
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    return A.add_new(bpy.context, st, d)


def arm_names():
    return sorted(c.name for c in A.asset_colls(bpy.context.edit_object))


# --------------------------------------------------------------------------------------------- one drop, both sides
@section
def sides():
    """X-Axis Mirror: a drop on +X and a drop on -X both give both sides"""
    for kind, side in (("leg", "L"), ("leg", "R"), ("arm", "L"), ("arm", "R")):
        kit.open_body3d()
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        kit.add(kind, side)
        name = kind.title()
        check("drop %s.%s with mirror gives both sides" % (kind, side), kit.labels() == [name + ".L", name + ".R"],
              labels=kit.labels())


@section
def mirrored_pair():
    """a handle moved on one side, remove, Ctrl Z and Build of a mirrored pair"""
    kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    kit.add("spine")
    p, note = kit.add("leg", "L")
    legs = [q for q in A.pending_new() if q["variant"] == "leg"]
    check("mirror adds the other side", len(legs) == 2 and {q.get("side") for q in legs} == {"L", "R"},
          parts=kit.labels(), note=note)
    a, b = legs
    n = a["joint_names"][1]
    x0 = b["pos"][n].copy()
    A.push_history()
    A.move_anchor(a["uid"], n, a["pos"][n] + Vector((0.02, 0, 0)))
    check("mirrored edit", abs((b["pos"][n] - x0).x + 0.02) < 2e-3, d=tuple(round(v, 4) for v in b["pos"][n] - x0))
    A.remove_new(a["uid"])
    check("remove removes both", not [q for q in A.pending_new() if q["variant"] == "leg"], parts=kit.labels())
    A.history_undo()
    check("ctrl z brings both back", len([q for q in A.pending_new() if q["variant"] == "leg"]) == 2)
    words = kit.build_all()
    rig = bpy.context.edit_object
    check("mirrored build", len(A.asset_colls(rig)) == 3, words=words,
          names=sorted(c.name for c in A.asset_colls(rig)))


@section
def two_legs():
    kit.open_body3d()
    kit.new_armature()
    kit.add("leg", "L")
    kit.add("leg", "R")
    got = [q.get("side") for q in A.pending_new()]
    check("two legs: one L one R", sorted(got) == ["L", "R"], sides=got, parts=kit.labels())
    kit.build_all()
    thighs = sorted(b.name for b in bpy.context.edit_object.data.edit_bones if "thigh" in b.name)
    check("no .001 names", bool(thighs) and not [n for n in thighs if n.endswith(".001")], names=thighs[:8])


@section
def mirror_to_other_side():
    kit.open_body3d()
    kit.new_armature()
    kit.add("leg", "L")
    kit.build_op()
    kit.back_to_edit()
    p = next(x for x in A.parts() if x["kind"] == "built")
    A.select(p["uid"])
    check("Mirror to Other Side is offered", bpy.ops.bfa_rig.asset_mirror.poll())
    bpy.ops.bfa_rig.asset_mirror()
    waiting = [q["label"] for q in A.pending_new()]
    check("a mirror of a built asset waits for Build", waiting == ["Leg.R"], waiting=waiting)
    A.select(p["uid"])
    check("greyed once the other side is there", not bpy.ops.bfa_rig.asset_mirror.poll())
    kit.build_op()
    kit.back_to_edit()
    rig = bpy.context.edit_object
    check("Mirror to Other Side", arm_names() == ["Leg.L", "Leg.R"], colls=arm_names())


# --------------------------------------------------------------------------------------------- remove
def built_pair(mirrored):
    kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    kit.add("arm", "L")
    kit.build_op()
    kit.back_to_edit()
    rig = bpy.context.edit_object
    rig.data.use_mirror_x = mirrored
    A.select(next(p for p in A.parts() if p["label"] == "Arm.L")["uid"])
    return rig


@section
def remove_one_side_and_both():
    built_pair(True)
    bpy.ops.bfa_rig.asset_remove()
    rig = bpy.context.edit_object
    left = [b.name for b in rig.data.edit_bones if b.name.endswith((".L", ".R"))]
    check("mirror on: Remove takes both sides", arm_names() == [] and not left, colls=arm_names(),
          bones=left[:6])
    built_pair(False)
    bpy.ops.bfa_rig.asset_remove()
    rig = bpy.context.edit_object
    names = [b.name for b in rig.data.edit_bones]
    check("mirror off: Remove takes one side", arm_names() == ["Arm.R"]
          and not [n for n in names if n.endswith(".L")] and [n for n in names if n.endswith(".R")],
          colls=arm_names())
    A.select(next(p for p in A.parts())["uid"])
    bpy.ops.bfa_rig.asset_remove()
    rig = bpy.context.edit_object
    left = sorted(k for k in rig.data.keys() if k.startswith("bfa_rig_trunk"))
    check("then the other: no asset, no leftover", arm_names() == [] and not left, keys=left)


# --------------------------------------------------------------------------------------------- beside the middle, turned
def placed(loc=(0, 0, 0), rot=0.0, scale=(1.0, 1.0, 1.0), shift=0.0):
    """the test body moved, turned about Z and scaled as an object; shift: the mesh itself moved off its origin"""
    b = kit.open_body3d(centre=False)
    V = kit.body_points()
    cx = (V[:, 0].min() + V[:, 0].max()) / 2
    b.data.transform(Matrix.Translation((shift, 0, 0)) @ Matrix.Translation((-cx, 0, 0)) @ b.matrix_world)
    b.matrix_world = Matrix.LocRotScale(Vector(loc), Euler((0, 0, rot)), Vector(scale))
    bpy.context.view_layer.update()
    return b


def drop_on_side(b, kind, sx, shift=0.0):
    """a drop on the limb on side sx of the body, from its front, wherever it stands"""
    V = np.array([tuple(v.co) for v in b.data.vertices])
    V[:, 0] -= shift
    H = V[:, 2].max() - V[:, 2].min()
    if kind == "arm":
        s = V[np.abs(V[:, 0] - sx * 0.27 * H) < 0.015 * H]
        p = Vector((sx * 0.27 * H + shift, 0, float((s[:, 2].min() + s[:, 2].max()) / 2)))
    else:
        p = Vector((sx * 0.06 * H + shift, 0, V[:, 2].min() + 0.3 * H))
    o = b.matrix_world @ (p + Vector((0, -5 * H, 0)))
    d = (b.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
    rig = bpy.context.edit_object
    dd = kit.definition(kind)
    return put(kind, o, d, kit.sockets_of(rig, dd))


def inside_share(b, points):
    """how far the points (world) are from the body's surface, the farthest of them, in units of the body"""
    inv = b.matrix_world.inverted()
    V = np.array([tuple(v.co) for v in b.data.vertices])
    return max(float(np.linalg.norm(V - np.array(tuple(inv @ q)), axis=1).min()) for q in points)


@section
def beside_the_middle_and_turned():
    """the armature stays at the origin and unturned; the body moves and turns: the other limb must be the fitted one,
    never the same side twice"""
    for label, kw in (("0.5 m beside", dict(loc=(0.5, 0, 0))), ("2 m beside", dict(loc=(2.0, 0, 0))),
                      ("2 m to the other side", dict(loc=(-2.0, 0, 0))), ("turned 20 degrees", dict(rot=20)),
                      ("turned -20 degrees", dict(rot=-20)), ("0.5 m beside and turned", dict(loc=(0.5, 0, 0), rot=20)),
                      ("2 m beside and turned", dict(loc=(2.0, 0, 0), rot=20))):
        kw = dict(kw, rot=math.radians(kw.get("rot", 0)))
        for kind in ("arm", "leg"):
            for sx in (1, -1):
                tag = "%s, %s on side %+d" % (label, kind, sx)
                b = placed(**kw)
                rig = kit.new_armature()
                rig.data.use_mirror_x = True
                p, note = drop_on_side(b, kind, sx)
                q = mirror.twin_of(p) if p is not None else None
                if q is None:
                    check(tag, False, note=note)
                    continue
                inv = b.matrix_world.inverted()
                xp = [(inv @ p["pos"][n]).x for n in p["joint_names"]]
                xq = [(inv @ q["pos"][n]).x for n in q["joint_names"]]
                far = max((Vector((-v.x, v.y, v.z)) - inv @ q["pos"][n]).length
                          for n, v in ((n, inv @ p["pos"][n]) for n in p["joint_names"]))
                other = all(x * sx > 0 for x in xp) and all(x * sx < 0 for x in xq)
                check(tag + ": the limb of the other side", other and far < 0.02 and q["side"] != p["side"],
                      far_m=round(far, 4), x=[round(v, 3) for v in xq], note=note)


@section
def built_off_the_middle_pair_again():
    """a pair fitted on a turned body is a pair again after Build, and its handles follow by as much"""
    b = placed(loc=(0.5, 0, 0), rot=math.radians(20))
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    drop_on_side(b, "arm", 1)
    kit.build_all()
    kit.back_to_edit()
    ps = [x for x in A.parts() if x["kind"] == "built"]
    p = next((x for x in ps if x["side"] == "L"), None)
    q = mirror.twin_of(p)
    if q is None:
        check("turned body: built, still a pair", False, parts=[(x["label"], x["side"]) for x in ps])
        return
    n = p["joint_names"][1]
    a = q["pos"][n].copy()
    move = Vector((0.01, -0.02, 0))
    A.move_anchor(p["uid"], n, p["pos"][n] + move)
    off = (q["pos"][n] - a - model_mirrored(b, move)).length
    check("turned body: built, the twin follows by as much", off < 1e-4, off_mm=round(off * 1000, 2))


def model_mirrored(b, move):
    """a world move as the model's own middle plane mirrors it, however the object is turned"""
    turn = b.matrix_world.to_quaternion()
    v = turn.inverted() @ move
    v.x = -v.x
    return turn @ v


def twin_follows(b, p, q, joint=1, out=None):
    """drags the handle `joint` of p 50 mm outward and a little up and forward -> how far (m) the twin's move is from
    the mirror of it in the frame of the body `b`"""
    n = p["joint_names"][joint]
    side = 1.0 if (b.matrix_world.inverted() @ p["pos"][n]).x > 0 else -1.0
    move = b.matrix_world.to_quaternion() @ Vector((0.05 * side, -0.01, 0.02))
    was_p, was_q = p["pos"][n].copy(), q["pos"][n].copy()
    A.move_anchor(p["uid"], n, was_p + move)
    off = (q["pos"][n] - was_q - model_mirrored(b, move)).length
    A.move_anchor(p["uid"], n, was_p)
    return max(off, (q["pos"][n] - was_q).length)


def reopened(name):
    path = os.path.join(kit.TMP, name + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    kit.open_file(path)
    if bpy.context.mode != 'EDIT_ARMATURE':
        bpy.context.view_layer.objects.active = next(x for x in bpy.data.objects if x.type == 'ARMATURE')
        bpy.ops.object.mode_set(mode='EDIT')
    kit.tool_on()


def pair_of(kind="waiting"):
    ps = A.pending_new() if kind == "waiting" else [x for x in A.parts() if x["kind"] == "built"]
    p = next((x for x in ps if x["side"] == "L"), None)
    return p, mirror.twin_of(p)


@section
def turned_body_drag():
    """the twin mirrors a drag across the model's own middle plane: waiting, saved and opened, after the mesh was moved,
    built, and built then saved and opened"""
    for deg, loc in ((0, (0, 0, 0)), (20, (0, 0, 0)), (45, (0, 0, 0)), (90, (0, 0, 0)), (-30, (0, 0, 0)),
                     (45, (0.5, 0.3, 0))):
        tag = "turned %d%s" % (deg, " and moved aside" if any(loc) else "")
        b = placed(loc=loc, rot=math.radians(deg))
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        drop_on_side(b, "arm", 1)
        p, q = pair_of()
        if q is None:
            check(tag + ": a pair", False, parts=kit.labels())
            continue

        def follows(state, b, p, q):
            off = max(twin_follows(b, p, q, j) for j in (1, 2))
            back = max(twin_follows(b, q, p, j) for j in (1, 2))
            check("%s, %s: the twin moves as the model's mirror" % (tag, state), off < 1e-4 and back < 1e-4,
                  off_mm=round(off * 1000, 2), back_mm=round(back * 1000, 2))

        follows("waiting", b, p, q)
        check(tag + ": a mirror is stored only for a turned model", ("across" in p) == ("across" in q) == bool(deg))
        keep.write(rig)
        reopened("turned_waiting")
        b = kit.body()
        follows("saved and opened", b, *pair_of())
        kit.build_all()
        kit.back_to_edit()
        follows("built", b, *pair_of("built"))
        check(tag + ": built, the collections hold a mirror only for a turned model",
              ["bfa_rigging_mirror" in c for c in A.asset_colls(bpy.context.edit_object)] == [bool(deg)] * 2)
        reopened("turned_built")
        b = kit.body()
        follows("built, saved and opened", b, *pair_of("built"))


@section
def turned_body_mesh_moved_and_older_file():
    """the pair's mirror does not move with the mesh; a pair with nothing stored behaves as before: the armature's X"""
    b = placed(rot=math.radians(45))
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    drop_on_side(b, "arm", 1)
    p, q = pair_of()
    turn = b.matrix_world.to_quaternion()
    b.rotation_euler.z, b.location.x = 0.0, 1.0
    bpy.context.view_layer.update()
    n = p["joint_names"][1]
    was = q["pos"][n].copy()
    move = turn @ Vector((0.05, 0, 0))
    A.move_anchor(p["uid"], n, p["pos"][n] + move)
    off = (q["pos"][n] - was - turn @ Vector((-0.05, 0, 0))).length
    check("the mesh turned back and moved: the waiting pair keeps its mirror", off < 1e-4, off_mm=off * 1000)
    b.rotation_euler.z, b.location.x = math.radians(45), 0.0
    bpy.context.view_layer.update()
    kit.build_all()
    kit.back_to_edit()
    b.location.x = 1.0
    bpy.context.view_layer.update()
    A.ADJ["parts"] = []
    A.sync_built(bpy.context, bpy.context.edit_object)
    p, q = pair_of("built")
    check("the mesh moved after Build: read again, still a pair with its mirror", q is not None and "across" in p)
    for c in A.asset_colls(bpy.context.edit_object):
        c.pop("bfa_rigging_mirror", None)
    b.location.x = 0.0
    bpy.context.view_layer.update()
    reopened("older_built")
    p, q = pair_of("built")
    n = p["joint_names"][1]
    was = q["pos"][n].copy()
    A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.05, 0, 0)))
    off = (q["pos"][n] - was - Vector((-0.05, 0, 0))).length
    check("an older file, nothing stored: built, the armature's mirror as before", off < 1e-4 and "across" not in p,
          off_mm=off * 1000)
    # a waiting pair of an older file
    b = placed(rot=math.radians(45))
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    drop_on_side(b, "arm", 1)
    for x in A.pending_new():
        x.pop("across", None)
    mirror._apart(rig, *pair_of())
    keep.write(rig)
    reopened("older_waiting")
    p, q = pair_of()
    n = p["joint_names"][1]
    was = q["pos"][n].copy()
    A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.05, 0, 0)))
    off = (q["pos"][n] - was - Vector((-0.05, 0, 0))).length
    check("an older file, nothing stored: waiting, the armature's mirror as before", off < 1e-4, off_mm=off * 1000)


@section
def turned_other_ways_to_a_pair():
    """Mirror to Other Side, two drops made a pair, Flip Root, a spine's sockets, a small turn, and an object turned
    over a mesh that stands straight"""
    for deg in (2, 45):
        b = placed(rot=math.radians(deg))
        rig = kit.new_armature()
        drop_on_side(b, "arm", 1)
        rig.data.use_mirror_x = True
        A.select(A.parts()[0]["uid"])
        bpy.ops.bfa_rig.asset_mirror()
        p, q = pair_of()
        off = twin_follows(b, p, q) if q else None
        check("turned %d, Mirror to Other Side: follows the model's mirror" % deg, q is not None and off < 1e-4,
              off=off, parts=kit.labels())
        A.flip_root(p)
        off = twin_follows(b, p, q) if q else None
        check("turned %d, after Flip Root too" % deg, q is not None and off < 1e-4, off=off)

        b = placed(rot=math.radians(deg))
        rig = kit.new_armature()
        drop_on_side(b, "arm", 1)
        drop_on_side(b, "arm", -1)
        kit.build_all()
        kit.back_to_edit()
        rig = bpy.context.edit_object
        rig.data.use_mirror_x = True
        A.ADJ["parts"] = []
        A.sync_built(bpy.context, rig)
        p, q = pair_of("built")
        off = twin_follows(b, p, q) if q else None
        check("turned %d, dropped one by one and built: a pair in the model's mirror" % deg,
              q is not None and off < 1e-4, off=off, parts=kit.labels())

        b = placed(rot=math.radians(deg))
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        put("spine", b.matrix_world @ Vector((0, -20, 1.1)), b.matrix_world.to_quaternion() @ Vector((0, 1, 0)))
        p = A.parts()[0]
        n, m = [next(x for x in p["sock_names"] if "hip" in x and x.endswith(e)) for e in ("_L", "_R")]
        was = p["pos"][m].copy()
        move = b.matrix_world.to_quaternion() @ Vector((0.05, -0.01, 0.02))
        A.move_anchor(p["uid"], n, p["pos"][n] + move)
        off = (p["pos"][m] - was - model_mirrored(b, move)).length
        check("turned %d, a spine's sockets follow in the model's mirror" % deg, off < 2e-3, off_mm=off * 1000)

    # the mesh data turned back under a turned object: it stands straight, and the armature's X stays the mirror
    b = placed()
    b.data.transform(Matrix.Rotation(math.radians(-90), 4, 'Z'))
    b.matrix_world = Matrix.Rotation(math.radians(90), 4, 'Z')
    bpy.context.view_layer.update()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    V = kit.body_points()
    s = V[np.abs(V[:, 0] - 0.486) < 0.027]
    p, note = put("arm", Vector((0.486, -20, float((s[:, 2].min() + s[:, 2].max()) / 2))))
    q = mirror.twin_of(p) if p else None
    off = max((mirror.reflect(rig, p["pos"][n]) - q["pos"][n]).length for n in p["joint_names"]) if q else None
    check("object turned, mesh straight: the armature's mirror", q is not None and "across" not in p and off < 0.02,
          off=off, note=note)


@section
def limb_of_its_own_object():
    """a figure of separate objects whose thigh leans: the object holds one limb, so nothing is mirrored onto that same
    limb about the middle of its box"""
    for deg in (0, 5, 20):
        b = kit.open_body3d()
        me = bpy.data.meshes.new("thigh")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.13, 0.13, 0.42, 1.0)))
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
        bm.to_mesh(me)
        bm.free()
        bpy.data.objects.remove(b)
        for side in (1, -1):
            o = bpy.data.objects.new("thigh", me)
            lean = Matrix.Rotation(math.radians(side * deg), 4, 'Z')
            o.matrix_world = Matrix.Translation((side * 0.1, 0, 0.68)) @ lean
            bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        p, note = put("leg", Vector((0.1, -20, 0.6)))
        q = mirror.twin_of(p) if p else None
        check("a thigh of its own, leaning %d: no twin on the thigh itself" % deg, p is not None and q is None,
              note=note)
        pts = [p["pos"][n] for n in p["joint_names"]] if p else []
        got = mirror.preview_points(bpy.context, rig, mirror._meshes_of(p), pts, p["radius"]) if p else []
        check("a thigh of its own, leaning %d: the preview is not on it either" % deg, bool(got)
              and min((a - c).length for a, c in zip(got, pts)) > 0.1)


@section
def turned_body_preview():
    """the drop preview shows the other side where the drop puts it"""
    for deg in (20, 45, 90, -30):
        b = placed(loc=(0.5, 0.3, 0), rot=math.radians(deg))
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        drop_on_side(b, "arm", 1)
        p, q = pair_of()
        got = mirror.preview_points(bpy.context, rig, [b], [p["pos"][n] for n in p["joint_names"]], p["radius"])
        off = max((a - q["pos"][n]).length for a, n in zip(got, q["joint_names"]))
        check("turned %d: the preview shows the other arm" % deg, off < 0.03, off=off)


# ------------------------------------------------------------------------------------- a figure of separate objects
def capsule(name, a, b, ra, rb, rings=24, segs=20):
    """a closed tube from a to b with round ends, an object of its own"""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    length = (b - a).length
    ends = (0.15, 0.7, 1.2)
    rows = [(-ra * math.cos(t), ra * math.sin(t)) for t in ends]
    rows += [(length * i / rings, ra + (rb - ra) * i / rings) for i in range(rings + 1)]
    rows += [(length + rb * math.cos(t), rb * math.sin(t)) for t in reversed(ends)]
    angles = [2 * math.pi * k / segs for k in range(segs)]
    verts = [a + d * s + (u * math.cos(w) + v * math.sin(w)) * r for s, r in rows for w in angles]
    faces = [(i * segs + k, i * segs + (k + 1) % segs, (i + 1) * segs + (k + 1) % segs, (i + 1) * segs + k)
             for i in range(len(rows) - 1) for k in range(segs)]
    faces += [tuple(range(segs))[::-1], tuple(range((len(rows) - 1) * segs, len(rows) * segs))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def joined(*objs):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].select_set(False)
    return objs[0]


def jointed(loc=(0, 0, 0), rot=0.0, hang=0.0, split=False, one_arms=False, torso=True, second=0.0, arm=capsule):
    """a straight figure of separate objects facing -Y: torso, arms (split: upper arm and forearm), legs with feet.
    hang: degrees the arms hang down from a T pose; one_arms: both arms in one object; second: another such figure so
    far beside it; arm: what makes an arm's piece -> (objects by name, the figure's matrix)"""
    A.end_session(quiet=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit.forget()
    place = Matrix.LocRotScale(Vector(loc), Euler((0, 0, rot)), None)
    figures = []
    for shift in (0.0, second) if second else (0.0,):
        out = {}
        if torso:
            out["torso"] = capsule("torso", (0, 0, 1.0), (0, 0, 1.42), 0.15, 0.17)
        for s, side in ((1, "L"), (-1, "R")):
            top = Vector((s * 0.28, 0, 1.42))
            way = Matrix.Rotation(math.radians(s * hang), 3, 'Y') @ Vector((s, 0, 0))
            if split:
                out["upper_" + side] = arm("upper_" + side, top, top + way * 0.28, 0.055, 0.042)
                out["fore_" + side] = arm("fore_" + side, top + way * 0.33, top + way * 0.62, 0.042, 0.032)
            else:
                out["arm_" + side] = arm("arm_" + side, top, top + way * 0.6, 0.055, 0.032)
            leg = capsule("leg_" + side, (s * 0.11, 0, 0.9), (s * 0.11, 0, 0.09), 0.08, 0.045)
            foot = capsule("foot", (s * 0.11, 0.02, 0.05), (s * 0.11, -0.17, 0.045), 0.045, 0.035)
            out["leg_" + side] = joined(leg, foot)
        if one_arms:
            out["arms"] = joined(out.pop("arm_L"), out.pop("arm_R"))
        for o in out.values():
            o.matrix_world = Matrix.Translation((shift, 0, 0)) @ place
        figures.append(out)
    bpy.context.view_layer.update()
    return figures[0], place


def limb_drop(objs, place, kind, side):
    """X-Axis Mirror on, a drop from the front on the limb on the figure's side `side`"""
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    if kind == "leg":
        at = place @ Vector((side * 0.11, 0, 0.5))
    else:
        name = next((n for n in ("arms", "arm_" + "LR"[side < 0], "upper_" + "LR"[side < 0]) if n in objs))
        V = [objs[name].matrix_world @ v.co for v in objs[name].data.vertices]
        inv = place.inverted()
        V = [v for v in V if (inv @ v).x * side > 0]
        at = Vector([(max(v[k] for v in V) + min(v[k] for v in V)) / 2 for k in range(3)])
    d = place.to_3x3() @ Vector((0, 1, 0))
    return put(kind, at - d * 10.0, d, kit.sockets_of(rig, kit.definition(kind)))


def on_other_limb(tag, place, p, q):
    """the twin lies on the mirror limb of the figure, within 30 mm, and is the other side"""
    inv = place.inverted()

    def across(point):
        local = inv @ point
        local.x = -local.x
        return place @ local

    off = max((across(p["pos"][n]) - q["pos"][n]).length for n in p["joint_names"])
    check(tag + ": the twin is on the other limb", off < 0.03, off_mm=round(off * 1000, 1))
    check(tag + ": left and right", {p["side"], q["side"]} == {"L", "R"}, sides=(p["side"], q["side"]))
    # a limb read from its own object alone is named by the figure's middle (read as a group of objects, the drop
    # names it itself)
    if len(p.get("objs") or ()) == 1:
        check(tag + ": named by its side of the figure", ((inv @ p["pos"][p["joint_names"][0]]).x > 0)
              == (p["side"] == "L"), side=p["side"])


POSES = (("in the middle", {}), ("0.5 m beside", dict(loc=(0.5, 0, 0))),
         ("turned 30", dict(loc=(0.3, 0.2, 0), rot=math.radians(30))))


@section
def figure_of_separate_objects():
    for how, kw in (("arms level", {}), ("arms hanging 45", dict(hang=45)), ("split arms", dict(split=True, hang=45)),
                    ("arms in one object", dict(one_arms=True))):
        for pose, at in POSES:
            for kind in ("arm", "leg"):
                if kind == "leg" and how != "arms level":
                    continue
                for side in (1, -1):
                    tag = "%s, %s, %s %+d" % (how, pose, kind, side)
                    objs, place = jointed(**kw, **at)
                    p, note = limb_drop(objs, place, kind, side)
                    q = mirror.twin_of(p) if p else None
                    if q is None:
                        check(tag + ": both sides", False, note=note)
                        continue
                    on_other_limb(tag, place, p, q)
                    rig = bpy.context.edit_object
                    pts = [p["pos"][n] for n in p["joint_names"]]
                    got = mirror.preview_points(bpy.context, rig, mirror._meshes_of(p), pts, p["radius"])
                    off = max((a - q["pos"][n]).length for a, n in zip(got, q["joint_names"]))
                    check(tag + ": the preview shows that limb", off < 0.04, off_mm=round(off * 1000, 1))


@section
def figure_of_box_arms():
    """arms of square section, 70 mm wide: read along the arm, the twin on the other one"""
    for segs, caps in ((1, True), (2, True), (4, True), (8, True), (4, False)):
        def arm(name, a, b, _ra, _rb):
            return kit_test.box_bar(name, a, b, 0.07, segs=segs, caps=caps)

        for how, kw, length in (("box arms", dict(hang=45), 0.6), ("split box arms", dict(split=True, hang=45), 0.6)):
            # a turned figure is read through the group of its meshes, which is not what is tested here
            for pose, at in POSES[:2]:
                for side in (1, -1):
                    tag = "%s of %d segments%s, %s, %+d" % (how, segs, "" if caps else " without ends", pose, side)
                    objs, place = jointed(arm=arm, **kw, **at)
                    try:
                        p, note = limb_drop(objs, place, "arm", side)
                    except Exception as ex:
                        check(tag + ": dropped", False, err=repr(ex))
                        continue
                    if not check(tag + ": dropped", p is not None, note=note):
                        continue
                    got = (p["pos"][p["joint_names"][-1]] - p["pos"][p["joint_names"][0]]).length
                    check(tag + ": read along the arm", got > 0.85 * length, mm=round(got * 1000))
                    others = [x for x in A.pending_new() if x["uid"] != p["uid"]]
                    if check(tag + ": two sides", len(others) == 1, parts=kit.labels()):
                        on_other_limb(tag, place, p, others[0])


@section
def thin_open_box_arms():
    """arms of 30 mm without ends: the finer proxy of such a sheet is empty, the drop is made all the same"""
    def arm(name, a, b, _ra, _rb):
        return kit_test.box_bar(name, a, b, 0.03, segs=4, caps=False)

    for side in (1, -1):
        objs, place = jointed(arm=arm, hang=45)
        try:
            p, note = limb_drop(objs, place, "arm", side)
        except Exception as ex:
            p, note = None, repr(ex)
        check("thin box arm without ends, %+d: dropped" % side, p is not None, note=note)


@section
def figure_of_objects_beside_another():
    for pose, at in POSES[:2]:
        for kind in ("arm", "leg"):
            for side in (1, -1):
                objs, place = jointed(second=1.5, hang=45, **at)
                p, note = limb_drop(objs, place, kind, side)
                q = mirror.twin_of(p) if p else None
                tag = "a second figure 1.5 m beside, %s, %s %+d" % (pose, kind, side)
                if q is None:
                    check(tag + ": both sides", False, note=note)
                    continue
                on_other_limb(tag, place, p, q)


@section
def figure_of_objects_selected_or_parented():
    """the pieces told by the selection, or by the parent they share, with another figure in the same collection"""
    for how in ("selected", "parented"):
        for side in (1, -1):
            objs, place = jointed(loc=(0.5, 0, 0), hang=45, second=2.5)
            if how == "selected":
                for o in objs.values():
                    o.select_set(True)
            else:
                for name, o in objs.items():
                    if name != "torso":
                        o.parent = objs["torso"]
                        o.matrix_parent_inverse = objs["torso"].matrix_world.inverted()
                bpy.context.view_layer.update()
            p, note = limb_drop(objs, place, "arm", side)
            q = mirror.twin_of(p) if p else None
            tag = "pieces %s, arm %+d" % (how, side)
            if q is None:
                check(tag + ": both sides", False, note=note)
                continue
            on_other_limb(tag, place, p, q)
            check(tag + ": read from this figure's pieces", set(q["objs"]) <= {o.name for o in objs.values()},
                  objs=list(q["objs"]))


@section
def figure_of_objects_with_nothing_there():
    """the kit cannot tell, or nothing is there: one limb and the message it has for that, never a twin on the limb
    itself"""
    for pose, at in POSES:
        for how, kw, drop_side in (("one arm only", dict(hang=45), 1), ("no torso", dict(hang=45, torso=False), -1)):
            objs, place = jointed(**kw, **at)
            if how == "one arm only":
                bpy.data.objects.remove(objs.pop("arm_R"))
            p, note = limb_drop(objs, place, "arm", drop_side)
            q = mirror.twin_of(p) if p else None
            tag = "%s, %s" % (how, pose)
            if q is None:
                check(tag + ": single, and said", p is not None and ("no limb found on the other side" in note
                                                                    or "on the model's middle" in note), note=note)
                continue
            own = [p["pos"][n] for n in p["joint_names"]]
            apart = min((q["pos"][n] - x).length for n in q["joint_names"] for x in own)
            check(tag + ": the twin is not on the dropped limb", apart > 0.15, apart_mm=round(apart * 1000), note=note)


@section
def figure_of_objects_one_arm_at_the_torso():
    """an arm that touches the torso is read together with it: with nothing on the other side no twin is made"""
    for pose, at in POSES:
        for drop_side in (1, -1):
            objs, place = jointed(**at)
            side, gone = ("L", "arm_R") if drop_side > 0 else ("R", "arm_L")
            bpy.data.objects.remove(objs.pop(gone))
            arm = objs["arm_" + side]
            arm.matrix_world = arm.matrix_world @ Matrix.Translation((-0.09 * drop_side, 0, 0))
            bpy.context.view_layer.update()
            p, note = limb_drop(objs, place, "arm", drop_side)
            check("one arm %+d at the torso, %s: single, and said" % (drop_side, pose), p is not None
                  and mirror.twin_of(p) is None and "no limb found on the other side" in note, note=note)


@section
def one_mesh_with_a_detailed_head_and_shoes():
    """a character in one mesh whose head and feet hold most of its vertices is no limb of a figure of pieces"""
    for pose, at in POSES:
        for kind in ("arm", "leg"):
            for side in (1, -1):
                objs, place = jointed(hang=45)
                parts = list(objs.values()) + [capsule("head", (0, 0, 1.68), (0, 0, 1.8), 0.09, 0.1, 200, 64)]
                parts += [capsule("shoulder", (s * 0.1, 0, 1.42), (s * 0.3, 0, 1.42), 0.06, 0.055) for s in (1, -1)]
                parts += [capsule("shoe", (s * 0.11, 0, 0.05), (s * 0.11, -0.17, 0.05), 0.05, 0.04, 100, 64)
                          for s in (1, -1)]
                body = joined(*parts)
                body.matrix_world = Matrix.LocRotScale(Vector(at.get("loc", (0, 0, 0))),
                                                       Euler((0, 0, at.get("rot", 0.0))), None)
                place = body.matrix_world.copy()
                bpy.context.view_layer.update()
                rig = kit.new_armature()
                rig.data.use_mirror_x = True
                mid = Vector((side * 0.49, 0, 1.21)) if kind == "arm" else Vector((side * 0.11, 0, 0.5))
                d = place.to_3x3() @ Vector((0, 1, 0))
                p, note = put(kind, place @ mid - d * 10.0, d, kit.sockets_of(rig, kit.definition(kind)))
                q = mirror.twin_of(p) if p else None
                tag = "one mesh, detailed head and shoes, %s, %s %+d" % (pose, kind, side)
                check(tag + ": not a piece", p is not None and mirror._figure(
                    bpy.context, rig, mirror._meshes_of(p), [p["pos"][n] for n in p["joint_names"]]) is None)
                if q is None:
                    check(tag + ": both sides", False, note=note)
                    continue
                on_other_limb(tag, place, p, q)


@section
def one_mesh_with_separate_boots():
    """boots of their own over the legs of a character in one mesh do not make the legs pieces of a figure"""
    for pose, at in POSES:
        for side in (1, -1):
            objs, place = jointed(**at)
            body = joined(*objs.values(), *[capsule("shoulder", (s * 0.1, 0, 1.42), (s * 0.3, 0, 1.42), 0.06, 0.055)
                                            for s in (1, -1)])
            for s in (1, -1):
                boot = capsule("boot", (s * 0.11, 0, 0.62), (s * 0.11, 0, 0.09), 0.08, 0.06)
                foot = capsule("foot", (s * 0.11, 0.02, 0.05), (s * 0.11, -0.17, 0.045), 0.055, 0.045)
                joined(boot, foot).matrix_world = place
            bpy.context.view_layer.update()
            p, note = limb_drop(dict(body=body), place, "leg", side)
            tag = "one mesh, separate boots, %s, leg %+d" % (pose, side)
            check(tag + ": read with the boots", p is not None and len(p["objs"]) > 1, objs=p and list(p["objs"]))
            check(tag + ": not a piece", p is not None and mirror._figure(
                bpy.context, bpy.context.edit_object, mirror._meshes_of(p),
                [p["pos"][n] for n in p["joint_names"]]) is None, note=note)


@section
def arms_alone_in_one_object():
    """a pair of arms without a body, in one object: its own box tells the middle, as for a character in one mesh"""
    for pose, at in POSES:
        for side in (1, -1):
            objs, place = jointed(one_arms=True, torso=False, **at)
            for name in ("leg_L", "leg_R"):
                bpy.data.objects.remove(objs.pop(name))
            p, note = limb_drop(objs, place, "arm", side)
            q = mirror.twin_of(p) if p else None
            tag = "arms alone, %s, arm %+d" % (pose, side)
            if q is None:
                check(tag + ": both sides", False, note=note)
                continue
            inv = place.inverted()
            a, b = (inv @ x["pos"][x["joint_names"][0]] for x in (p, q))
            check(tag + ": the twin is on the other arm", abs(a.x + b.x) < 0.03 and a.x * side > 0.2, a=a.x, b=b.x)


@section
def figure_of_objects_built_and_read_again():
    """after Build the pair is still a pair, and Mirror to Other Side finds the other limb"""
    for pose, at in POSES[:2]:
        objs, place = jointed(hang=45, **at)
        p, _note = limb_drop(objs, place, "arm", 1)
        A.apply(bpy.context)
        built = [x for x in A.parts() if x["kind"] == "built"]
        check("built, %s: still a pair" % pose, len(built) == 2 and all(mirror.twin_of(x) for x in built),
              parts=[(x["label"], x.get("twin")) for x in built])
        objs, place = jointed(hang=45, **at)
        rig = kit.new_armature()
        d = place.to_3x3() @ Vector((0, 1, 0))
        V = [objs["arm_L"].matrix_world @ v.co for v in objs["arm_L"].data.vertices]
        mid = Vector([(max(v[k] for v in V) + min(v[k] for v in V)) / 2 for k in range(3)])
        p, _note = put("arm", mid - d * 10.0, d, kit.sockets_of(rig, kit.definition("arm")))
        A.apply(bpy.context)
        rig = bpy.context.edit_object
        rig.data.use_mirror_x = False
        done = next(x for x in A.parts() if x["kind"] == "built")
        q, note = mirror.partner_for(bpy.context, rig, done)
        check("Mirror to Other Side of a built arm, %s: the other arm" % pose, q is not None, note=note)
        if q is not None:
            on_other_limb("Mirror to Other Side, " + pose, place, done, q)


# --------------------------------------------------------------------------------- a pair of several objects, built
def hold_share(o):
    """how much of the object's weight is on the hold bone, 0 to 1"""
    hold = {g.index for g in o.vertex_groups if g.name.startswith("DEF-hold")}
    return sum(g.weight for v in o.data.vertices for g in v.groups if g.group in hold) / len(o.data.vertices)


def turned_fk(rig, objs, place, kind, side, names):
    """the upper arm or thigh of side `side` turned 50 degrees (FK) -> {object: each vertex's distance from a rigid
    turn with it}"""
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()
        if "ik" in pb.keys():
            pb["ik"] = 0.0
    rig.update_tag()
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    bpy.context.view_layer.update()
    mine = [n for n in names if n.endswith("_" + "LR"[side < 0])]
    was = kit.points()
    pb = rig.pose.bones["fk_%s.%s" % ("upper_arm" if kind == "arm" else "thigh", "LR"[side < 0])]
    head = rig.matrix_world @ pb.head
    axis = place.to_3x3() @ Vector((0, 1, 0) if kind == "arm" else (1, 0, 0))
    angle = math.radians(-50.0 * side if kind == "arm" else 50.0)
    turn = Matrix.Translation(head) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-head)
    pb.matrix = rig.matrix_world.inverted() @ turn @ rig.matrix_world @ pb.matrix
    bpy.context.view_layer.update()
    now = kit.points()
    pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()

    return {n: np.array([(Vector(a) - turn @ Vector(b)).length for a, b in zip(now[n], was[n])]) for n in mine}


BUILT_FIGURES = (("arms", "arm", dict(hang=45), ("arm_L", "arm_R")),
                 ("split arms", "arm", dict(split=True, hang=45), ("upper_L", "fore_L", "upper_R", "fore_R")),
                 ("legs", "leg", dict(), ("leg_L", "leg_R")))


@section
def figure_of_objects_built_posed():
    """both limbs of a figure of separate objects follow their bones alike, whichever was built first"""
    for how, kind, kw, names in BUILT_FIGURES:
        for pose, at in POSES[:2]:
            for side in (1, -1):
                tag = "%s posed, %s, first %+d" % (how, pose, side)
                objs, place = jointed(**kw, **at)
                p, note = limb_drop(objs, place, kind, side)
                if not check(tag + ": a pair waits", p is not None and mirror.twin_of(p) is not None, note=note):
                    continue
                A.apply(bpy.context)
                rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
                bpy.ops.object.mode_set(mode='OBJECT')
                share = {n: round(100 * hold_share(objs[n]), 2) for n in names}
                check(tag + ": little on the hold bone, alike on both sides", max(share.values()) < 2.0
                      and all(abs(v - share[n[:-1] + "R"]) < 0.5 for n, v in share.items() if n.endswith("L")),
                      percent=share)
                got = {}
                for one in (1, -1):
                    got.update(turned_fk(rig, objs, place, kind, one, names))
                worst = {n: round(1000 * float(v.max()), 2) for n, v in got.items()}
                mean = {n: round(1000 * float(v.mean()), 2) for n, v in got.items()}
                check(tag + ": every object follows its bones", max(worst.values()) < (15 if kind == "arm" else 45),
                      off_mm=worst)
                # the legs are copies moved aside, not mirror images: their feet are not weighted to the vertex alike
                within = 1.0 if kind == "arm" else 3.0
                check(tag + ": the two alike", all(abs(v[n] - v[n[:-1] + "R"]) < within for v in (worst, mean)
                                                   for n in v if n.endswith("L")), worst_mm=worst, mean_mm=mean)


@section
def figures_of_objects_little_held_back():
    """the second limb is not taken for the other side's: with a second figure in the same armature (the middle between
    the two is nobody's) and on a figure turned a quarter, where the armature's X does not part left and right"""
    for how, kind in (("arm", "arm"), ("leg", "leg")):
        objs, place = jointed(second=3.0, hang=45)
        limb_drop(objs, place, kind, 1)
        rig = bpy.context.edit_object
        mid = Vector((3.49, 0, 1.21) if kind == "arm" else (3.11, 0, 0.5))
        p, note = put(kind, mid - Vector((0, 10, 0)), sockets=kit.sockets_of(rig, kit.definition(kind)))
        if check("two figures, %s: two pairs wait" % how, p is not None and len(A.pending_new()) == 4, note=note):
            A.apply(bpy.context)
            share = {n: round(100 * hold_share(bpy.data.objects[n]), 2)
                     for n in (how + s + k for s in ("_L", "_R") for k in ("", ".001"))}
            check("two figures, %s: little on the hold bone" % how, max(share.values()) < 2.0, percent=share)
    objs, place = jointed(rot=math.radians(90))
    limb_drop(objs, place, "arm", 1)
    A.apply(bpy.context)
    share = {n: round(100 * hold_share(objs[n]), 2) for n in ("arm_L", "arm_R")}
    check("turned 90, arms: little on the hold bone", max(share.values()) < 2.0, percent=share)


@section
def limb_objects_told_by_their_surface():
    """a box leg, whose corners lie beyond the mask radius, is bound whole; an upper arm finely modelled in one object
    with a chest of a few faces does not take the chest along"""
    def box(name, lo, hi, cuts):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        if cuts:
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
        for v in bm.verts:
            v.co = [a + (x + 0.5) * (b - a) for x, a, b in zip(v.co, lo, hi)]
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o

    objs, place = jointed()
    for s, side in ((1, "L"), (-1, "R")):
        bpy.data.objects.remove(objs.pop("leg_" + side))
        x = sorted((s * 0.06, s * 0.18))
        objs["leg_" + side] = joined(box("leg_" + side, (x[0], -0.05, 0.06), (x[1], 0.05, 0.97), 5),
                                     box("foot", (x[0], -0.2, 0.0), (x[1], 0.06, 0.07), 3))
    bpy.context.view_layer.update()
    limb_drop(objs, place, "leg", 1)
    A.apply(bpy.context)
    share = {n: round(100 * hold_share(objs[n]), 2) for n in ("leg_L", "leg_R")}
    check("box legs: little on the hold bone", all(objs[n].modifiers for n in share) and max(share.values()) < 3.0,
          percent=share)

    objs, place = jointed(split=True, hang=25, torso=False)
    for name in ("leg_L", "leg_R"):
        bpy.data.objects.remove(objs.pop(name))
    for s, side in ((1, "L"), (-1, "R")):
        x = sorted((0.0, s * 0.22))
        joined(objs["upper_" + side], box("chest", (x[0], -0.12, 1.12), (x[1], 0.12, 1.49), 0))
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    on_arm = Vector((0.28, 0, 1.42)) + Matrix.Rotation(math.radians(25), 3, 'Y') @ Vector((0.2, 0, 0))
    p, note = put("arm", on_arm - Vector((0, 10, 0)), sockets=kit.sockets_of(rig, kit.definition("arm")))
    n = len(objs["upper_L"].data.vertices)
    A.apply(bpy.context)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    arm = {b.name for b in rig.data.bones if b.use_deform and not b.name.startswith("DEF-hold")}
    for name in ("upper_L", "upper_R"):
        o = objs[name]
        groups = {g.index for g in o.vertex_groups if g.name in arm}
        low = [sum(g.weight for g in v.groups if g.group in groups) for v in o.data.vertices
               if (o.matrix_world @ v.co).z < 1.2]
        check("chest of a few faces, %s: it stays" % name, len(objs[name].modifiers) == 1 and low and max(low) < 0.05,
              most=low and round(max(low), 3), vertices=n, note=note)


def built_pair_of(kind):
    return [x for x in A.parts() if x["kind"] == "built" and x["variant"] == kind]


def handle_follows(place, kind):
    """a handle of either built limb moved: the other's goes the mirrored way. At the middle it goes to the exact
    mirror, which is some millimetres from where the two were read"""
    both = built_pair_of(kind)
    rig = bpy.context.edit_object
    rig.data.use_mirror_x = True
    for p in both:
        q = mirror.twin_of(p)
        if q is None:
            return False
        n = p["joint_names"][1]
        was_p, was_q = p["pos"][n].copy(), q["pos"][n].copy()
        move = place.to_3x3() @ Vector((0.03, 0.01, 0.02))
        want = place.to_3x3() @ Vector((-0.03, 0.01, 0.02))
        A.move_anchor(p["uid"], n, was_p + move)
        off = (q["pos"][n] - was_q - want).length
        A.move_anchor(p["uid"], n, was_p)
        if off > 0.01:
            return False
    return len(both) == 2


@section
def figure_of_objects_pair_stays_through_build():
    """a limb of several objects names no mesh on its collection: the pair is found again from what follows its bones,
    wherever the figure stands"""
    far = POSES + (("2 m beside", dict(loc=(2.0, 0, 0))),)
    for how, kind, kw, _names in BUILT_FIGURES:
        for pose, at in far:
            tag = "%s built, %s" % (how, pose)
            objs, place = jointed(**kw, **at)
            p, note = limb_drop(objs, place, kind, 1)
            if not check(tag + ": a pair waits", p is not None and mirror.twin_of(p) is not None, note=note):
                continue
            rig = bpy.context.edit_object
            keep.write(rig)
            bpy.ops.ed.undo_push(message="waiting")
            kit.build_all()
            kit.back_to_edit()
            bpy.ops.ed.undo_push(message="built")
            check(tag + ": still a pair", handle_follows(place, kind),
                  parts=[(x["label"], x.get("twin")) for x in built_pair_of(kind)])
            kit.step()
            check(tag + ": Ctrl Z gives the waiting pair back", len(A.pending_new()) == 2
                  and all(mirror.twin_of(x) is not None for x in A.pending_new()), parts=kit.labels())
            kit.step(redo=True)
            check(tag + ": redo, a pair", handle_follows(place, kind), parts=kit.labels())
            reopened("pair_stays_built")
            check(tag + ": saved and opened, a pair", handle_follows(place, kind), parts=kit.labels())
    # pieces that are not skinned hang from the bones: the other way an asset holds objects
    for pose, at in POSES[:2]:
        objs, place = jointed(split=True, hang=45, **at)
        p, _note = limb_drop(objs, place, "arm", 1)
        for x in A.pending_new():
            x["skin"], x["parent"] = False, True
        kit.build_all()
        kit.back_to_edit()
        hung = sorted(o.name for o in bpy.data.objects if o.parent_type == 'BONE')
        check("pieces hung on bones, %s: still a pair" % pose, len(hung) == 4 and handle_follows(place, "arm"),
              hung=hung, parts=[(x["label"], x.get("twin")) for x in built_pair_of("arm")])


# --------------------------------------------------------------------------------------------- one by one, then a pair
def one_by_one(beside, order=(1, -1), mirrored_second=True):
    """the body `beside` metres off the armature's middle, an arm dropped on each side on its own (X-Axis Mirror off);
    mirrored_second: the option is on for the second drop, which pairs the two -> (body, armature)"""
    b = placed(loc=(beside, 0, 0))
    rig = kit.new_armature()
    rig.data.use_mirror_x = False
    drop_on_side(b, "arm", order[0])
    rig.data.use_mirror_x = mirrored_second
    drop_on_side(b, "arm", order[1])
    return b, rig


def pair_follows(tag, b, state="waiting"):
    """the two are a pair and a drag of either moves the other as its mirror across the model's middle: at the first
    drag too, so nothing jumps"""
    p, q = pair_of(state)
    if q is None:
        check(tag + ": a pair", False, parts=kit.labels())
        return
    off = max(twin_follows(b, a, c, j) for a, c in ((p, q), (q, p)) for j in (1, 2))
    check(tag + ": the twin moves as the model's mirror, no jump", off < 1e-4, off_mm=round(off * 1000, 2))


def on_middle(b, p, q):
    """how far (m) the joints of q are from the mirror of p's across the middle of the body"""
    middle = b.matrix_world.translation.x
    return max((Vector((2 * middle - v.x, v.y, v.z)) - q["pos"][n]).length for n, v in p["pos"].items()
               if n in p["joint_names"])


@section
def one_by_one_waiting():
    """two arms dropped one by one on a model beside the middle: paired by the second drop or by Mirror to Other Side;
    through Ctrl Z, redo, save and reload"""
    for beside in (0.1, 0.5, 2.0, -0.5):
        tag = "%+.1f m beside" % beside
        for order in ((1, -1), (-1, 1)):
            b, rig = one_by_one(beside, order)
            pair_follows(tag + ", sides %+d %+d, the second drop mirrored" % order, b)
        p, q = pair_of()
        if q is None:
            continue
        off = on_middle(b, p, q)
        check(tag + ": the two lie across the model's middle", off < 0.01, off_mm=round(off * 1000, 1))
        A.history_undo()
        check(tag + ": one handle step back leaves one arm, no pair",
              len(A.pending_new()) == 1 and mirror.twin_of(A.pending_new()[0]) is None, parts=kit.labels())
        A.history_redo()
        pair_follows(tag + ", after handle redo", b)
        # Flip Root and Flip Bend go to the twin and leave it in the same mirror
        A.flip_root(pair_of()[0])
        pair_follows(tag + ", after Flip Root", b)
        p, q = pair_of()
        A.select(p["uid"])
        n = p["joint_names"][1]
        was_p, was_q = p["pos"][n].copy(), q["pos"][n].copy()
        bpy.ops.bfa_rig.build_flip_bend()
        move = p["pos"][n] - was_p
        off = (q["pos"][n] - was_q - model_mirrored(b, move)).length
        check(tag + ": Flip Bend bends the twin as the model's mirror", off < 1e-4, off_mm=round(off * 1000, 2),
              moved_mm=round(move.length * 1000, 2))
        keep.write(rig)
        reopened("one_by_one_waiting")
        pair_follows(tag + ", saved and opened", kit.body())

        b, rig = one_by_one(beside, mirrored_second=False)
        rig.data.use_mirror_x = True
        A.select(A.pending_new()[0]["uid"])
        bpy.ops.bfa_rig.asset_mirror()
        pair_follows(tag + ", paired by Mirror to Other Side", b)


@section
def one_by_one_undo():
    """Ctrl Z and redo of the second drop, the one that pairs the two"""
    b = placed(loc=(0.5, 0, 0))
    rig = kit.new_armature()
    drop_on_side(b, "arm", 1)
    keep.write(rig)
    bpy.ops.ed.undo_push(message="first")
    rig.data.use_mirror_x = True
    drop_on_side(b, "arm", -1)
    keep.write(rig)
    bpy.ops.ed.undo_push(message="second")
    kit.step()
    check("Ctrl Z takes the second drop back", len(A.pending_new()) == 1, parts=kit.labels())
    kit.step(redo=True)
    pair_follows("0.5 m beside, after Ctrl Z and redo", kit.body())


@section
def one_by_one_built():
    """the same for built arms: built one by one and then paired, paired while waiting and built together, or the first
    built before the second drop"""
    for beside in (0.1, 0.5, 2.0):
        tag = "%.1f m beside" % beside
        b, rig = one_by_one(beside)
        kit.build_all()
        kit.back_to_edit()
        pair_follows(tag + ", paired waiting, built", b, "built")
        reopened("one_by_one_built")
        pair_follows(tag + ", paired waiting, built, saved and opened", kit.body(), "built")

        b, rig = one_by_one(beside, mirrored_second=False)
        kit.build_all()
        kit.back_to_edit()
        rig = bpy.context.edit_object
        rig.data.use_mirror_x = True
        A.ADJ["parts"] = []
        A.sync_built(bpy.context, rig)
        pair_follows(tag + ", built unpaired, then paired", b, "built")

        b = placed(loc=(beside, 0, 0))
        rig = kit.new_armature()
        drop_on_side(b, "arm", 1)
        kit.build_all()
        kit.back_to_edit()
        rig = bpy.context.edit_object
        rig.data.use_mirror_x = True
        drop_on_side(b, "arm", -1)
        p = next((x for x in A.parts() if x["side"] == "L"), None)
        q = mirror.twin_of(p)
        off = max(twin_follows(b, a, c, j) for a, c in ((p, q), (q, p)) for j in (1, 2)) if q else None
        check(tag + ", one built, the other dropped after: the twin moves as the model's mirror",
              off is not None and off < 1e-4, off=off, parts=kit.labels())


@section
def one_by_one_at_the_middle():
    """a model at the armature's middle stores no distance from the mirror: the twin's joint goes to the exact mirror"""
    b, rig = one_by_one(0.0)
    p, q = pair_of()
    check("at the middle: a pair with nothing stored beside it",
          q is not None and not [k for x in (p, q) for k in ("apart", "across") if k in x], parts=kit.labels())
    # a pair beside the middle loses one arm, the armature is put under the model and the arm is dropped again
    b, rig = one_by_one(0.5)
    rig.data.use_mirror_x = False
    A.remove_new(pair_of()[1]["uid"])
    rig.matrix_world = Matrix.Translation((0.5, 0, 0))
    bpy.context.view_layer.update()
    rig.data.use_mirror_x = True
    drop_on_side(b, "arm", -1)
    pair_follows("paired anew after the armature was put under the model", b)


@section
def one_by_one_other_poses():
    """the roots make the pair: arms in different poses are a pair, and beside the middle each keeps its pose"""
    b, rig = one_by_one(0.5, mirrored_second=False)
    check("dropped with the mirror off: no pair", not [x for x in A.pending_new() if mirror.twin_of(x)])
    p, q = (next(x for x in A.pending_new() if x["side"] == s) for s in ("L", "R"))
    A.move_anchor(q["uid"], q["joint_names"][2], q["pos"][q["joint_names"][2]] + Vector((0, 0, 0.15)))
    rig.data.use_mirror_x = True
    A.select(p["uid"])
    bpy.ops.bfa_rig.asset_mirror()
    pair_follows("0.5 m beside, one hand raised: paired by the roots", b)


# --------------------------------------------------------------------------------------------- a prop, a second body
def add_box(bm, lo, hi):
    for v in bmesh.ops.create_cube(bm, size=1.0)["verts"]:
        v.co = Vector(lo) + Vector([(v.co[i] + 0.5) * (hi[i] - lo[i]) for i in range(3)])


def crowded(prop=0.0, welded=False, second=0.0, size=1.0, rot=0.0):
    """the test body, scaled by `size` in its data, with a stick of `prop` metres in its left hand (a piece of its own,
    or welded on by a voxel remesh) or a copy of itself `second` metres to its left in the same object, the object
    turned by `rot` -> (body object, armature with X-Axis Mirror, the height of the arm)"""
    b = kit.open_body3d()
    if size != 1.0:
        b.data.transform(Matrix.Scale(size, 4))
        b.data.update()
        bpy.context.view_layer.update()
    V = kit.body_points()
    lo, hi = V.min(0), V.max(0)
    H = hi[2] - lo[2]
    s = V[np.abs(V[:, 0] - 0.27 * H) < 0.015 * H]
    z = float((s[:, 2].min() + s[:, 2].max()) / 2)
    bm = bmesh.new()
    bm.from_mesh(b.data)
    if second:
        copy = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])["geom"]
        bmesh.ops.translate(bm, verts=[v for v in copy if isinstance(v, bmesh.types.BMVert)], vec=(second, 0, 0))
    if prop:
        hand = V[V[:, 0] > hi[0] - 0.05]
        hy, hz = float(hand[:, 1].mean()), float(hand[:, 2].mean())
        x0 = float(hi[0]) + (-0.03 if welded else 0.001)
        add_box(bm, (x0, hy - 0.02, hz - 0.02), (x0 + prop, hy + 0.02, hz + 0.02))
    bm.to_mesh(b.data)
    bm.free()
    b.data.update()
    bpy.context.view_layer.update()
    if welded:
        b.data.remesh_voxel_size = 0.012
        bpy.context.view_layer.objects.active = b
        b.select_set(True)
        bpy.ops.object.voxel_remesh()
    b.rotation_euler.z = rot
    bpy.context.view_layer.update()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    return b, rig, z


def mirrored_on_body(tag, b, rig, z, side, middle=0.0, size=1.0):
    """an arm dropped on side `side` of the body whose middle is at the X `middle` of its object: the twin lies within
    10 mm of the true mirror limb, named for the other side, and a dragged handle is followed across that middle"""
    M = b.matrix_world
    turn = M.to_quaternion()
    o = M @ Vector((middle + side * 0.27 * 1.8 * size, -20.0, z))
    p, note = put("arm", o, turn @ Vector((0, 1, 0)))
    q = mirror.twin_of(p) if p is not None else None
    if q is None:
        check(tag, False, note=note)
        return
    inv = M.inverted()

    def across(point):
        local = inv @ point
        local.x = 2.0 * middle - local.x
        return M @ local

    off = max((across(p["pos"][n]) - q["pos"][n]).length for n in p["joint_names"])
    check(tag + ": the twin is the mirror limb of that body", off < 0.01, off_mm=round(off * 1000, 1), note=note)
    check(tag + ": left and right", (p["side"], q["side"]) == (("L", "R") if side > 0 else ("R", "L")),
          sides=(p["side"], q["side"]))
    n = p["joint_names"][1]
    was = q["pos"][n].copy()
    move = turn @ Vector((0.03 * side, -0.01, 0.02))
    A.move_anchor(p["uid"], n, p["pos"][n] + move)
    jump = (q["pos"][n] - was - model_mirrored(b, move)).length
    check(tag + ": a dragged handle is followed", jump < 1e-4, off_mm=round(jump * 1000, 2))


@section
def prop_in_the_hand():
    for prop in (0.4, 0.8):
        for welded in (False, True):
            for side in (1, -1):
                b, rig, z = crowded(prop=prop, welded=welded)
                how = "welded on" if welded else "apart"
                mirrored_on_body("a %.1f m prop %s, drop on side %+d" % (prop, how, side), b, rig, z, side)
    for side in (1, -1):
        b, rig, z = crowded(prop=0.4, welded=True, rot=math.radians(20))
        mirrored_on_body("turned 20 degrees with a welded prop, drop on side %+d" % side, b, rig, z, side)


@section
def two_bodies_in_one_object():
    """two bodies side by side in one mesh, at a size at which the drop reads them"""
    for apart in (1.05, 1.1):
        for at in (0.0, apart):
            for side in (1, -1):
                b, rig, z = crowded(second=apart, size=0.55)
                mirrored_on_body("two bodies %.2f m apart, the one at %.2f, side %+d" % (apart, at, side), b, rig, z,
                                 side, middle=at, size=0.55)
    # built, then Mirror to Other Side of the second body's arm: not the first body's
    b, rig, z = crowded(second=1.1, size=0.55)
    rig.data.use_mirror_x = False
    put("arm", Vector((1.1 + 0.27 * 1.8 * 0.55, -20.0, z)))
    kit.build_all()
    kit.back_to_edit()
    p = A.parts()[0]
    q, note = mirror.partner_for(bpy.context, A.rig_of(), p)
    off = max((Vector((2.2 - v.x, v.y, v.z)) - q["pos"][n]).length for n, v in p["pos"].items()
              if n in p["joint_names"]) if q else None
    check("two bodies, Mirror to Other Side: the arm of the same body", q is not None and off < 0.01, off=off,
          note=note)


@section
def one_sided_things_inside_the_box():
    """where the box's middle is right it stays, though something alike on both sides of its own middle hangs
    on one side (a cape), or the body's pieces do not touch (a jointed figure)"""
    for tag, far in (("a cape on the left", 0.0), ("arms apart from the body", 0.0), ("the same, 0.6 m beside", 0.6)):
        for side in (1, -1):
            b, rig, z = crowded()
            bpy.ops.object.mode_set(mode='OBJECT')
            bm = bmesh.new()
            bm.from_mesh(b.data)
            if "cape" in tag:
                add_box(bm, (0.0, 0.13, 0.2), (0.85, 0.16, 1.45))
            else:
                bmesh.ops.delete(bm, geom=[f for f in bm.faces if 0.17 < abs(f.calc_center_median().x) < 0.23
                                           and f.calc_center_median().z > 1.1], context='FACES')
            bm.to_mesh(b.data)
            bm.free()
            b.location.x += far
            bpy.context.view_layer.update()
            bpy.context.view_layer.objects.active = rig
            bpy.ops.object.mode_set(mode='EDIT')
            p, note = put("arm", Vector((far + side * 0.27 * 1.8, -20.0, z)))
            q = mirror.twin_of(p) if p else None
            off = max((Vector((2 * far - p["pos"][n].x, *p["pos"][n].yz)) - q["pos"][n]).length
                      for n in p["joint_names"]) if q else None
            check("%s, drop on side %+d: the other arm" % (tag, side), q is not None and off < 0.01, off=off, note=note)
            if not far:
                check("%s, drop on side %+d: left and right" % (tag, side), p["side"] == ("L" if side > 0 else "R"))


@section
def two_bodies_same_side():
    """the left arm of each of two bodies in one mesh: both are left ones"""
    b, rig, z = crowded(second=1.05, size=0.55)
    rig.data.use_mirror_x = False
    for at in (0.0, 1.05):
        put("arm", Vector((at + 0.27 * 1.8 * 0.55, -20.0, z)))
    check("two bodies, the left arm of each", [p["side"] for p in A.parts()] == ["L", "L"], parts=kit.labels())


@section
def middle_of_one_body():
    """a plain body and two objects leave the box in charge; a spine in the body tells the middle where the
    box cannot"""
    def limb_of(b):
        return [b.matrix_world @ Vector((x, 0.0, 1.41)) for x in (0.14, 0.44, 0.68, 0.88)]

    b, rig, _z = crowded()
    check("a plain body: the box's middle stands", mirror.body_middle(rig, rig.matrix_world, [b], limb_of(b)) is None)
    check("two objects: the boxes' middle stands",
          mirror.body_middle(rig, rig.matrix_world, [b, b], limb_of(b)) is None)
    b, rig, _z = crowded(prop=0.8, welded=True)
    p, _note = put("spine", Vector((0, -20, 1.17)))
    xs = [p["pos"][n].x for n in p["joint_names"]]
    for n in p["joint_names"]:
        p["pos"][n] = p["pos"][n] + Vector((0.03, 0, 0))
    got = mirror.body_middle(rig, rig.matrix_world, [b], limb_of(b))
    check("a waiting spine in the body gives the middle", got is not None
          and abs(got[0] - sum(xs) / len(xs) - 0.03) < 1e-5, got=got, spine=xs)


@section
def kept_answers_are_not_stale():
    """body_middle keeps its surface and its answers: every change of the mesh or its place is answered anew, a change
    elsewhere is not read again, and the drop preview's draw callback reads nothing"""
    pts = [Vector((x, 0.0, 1.41)) for x in (0.14, 0.44, 0.68, 0.88)]

    def welded():
        def edit(b):
            V = np.array([tuple(v.co) for v in b.data.vertices])
            hand = V[V[:, 0] > V[:, 0].max() - 0.05]
            hy, hz, x1 = float(hand[:, 1].mean()), float(hand[:, 2].mean()), float(V[:, 0].max())
            bm = bmesh.new()
            bm.from_mesh(b.data)
            add_box(bm, (x1 - 0.03, hy - 0.02, hz - 0.02), (x1 + 0.4, hy + 0.02, hz + 0.02))
            bm.to_mesh(b.data)
            bm.free()
            b.data.update()
        b = kit.open_body3d()
        edit(b)
        b.data.remesh_voxel_size = 0.012
        bpy.context.view_layer.objects.active = b
        b.select_set(True)
        bpy.ops.object.voxel_remesh()
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        return rig

    def middle():
        rig = next(x for x in bpy.context.scene.objects if x.type == 'ARMATURE')
        got = mirror.body_middle(rig, rig.matrix_world, [kit.body()], pts)
        return None if got is None else got[0]

    def fresh(tag, was):
        got = middle()
        mirror._surfaces.clear()
        want = middle()
        check("%s: answered anew" % tag, got is not None and want is not None and abs(got - want) < 1e-9
              and abs(got - was) > 0.02, got=got, want=want, was=was)
        return want

    welded()
    bpy.ops.object.mode_set(mode='OBJECT')          # in Edit Mode of the armature undo does not reach the mesh
    bpy.ops.ed.undo_push(message="a")
    start = middle()
    check("a welded prop: the body's middle is told", start is not None and abs(start) < 0.01, got=start)
    for v in kit.body().data.vertices:
        v.co.x += 0.1
    kit.body().data.update()
    edited = fresh("the mesh edited", start)
    bpy.ops.ed.undo_push(message="b")
    kit.step()
    undone = fresh("undo", edited)
    kit.step(redo=True)
    redone = fresh("redo", undone)
    kit.body().location.x = 0.2
    moved = fresh("the object moved, no update asked for", redone)
    o = kit.body()
    o.data = o.data.copy()
    o.data.transform(Matrix.Translation((-0.25, 0, 0)))
    fresh("other mesh data on the object", moved)
    path = os.path.join(kit.TMP, "other_body.blend")
    welded()
    kit.body().data.transform(Matrix.Translation((0.15, 0, 0)))
    bpy.ops.wm.save_as_mainfile(filepath=path)
    welded()
    was = middle()
    kit.open_file(path)
    if bpy.context.mode != 'EDIT_ARMATURE':
        bpy.context.view_layer.objects.active = next(x for x in bpy.data.objects if x.type == 'ARMATURE')
        bpy.ops.object.mode_set(mode='EDIT')
    fresh("another file", was)

    # a change that leaves the mesh as it is: the surface is not read again
    rig = bpy.context.edit_object
    rig.data.use_mirror_x = True
    middle()
    kept = mirror._surfaces[kit.body().session_uid]["surface"]
    rig.data.edit_bones.new("x").tail = (0, 0, 1)
    rig.update_from_editmode()
    bpy.context.view_layer.update()
    rig.update_tag()
    bpy.context.view_layer.update()
    middle()
    check("a bone added in Edit Mode: the surface is kept", mirror._surfaces[kit.body().session_uid]["surface"] is kept)

    # the draw callback's function
    b = kit.body()
    state = dict(kind="ok", targets=[b.name], tube=dict(joints=[(str(i), p, 0.0) for i, p in enumerate(pts)], r0=0.03))
    prepared = mirror.preview_prepare(bpy.context, rig, state)
    shown = mirror.preview_points(bpy.context, rig, [b], pts, 0.03)
    real = mirror._surface, mirror._on_mesh, mirror.body_middle

    def reads_the_mesh(*_a):
        raise AssertionError("the mesh read while drawing")

    mirror._surface = mirror._on_mesh = mirror.body_middle = reads_the_mesh
    try:
        got = mirror.preview_drawn(rig, state, prepared, pts)
        early = mirror.preview_drawn(rig, dict(state), prepared, pts)
    finally:
        mirror._surface, mirror._on_mesh, mirror.body_middle = real
    check("drawing shows what was prepared", max((a - c).length for a, c in zip(got, shown)) < 1e-9)
    x = [(b.matrix_world @ Vector(c)).x for c in b.bound_box]
    off = max(abs(a.x - (min(x) + max(x) - p.x)) for a, p in zip(early, pts))
    check("a state nothing was prepared for: the box's middle, nothing read", off < 1e-5, off=off)


@section
def kept_proxy_and_memory():
    """a proxy of the mesh as it was is not used after an edit, and what is kept stays small and goes with the file"""
    pts = [Vector((x, 0.0, 1.41)) for x in (0.14, 0.44, 0.68, 0.88)]
    b, rig, _z = crowded(prop=0.4, welded=True)

    def middle(frame=Matrix()):
        got = mirror.body_middle(None, frame, [b], pts)
        return None if got is None else got[0]

    dg = bpy.context.evaluated_depsgraph_get()
    cache = limb.LimbCache(dg, b, proxy="always")
    cache.signature = drop.mesh_signature(dg, b)
    drop._caches[b.name] = cache
    start = middle()
    for v in b.data.vertices:
        v.co.x += 0.1
    b.data.update()
    got = middle()
    check("the drop's proxy is not used for a mesh edited since", None not in (start, got)
          and abs(got - start - 0.1) < 0.01, start=start, got=got)
    # turned over within its own box: only the count of updates tells the old mesh from the new one
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.ed.undo_push(message="a")
    was, ends = middle(), sum(c[0] for c in kit.body().bound_box) / 4
    for v in kit.body().data.vertices:
        v.co.x = ends - v.co.x
    kit.body().data.update()
    b = kit.body()
    got = middle()
    check("another mesh in the same box: answered anew", got is not None and abs(was + got - ends) < 0.02
          and abs(got - was) > 0.1, was=was, got=got, ends=ends)
    bpy.ops.ed.undo_push(message="b")
    kit.step()
    b = kit.body()
    got = middle()
    check("undone in the same box: answered anew", got is not None and abs(got - was) < 1e-9, was=was, got=got)
    for i in range(30):
        middle(Matrix.Rotation(0.01 * i, 4, 'Z'))
    count = len(mirror._surfaces[b.session_uid]["worked"])
    check("asked in many spaces: a few are kept", count <= 15, count=count)
    kit.open_body3d()
    check("another file: nothing is kept of the last one", not mirror._surfaces)


@section
def no_peak_no_parabola():
    """a flat figure joined to a plate: the shares rise steadily where the middle is looked for, so there is no peak to
    refine, and the middle stays inside the figure"""
    bm = bmesh.new()

    def plate(x0, z0, nx, nz, s=0.05):
        v = [[bm.verts.new((x0 + i * s, 0, z0 + j * s)) for j in range(nz + 1)] for i in range(nx + 1)]
        for i in range(nx):
            for j in range(nz):
                bm.faces.new((v[i][j], v[i + 1][j], v[i + 1][j + 1], v[i][j + 1]))
        return v

    kit.open_body3d()
    arms, _body, held = plate(-0.8, 1.35, 32, 3), plate(-0.2, 0.4, 8, 18), plate(0.85, 1.1, 14, 12)
    plate(-0.8, 0.0, 3, 3), plate(-0.6, 0.0, 3, 3)
    bm.faces.new((arms[32][1], held[0][6], held[0][7], arms[32][2]))
    me = bpy.data.meshes.new("figure")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("figure", me)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    got = mirror.body_middle(None, Matrix(), [o], [Vector((x, 0, 1.425)) for x in (0.2, 0.45, 0.6, 0.78)])
    check("the middle lies in the figure", got is None or -0.8 < got[0] < 1.55, got=got)


@section
def built_asset_of_a_turned_model():
    """Mirror to Other Side of a built asset on a model turned far: the other limb, bound, and a pair after Build"""
    for deg in (45, 90):
        b = placed(rot=math.radians(deg))
        kit.new_armature()
        drop_on_side(b, "arm", 1)
        A.parts()[0]["skin"] = True
        kit.build_all()
        kit.back_to_edit()
        p = A.parts()[0]
        A.select(p["uid"])
        q, note = mirror.partner_for(bpy.context, A.rig_of(), p)
        inv = b.matrix_world.inverted()
        off = max((Vector((-v.x, v.y, v.z)) - inv @ q["pos"][n]).length
                  for n, v in ((n, inv @ p["pos"][n]) for n in p["joint_names"])) if q else None
        check("built, turned %d degrees: the other arm" % deg, q is not None and off < 0.03, off=off, note=note)
        if q is None:
            continue
        check("built, turned %d degrees: it is bound as the first" % deg, q["skin"] is True)
        A.ADJ["parts"].append(q)
        kit.build_all()
        kit.back_to_edit()
        check("built, turned %d degrees: a pair" % deg,
              len(A.parts()) == 2 and all(mirror.twin_of(x) is not None for x in A.parts()), parts=kit.labels())


def mirror_op():
    """Mirror to Other Side as a press of the button runs it -> (result, [(report type, words)], handle steps added)"""
    said, n = [], len(A.ADJ.get("undo", []))
    op = types.SimpleNamespace(report=lambda kind, words: said.append((min(kind), words)))
    out = tool_ui.BFA_RIG_OT_asset_mirror.execute(op, bpy.context)
    return out, said, len(A.ADJ.get("undo", [])) - n


def moved_and_undone(p):
    """a handle of p moved 30 mm and taken back, so that the handle history has a redo -> (name, where it was moved)"""
    n = p["joint_names"][1]
    to = p["pos"][n] + Vector((0.0, -0.03, 0.0))
    A.push_history()
    A.move_anchor(p["uid"], n, to)
    A.history_undo()
    return n, to


def history_state():
    return len(A.ADJ.get("undo", [])), len(A.ADJ.get("redo", []))


def records():
    """everything the session holds of its assets, to tell that nothing at all changed"""
    return [sorted((k, repr(v)) for k, v in p.items() if k not in ("view_state", "state", "defn"))
            for p in A.parts()]


@section
def other_side_there_is_paired():
    """Mirror to Other Side on a limb whose other side waits already: the two are a pair, that is said, and it is one
    handle step"""
    for beside, option in ((0.0, True), (0.0, False), (0.5, True), (0.5, False)):
        tag = "other side there, %.1f m beside, mirror %s" % (beside, "on" if option else "off")
        b, rig = one_by_one(beside, mirrored_second=False)
        rig.data.use_mirror_x = option
        p, q = (next(x for x in A.pending_new() if x["side"] == s) for s in ("L", "R"))
        A.select(p["uid"])
        before = [x["pos"][n].copy() for x in (p, q) for n in x["joint_names"]]
        out, said, steps = mirror_op()
        check(tag + ": finished", out == {'FINISHED'}, out=out, said=said)
        check(tag + ": the pairing is information",
              said == [('INFO', "%s is there already on the other side" % q["label"])], said=said)
        check(tag + ": a pair, nothing added", mirror.twin_of(p) is q and mirror.twin_of(q) is p
              and len(A.pending_new()) == 2, parts=kit.labels())
        check(tag + ": no handle moved", before == [x["pos"][n] for x in (p, q) for n in x["joint_names"]])
        check(tag + ": one handle step", steps == 1, steps=steps)
        A.history_undo()
        check(tag + ": handle undo leads back to both limbs, not paired",
              len(A.pending_new()) == 2 and mirror.twin_of(p) is None and mirror.twin_of(q) is None,
              parts=kit.labels())
        A.history_redo()
        check(tag + ": handle redo pairs them again", mirror.twin_of(p) is q and mirror.twin_of(q) is p)
        keep.write(rig)
        reopened("other_side_there")
        p, q = pair_of()
        check(tag + ": a pair after save and reload", q is not None and mirror.twin_of(q) is p, parts=kit.labels())
        if option and q is not None:
            pair_follows(tag + ", saved and opened", kit.body())


@section
def nothing_done_keeps_the_handle_history():
    """where Mirror to Other Side can do nothing, nothing changes: not the assets, not the undo and redo lists"""
    # already a pair
    kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    kit.add("arm", "L")
    p = A.current()
    rig.data.use_mirror_x = False
    n, to = moved_and_undone(p)
    was, history = records(), history_state()
    out, said, _steps = mirror_op()
    check("a pair already: cancelled, as said", out == {'CANCELLED'}
          and said == [('WARNING', "%s has its other side already" % p["label"])], out=out, said=said)
    check("a pair already: nothing changed", records() == was and history_state() == history,
          history=history_state(), was=history)
    A.history_redo()
    check("a pair already: redo gives the 30 mm back", (p["pos"][n] - to).length < 1e-6)

    # the other side there is another limb's twin: an arm dropped again beside a pair
    kit.add("arm", "L")
    old = next(x for x in A.parts() if x["label"] == "Arm.L")
    other = mirror.twin_of(old)
    extra = next(x for x in A.parts() if x["label"] == "Arm.L.001")
    A.select(extra["uid"])
    n, to = moved_and_undone(extra)
    was, history = records(), history_state()
    out, said, _steps = mirror_op()
    check("the other side is taken: cancelled with the warning", out == {'CANCELLED'}
          and said == [('WARNING', "%s is there already on the other side" % other["label"])], out=out, said=said)
    check("the other side is taken: the pair stays whole, the extra arm alone",
          mirror.twin_of(old) is other and mirror.twin_of(other) is old and mirror.twin_of(extra) is None)
    check("the other side is taken: nothing changed", records() == was and history_state() == history,
          history=history_state(), was=history)
    A.history_redo()
    check("the other side is taken: redo gives the 30 mm back", (extra["pos"][n] - to).length < 1e-6)

    # a second free arm on the other side is taken, though the paired one comes first
    kit.add("arm", "R")
    free = next(x for x in A.parts() if x["label"] == "Arm.R.001")
    A.select(extra["uid"])
    out, said, steps = mirror_op()
    check("a free one behind a taken one is paired", out == {'FINISHED'} and steps == 1
          and mirror.twin_of(extra) is free and mirror.twin_of(old) is other, said=said, parts=kit.labels())

    # no limb on the other side
    for label, option, kw in (("no limb there", True, dict(side_x=0.11, above=0.55)),
                              ("no limb there, 0.5 m beside", True, dict(side_x=0.11, above=0.55, dx=0.5)),
                              ("no limb there, mirror off", False, dict(side_x=0.11, above=0.55))):
        body, lo, hi = cut_body(**kw)
        H = hi[2] - lo[2]
        rig = kit.new_armature()
        rig.data.use_mirror_x = option
        cx = body.location.x
        V = kit.body_points()
        s = V[np.abs(V[:, 0] - cx - 0.27 * H) < 0.015 * H]
        p, note = put("arm", Vector((cx + 0.27 * H, -20, float((s[:, 2].min() + s[:, 2].max()) / 2))))
        if p is None:
            check(label + ": a drop", False, note=note)
            continue
        note = note or "%s not mirrored: no limb found on the other side" % p["label"]          # said by the drop
        A.select(p["uid"])
        n, to = moved_and_undone(p)
        was, history = records(), history_state()
        out, said, _steps = mirror_op()
        check(label + ": cancelled with the same warning", out == {'CANCELLED'}
              and said == [('WARNING', note[:1].upper() + note[1:])], out=out, said=said, note=note)
        check(label + ": nothing changed", records() == was and history_state() == history,
              history=history_state(), was=history)
        A.history_redo()
        check(label + ": redo gives the 30 mm back", (p["pos"][n] - to).length < 1e-6)


@section
def undone_pairing_gives_the_names_back():
    """a figure of separate objects beside the armature's middle: dropped with the mirror off both arms read as left.
    Pairing them tells the right one; handle undo gives every value back, redo the pair"""
    objs, _place = jointed(loc=(0.5, 0, 0), hang=45)
    rig = kit.new_armature()
    rig.data.use_mirror_x = False
    for name in ("arm_L", "arm_R"):
        V = [objs[name].matrix_world @ v.co for v in objs[name].data.vertices]
        put("arm", Vector([(max(v[k] for v in V) + min(v[k] for v in V)) / 2 for k in range(3)]) - Vector((0, 10, 0)))
    p = A.pending_new()[-1]
    A.select(p["uid"])
    names = [x["label"] for x in A.parts()]
    out, said, steps = mirror_op()
    check("figure beside the middle: paired and named by side", out == {'FINISHED'} and steps == 1
          and kit.labels() == ["Arm.L", "Arm.R"], out=out, said=said, parts=kit.labels())
    A.history_undo()
    check("figure beside the middle: undo gives the names back", [x["label"] for x in A.parts()] == names
          and [x["side"] for x in A.parts()] == ["L", "L"] and mirror.twin_of(p) is None, was=names, parts=kit.labels())
    A.history_redo()
    check("figure beside the middle: redo names and pairs them again", kit.labels() == ["Arm.L", "Arm.R"]
          and mirror.twin_of(p) is not None, parts=kit.labels())

    # nor is the mirror of the undone pair kept: the armature is turned to the model before the two are paired again
    b = placed(rot=math.radians(30))
    rig = kit.new_armature()
    rig.data.use_mirror_x = False
    drop_on_side(b, "arm", 1)
    drop_on_side(b, "arm", -1)
    A.select(A.pending_new()[0]["uid"])
    mirror_op()
    A.history_undo()
    rig.matrix_world = b.matrix_world.copy()
    bpy.context.view_layer.update()
    rig.data.use_mirror_x = True
    mirror_op()
    pair_follows("undone, the armature turned to the model, paired again", b)


@section
def pair_rules():
    """what a pair shares and what it does not"""
    kit.open_body3d()
    rig = kit.new_armature()
    p, _note = kit.add("leg", "L")
    p["flip_bend"] = True
    A.select(p["uid"])
    bpy.ops.bfa_rig.asset_mirror()
    q = mirror.twin_of(p)
    check("the bend's flip is mirrored", q is not None and q["flip_bend"] is True)
    n = p["joint_names"][1]
    was = q["pos"][n].copy()
    A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.0, -0.03, 0.0)))
    check("X-Axis Mirror off: the twin stays", (q["pos"][n] - was).length < 1e-6)
    rig.data.use_mirror_x = True
    view = front_view()
    twins = [z["key"] for z in editor._zones(view, [(p["uid"], n)], (p["uid"], n)) if q["uid"] in z["key"]]
    check("X-Axis Mirror on: the twin that follows is no snap place", twins == [], twins=twins)
    rig.data.use_mirror_x = False
    A.history_undo()
    check("one step back takes the mirrored side away", kit.labels() == ["Leg.L"], parts=kit.labels())
    kit.add("leg", "R")
    p["twin"] = None
    p = next(x for x in A.parts() if x["side"] == "L")
    p["twin"] = None
    q, note = mirror.partner_for(bpy.context, rig, p)
    check("a limb that is there on the other side is not doubled, the two are a pair",
          q is None and mirror.twin_of(p) is not None and mirror.twin_of(p)["side"] == "R", note=note)
    state = dict(tube=dict(joints=[(n, p["pos"][n].copy(), 0.0) for n in p["joint_names"]]))
    moved_state = dict(tube=dict(joints=[(n, p["pos"][n] + Vector((-0.2, 0, 0)), 0.0) for n in p["joint_names"]]))
    check("the limb itself read again is told from the other one",
          mirror._same_limb(state, p) and not mirror._same_limb(moved_state, p))


# --------------------------------------------------------------------------------------------- nothing on the other side
def cut_body(side_x, above=None, below=None, dx=0.0):
    """the body without what lies beyond `side_x` (a share of its height, towards -X) above or below a height"""
    body = kit.open_body3d()
    body.location.x = dx
    bpy.context.view_layer.update()
    lo, hi = kit.bounds()
    H = hi[2] - lo[2]
    cx = (lo[0] + hi[0]) / 2
    bm = bmesh.new()
    bm.from_mesh(body.data)
    gone = []
    for v in bm.verts:
        w = body.matrix_world @ v.co
        if w.x < cx - side_x * H and (above is None or w.z > lo[2] + above * H) \
                and (below is None or w.z < lo[2] + below * H):
            gone.append(v)
    bmesh.ops.delete(bm, geom=gone, context='VERTS')
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    bpy.context.view_layer.update()
    return body, lo, hi


@section
def nothing_on_the_other_side():
    for label, kind, kw in (("one arm", "arm", dict(side_x=0.11, above=0.55)),
                            ("one arm with a stump", "arm", dict(side_x=0.27, above=0.6)),
                            ("one arm, 0.5 m beside", "arm", dict(side_x=0.11, above=0.55, dx=0.5)),
                            ("one leg", "leg", dict(side_x=0.005, below=0.42))):
        body, lo, hi = cut_body(**kw)
        H = hi[2] - lo[2]
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        cx = body.location.x
        if kind == "arm":
            V = kit.body_points()
            s = V[np.abs(V[:, 0] - cx - 0.27 * H) < 0.015 * H]
            o = Vector((cx + 0.27 * H, -20, float((s[:, 2].min() + s[:, 2].max()) / 2)))
        else:
            o = Vector((cx + 0.06 * H, -20, lo[2] + 0.30 * H))
        p, note = put(kind, o)
        check("%s: one asset, a clear message" % label,
              p is not None and len(A.pending_new()) == 1 and "no limb found on the other side" in note
              and p.get("mirror_note") == note, parts=kit.labels(), note=note)
        if p is not None:
            A.select(p["uid"])
            try:
                out = str(list(bpy.ops.bfa_rig.asset_mirror()))
            except RuntimeError as ex:
                out = str(ex)
            check("%s: Mirror to Other Side says so and adds nothing" % label,
                  "no limb found on the other side" in out or out == "['CANCELLED']", out=out)
            check("%s: still one asset" % label, len(A.pending_new()) == 1, parts=kit.labels())


@section
def limb_there_is_found():
    """a limb that is there is never refused: a body in other units, clothes over the skin, holes, faces turned
    inside out, and a limb that stands a little differently on the other side"""
    def second_skin(b):
        bm = bmesh.new()
        bm.from_mesh(b.data)
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * 0.008
        me = bpy.data.meshes.new("skin")
        bm.to_mesh(me)
        bm.from_mesh(b.data)
        bm.to_mesh(b.data)
        bm.free()

    def holes(b):
        bm = bmesh.new()
        bm.from_mesh(b.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index % 5 == 0], context='FACES')
        bm.to_mesh(b.data)
        bm.free()

    def leg_forward(b):
        V = np.array([tuple(v.co) for v in b.data.vertices])
        hip = Vector((0.0, 0.0, (V[:, 2].min() + V[:, 2].max()) / 2))
        turn = Matrix.Rotation(math.radians(10), 3, 'X')
        for v in b.data.vertices:
            if v.co.x < -0.004 and v.co.z < hip.z:
                v.co = hip + turn @ (v.co - hip)

    for label, scale, change in (("scale 0.01", 0.01, None), ("scale 100", 100.0, None),
                                 ("a second skin", 1.0, second_skin), ("holes", 1.0, holes),
                                 ("inside out", 1.0, lambda b: b.data.flip_normals()),
                                 ("other leg 10 degrees forward", 1.0, leg_forward)):
        for kind in ("arm", "leg"):
            b = placed(scale=(scale,) * 3)
            if change is not None:
                change(b)
                b.data.update()
                bpy.context.view_layer.update()
            kit.new_armature().data.use_mirror_x = True
            p, note = drop_on_side(b, kind, 1)
            q = mirror.twin_of(p) if p is not None else None
            off = max((mirror.reflect(A.rig_of(), p["pos"][n]) - q["pos"][n]).length / scale
                      for n in p["joint_names"]) if q else None
            tilted = change is leg_forward and kind == "leg"
            check("%s, %s: both sides" % (label, kind),
                  q is not None and (0.05 < off < 0.2 if tilted else off < 1e-3), off=off, note=note)


# --------------------------------------------------------------------------------------------- uneven legs
def uneven_scene(dx, uneven):
    body = kit.open_body3d()
    body.location = Vector((dx, 0, 0))
    bpy.context.view_layer.update()
    V = kit.body_points()
    lo, hi = V.min(0), V.max(0)
    H = hi[2] - lo[2]
    cx = (lo[0] + hi[0]) / 2
    if uneven:          # the right leg stands further out
        inv = body.matrix_world.inverted()
        top = lo[2] + 0.45 * H
        for v in body.data.vertices:
            w = body.matrix_world @ v.co
            if w.x < cx - 0.004 and w.z < top:
                d = w.z - top
                t = min(1.0, -d / (0.05 * H))
                v.co = inv @ Vector((w.x + d * math.tan(math.radians(uneven)) * t, w.y, w.z))
        body.data.update()
        bpy.context.view_layer.update()
        V = kit.body_points()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    return body, rig, V, lo, hi, cx, H


def slice_mid(V, cx, side, z, H):
    s = V[(np.abs(V[:, 2] - z) < 0.02 * H) & ((V[:, 0] - cx) * side > 0) & (np.abs(V[:, 0] - cx) < 0.2 * H)]
    return (s[:, 0].min() + s[:, 0].max()) / 2 if len(s) else None


def moved_by(body, rig, base, name, dist):
    pb = rig.pose.bones[name]
    old = pb.matrix_basis.copy()
    pb.location = pb.bone.matrix_local.to_3x3().inverted() @ Vector((0, -dist, dist))
    bpy.context.view_layer.update()
    d = np.linalg.norm(kit.points()[body.name] - base, axis=1)
    pb.matrix_basis = old
    bpy.context.view_layer.update()
    return d


@section
def uneven_legs():
    """dropped from both sides, a handle moved, built, posed: each limb moves its own side only"""
    for dx, uneven, sign in ((0.05, 0, 1), (0.05, 0, -1), (0.05, 6, 1), (0.05, 6, -1), (0.3, 6, 1), (0.3, 6, -1),
                             (0.0, 6, 1), (-0.15, 0, 1)):
        tag = "%d cm beside%s, drop on %sX" % (dx * 100, ", legs differ" if uneven else "", "+" if sign > 0 else "-")
        try:
            body, rig, V, lo, hi, cx, H = uneven_scene(dx, uneven)
            z = lo[2] + 0.30 * H
            p, note = put("leg", Vector((slice_mid(V, cx, sign, z, H), lo[1] - 20, z)))
            q = mirror.twin_of(p)
            off = [round((q["pos"][n].x - slice_mid(V, cx, -sign, q["pos"][n].z, H)) * 1000)
                   for n in q["joint_names"][1:3]] if q else None
            a = {n: q["pos"][n].copy() for n in q["joint_names"]}
            n = p["joint_names"][1]
            A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.01, -0.02, 0.0)))
            jump = (q["pos"][n] - a[n] - Vector((-0.01, -0.02, 0))).length * 1000
            check("%s: knee and ankle of the other leg in its middle" % tag,
                  q is not None and (not dx or max(map(abs, off)) < 25), off_mm=off, note=note)
            check("%s: a knee moved 22 mm moves the twin's by as much" % tag, jump < 0.5 or not dx,
                  jump_mm=round(jump, 1))
            kit.build_all()
            rig = R.built_rig()
            if rig.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.context.view_layer.update()
            base = kit.points()[body.name]
            out = {}
            for b in sorted(x.name for x in rig.pose.bones if x.name.startswith("ik_") and "pole" not in x.name):
                m = moved_by(body, rig, base, b, 0.12)
                own = 1 if b.endswith(("L", "l")) else -1
                low = base[:, 2] < lo[2] + 0.25 * H
                mine = low & ((base[:, 0] - cx) * own > 0)
                other = low & ((base[:, 0] - cx) * own < 0)
                out[b] = (round(float((m[mine] > 0.01).mean()), 2), round(float((m[other] > 0.01).mean()), 2))
            check("%s: built, each foot control moves its own lower leg and not the other" % tag,
                  all(out["ik_foot." + k][0] > 0.9 and out["ik_foot." + k][1] < 0.02 for k in "LR"),
                  own_and_other={k: v for k, v in out.items() if k in ("ik_foot.L", "ik_foot.R")})
            # built, the handles again
            bpy.ops.object.mode_set(mode='EDIT')
            kit.tool_on()
            ps = [x for x in A.parts() if x["kind"] == "built"]
            p = next((x for x in ps if x["side"] == ("L" if sign > 0 else "R")), None)
            q = mirror.twin_of(p)
            if q is None:
                check("%s: built, still a pair" % tag, False, parts=[(x["label"], x["side"]) for x in ps])
                continue
            a = q["pos"][n].copy()
            A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.01, -0.02, 0.0)))
            jump = (q["pos"][n] - a - Vector((-0.01, -0.02, 0))).length * 1000
            check("%s: built, the twin's knee follows by as much" % tag, jump < 0.5 or not dx, jump_mm=round(jump, 1))
        except Exception:
            import traceback
            check(tag + " raised", False, err=traceback.format_exc()[-600:])


@section
def beside_spine_and_saved_pair():
    """a waiting spine's sockets, and a fitted pair kept in a saved file"""
    body, rig, V, lo, hi, cx, H = uneven_scene(0.05, 0)
    p, _note = put("spine", Vector((cx, lo[1] - 20, lo[2] + 0.6 * H)))
    n, m = [next(x for x in p["sock_names"] if "hip" in x and x.endswith(e)) for e in ("_L", "_R")]
    a = p["pos"][m].copy()
    A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.01, -0.02, 0)))
    off = (p["pos"][m] - a - Vector((-0.01, -0.02, 0))).length
    check("a waiting spine 5 cm beside: the other hip socket moves by as much", off < 0.002,
          off_mm=round(off * 1000, 1))
    body, rig, V, lo, hi, cx, H = uneven_scene(0.05, 0)
    put("leg", Vector((slice_mid(V, cx, 1, lo[2] + 0.3 * H, H), lo[1] - 20, lo[2] + 0.3 * H)))
    keep.write(rig)
    path = os.path.join(kit.TMP, "saved_pair.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    kit.open_file(path)
    if bpy.context.mode != 'EDIT_ARMATURE':
        bpy.context.view_layer.objects.active = next(x for x in bpy.data.objects if x.type == 'ARMATURE')
        bpy.ops.object.mode_set(mode='EDIT')
    kit.tool_on()
    ps = A.pending_new()
    p = ps[0]
    q = mirror.twin_of(p)
    n = p["joint_names"][1]
    a = q["pos"][n].copy()
    A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.01, -0.02, 0)))
    off = (q["pos"][n] - a - Vector((-0.01, -0.02, 0))).length
    check("a fitted pair saved, opened: the twin follows by as much", len(ps) == 2 and off < 5e-4,
          off_mm=round(off * 1000, 1))


# --------------------------------------------------------------------------------------------- names and rolls
@section
def side_names():
    """arms dropped one by one, also on a mesh far from its own origin"""
    cases = (("origin", {}), ("object moved 3 m", dict(loc=(3, 0, 0))), ("mesh off its own origin", dict(shift=3.0)),
             ("mesh off its own origin, other way", dict(shift=-3.0)))
    for name, kw in cases:
        for order in ((1, -1), (-1, 1)):
            b = placed(**kw)
            kit.new_armature()
            for s in order:
                drop_on_side(b, "arm", s, kw.get("shift", 0.0))
            shown = [p["label"] for p in A.parts()]
            A.apply(bpy.context)
            cs = sorted(c.name for c in A.asset_colls(bpy.context.edit_object))
            left = next((e for e in bpy.context.edit_object.data.edit_bones if e.name.endswith(".L") and e.use_deform),
                        None)
            c_x = (b.matrix_world @ Vector((kw.get("shift", 0.0), 0, 0))).x
            check("arms one by one, %s, order %s" % (name, order),
                  cs == ["Arm.L", "Arm.R"] and (bpy.context.edit_object.matrix_world @ left.head).x > c_x,
                  shown=shown, built=cs)


def bones_of(rig, side):
    """{name: (head, tail, matrix)} of the edit bones of one side"""
    return {e.name: (e.head.copy(), e.tail.copy(), e.matrix.to_quaternion())
            for e in rig.data.edit_bones if e.name.endswith("." + side)}


@section
def mirrored_build_like_symmetrize():
    """the right side a mirrored Build gives against the program's Symmetrize of the left side"""
    for side in ("L", "R"):
        kit.open_body3d()
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        kit.add("spine")
        kit.add("arm", side)
        kit.add("leg", side)
        kit.build_all()
        rig = bpy.context.edit_object
        ours = bones_of(rig, "R")
        ebs = rig.data.edit_bones
        for e in [e for e in ebs if e.name.endswith(".R")]:
            ebs.remove(e)
        rig.data.animation_data_clear()          # the IK/FK drivers hide bones
        for c in rig.data.collections_all:          # hidden bones cannot be selected
            c.is_visible = True
        for e in ebs:
            e.hide = e.hide_select = False
        for e in ebs:
            e.select = e.select_head = e.select_tail = e.name.endswith(".L")
        rig.data.use_mirror_x = False
        bpy.ops.armature.symmetrize(direction='NEGATIVE_X')
        stock = bones_of(rig, "R")
        both = sorted(set(ours) & set(stock))
        at = max(max((ours[n][0] - stock[n][0]).length, (ours[n][1] - stock[n][1]).length) for n in both)
        turn = max(math.degrees(ours[n][2].rotation_difference(stock[n][2]).angle) for n in both)
        turn = min(turn, 360 - turn)
        check("dropped on %s: the same .R bones as Symmetrize makes" % side, set(ours) == set(stock),
              only_built=sorted(set(ours) - set(stock))[:5], only_stock=sorted(set(stock) - set(ours))[:5])
        check("dropped on %s: heads and tails within 0.1 mm of Symmetrize" % side, at < 1e-4,
              mm=round(at * 1000, 4), bones=len(both))
        check("dropped on %s: rolls within 0.1 degree of Symmetrize" % side, turn < 0.1, degrees=round(turn, 4),
              worst=max(both, key=lambda n: ours[n][2].rotation_difference(stock[n][2]).angle))


# --------------------------------------------------------------------------------------------- weights
@section
def weights_stay_on_their_side():
    kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    kit.add("spine")
    kit.add("arm", "L")
    kit.add("leg", "L")
    for p in A.parts():
        p["skin"] = True
    radius = {p["variant"]: p["radius"] for p in A.parts()}
    kit.build_all()
    rig = bpy.context.edit_object
    bpy.ops.object.mode_set(mode='OBJECT')
    body = kit.body()
    V = kit.body_points()
    cx = (V[:, 0].min() + V[:, 0].max()) / 2
    limbs = {c.name: set(json.loads(c["bfa_rigging_bones"])) for c in rig.data.collections_all
             if "bfa_rigging_bones" in c and c.name.startswith(("Arm", "Leg"))}
    worst = {}
    for name, bones in limbs.items():
        groups = {body.vertex_groups[n].index for n in bones if n in body.vertex_groups}
        sign = 1 if name.endswith(".L") else -1
        r = radius["arm" if name.startswith("Arm") else "leg"]
        beyond = np.nonzero((V[:, 0] - cx) * sign < -r)[0]
        largest = 0.0
        for i in beyond:
            largest = max([largest] + [g.weight for g in body.data.vertices[int(i)].groups if g.group in groups])
        worst[name] = (round(largest, 4), len(groups))
    check("both sides of a mirrored Build are bound", sorted(worst) == ["Arm.L", "Arm.R", "Leg.L", "Leg.R"]
          and all(g > 0 for _w, g in worst.values()), limbs=worst)
    check("no weight of a limb beyond the middle by more than its radius", all(w < 0.05 for w, _g in worst.values()),
          largest_weight_and_groups=worst, radius={k: round(v, 3) for k, v in radius.items()})
    print("largest weight beyond the middle:", worst, flush=True)


# --------------------------------------------------------------------------------------------- scaled bodies
@section
def mirror_turned_and_scaled():
    """the armature turned and moved with the body, the object scaled"""
    for name, kw in (("at the origin", {}), ("off", dict(loc=(3, 1, 0))),
                     ("rotated 40 deg", dict(loc=(1, 0, 0), rot=0.7)), ("scaled 2.5", dict(scale=(2.5,) * 3)),
                     ("scaled 0.1", dict(scale=(0.1,) * 3)), ("scaled 0.01", dict(scale=(0.01,) * 3)),
                     ("scaled 100", dict(scale=(100.0,) * 3)), ("scaled unevenly", dict(scale=(1.0, 1.3, 0.8)))):
        b = placed(**kw)
        bpy.context.scene.cursor.location = b.matrix_world.translation
        rig = kit.new_armature(tooled=False)
        rig.rotation_euler.z = kw.get("rot", 0.0)
        bpy.context.view_layer.update()
        rig.data.use_mirror_x = True
        kit.tool_on()
        p, note = drop_on_side(b, "arm", 1)
        if p is None:
            check("mirror " + name, False, why=note)
            continue
        q = mirror.twin_of(p)
        if q is None:
            check("mirror " + name, False, note=note)
            continue
        size = max(kw.get("scale", (1.0,))[0], 0.01)
        A.move_anchor(p["uid"], p["joint_names"][1], p["pos"][p["joint_names"][1]] + Vector((0.01, 0, 0.03)) * size)
        inv = rig.matrix_world.inverted()

        def flipped(v):
            return Vector((-v.x, v.y, v.z))
        worst = max((flipped(inv @ p["pos"][n]) - inv @ q["pos"][n]).length for n in p["joint_names"])
        A.apply(bpy.context)
        r = bpy.context.edit_object
        pairs = [(e, r.data.edit_bones.get(e.name[:-2] + ".R")) for e in r.data.edit_bones if e.name.endswith(".L")]
        off = max((flipped(e.head) - f.head).length for e, f in pairs if f)
        check("mirror " + name, worst < 1e-5 * size and off < 1e-3 * size and all(f for _e, f in pairs),
              handles=round(worst, 7), bones_m=round(off, 6), colls=arm_names())


@section
def scaled_bodies():
    """Mirror to Other Side and the X-Axis Mirror drop on a body scaled 0.1, 1 and 10, with the object scale kept and
    applied"""
    for applied in (True, False):
        for k in (0.1, 1.0, 10.0):
            for mirrored_drop in (True, False):
                body = kit.open_body3d(centre=False)
                body.matrix_world = Matrix.Scale(k, 4) @ body.matrix_world
                bpy.context.view_layer.update()
                if applied:
                    for o in bpy.context.view_layer.objects:
                        o.select_set(o == body)
                    bpy.context.view_layer.objects.active = body
                    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
                vs = kit.body_points()
                lo, hi = vs.min(0), vs.max(0)
                H = hi[2] - lo[2]
                bpy.context.scene.cursor.location = ((lo[0] + hi[0]) / 2, 0, 0)
                rig = kit.new_armature()
                rig.data.use_mirror_x = mirrored_drop
                tag = "scale %g%s %s" % (k, "" if applied else " unapplied",
                                         "x-mirror drop" if mirrored_drop else "mirror to other side")
                got = []
                for kind, x, z in (("arm", 0.30, 0.66), ("leg", 0.06, 0.30)):
                    d = kit.definition(kind)
                    st = None
                    if kind == "arm":          # where the arm is, measured: the middle of the mesh at that x
                        sl = vs[np.abs(vs[:, 0] - ((lo[0] + hi[0]) / 2 + x * H)) < 0.05 * H]
                        z = (float((sl[:, 2].min() + sl[:, 2].max()) / 2) - lo[2]) / H
                    for dx, dz in ((a, b) for a in (0, 0.03, -0.03, 0.06, -0.06) for b in (0, 0.04, -0.04, 0.08)):
                        o = Vector(((lo[0] + hi[0]) / 2 + (x + dx) * H, -5 * k, lo[2] + (z + dz) * H))
                        st = kit.state(d, kind, o, Vector((0, 1, 0)), sockets=[])
                        if st.get("kind") == "ok":
                            break
                    if st.get("kind") != "ok":
                        got.append((kind, "no drop", st.get("reason")))
                        continue
                    st["attach"] = None
                    drop.prepare_build(bpy.context, st)
                    note = A.add_new(bpy.context, st, d)[1]
                    if not mirrored_drop:
                        p = A.current()
                        A.apply(bpy.context)
                        done = next(q for q in A.parts() if q["kind"] == "built" and q["variant"] == p["variant"])
                        A.select(done["uid"])
                        try:
                            note = str(list(bpy.ops.bfa_rig.asset_mirror()))
                        except RuntimeError as ex:
                            note = str(ex).strip()
                    got.append((kind, (st.get("guess") or {}).get("kind"),
                                len([q for q in A.parts() if q["variant"] == kind]), note))
                check(tag, len(got) == 2 and all(len(g) == 4 and g[2] == 2 for g in got), got=got)


# --------------------------------------------------------------------------------------------- undo and redo
@section
def undo_and_redo():
    kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    bpy.ops.ed.undo_push(message="empty")
    kit.add("arm", "L")
    keep.write(rig)
    bpy.ops.ed.undo_push(message="drop")
    dropped = kit.waiting()
    check("a mirrored drop: two wait", len(dropped) == 2, waiting=[w[0] for w in dropped])
    kit.step()
    check("Ctrl Z takes the mirrored drop back", kit.waiting() == [], waiting=[w[0] for w in kit.waiting()])
    kit.step(redo=True)
    back = kit.waiting()
    check("redo brings both back where they were", back == dropped, waiting=[w[0] for w in back])
    p = next(x for x in A.parts() if x["label"] == "Arm.L")
    check("and still a pair", mirror.twin_of(p) is not None)
    kit.build_op()
    built = arm_names()
    check("Build makes both", built == ["Arm.L", "Arm.R"], colls=built)
    kit.step()
    check("Ctrl Z takes the Build back, both wait again",
          arm_names() == [] and [w[0] for w in kit.waiting()] == ["Arm.L", "Arm.R"],
          colls=arm_names(), waiting=[w[0] for w in kit.waiting()])
    kit.step(redo=True)
    both = arm_names() == ["Arm.L", "Arm.R"] and kit.waiting() == []
    check("redo builds both again", both, colls=arm_names())


# --------------------------------------------------------------------------------------------- sockets
@section
def socket_pair_and_waiting_socket():
    kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    lo, hi = kit.bounds()
    put("spine", Vector((0, -20, lo[2] + 0.6 * (hi[2] - lo[2]))))
    spine = A.parts()[0]
    names = sorted(spine["sock_names"])
    left = next(n for n in names if n.endswith("_L") and "hip" in n)
    right = left[:-1] + "R"
    d = kit.definition("leg")
    rig.update_from_editmode()
    socks = A.waiting_sockets(rig, d["plug"])
    st = kit.state(d, "leg", spine["pos"]["sock_" + left[5:]] + Vector((0, -20, 0)), Vector((0, 1, 0)), sockets=socks)
    check("a waiting spine offers its sockets", len(socks) >= 2 and all("waiting" in s for s in socks),
          socks=[s["bone"] for s in socks])
    got = st.get("socket_index") is not None and st["sockets"][st["socket_index"]]["bone"]
    check("a leg on the waiting hip socket takes it", got == "SOCK-hip.L", got=got, kind=st.get("kind"),
          reason=st.get("reason"))
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    leg, _note = A.add_new(bpy.context, st, d)
    root = leg["joint_names"][0]
    off = (leg["pos"][root] - spine["pos"][left]).length
    check("its root sits on the socket", off < 1e-4, off=off)
    A.select(leg["uid"])
    # the socket's handle moves, its pair and both legs' roots follow
    move = Vector((0.03, 0.0, 0.02))
    before = spine["pos"][right].copy()
    A.move_anchor(spine["uid"], left, spine["pos"][left] + move)
    want = mirror.reflect(rig, spine["pos"][left], 0.0)
    check("the other socket follows as a mirror",
          (spine["pos"][right] - want).length < 1e-4 and (spine["pos"][right] - before).length > 0.5 * move.length,
          off=(spine["pos"][right] - want).length)
    twin = mirror.twin_of(leg)
    check("both legs' roots go with their sockets", (leg["pos"][root] - spine["pos"][left]).length < 1e-4
          and twin is not None and (twin["pos"][twin["joint_names"][0]] - spine["pos"][right]).length < 1e-4)
    kit.build_op()
    check("Build stays in Edit Mode, the Tweak tool picked",
          bpy.context.mode == 'EDIT_ARMATURE' and kit.tool()._tool_idname(bpy.context.workspace) == kit.tool().TWEAK,
          mode=bpy.context.mode, tool=kit.tool()._tool_idname(bpy.context.workspace))
    rig = bpy.context.object
    parents = {}
    for c in rig.data.collections_all:
        if "bfa_rigging_bones" in c and c.get("bfa_rig_kind") != "spine":
            bs = [b for b in json.loads(c["bfa_rigging_bones"]) if b in rig.data.bones]
            parents[c.name] = sorted({rig.data.bones[b].parent.name for b in bs
                                      if rig.data.bones[b].parent and rig.data.bones[b].parent.name not in bs})
    check("after Build each leg hangs on the socket of its side",
          "SOCK-hip.L" in parents.get("Leg.L", []) and "SOCK-hip.R" in parents.get("Leg.R", []), parents=parents)


# --------------------------------------------------------------------------------------------- snapping
def front_view():
    """what the drag reads of a 3D view: 1000 x 1000 pixels, orthographic, from the front, 2 m wide around 1 m up"""
    view = Matrix.Rotation(math.radians(-90.0), 4, 'X') @ Matrix.Translation((0, 0, -1.0))
    window = Matrix.Diagonal((1.0, 1.0, -0.01, 1.0))
    c = bpy.context
    return types.SimpleNamespace(
        region=types.SimpleNamespace(width=1000, height=1000, type='WINDOW', tag_redraw=lambda: None),
        region_data=types.SimpleNamespace(view_matrix=view, window_matrix=window, perspective_matrix=window @ view,
                                          is_perspective=False, view_perspective='ORTHO'),
        scene=c.scene, window_manager=c.window_manager, preferences=c.preferences, workspace=None,
        edit_object=c.edit_object, evaluated_depsgraph_get=c.evaluated_depsgraph_get)


def pixel(view, point):
    q = view3d_utils.location_3d_to_region_2d(view.region, view.region_data, point)
    return q.x, q.y


def at(xy, ctrl=False):
    return types.SimpleNamespace(mouse_region_x=xy[0], mouse_region_y=xy[1], mouse_x=xy[0], mouse_y=xy[1], shift=False,
                                 ctrl=ctrl, alt=False, type='MOUSEMOVE', value='NOTHING')


class Gesture(editor._Drag):
    grab = False


def drag(view, p, name, target, ctrl=False):
    """drags the handle to near the world point `target` -> (the gesture, where the handle is, what is lit)"""
    d = Gesture()
    key = (p["uid"], name)
    d.start_drag(view, pixel(view, p["pos"][name]), key, {key})
    d.move_to(view, at(pixel(view, target), ctrl))
    return d, p["pos"][name].copy(), editor.STATE["drag"]["lit"]


def snapping_on_socket(built):
    """an arm dropped away from the spine's socket, its root dragged to it and away again"""
    kit.open_body3d()
    rig = kit.new_armature()
    kit.add("spine")
    if built:
        kit.build_all()
        kit.back_to_edit()
        rig = bpy.context.edit_object
    arm, _note = kit.add("arm", "L", sockets=[])
    arm["socket_ref"] = None
    spine_socks = [s for s in drop.find_sockets(bpy.context.scene, arm["defn"]["plug"]) + A.waiting_sockets(
        rig, arm["defn"]["plug"]) if s["armature"] == rig.name and s["pos"].x > 0]
    sock = spine_socks[0]
    root = arm["joint_names"][0]
    # away from every socket, so that nothing holds it at the start
    away = sock["pos"] + Vector((0.35, 0.0, -0.45))
    A.move_anchor(arm["uid"], root, away)
    A.ADJ["links"] = []
    view = front_view()
    near = sock["pos"] + Vector((0.012, 0.0, 0.008))          # a few pixels beside the socket
    tag = "a built spine" if built else "a waiting spine"
    s = view.scene
    s.tool_settings.use_snap = False
    for snap, ctrl, snaps in ((True, False, True), (False, False, False), (True, True, False), (False, True, True)):
        s.bfa_rig_snap = snap
        d, where, lit = drag(view, arm, root, near, ctrl)
        hit = (where - sock["pos"]).length < 1e-4
        check("%s, Snap %s, Ctrl %s: the socket %s" % (tag, snap, ctrl, "snaps" if snaps else "does not snap"),
              hit == snaps and (lit is not None) == snaps, lit=lit, off=(where - sock["pos"]).length)
        d.finish(view, True)
    s.bfa_rig_snap = True
    d, where, lit = drag(view, arm, root, near)
    d.finish(view, False)
    words = A.attached_words(arm)
    name = sock["label"] if "waiting" in sock else "socket " + sock["bone"].replace("SOCK-", "")
    check("%s: released on the socket, the arm plugs in" % tag, words.endswith(name), words=words, socket=name)
    d, where, lit = drag(view, arm, root, away)
    d.finish(view, False)
    words = A.attached_words(arm)
    check("%s: dragged away it unplugs" % tag, "no socket" in words, words=words)
    # one that was dropped on the socket lets go as well
    arm["socket_ref"] = sock["bone"]
    words = A.attached_words(arm)
    check("%s: dropped on it and dragged away it unplugs" % tag, "no socket" in words, words=words)
    d, where, lit = drag(view, arm, root, near)
    d.finish(view, False)
    kit.build_all()
    rig = bpy.context.edit_object
    bs = [b for c in rig.data.collections_all if c.name == "Arm.L" for b in json.loads(c["bfa_rigging_bones"])]
    parents = sorted({rig.data.edit_bones[b].parent.name for b in bs
                      if rig.data.edit_bones[b].parent and rig.data.edit_bones[b].parent.name not in bs})
    check("%s: after Build the arm hangs on that socket" % tag, sock["bone"] in parents, parents=parents,
          socket=sock["bone"])


@section
def socket_snaps_and_plugs():
    snapping_on_socket(False)
    snapping_on_socket(True)


@section
def nearest_zone_and_own_armature():
    """of two places within reach the nearer one wins; the sockets of another armature are none"""
    kit.open_body3d()
    kit.new_armature()
    kit.add("spine")
    kit.build_all()
    bpy.ops.object.mode_set(mode='OBJECT')
    other = bpy.context.object
    kit.new_armature()
    arm, _note = kit.add("arm", "L", sockets=[])
    view = front_view()
    view.scene.bfa_rig_snap, view.scene.tool_settings.use_snap = True, False
    name = arm["joint_names"][1]
    zones = editor._zones(view, [(arm["uid"], name)], (arm["uid"], name))
    theirs = [s["bone"] for s in drop.find_sockets(bpy.context.scene, "limb_root") if s["armature"] == other.name]
    check("no zone at a socket of another armature", theirs and not [z for z in zones if z["key"][0] == "socket"],
          theirs=theirs, zones=[z["key"] for z in zones])
    free = arm["pos"][name] + Vector((0.0, 0.0, 0.4))
    places = [dict(key=(k,), pos=free + Vector((x, 0.0, 0.0)), label=k) for k, x in (("far", 0.02), ("near", -0.008))]
    zones_of, editor._zones = editor._zones, lambda *_a: places
    try:
        for order in ("far first", "near first"):
            d, where, lit = drag(view, arm, name, free)
            check("the nearer of two zones wins, %s" % order, lit == ("near",), lit=lit)
            d.finish(view, True)
            places.reverse()
        d, where, lit = drag(view, arm, name, free + Vector((0.045, 0.0, 0.0)))
        check("12 px beside a zone it snaps", lit == ("far",), lit=lit)
        d.finish(view, True)
        d, where, lit = drag(view, arm, name, free + Vector((0.06, 0.0, 0.0)))
        check("20 px beside a zone it does not", lit is None, lit=lit)
        d.finish(view, True)
    finally:
        editor._zones = zones_of


@section
def scene_snap_settings():
    """with the program's magnet on, the handle snaps as the scene's snap settings say"""
    kit.open_body3d()
    kit.new_armature()
    arm, _note = kit.add("arm", "L", sockets=[])
    view = front_view()
    s = view.scene
    s.bfa_rig_snap, s.tool_settings.use_snap = True, True
    name = arm["joint_names"][1]
    start = arm["pos"][name].copy()
    target = start + Vector((0.0, 0.0, 0.33))          # beside the body: nothing under the pointer
    step = 10.0 ** round(math.log10(A.px_world(view.region, view.region_data, start, 25.0)))
    s.tool_settings.snap_elements_base = {'INCREMENT'}
    d, where, lit = drag(view, arm, name, target)
    moved = where - start
    check("increment: in whole steps of the view from where it started", lit is None and abs(moved.z - 0.3) < 1e-4
          and "%g" % step in editor.STATE["drag"]["snapped"], moved=moved, word=editor.STATE["drag"]["snapped"],
          step=step)
    d.finish(view, True)
    s.tool_settings.snap_elements_base = {'GRID'}
    d, where, lit = drag(view, arm, name, target)
    check("grid: on the world's grid", all(abs(v / step - round(v / step)) < 1e-4 for v in where), at=where,
          step=step)
    d.finish(view, True)
    s.tool_settings.snap_elements_base = {'VERTEX'}
    V = kit.body_points()
    front = V[np.abs(V[:, 0] - start.x) < 0.04]          # a vertex of the arm's front, seen from the front
    front = front[np.abs(front[:, 2] - start.z) < 0.1]
    front = front[np.argmin(front[:, 1])]
    d, where, lit = drag(view, arm, name, Vector(front))
    near = float(np.linalg.norm(V - np.array(tuple(where)), axis=1).min())
    check("vertex: on a vertex of the mesh", near < 1e-5, off=near, word=editor.STATE["drag"]["snapped"])
    d.finish(view, True)
    s.tool_settings.snap_elements_base = {'EDGE'}
    d, where, lit = drag(view, arm, name, start + Vector((0.013, 0.0, 0.007)))
    check("edge: on an edge of the mesh", editor.STATE["drag"]["snapped"] == "edge", at=where,
          word=editor.STATE["drag"]["snapped"])
    d.finish(view, True)
    s.tool_settings.snap_elements_base = {'INCREMENT'}
    _at, coarse = editor.scene_snap(view, pixel(view, target), start, target, False)
    _at, fine = editor.scene_snap(view, pixel(view, target), start, target, True)
    check("Shift makes the steps ten times finer", "%g" % step in coarse and "%g" % (step / 10) in fine,
          coarse=coarse, fine=fine)
    s.tool_settings.use_snap, s.tool_settings.snap_elements_base = False, {'INCREMENT'}
    d, where, lit = drag(view, arm, name, target)
    check("magnet off: no steps", (where - target).length < 1e-3, off=(where - target).length)
    d.finish(view, True)


@section
def built_asset_snaps():
    """the handles of a built asset snap as those of a waiting one, and the status bar says what Ctrl does"""
    kit.open_body3d()
    kit.new_armature()
    kit.add("spine")
    kit.add("arm", "L", sockets=[])
    kit.build_all()
    kit.back_to_edit()
    arm = next(x for x in A.parts() if x["kind"] == "built" and x["variant"] == "arm")
    A.select(arm["uid"])
    view = front_view()
    view.scene.bfa_rig_snap, view.scene.tool_settings.use_snap = True, False
    rig = bpy.context.edit_object
    sock = next(s for s in drop.find_sockets(bpy.context.scene, "limb_root") if s["armature"] == rig.name
                and s["pos"].x > 0)
    root = arm["joint_names"][0]
    A.move_anchor(arm["uid"], root, sock["pos"] + Vector((0.3, 0, -0.4)))
    d, where, lit = drag(view, arm, root, sock["pos"] + Vector((0.01, 0, 0.0)))
    check("a built arm's handle snaps to the socket", (where - sock["pos"]).length < 1e-4 and lit is not None, lit=lit)
    d.finish(view, True)
    words = []

    class Lay:
        def label(self, text="", icon='NONE'):
            words.append(text)

    kit.tool()._status_keys(Lay(), bpy.context)
    check("the status bar names Ctrl for a built asset", "Snap off" in words, words=words)


# --------------------------------------------------------------------------------------------- the interface
class Layout:
    """takes every call a draw function makes and records the words, the operators, the properties and widths kept"""

    def __init__(self, log):
        self.__dict__["log"] = log

    def __setattr__(self, name, value):
        self.log.append((name, [], {"value": value}))

    def __getattr__(self, name):
        def call(*a, **k):
            self.log.append((name, [x for x in a if isinstance(x, str)], k))
            return Layout(self.log)
        return call


def operators(log):
    return [a[0] for n, a, _k in log if n == "operator"]


def props(log):
    return [a[0] for n, a, _k in log if n == "prop"]


def mirror_beside_x(view):
    """the call in space_view3d.py is what puts Mirror to Other Side in the tool settings; a merge must not drop it"""
    check("the add-on offers draw_mirror_beside_x", callable(getattr(tool_ui, "draw_mirror_beside_x", None)))
    with open(space_view3d.__file__, encoding="utf-8") as f:
        source = f.read()
    check("space_view3d.py calls draw_mirror_beside_x", "draw_mirror_beside_x(sub, context)" in source)

    def settings(addons):
        """the stock mode settings of Armature Edit Mode as (call, words) with the add-ons `addons` turned on"""
        log = []
        context = types.SimpleNamespace(**vars(view), object=view.edit_object,
                                        tool_settings=view.scene.tool_settings)
        context.preferences = types.SimpleNamespace(view=view.preferences.view, addons=addons)
        bpy.types.VIEW3D_HT_tool_header.draw_mode_settings(types.SimpleNamespace(layout=Layout(log)), context)
        return [(n, a[-1] if a else "") for n, a, _k in log]

    on, off = settings({"bfa_rigging": True}), settings({})
    x, button = ("prop", "use_mirror_x"), ("operator", "bfa_rig.asset_mirror")
    check("Mirror to Other Side follows the X-Axis Mirror button",
          x in on and on[on.index(x) + 1] == button and on.count(button) == 1, on=on)
    check("add-on off: the stock tool settings", button not in off and off == [e for e in on if e != button], off=off)
    real = tool_ui.draw_mirror_beside_x

    def broken(_layout, _context):
        raise RuntimeError("broken add-on (expected by this test)")

    tool_ui.draw_mirror_beside_x = broken
    said = io.StringIO()
    try:
        with contextlib.redirect_stderr(said):
            got = [settings({"bfa_rigging": True}) for _ in range(3)][-1]
    except RuntimeError:
        got = None
    finally:
        tool_ui.draw_mirror_beside_x = real
    check("a broken add-on leaves the tool settings whole", got == off, got=got)
    check("three redraws of a broken add-on print one traceback", said.getvalue().count("Traceback") == 1,
          said=said.getvalue())


@section
def interface():
    kit.open_body3d()
    kit.new_armature()
    kit.add("arm", "L")
    context = bpy.context
    listed = {e[0]: e for e in tool_ui.entries(context) if e}
    check("Mirror to Other Side is listed with its icon",
          listed.get("bfa_rig.asset_mirror", ("", "", ""))[2] == 'RIG_ASSET_MIRROR_OTHER_SIDE')
    log = []
    tool_ui.draw_menu(Layout(log), context)
    check("the Armature menu has Mirror and Snap",
          {"bfa_rig.asset_mirror", "bfa_rig.snap_toggle"} <= set(operators(log)), ops=operators(log))
    shelf = tool_ui.VIEW3D_PT_bfa_rig_tools_build.shown(None, context)
    ids = [e[0] for e in shelf if e]
    check("the tool shelf has Mirror and Snap", "bfa_rig.asset_mirror" in ids and "bfa_rig.snap_toggle" in ids, ids=ids)
    wide = types.SimpleNamespace(type='TOOL_HEADER', width=1600)
    view = types.SimpleNamespace(region=wide, preferences=context.preferences, mode=context.mode, scene=context.scene,
                                 edit_object=context.edit_object, workspace=context.workspace,
                                 window_manager=context.window_manager)
    log = []
    tool_ui.draw_settings(Layout(log), view)
    ops_ = operators(log)
    check("the tool's own group in order: Snap and the flips after the handle steps, Remove last, no Mirror",
          ops_ == ["bfa_rig.build_apply", "bfa_rig.build_cancel", "bfa_rig.build_undo", "bfa_rig.build_redo",
                   "bfa_rig.snap_toggle", "bfa_rig.build_flip", "bfa_rig.build_flip_bend", "bfa_rig.asset_adjust",
                   "bfa_rig.asset_remove"], ops=ops_)
    buttons = [(a[0], k) for n, a, k in log if n == "operator"]
    snap = dict(buttons).get("bfa_rig.snap_toggle", {})
    check("the Snap button is an icon, drawn pressed as Snap is on",
          snap.get("text") == "" and snap.get("depress") == context.scene.bfa_rig_snap, snap=snap)
    words = {i: k.get("text") for i, k in buttons}
    check("a wide bar: the flips in words", (words.get("bfa_rig.build_flip"), words.get("bfa_rig.build_flip_bend"))
          == ("Flip Root", "Flip Bend"), words=words)
    appended = [f.__name__ for f in getattr(bpy.types.VIEW3D_HT_tool_header.draw, "_draw_funcs", [])
                if f.__module__.startswith("bfa_rigging")]
    check("nothing of the add-on is appended after Options", not appended, appended=appended)
    narrow = types.SimpleNamespace(**vars(view))
    narrow.region = types.SimpleNamespace(type='TOOL_HEADER', width=700)
    log = []
    tool_ui.draw_settings(Layout(log), narrow)
    words = {a[0]: k.get("text") for n, a, k in log if n == "operator"}
    check("a narrow bar: the answers in words, the flips as icons",
          (words.get("bfa_rig.build_apply"), words.get("bfa_rig.build_cancel"), words.get("bfa_rig.build_flip"),
           words.get("bfa_rig.build_flip_bend")) == ("Build", "Cancel", "", ""), words=words)
    for place, region_type in (("the sidebar's Tool tab", 'UI'), ("the Properties editor", 'WINDOW')):
        other = types.SimpleNamespace(**vars(view))
        other.region = types.SimpleNamespace(type=region_type, width=300)
        log = []
        tool_ui.draw_settings(Layout(log), other)
        check("%s: no operators, it holds properties only" % place, not log, log=log)

    def kept(log):          # the room Cancel keeps, in buttons' heights
        return [k["value"] for n, _a, k in log if n == "ui_units_x"]
    log = []
    tool_ui.draw_settings(Layout(log), view)
    one = kept(log)
    kit.add("arm", "R")
    said = {}
    for bar in (view, narrow):
        log = []
        tool_ui.draw_settings(Layout(log), bar)
        if bar is view:
            check("a wide bar: Cancel keeps the room of Cancel All, so undo and redo stay under the pointer",
                  len(one) == 1 and one[0] > 3.0 and one == kept(log), one=one, two=kept(log))
        said[bar.region.width] = {a[0]: k.get("text") for n, a, k in log if n == "operator"}["bfa_rig.build_cancel"]
    check("two waiting: Cancel All, but a narrow bar keeps the width of Cancel",
          said == {1600: "Cancel All", 700: "Cancel"}, said=said)
    mirror_beside_x(view)
    context.scene.bfa_rig_snap = True
    log = []
    tool_ui.draw_tool_properties(Layout(log), context)
    on = props(log)
    check("sidebar: the Snap checkbox and its child", on[:2] == ["bfa_rig_snap", "bfa_rig_adj_snap"], props=on)
    was = context.scene.bfa_rig_snap
    bpy.ops.bfa_rig.snap_toggle()
    log = []
    tool_ui.draw_tool_properties(Layout(log), context)
    off = props(log)
    check("the button toggles Snap; off, the child collapses",
          was and not context.scene.bfa_rig_snap and "bfa_rig_adj_snap" not in off, props=off)
    check("no mirror toggle of the tool's own", "use_mirror_x" not in on + off)
    with open(tool_ui.__file__, encoding="utf-8") as f:
        check("no use_mirror_x drawn anywhere in the tool's interface", '"use_mirror_x"' not in f.read())
    with open(entry.__file__, encoding="utf-8") as f:
        check("no mirror hook asked for", "tools_with_own_mirror" not in f.read())
    classes = {c.bl_idname: c for c in tool_ui.classes if hasattr(c, "bl_idname")}
    check("no icon on a panel title", all("icon" not in getattr(c, "bl_label", "").lower() for c in classes.values()))


kit.main("test_mirror_snap_sockets")
