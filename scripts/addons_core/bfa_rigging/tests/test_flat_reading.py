# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Reading flat cutout characters (#7201): which targets are flat, the limbs and the spine of the flat test character, and
a reading that follows every change of the file.

data/flat_body.blend holds the mesh objects, with plain colour materials and nothing else, of a flat figure made by
script (14 rounded pieces, 1.8 m, arms down at an angle, facing -Y, each piece at a depth of its own as cutout rigs
layer them). data/flat_expected.json holds
"known", the joints the figure was made with, and "read", what the reading answered on it when this test was written
(u = world X, v = world Z). A deliberate change of the reading puts its new numbers there.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_flat_reading.py
"""

import json
import math
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kit_test as K
from kit_test import check, section

import bpy
import numpy as np
from mathutils import Matrix, Vector

from bfa_rigging import drop, flat, flat_chain

with open(os.path.join(K.DATA, "flat_expected.json"), encoding="utf-8") as _f:
    EXPECTED = json.load(_f)
KNOWN, READ = EXPECTED["known"], EXPECTED["read"]
LIMBS = ("arm.L", "arm.R", "leg.L", "leg.R")
NAMES = dict(arm=["shoulder", "elbow", "wrist", "hand_tip"], leg=["hip", "knee", "ankle", "toe_tip"])
NORMAL = (0.0, -1.0, 0.0)
TOL_KNOWN = 0.012          # metres, a read joint against the one the figure was made with (9 mm at most today)
TOL_READ = 0.0005          # ... and against what was read before


# --------------------------------------------------------------------------------------------- the figure
def open_flat():
    """an empty scene with the flat figure -> {name: object}"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(os.path.join(K.DATA, "flat_body.blend")) as (src, dst):
        dst.objects = src.objects
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    return {o.name: o for o in dst.objects}


def dg():
    return bpy.context.evaluated_depsgraph_get()


def reading(normal=NORMAL):
    return flat.scene_of(dg(), bpy.context.scene, normal)


def read_limb(limb, M=None, F=None):
    """a drop on the middle of the limb's first segment, seen from the front; M: where the figure was moved to"""
    M = M or Matrix()
    kind = limb[:3]
    a, b = list(KNOWN[limb].values())[:2]
    mid = M @ ((Vector(a) + Vector(b)) / 2)
    n = Vector(NORMAL)
    if M != Matrix():
        n = (M.to_3x3() @ n).normalized()
    F = F or reading(tuple(n))
    hits = F.pick_all(mid + n * 20.0 * max(1.0, max(M.to_scale())), -n)
    if not hits:
        return F, dict(ok=False, reason="the ray hits nothing", piece=None)
    return F, flat_chain.find(F, hits, kind, NAMES[kind], kind == "leg")


def world(F, joints):
    """the joints on the figure's own plane (depth 0)"""
    return [F.world(q, 0.0) for q in joints]


def off(points, want, M=None):
    """the largest distance in the character's plane, in metres of the unmoved figure"""
    M = M or Matrix()
    inv = M.inverted()
    out = 0.0
    for p, w in zip(points, want):
        d = inv @ p - Vector(w)
        out = max(out, math.hypot(d.x, d.z))
    return out


def as_world(uv):
    return [(u, 0.0, v) for u, v in uv]


def all_limbs(tag, M=None, limbs=LIMBS, rename=None):
    """every limb read and equal to the recorded one, pieces included; rename: {old piece name: new}"""
    for limb in limbs:
        F, res = read_limb(limb, M)
        name = "%s: %s" % (tag, limb)
        if not check(name + " is read", res["ok"], reason=res.get("reason")):
            continue
        m = res["model"]
        miss = off(world(F, m["joints"]), as_world(READ[limb]["joints"]), M)
        check(name + " joints as recorded", len(m["joints"]) == 4 and miss <= TOL_READ, mm=round(miss * 1000, 2))
        want = {(rename or {}).get(i, i) for i in READ[limb]["chosen"]}
        check(name + " pieces", set(m["chosen"]) == want and m["ask"] == READ[limb]["ask"], chosen=m["chosen"],
              ask=m["ask"])


# --------------------------------------------------------------------------------------------- reading
@section
def limbs():
    objs = open_flat()
    check("the figure has its 14 pieces", len(objs) == 14, n=len(objs))
    check("every piece is flat", all(flat.is_flat(o) for o in objs.values()),
          no=[n for n, o in objs.items() if not flat.is_flat(o)])
    F = reading()
    check("every piece is read", sorted(p.id for p in F.pieces) == sorted(objs), n=len(F.pieces))
    for limb in LIMBS:
        F, res = read_limb(limb)
        if not check(limb + " is read", res["ok"], reason=res.get("reason")):
            continue
        m = res["model"]
        pts = world(F, m["joints"])
        known, recorded = off(pts, list(KNOWN[limb].values())), off(pts, as_world(READ[limb]["joints"]))
        check(limb + " joints near the known ones", len(pts) == 4 and known <= TOL_KNOWN, mm=round(known * 1000, 1))
        check(limb + " joints as recorded", recorded <= TOL_READ, mm=round(recorded * 1000, 2))
        check(limb + " pieces and segments", m["chosen"] == READ[limb]["chosen"] and m["slots"] == READ[limb]["slots"],
              chosen=m["chosen"], slots=m["slots"])
        check(limb + " asks nothing", m["ask"] == [], ask=m["ask"])
        check(limb + " side", flat_chain.side_of(m) == limb[-1], side=flat_chain.side_of(m))


