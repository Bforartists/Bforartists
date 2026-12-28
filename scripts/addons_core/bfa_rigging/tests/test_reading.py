# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Reading a mesh (#7201): the arm, the leg and the spine are found on the test body, both sides, with their joints near
the known ones; the guesses for targets that are not one skin; the rays and the proxy they rest on.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_reading.py
"""

import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kit_test as K
from kit_test import check, section

import bpy
import numpy as np
from mathutils import Matrix, Vector

from bfa_rigging import guess, limb, placement, proxy, tube

# the joints of the left side of the test body (world, body in the middle), as the body was modelled; right is mirrored
LEFT = dict(shoulder=(0.195, 0.0, 1.415), elbow=(0.470, 0.012, 1.410), wrist=(0.700, -0.003, 1.410),
            hand_tip=(0.785, -0.003, 1.410), hip=(0.092, 0.0, 0.925), knee=(0.094, -0.012, 0.500),
            ankle=(0.092, 0.016, 0.085))
PELVIS, NECK = (0.0, 0.02, 0.96), (0.0, 0.0, 1.50)
ARM_JOINTS = ["shoulder", "elbow", "wrist", "hand_tip"]
LEG_JOINTS = ["hip", "knee", "ankle", "toe_tip"]
SPINE_JOINTS = ["pelvis", "spine_1", "spine_2", "chest", "neck_base"]
TOL = 0.07          # metres, a joint of a limb; the finder is at most 55 mm off on this body
TOL_SPINE = 0.10
SIDES = (("L", 1.0), ("R", -1.0))
# what the finder answers on this body today (left side; world, metres). The tolerances above say that an answer is good
# enough, these say that it did not change: a deliberate change of the finder puts its new numbers here
PINNED = dict(
    arm=dict(shoulder=(0.1431, -0.0013, 1.4096), elbow=(0.4354, 0.0069, 1.4091), wrist=(0.6783, -0.0109, 1.4088),
             hand_tip=(0.8799, -0.0030, 1.4049)),
    leg=dict(hip=(0.0778, -0.0004, 0.9520), knee=(0.0849, -0.0265, 0.5300), ankle=(0.0920, -0.0105, 0.1112),
             toe_tip=(0.0920, -0.1905, 0.0278)),
    spine=dict(pelvis=(0.0, -0.0029, 0.8899), spine_1=(0.0, 0.0003, 1.0318), spine_2=(0.0, 0.0044, 1.1931),
               chest=(0.0, 0.0003, 1.3737), neck_base=(0.0, -0.0037, 1.5350)))
TOL_PINNED = 0.002


def ref(name, sign):
    x, y, z = LEFT[name]
    return Vector((sign * x, y, z))


def between(a, b, t=0.5):
    return a.lerp(b, t)


def scene_parts():
    body = K.open_body3d()
    dg = bpy.context.evaluated_depsgraph_get()
    return body, dg, limb.LimbCache(dg, body)


def seed(dg, point, direction=(0.0, 1.0, 0.0)):
    """the first surface under a point, seen from the front"""
    d = Vector(direction)
    hits = placement.all_hits(dg, point - d * 5.0, d, 100.0)
    return hits[0] if hits else None


def find(cache, dg, point, **kw):
    h = seed(dg, point)
    cache.reset()
    return limb.find_limb(cache, h["face"], h["location"], **kw)


def joints_of(result):
    return {n: p for n, p, _s in result["joints"]}


def errors(result, sign, names, to_world=None):
    """the distance of every named joint from the known one, in mm"""
    j = joints_of(result)
    M = to_world or Matrix()
    return {n: round((j[n] - M @ ref(n, sign)).length * 1000.0) for n in names}


def leftovers():
    return (sorted(o.name for o in bpy.data.objects), sorted(m.name for m in bpy.data.meshes))


@section
def arm():
    _body, dg, cache = scene_parts()
    for side, sg in SIDES:
        aims = dict(upper_arm=between(ref("shoulder", sg), ref("elbow", sg)),
                    forearm=between(ref("elbow", sg), ref("wrist", sg)),
                    hand=between(ref("wrist", sg), ref("hand_tip", sg)))
        for aim, point in aims.items():
            r = find(cache, dg, point, part="arm")
            name = "arm %s, cursor on the %s" % (side, aim)
            if not check(name + ": found", r["ok"], reason=r["reason"]):
                continue
            check(name + ": joints", [n for n, _p, _s in r["joints"]] == ARM_JOINTS)
            err = errors(r, sg, ["shoulder", "elbow", "wrist"])
            check(name + ": near", max(err.values()) <= TOL * 1000, mm=err)
            check(name + ": root at the body", r["root_end"] == "body" and r["inside_volume"], end=r["root_end"])
        # a straight arm: the elbow is put off the line toward the back, so that IK bends the right way
        r = find(cache, dg, aims["upper_arm"], part="arm")
        j = joints_of(r)
        line = j["shoulder"].lerp(j["wrist"], (j["elbow"] - j["shoulder"]).length
                                  / max((j["wrist"] - j["shoulder"]).length, 1e-9))
        check("arm %s: straight elbow hinted to the back" % side, r["hinted"] and j["elbow"].y > line.y,
              elbow_y=j["elbow"].y, line_y=line.y)
        flipped = find(cache, dg, aims["upper_arm"], part="arm", flip=True)
        check("arm %s: flip turns the root" % side, flipped["ok"] and flipped["flipped"]
              and abs(joints_of(flipped)["shoulder"].x) > abs(joints_of(flipped)["wrist"].x))
        # a socket takes the root over, the joints are planned again on the line that is left
        socket = ref("shoulder", sg) + Vector((0.0, 0.0, 0.02))
        moved = tube.with_root(r, socket, "arm")
        check("arm %s: root on a socket" % side, (joints_of(moved)["shoulder"] - socket).length < 1e-5
              and [n for n, _p, _s in moved["joints"]] == ARM_JOINTS)


@section
def leg():
    _body, dg, cache = scene_parts()
    trunk_seed = seed(dg, Vector((0.0, 0.0, 1.2)))
    trunk = limb.find_trunk(cache, trunk_seed["face"], trunk_seed["location"])
    check("leg: the trunk it starts below is found", trunk["ok"], reason=trunk["reason"])
    for side, sg in SIDES:
        point = between(ref("hip", sg), ref("knee", sg))
        # alone, and as it is built on a character with a spine: below the crotch, on its own side of the midline
        for label, kw in (("alone", dict()),
                          ("below the trunk", dict(zmax=trunk["zc"] + 0.03 / cache.scale, xlim=(trunk["xc"], sg)))):
            r = find(cache, dg, point, part="leg", **kw)
            name = "leg %s, %s" % (side, label)
            if not check(name + ": found", r["ok"], reason=r["reason"]):
                continue
            check(name + ": joints", [n for n, _p, _s in r["joints"]] == LEG_JOINTS)
            err = errors(r, sg, ["hip", "knee", "ankle"])
            check(name + ": near", max(err.values()) <= TOL * 1000, mm=err)
            toe = joints_of(r)["toe_tip"]
            ahead = ref("ankle", sg).y - toe.y
            check(name + ": toe in front of the ankle", ahead > 0.1 and toe.z < 0.1, toe=tuple(toe))


@section
def spine():
    _body, dg, cache = scene_parts()
    for label, point, direction in (("chest, from the front", Vector((0.0, 0.0, 1.3)), (0.0, 1.0, 0.0)),
                                    ("belly, from the front", Vector((0.0, 0.0, 1.05)), (0.0, 1.0, 0.0)),
                                    ("back", Vector((0.0, 0.0, 1.2)), (0.0, -1.0, 0.0))):
        h = seed(dg, point, direction)
        cache.reset()
        r = limb.find_trunk(cache, h["face"], h["location"])
        name = "spine, " + label
        if not check(name + ": found", r["ok"], reason=r["reason"]):
            continue
        check(name + ": joints", [n for n, _p, _s in r["joints"]] == SPINE_JOINTS)
        j = joints_of(r)
        err = dict(pelvis=round((j["pelvis"] - Vector(PELVIS)).length * 1000),
                   neck=round((j["neck_base"] - Vector(NECK)).length * 1000))
        check(name + ": near", max(err.values()) <= TOL_SPINE * 1000, mm=err)
        sockets = {n: (p, est) for n, p, _k, _s, est in r["socket_points"]}
        check(name + ": sockets", sorted(sockets) == ["hip_L", "hip_R", "neck", "shoulder_L", "shoulder_R"])
        for side, sg in SIDES:
            for socket, joint in (("shoulder", "shoulder"), ("hip", "hip")):
                p, estimated = sockets["%s_%s" % (socket, side)]
                off = (p - ref(joint, sg)).length
                check("%s: %s %s socket measured and near" % (name, socket, side), off <= TOL and not estimated,
                      mm=round(off * 1000), estimated=estimated)


@section
def pinned():
    """every joint where it was: a shift of a centimetre passes the tolerances of the other sections, not this one"""
    _body, dg, cache = scene_parts()

    def same(name, result, part, sign=1.0):
        found = joints_of(result) if result["ok"] else {}
        off = {n: round((found[n] - Vector((sign * x, y, z))).length * 1000, 1) if n in found else None
               for n, (x, y, z) in PINNED[part].items()}
        check("pinned: " + name, len(found) == len(off) and all(
            d is not None and d <= TOL_PINNED * 1000 for d in off.values()), mm=off)

    for side, sg in SIDES:
        same("arm " + side, find(cache, dg, between(ref("shoulder", sg), ref("elbow", sg)), part="arm"), "arm", sg)
        same("leg " + side, find(cache, dg, between(ref("hip", sg), ref("knee", sg)), part="leg"), "leg", sg)
    h = seed(dg, Vector((0.0, 0.0, 1.3)))
    cache.reset()
    same("spine", limb.find_trunk(cache, h["face"], h["location"]), "spine")


@section
def turned_body():
    """the frame is the object's own: a body turned in the scene is read the same way, and bends to its own back"""
    body, _dg, _cache = scene_parts()
    body.rotation_euler = (0.0, 0.0, math.radians(90.0))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    cache = limb.LimbCache(dg, body)
    M = body.matrix_world.copy()
    point = M @ between(ref("shoulder", 1.0), ref("elbow", 1.0))
    h = placement.all_hits(dg, point - (M.to_3x3() @ Vector((0.0, 1.0, 0.0))) * 5.0,
                           M.to_3x3() @ Vector((0.0, 1.0, 0.0)), 100.0)[0]
    r = limb.find_limb(cache, h["face"], h["location"], part="arm")
    if check("turned body: arm found", r["ok"], reason=r["reason"]):
        err = errors(r, 1.0, ["shoulder", "elbow", "wrist"], to_world=M)
        check("turned body: near", max(err.values()) <= TOL * 1000, mm=err)
        local = {n: M.inverted() @ p for n, p in joints_of(r).items()}
        check("turned body: elbow to its back", local["elbow"].y > (local["shoulder"].y + local["wrist"].y) / 2)