@section
def kept_answers():
    """a limb asked again is the same answer in a model of its own: what is changed in one does not reach the next"""
    open_flat()
    F, first = read_limb("arm.L")
    before = [tuple(q) for q in first["model"]["joints"]]
    flat_chain.click_joint(first["model"], 1, (0.4, 1.2))
    flat_chain.toggle(first["model"], "hand.L")
    _F, again = read_limb("arm.L", F=F)
    m = again["model"]
    check("a model of its own", m is not first["model"] and not m["clicked"])
    check("untouched by the corrections", [tuple(q) for q in m["joints"]] == before
          and m["chosen"] == READ["arm.L"]["chosen"], chosen=m["chosen"])
    check("flipped is another answer", flat_chain.find(F, F.pick_all((0.295, -20.0, 1.305), (0.0, 1.0, 0.0)), "arm",
                                                       NAMES["arm"], False, flip=True)["model"]["joints"][0][1] <
          m["joints"][0][1])
    hits = F.pick_all((0.295, -20.0, 1.305), (0.0, 1.0, 0.0))
    res = flat_chain.find(F, hits, "arm", NAMES["arm"], False, excluded={"upper_arm.L"})
    check("a taken piece is another answer", not res["ok"], reason=res.get("reason"))


@section
def trunk():
    open_flat()
    F = reading()
    res = flat_chain.spine(F, F.pick_all((0.0, -20.0, 1.2), (0.0, 1.0, 0.0)))
    if not check("spine is read", res["ok"], reason=res.get("reason")):
        return
    want = READ["spine"]
    miss = off(world(F, res["joints"]), as_world(want["joints"]))
    check("spine joints as recorded", len(res["joints"]) == 5 and miss <= TOL_READ, mm=round(miss * 1000, 2))
    heights = [float(q[1]) for q in res["joints"]]
    check("spine goes up the torso", heights == sorted(heights) and max(
        abs(float(q[0])) for q in res["joints"]) < 0.005, heights=heights)
    check("spine sockets", sorted(res["sockets"]) == sorted(want["sockets"]))
    for name, q in want["sockets"].items():
        miss = off(world(F, [res["sockets"][name]]), as_world([q]))
        check("socket " + name, miss <= TOL_READ, mm=round(miss * 1000, 2))
    for limb, socket in (("arm.L", "shoulder_L"), ("arm.R", "shoulder_R"), ("leg.L", "hip_L"), ("leg.R", "hip_R")):
        root = Vector(list(KNOWN[limb].values())[0])
        miss = off(world(F, [res["sockets"][socket]]), [root])
        check("socket %s at the root of the %s" % (socket, limb), miss <= 0.08, mm=round(miss * 1000))
    check("the piece is the torso", res["piece"].id == "torso" and flat_chain.torso_of(F, list(F.by_id)).id == "torso")
    check("an upright body", flat_chain.facing(F, F.by_id["torso"]) == 0)


@section
def refusals():
    open_flat()
    F = reading()
    hits = F.pick_all((0.0, -20.0, 1.2), (0.0, 1.0, 0.0))
    res = flat_chain.find(F, hits, "arm", NAMES["arm"], False)
    check("an arm on the torso is refused in words", not res["ok"] and res["reason"] ==
          "this is the body: drop on an arm piece", reason=res.get("reason"))
    res = flat_chain.find(F, hits, "leg", NAMES["leg"], True)
    check("a leg on the torso is refused in words", not res["ok"] and res["reason"] ==
          "this is the body: drop on a leg piece", reason=res.get("reason"))
    check("a ray beside the figure hits no piece", F.pick_all((3.0, -20.0, 1.0), (0.0, 1.0, 0.0)) == [])
    check("a ray along the plane hits no piece", F.pick_all((-20.0, 0.0, 1.2), (1.0, 0.0, 0.0)) == [])


@section
def mirrored():
    """the same figure seen in a mirror: the joints mirror, and what was on its left is on its right"""
    objs = open_flat()
    M = Matrix.Scale(-1.0, 4, Vector((1.0, 0.0, 0.0)))
    for o in objs.values():
        o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()
    for limb in LIMBS:
        kind = limb[:3]
        a, b = list(KNOWN[limb].values())[:2]
        mid = M @ ((Vector(a) + Vector(b)) / 2)
        F = reading()
        res = flat_chain.find(F, F.pick_all((mid.x, -20.0, mid.z), (0.0, 1.0, 0.0)), kind, NAMES[kind], kind == "leg")
        if not check("mirrored %s is read" % limb, res["ok"], reason=res.get("reason")):
            continue
        m = res["model"]
        want = [M @ Vector(w) for w in as_world(READ[limb]["joints"])]
        miss = off(world(F, m["joints"]), want)
        # the grid cells do not mirror exactly: a cell or two
        check("mirrored %s joints" % limb, miss <= 0.006, mm=round(miss * 1000, 2))
        check("mirrored %s is on the other side" % limb, flat_chain.side_of(m) != limb[-1], side=flat_chain.side_of(m))


# degrees the figure is turned in its own plane: both ways, and on its head
LEANS = (0, 5, -5, 11, -11, 20, -20, 45, -45, 90, -90, 180)
TOL_LEAN = 0.001          # metres, a joint of the leaning figure against the turned upright one


@section
def leaning():
    """a figure that leans or lies in its plane is read as the upright one, turned: left and right, the root ends and
    every joint follow the body, not the world. Upside down too: it is the same drawing, and its left hand stays its
    left"""
    for degrees in LEANS:
        objs = open_flat()
        M = Matrix.Rotation(math.radians(degrees), 4, 'Y')
        for o in objs.values():
            o.matrix_world = M @ o.matrix_world
        bpy.context.view_layer.update()
        for limb in LIMBS:
            tag = "%d degrees: %s" % (degrees, limb)
            _F, res = read_limb(limb, M)
            if not check(tag + " is read", res["ok"], reason=res.get("reason")):
                continue
            m = res["model"]
            check(tag + " side", flat_chain.side_of(m) == limb[-1], side=flat_chain.side_of(m))
            miss = off(world(m["F"], m["joints"]), as_world(READ[limb]["joints"]), M)
            check(tag + " joints turned with the figure, root first", len(m["joints"]) == 4 and miss <= TOL_LEAN,
                  mm=round(miss * 1000, 2))
            check(tag + " pieces", m["chosen"] == READ[limb]["chosen"] and m["slots"] == READ[limb]["slots"]
                  and m["ask"] == [], chosen=m["chosen"], ask=m["ask"])
        n = tuple((M.to_3x3() @ Vector(NORMAL)).normalized())
        F = reading(n)
        res = flat_chain.spine(F, F.pick_all(M @ Vector((0.0, -20.0, 1.2)), (0.0, 1.0, 0.0)))
        tag = "%d degrees: spine" % degrees
        if not check(tag + " is read", res["ok"] and not res.get("front"), reason=res.get("reason")):
            continue
        want = READ["spine"]
        miss = off(world(res.get("F", F), res["joints"]), as_world(want["joints"]), M)
        check(tag + " joints turned with the figure", miss <= TOL_LEAN, mm=round(miss * 1000, 2))
        miss = max(off(world(res.get("F", F), [res["sockets"][k]]), as_world([q]), M)
                   for k, q in want["sockets"].items())
        check(tag + " sockets on the same sides", miss <= TOL_LEAN, mm=round(miss * 1000, 2))


@section
def upright_grid_kept():
    """what says nothing about a lean leaves the world's up in charge: an upright figure, a lone limb, a torso with arms
    only"""
    open_flat()
    F = reading()
    check("the upright figure is read on the upright grid",
          all(flat_chain.own_reading(F, p) is F for p in F.pieces))
    for gone, tag in ((("thigh", "shin", "foot"), "no legs"), (("thigh", "shin", "foot", "head"), "no legs, no head"),
                      (("torso", "head"), "no torso")):
        objs = open_flat()
        for name, o in objs.items():
            if name.split(".")[0] in gone:
                bpy.data.objects.remove(o)
        bpy.context.view_layer.update()
        F = reading()
        check("%s: the upright grid" % tag, all(flat_chain.own_reading(F, p) is F for p in F.pieces))


@section
def missing_limb():
    objs = open_flat()
    for name in ("upper_arm.R", "forearm.R", "hand.R"):
        bpy.data.objects.remove(objs[name])
    bpy.context.view_layer.update()
    all_limbs("one arm gone", limbs=("arm.L", "leg.L", "leg.R"))
    _F, res = read_limb("arm.R")
    check("the missing arm is not made up", not res["ok"], chosen=res.get("model", {}).get("chosen"))
    objs = open_flat()
    for name in ("forearm.L", "hand.L"):
        bpy.data.objects.remove(objs[name])
    bpy.context.view_layer.update()
    F, res = read_limb("arm.L")
    check("an arm of one piece keeps to that piece", not res["ok"] or res["model"]["chosen"] == ["upper_arm.L"],
          got=res.get("reason") or res["model"]["chosen"])