@section
def rays():
    body, dg, _cache = scene_parts()
    hits = placement.all_hits(dg, Vector((0.0, -5.0, 1.2)), Vector((0.0, 1.0, 0.0)), 100.0)
    check("a ray through the chest enters and leaves", len(hits) == 2 and hits[0]["t"] < hits[1]["t"], n=len(hits))
    check("the body is the body", placement.pick_body(dg, hits) == body)
    check("a named target that is not on the ray", placement.pick_body(dg, hits, target=bpy.data.objects.new(
        "elsewhere", None)) is None)
    sockets = [("far", (0.5, 0.0, 1.2)), ("near", (0.01, 0.0, 1.2))]
    found = placement.find_socket((0.0, -5.0, 1.2), (0.0, 1.0, 0.0), sockets)
    check("the socket nearest to the ray", found is not None and found[0] == 1, found=found)
    check("a socket outside the depth range", placement.find_socket((0.0, -5.0, 1.2), (0.0, 1.0, 0.0), sockets,
                                                                    t_range=(0.0, 1.0)) is None)


@section
def proxy_mesh():
    body, dg, _cache = scene_parts()
    before = leftovers()
    made = proxy.build(dg, body)
    check("the proxy leaves nothing behind", leftovers() == before)
    check("the proxy is a mesh", len(made["co"]) > 0 and len(made["tris"]) > 0)
    cache = limb.LimbCache(dg, body, proxy="always")
    r = find(cache, dg, between(ref("shoulder", 1.0), ref("elbow", 1.0)), part="arm")
    check("arm on the proxy cache", cache.is_proxy and r["ok"], reason=r["reason"])
    if r["ok"]:
        err = errors(r, 1.0, ["shoulder", "elbow", "wrist"])
        check("arm on the proxy cache: near", max(err.values()) <= TOL * 1000, mm=err)
    if not bpy.app.build_options.mod_remesh:
        # without the voxel Remesh the "proxy" is the mesh itself: the checks above ran on the unchanged mesh
        check("without Remesh the mesh comes back unchanged", len(made["co"]) == len(body.data.vertices))
        K.SKIPPED.append("proxy path skipped: this build has no voxel Remesh")
    else:
        check("the voxel remesh made a proxy of its own", len(made["co"]) != len(body.data.vertices))

    # a remesh that gives nothing (a thin open sheet): the finder measures the mesh itself
    real = proxy.build
    proxy.build = lambda *_a, **_k: dict(co=np.zeros((0, 3)), tris=np.zeros((0, 3), np.int32))
    try:
        cache = limb.LimbCache(dg, body, proxy="always")
    finally:
        proxy.build = real
    check("an empty proxy falls back to the mesh", not cache.is_proxy and cache.nv == len(body.data.vertices))