@section
def names_and_collections():
    objs = open_flat()
    renamed = {}
    for k, name in enumerate(sorted(objs, key=lambda n: (len(n), n[::-1]))):
        renamed[name] = "Plane.%03d" % k
        objs[name].name = objs[name].data.name = renamed[name]
    bpy.context.view_layer.update()
    all_limbs("unhelpful names", rename=renamed)

    objs = open_flat()
    scene = bpy.context.scene
    groups = [bpy.data.collections.new("group %d" % i) for i in range(3)]
    scene.collection.children.link(groups[0])
    groups[0].children.link(groups[1])
    scene.collection.children.link(groups[2])
    for k, o in enumerate(objs.values()):
        scene.collection.objects.unlink(o)
        groups[k % 3].objects.link(o)
    bpy.context.view_layer.update()
    all_limbs("several collections")

    # a piece that is not shown is not part of the drawing
    bpy.data.objects["hand.L"].hide_set(True)
    bpy.context.view_layer.update()
    check("a hidden piece is not read", "hand.L" not in reading().by_id)
    bpy.data.objects["hand.L"].hide_set(False)
    bpy.context.view_layer.update()
    check("shown again, it is read", "hand.L" in reading().by_id)
    bpy.context.view_layer.layer_collection.children["group 2"].exclude = True
    bpy.context.view_layer.update()
    check("an excluded collection is not read", len(reading().pieces) == 10, n=len(reading().pieces))


# --------------------------------------------------------------------------------------------- what is flat
def mesh_object(name, verts, faces=(), edges=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, faces)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def card(name, x0, x1, z0, z1, y=0.0):
    return mesh_object(name, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 2, 3)])


def join(objects):
    with bpy.context.temp_override(active_object=objects[0], selected_editable_objects=objects,
                                   selected_objects=objects, object=objects[0]):
        bpy.ops.object.join()
    bpy.context.view_layer.update()
    return objects[0]


def strip(name, a, b, r, y):
    """a flat piece with round ends from a to b (x, z), at a depth of its own"""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    side = np.array((-d[1], d[0]))
    turns = [math.pi * k / 10 for k in range(11)]
    pts = [a + side * r * math.cos(t) - d * r * math.sin(t) for t in turns]
    pts += [b - side * r * math.cos(t) + d * r * math.sin(t) for t in turns]
    return mesh_object(name, [(x, y, z) for x, z in pts], [tuple(range(len(pts)))])


@section
def standing_bodies_kept():
    """what a turned reading must not take for a lean: an animal with short legs and a long heavy tail, and raised arms
    on a figure without legs or without a head"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    strip("torso", (0.0, 0.35), (1.1, 0.35), 0.2, 0.0)
    strip("tail", (-0.15, 0.35), (-1.0, 0.2), 0.06, 0.03)
    strip("neck", (1.19, 0.39), (1.42, 0.5), 0.11, 0.02)
    strip("head", (1.42, 0.5), (1.52, 0.52), 0.12, 0.01)
    for name, x, y in (("front near", 1.1, -0.05), ("front far", 1.0, 0.05), ("hind near", 0.1, -0.04),
                       ("hind far", 0.0, 0.06)):
        strip(name + " thigh", (x, 0.29), (x + 0.02, 0.16), 0.05, y)
        strip(name + " shin", (x + 0.02, 0.16), (x, 0.05), 0.04, y - 0.001)
    bpy.context.view_layer.update()
    F = reading()
    check("a low animal: the upright grid", all(flat_chain.own_reading(F, p) is F for p in F.pieces))
    for name, x, side in (("front near", 1.1, "Front.R"), ("hind far", 0.0, "Hind.L")):
        hits = [h for h in F.pick_all((x + 0.01, -20.0, 0.2), (0.0, 1.0, 0.0)) if h[1].obj.startswith(name)]
        res = flat_chain.find(F, hits, "leg", NAMES["leg"], True)
        got = flat_chain.side_of(res["model"]) if res["ok"] else res["reason"]
        check("a low animal: %s is %s" % (name, side), got == side, got=got)

    for tag, low, legs, head in (("a robe", 0.5, False, True), ("no head", 0.95, True, False)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        strip("torso", (0.0, low), (0.0, 1.45), 0.2, 0.0)
        if head:          # an oval one on a neck, so that it does not touch the torso
            strip("neck", (0.0, 1.6), (0.0, 1.78), 0.05, 0.02)
            strip("head", (0.0, 1.88), (0.0, 2.04), 0.13, -0.03)
        for s in (1, -1):
            strip("arm %d" % s, (0.17 * s, 1.45), (0.3 * s, 1.85), 0.08, -0.05)
            strip("forearm %d" % s, (0.3 * s, 1.85), (0.36 * s, 2.2), 0.07, -0.051)
            if legs:
                strip("thigh %d" % s, (0.1 * s, 0.9), (0.11 * s, 0.65), 0.05, -0.04)
                strip("shin %d" % s, (0.11 * s, 0.65), (0.11 * s, 0.4), 0.04, -0.041)
        bpy.context.view_layer.update()
        F = reading()
        res = flat_chain.find(F, F.pick_all((0.235, -20.0, 1.65), (0.0, 1.0, 0.0)), "arm", NAMES["arm"], False)
        got = flat_chain.side_of(res["model"]) if res["ok"] else res["reason"]
        check("raised arms, %s: left stays left" % tag, got == "L" and res["model"]["F"] is F, got=got)


@section
def the_lean_is_kept():
    """the body's axis is worked out from every triangle of the torso: once for a reading, not at every mouse move"""
    open_flat()
    F = reading()
    was, asked = flat_chain.body_up, []
    flat_chain.body_up = lambda F, piece: asked.append(piece.id) or was(F, piece)
    try:
        for _ in range(5):
            read_limb("arm.L", F=F)
    finally:
        flat_chain.body_up = was
    check("the lean of a piece is asked once", asked == ["upper_arm.L"], asked=asked)


@section
def bodies_are_not_flat():
    body = K.open_body3d()
    check("the 3D body", not flat.is_flat(body))
    for axis in range(3):
        body.scale = (1.0, 1.0, 1.0)
        body.scale[axis] = 0.3
        bpy.context.view_layer.update()
        check("the body scaled thin on %s" % "XYZ"[axis], not flat.is_flat(body))
    body.scale = (1.0, 1.0, 1.0)
    body.rotation_euler.z = math.radians(90.0)
    bpy.context.view_layer.update()
    check("the body seen from the side", not flat.is_flat(body))
    body.rotation_euler.z = 0.0
    cape = card("cape", -0.3, 0.3, 0.5, 1.45, y=0.2)
    held = card("card", 0.75, 0.95, 1.3, 1.5, y=-0.05)
    bpy.context.view_layer.update()
    check("a body with a flat cape and a flat card stays 3D", not flat.is_flat(body))
    check("the cape and the card are flat by themselves", flat.is_flat(cape) and flat.is_flat(held))
    F = reading()
    check("only the flat objects are read", sorted(p.id for p in F.pieces) == ["cape", "card"], read=list(F.by_id))
    check("one mesh of a body and a card stays 3D", not flat.is_flat(join([body, card("tag", 0.5, 0.7, 1.0, 1.2)])))


@section
def flat_stays_flat():
    def every(objs, tag):
        no = [o.name for o in objs if not flat.is_flat(o)]
        check("flat: " + tag, not no, no=no)

    moves = (("lying on the ground", Matrix.Rotation(math.radians(-90.0), 4, 'X')),
             ("seen from the side", Matrix.Rotation(math.radians(90.0), 4, 'Z')),
             ("in a tilted plane", Matrix.Rotation(math.radians(30.0), 4, 'X') @
              Matrix.Rotation(math.radians(20.0), 4, 'Z')),
             ("moved", Matrix.Translation((5.0, -3.0, 2.0))),
             ("scaled 0.001", Matrix.Scale(0.001, 4)),
             ("scaled 0.01", Matrix.Scale(0.01, 4)),
             ("scaled 100", Matrix.Scale(100.0, 4)))
    for tag, M in moves:
        objs = open_flat()
        for o in objs.values():
            o.matrix_world = M @ o.matrix_world
        bpy.context.view_layer.update()
        every(objs.values(), tag)
        n = (M.to_3x3() @ Vector(NORMAL)).normalized()
        size = max(M.to_scale())
        F = reading(tuple(n))
        if not check(tag + ": every piece read", len(F.pieces) == 14, n=len(F.pieces)):
            continue
        for limb in ("arm.L", "leg.R"):
            a, b = list(KNOWN[limb].values())[:2]
            mid = M @ ((Vector(a) + Vector(b)) / 2)
            kind = limb[:3]
            res = flat_chain.find(F, F.pick_all(mid + n * 20.0 * max(1.0, size), -n), kind, NAMES[kind], kind == "leg")
            if not check("%s: %s is read" % (tag, limb), res["ok"], reason=res.get("reason")):
                continue
            # the plane's own axes are not the figure's: compare what does not depend on them, the lengths of the
            # segments and the distance of each joint from the known one
            # this plane holds the figure leaning by 11 degrees: the joints are on the grid turned with it
            pts = [M.inverted() @ p for p in world(res["model"]["F"], res["model"]["joints"])]
            each = [math.hypot(p.x - w[0], p.z - w[2]) for p, w in zip(pts, KNOWN[limb].values())]
            check("%s: %s joints" % (tag, limb), max(each) <= TOL_KNOWN, mm=[round(d * 1000, 1) for d in each])

    objs = open_flat()
    holder = bpy.data.objects.new("holder", None)
    bpy.context.scene.collection.objects.link(holder)
    holder.location = (0.4, 0.0, 0.2)
    holder.rotation_euler.z = math.radians(15.0)
    for o in objs.values():
        o.parent = holder
    bpy.context.view_layer.update()
    every(objs.values(), "parented to a turned empty")

    objs = open_flat()
    for o in objs.values():
        o.modifiers.new("Solidify", 'SOLIDIFY').thickness = 0.01
    bpy.context.view_layer.update()
    every(objs.values(), "with thickness from Solidify")
    all_limbs("solidified")
    o = objs["upper_arm.L"]
    o.modifiers["Solidify"].thickness = 0.2
    bpy.context.view_layer.update()
    check("Solidify as thick as a block is no cutout", not flat.is_flat(o))
    o.modifiers["Solidify"].show_viewport = False
    bpy.context.view_layer.update()
    check("... and is one again with the modifier hidden", flat.is_flat(o))

    objs = open_flat()
    for k, o in enumerate(objs.values()):
        o.location.y *= 3.0
    bpy.context.view_layer.update()
    every(objs.values(), "layers further apart in depth")
    all_limbs("layers further apart")

    objs = open_flat()
    one = join(list(objs.values()))
    check("flat: all pieces as one mesh", flat.is_flat(one))
    F = reading()
    check("one mesh: every loose part is a piece", len(F.pieces) == 14, n=len(F.pieces))
    F, res = read_limb("arm.L")
    check("one mesh: the arm is read", res["ok"] and off(world(F, res["model"]["joints"]),
                                                         as_world(READ["arm.L"]["joints"])) <= TOL_READ,
          reason=res.get("reason"))