def capsule(name, a, b, ra, rb, rings=24, steps=12):
    """a tapered tube from a to b, closed at both ends, linked into the scene"""
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    verts, faces = [], []
    for i in range(rings + 1):
        f = i / rings
        for k in range(steps):
            ang = 2.0 * math.pi * k / steps
            verts.append(a.lerp(b, f) + (u * math.cos(ang) + v * math.sin(ang)) * (ra + (rb - ra) * f))
    for i in range(rings):
        for k in range(steps):
            p, q = i * steps + k, i * steps + (k + 1) % steps
            faces.append((p, q, q + steps, p + steps))
    faces.append(tuple(range(steps))[::-1])
    faces.append(tuple(range(rings * steps, (rings + 1) * steps)))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


@section
def guesses():
    body = K.open_body3d()
    check("a single skin is no object tree", not guess.tree_applicable(body))

    up, right = Vector((0, 0, 1)), Vector((1, 0, 0))
    d = guess.default_guess("arm", Vector((0, 0, 1)), right, up, 0.7)
    check("default arm", d["kind"] == "default" and [n for n, _p, _s in d["joints"]] == ARM_JOINTS
          and abs(d["length"] - 0.70) < 0.02, length=d["length"])
    d = guess.default_guess("leg", Vector((0, 0, 1)), right, up, 0.7)
    check("default leg goes down", [n for n, _p, _s in d["joints"]] == LEG_JOINTS
          and joints_of(d)["ankle"].z < 0.5)
    check("a spine has no default shape", guess.default_guess("spine", Vector(), right, up, 0.7) is None)

    # a mechanical arm: rigid pieces under a tree of named empties
    bpy.ops.wm.read_factory_settings(use_empty=True)
    at = dict(Shoulder=(0.0, 0.0, 1.0), Elbow=(0.4, 0.05, 1.0), Wrist=(0.75, 0.0, 1.0))
    nodes, parent = {}, None
    for name, co in at.items():
        e = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(e)
        e.parent = parent
        bpy.context.view_layer.update()
        e.matrix_world = Matrix.Translation(co)
        bpy.context.view_layer.update()
        nodes[name], parent = e, e
    pieces = (("upper", "Shoulder", (0.02, 0, 1), (0.38, 0.05, 1)), ("lower", "Elbow", (0.42, 0.05, 1), (0.73, 0, 1)),
              ("hand", "Wrist", (0.76, 0, 1), (0.92, 0, 1)))
    for name, node, a, b in pieces:
        o = capsule(name, a, b, 0.04, 0.03)
        o.parent = nodes[node]
        o.matrix_parent_inverse = nodes[node].matrix_world.inverted()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    piece = bpy.data.objects["upper"]
    check("an object tree is recognised", guess.tree_applicable(piece))
    g = guess.tree_guess(piece, "arm", dg)
    if check("tree guess", g is not None and g["kind"] == "tree"):
        j = joints_of(g)
        check("tree guess: joints from the names", [n for n, _p, _s in g["joints"]] == ARM_JOINTS
              and (j["elbow"] - Vector(at["Elbow"])).length < 0.05
              and (j["shoulder"] - Vector(at["Shoulder"])).length < 0.08
              and j["hand_tip"].x > 0.85, joints={n: tuple(round(c, 3) for c in p) for n, p in j.items()})
    check("the group of the tree", len(guess.group_of(piece)) == 3)

    # one long shape, thick at one end: the guess from its axis
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = capsule("limb", (0.0, 0.0, 1.0), (0.8, 0.0, 1.0), 0.045, 0.035, rings=80)
    bpy.context.view_layer.update()
    g = guess.shape_guess(bpy.context.evaluated_depsgraph_get(), [o], "arm")
    if check("shape guess", g is not None and g["kind"] == "shape"):
        j = joints_of(g)
        check("shape guess: root at the thick end", j["shoulder"].x < 0.05 and j["hand_tip"].x > 0.75
              and 0.25 < j["elbow"].x < 0.4 and 0.5 < j["wrist"].x < 0.65, x={n: round(p.x, 3) for n, p in j.items()})

    spec = dict(tube.SPECS["arm"], proportions=[0.0, 0.25, 0.5, 1.0])
    line = [Vector((i / 10.0, 0.0, 0.0)) for i in range(11)]
    plan, _bends = tube.plan_joints(line, [p.x for p in line], [0.03] * 11, spec)
    check("an asset's own proportions place the joints", [s for _n, s in plan] == [0.0, 0.25, 0.5, 1.0], plan=plan)


if __name__ == "__main__":
    K.main("test_reading")