def block(name, x, y, z):
    """a box of these sizes, in metres"""
    verts = [(i * x, j * y, k * z) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh_object(name, verts, faces)


@section
def thin_is_not_flat():
    """what is thin only because it is small or long is no drawing"""
    body = K.open_body3d()
    for size in (0.01, 0.005, 0.001):
        body.scale = (size, size, size)
        bpy.context.view_layer.update()
        check("the 3D body scaled %g" % size, not flat.is_flat(body))
    limb = block("limb", 0.008, 0.0015, 0.03)
    rod = block("rod", 0.004, 0.004, 1.0)
    sheet = block("sheet", 0.3, 0.0015, 1.0)
    bpy.context.view_layer.update()
    check("a miniature's limb, 1.5 mm thick and 3 cm long", not flat.is_flat(limb))
    check("a rod of 4 mm and 1 m", not flat.is_flat(rod))
    check("a large sheet modelled 1.5 mm thick is flat", flat.is_flat(sheet))


@section
def other_shapes():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    check("a single plane is flat", flat.is_flat(card("plane", -1.0, 1.0, 0.0, 1.0)))
    check("a single triangle is flat", flat.is_flat(mesh_object("tri", [(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 1, 2)])))
    check("an empty mesh is not", not flat.is_flat(mesh_object("empty mesh", [])))
    check("only points are not", not flat.is_flat(mesh_object("points", [(0, 0, 0), (1, 0, 0), (0, 0, 1)])))
    check("only edges are not", not flat.is_flat(mesh_object("edges", [(0, 0, 0), (1, 0, 0), (1, 0, 1)],
                                                             edges=[(0, 1), (1, 2)])))
    check("no object is not", not flat.is_flat(None))
    curve = bpy.data.objects.new("curve", bpy.data.curves.new("curve", 'CURVE'))
    spline = curve.data.splines.new('POLY')
    spline.points.add(2)
    for p, co in zip(spline.points, ((0, 0, 0), (1, 0, 0), (1, 0, 1))):
        p.co = (*co, 1.0)
    pencil = bpy.data.objects.new("drawing", bpy.data.grease_pencils.new("drawing"))
    empty = bpy.data.objects.new("null", None)
    for o in (curve, pencil, empty):
        bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    check("a curve is not read", not flat.is_flat(curve))
    check("a Grease Pencil drawing is not read", pencil.type == 'GREASEPENCIL' and not flat.is_flat(pencil),
          type=pencil.type)
    check("an empty is not", not flat.is_flat(empty))
    F = reading()
    check("a scene with all of them reads the two sheets", sorted(p.id for p in F.pieces) == ["plane", "tri"],
          read=list(F.by_id))
    for name in ("plane", "tri", "empty mesh", "points", "edges"):
        bpy.data.objects.remove(bpy.data.objects[name])
    bpy.context.view_layer.update()
    F = reading()
    check("line art alone reads as nothing", F.pieces == [] and F.pick_all((0.5, -5.0, 0.5), (0.0, 1.0, 0.0)) == [])


@section
def pictures():
    """a picture plane counts only where its picture is visible"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = card("picture", 0.0, 1.0, 0.0, 1.0)
    uv = ob.data.uv_layers.new()
    for loop, co in zip(uv.uv, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.vector = co
    img = bpy.data.images.new("half", 64, 64, alpha=True)

    def paint(x0, x1):
        px = np.zeros((64, 64, 4), np.float32)
        px[:, x0:x1] = 1.0
        img.pixels.foreach_set(px.ravel())
        img.update()

    paint(0, 32)
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    tex = m.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = img
    m.node_tree.links.new(tex.outputs["Alpha"], m.node_tree.nodes["Principled BSDF"].inputs["Alpha"])
    ob.data.materials.append(m)
    bpy.context.view_layer.update()

    def span():
        q = reading().cells(reading().by_id["picture"])[:, 0]
        return float(q.min()), float(q.max())

    lo, hi = span()
    check("only the visible half is read", lo < 0.02 and 0.47 < hi < 0.53, span=(lo, hi))
    paint(32, 64)
    flat.clear()          # what the start of a drag does
    lo, hi = span()
    check("a repainted picture is read again", 0.47 < lo < 0.53 and hi > 0.98, span=(lo, hi))


@section
def layers_and_backdrop():
    """what lies in front is hit first, and a wall behind the figure does not make the reading coarse"""
    objs = open_flat()
    F = reading()
    cell = F.cell
    shield = card("shield", 0.2, 0.4, 1.2, 1.4, y=-0.5)
    bpy.context.view_layer.update()
    F = reading()
    hits = F.pick_all((0.295, -20.0, 1.305), (0.0, 1.0, 0.0))
    check("the nearest piece first", [p.id for _t, p, _x in hits][:2] == ["shield", "upper_arm.L"],
          hits=[p.id for _t, p, _x in hits])
    check("from behind the other way round", F.pick_all((0.295, 20.0, 1.305), (0.0, -1.0, 0.0))[-1][1].id == "shield")
    bpy.data.objects.remove(shield)
    card("wall", -10.0, 10.0, 0.0, 10.0, y=2.0)
    bpy.context.view_layer.update()
    check("a wall behind keeps the grid", len(reading().pieces) == len(objs) + 1 and reading().cell <= cell * 1.01,
          cell=reading().cell, was=cell)
    all_limbs("before a wall")
    ramp = card("ramp", 1.0, 3.0, 0.0, 2.0)
    ramp.rotation_euler.x = math.radians(45.0)
    bpy.context.view_layer.update()
    check("a ramp is flat, but in another plane: not read", flat.is_flat(ramp) and "ramp" not in reading().by_id)


# --------------------------------------------------------------------------------------------- nothing goes stale
def holds_data(x, seen=None):
    """does this cache reach anything that belongs to the file"""
    seen = set() if seen is None else seen
    if isinstance(x, bpy.types.bpy_struct):
        return True
    if id(x) in seen or isinstance(x, (str, bytes, int, float, np.ndarray, type(None))):
        return False
    seen.add(id(x))
    if isinstance(x, dict):
        return any(holds_data(v, seen) for pair in x.items() for v in pair)
    if isinstance(x, (list, tuple, set)):
        return any(holds_data(v, seen) for v in x)
    return any(holds_data(v, seen) for v in getattr(x, "__dict__", {}).values())


@section
def stale():
    objs = open_flat()
    o = objs["upper_arm.L"]
    check("flat to begin with", flat.is_flat(o))
    co = o.data.vertices[0].co.copy()
    o.data.vertices[0].co.y += 0.2
    o.data.update()
    bpy.context.view_layer.update()
    check("a point pulled out of the plane: seen, although the counts are the same", not flat.is_flat(o))
    o.data.vertices[0].co = co
    o.data.update()
    bpy.context.view_layer.update()
    check("put back: flat again", flat.is_flat(o))

    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    import bmesh
    bm = bmesh.from_edit_mesh(o.data)
    bm.verts.ensure_lookup_table()
    bm.verts[0].co.y += 0.2
    bm.normal_update()
    bmesh.update_edit_mesh(o.data)
    bpy.context.view_layer.update()
    check("edited in Edit Mode: seen while still editing", not flat.is_flat(o))
    bm.verts[0].co.y -= 0.2
    bm.normal_update()
    bmesh.update_edit_mesh(o.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    check("left Edit Mode: flat", flat.is_flat(o))

    before = reading()
    check("the same reading while nothing changes", reading() is before)
    hand = objs["hand.L"]
    hand.location.x += 0.01
    bpy.context.view_layer.update()
    after = reading()
    moved = after.shape(after.by_id["hand.L"])["centre"][0] - before.shape(before.by_id["hand.L"])["centre"][0]
    check("a moved piece is read where it is", after is not before and 0.006 < moved < 0.014, moved=float(moved))
    for v in hand.data.vertices:
        v.co.z -= 0.05
    hand.data.update()
    bpy.context.view_layer.update()
    again = reading()
    moved = again.shape(again.by_id["hand.L"])["centre"][1] - after.shape(after.by_id["hand.L"])["centre"][1]
    check("moved points are read, the counts being the same", -0.056 < moved < -0.044, moved=float(moved))

    check("no cache holds anything of the file", not holds_data([flat._flatness, flat._scene_cache, flat._mask_cache,
                                                                 flat._touched]))
    # a 3D shape under the name, the counts and the place of a deleted flat one
    old = objs["head"]
    name, n, matrix = old.name, len(old.data.vertices), old.matrix_world.copy()
    check("the head is flat", flat.is_flat(old))
    faces = [list(p.vertices) for p in old.data.polygons]
    verts = [(v.co.x, v.co.y + (0.1 if v.index % 2 else 0.0), v.co.z) for v in old.data.vertices]
    bpy.data.objects.remove(old)
    new = mesh_object(name, verts, faces)
    new.matrix_world = matrix
    bpy.context.view_layer.update()
    check("same name and counts, another shape: read anew", new.name == name and len(new.data.vertices) == n
          and not flat.is_flat(new))


@section
def undo_and_load():
    objs = open_flat()
    tmp = tempfile.mkdtemp(prefix="bfa_rig_flat_")
    path = os.path.join(tmp, "flat.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    o = bpy.data.objects["upper_arm.L"]
    reading()
    check("read", flat.is_flat(o) and flat._flatness and flat._scene_cache["flat"] is not None)
    bpy.ops.wm.open_mainfile(filepath=path)
    shutil.rmtree(tmp, ignore_errors=True)
    check("a file load empties the caches", not flat._flatness and flat._scene_cache["flat"] is None
          and not flat._touched)

    window = bpy.context.window_manager.windows[0]
    with bpy.context.temp_override(window=window):
        bpy.ops.ed.undo_push(message="flat")
        for v in bpy.data.objects["upper_arm.L"].data.vertices:
            v.co.y += 0.2 * (v.index % 2)
        bpy.data.objects["upper_arm.L"].data.update()
        bpy.context.view_layer.update()
        bpy.ops.ed.undo_push(message="bent out of the plane")
        check("changed: not flat", not flat.is_flat(bpy.data.objects["upper_arm.L"]))
        bpy.ops.ed.undo()
        check("undone: flat", flat.is_flat(bpy.data.objects["upper_arm.L"]))
        bpy.ops.ed.redo()
        check("redone: not flat", not flat.is_flat(bpy.data.objects["upper_arm.L"]))


@section
def change_of_frame():
    """another frame moves and bends objects without a dependency graph update being reported"""
    objs = open_flat()
    scene = bpy.context.scene
    hand, torso = objs["hand.L"], objs["torso"]
    x = hand.location.x
    for frame, dx in ((1, 0.0), (20, 0.3)):
        hand.location.x = x + dx
        hand.keyframe_insert("location", frame=frame)
    torso.shape_key_add(name="Basis")
    bent = torso.shape_key_add(name="bent")
    bent.data[0].co.y += 0.2
    for frame, value in ((1, 0.0), (20, 1.0)):
        bent.value = value
        bent.keyframe_insert("value", frame=frame)
    scene.frame_set(1)
    before = reading()
    check("flat on the first frame", flat.is_flat(torso) and "torso" in before.by_id)
    scene.frame_set(20)
    after = reading()
    moved = after.shape(after.by_id["hand.L"])["centre"][0] - before.shape(before.by_id["hand.L"])["centre"][0]
    check("an animated piece is read where the frame puts it", 0.29 < moved < 0.31, moved=float(moved))
    check("bent out of the plane by the frame: not flat", not flat.is_flat(torso) and "torso" not in after.by_id)


@section
def handlers():
    import bfa_rigging

    def mine():
        return [f.__name__ for where, f in flat._handlers() if f in where]
    check("the handlers are on", len(mine()) == 5, on=mine())
    bfa_rigging.unregister()
    check("turned off, they are gone and the caches empty", not mine() and not flat._flatness, on=mine())
    bfa_rigging.register()
    check("on again", len(mine()) == 5, on=mine())


@section
def drag_on_a_cutout():
    """a drop on a cutout takes the flat path and hands the drop state its reading"""
    open_flat()
    body = bpy.data.objects["upper_arm.L"]
    check("no white highlight for a cutout", drop._is_flat_name(body.name))
    drop._caches.clear()
    parts = os.path.join(os.path.dirname(flat.__file__), "parts.blend")
    d = drop.read_definition_from_file(parts, "Arm")
    a, b = list(KNOWN["arm.L"].values())[:2]
    mid = (Vector(a) + Vector(b)) / 2
    st = drop.make_state(dg(), bpy.context.scene, d, "arm", Vector((mid.x, -20.0, mid.z)), Vector((0.0, 1.0, 0.0)),
                         sockets=[])
    model = st.get("flat") or {}
    check("the drop takes the flat path", st.get("kind") == "ok" and sorted(model.get("chosen", ())) == sorted(
        READ["arm.L"]["chosen"]), kind=st.get("kind"), reason=st.get("reason"), chosen=model.get("chosen"))


K.main("test_flat_reading")
