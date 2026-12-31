# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Reading a mesh (#7201): the arm, the leg and the spine are found on the test body, both sides, with their joints near
the known ones; a mesh object that holds several bodies; the guesses for targets that are not one skin; the rays and the
proxy they rest on.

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
import kit_tool as kit
from kit_test import check, section

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from bfa_rigging import session as A, drop, guess, limb, placement, proxy, tube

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


# --------------------------------------------------------------------------------------- several bodies in one object
def joined(copies=(), pieces=()):
    """the test body with copies of itself (x, y, size) and boxes (low, high) in the same mesh -> what scene_parts
    gives"""
    body = K.open_body3d()
    bm = bmesh.new()
    bm.from_mesh(body.data)
    first = bm.verts[:] + bm.edges[:] + bm.faces[:]
    for x, y, size in copies:
        made = bmesh.ops.duplicate(bm, geom=first)["geom"]
        verts = [v for v in made if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.scale(bm, verts=verts, vec=(size, size, size))
        bmesh.ops.translate(bm, verts=verts, vec=(x, y, 0.0))
    for low, high in pieces:
        for v in bmesh.ops.create_cube(bm, size=1.0)["verts"]:
            v.co = Vector(low) + Vector([(v.co[i] + 0.5) * (high[i] - low[i]) for i in range(3)])
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    return body, dg, limb.LimbCache(dg, body)


def size_at(cache, point):
    """the size the finder takes for the body at a point"""
    return cache.body_at(point)[0] if hasattr(cache, "body_at") else cache.size_scale


@section
def two_bodies():
    """two full-size bodies in one object: each limb is read at its own body's size"""
    # two clean bodies are read as each is alone: each leg is compared with one body standing at the same place
    legs = {}
    for x in (0.0, 2.0):
        body, _dg, _cache = scene_parts()
        body.data.transform(Matrix.Translation((x, 0.0, 0.0)))
        body.data.update()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        one = limb.LimbCache(dg, body)
        for side, sg in SIDES:
            point = Vector((x, 0.0, 0.0)) + between(ref("hip", sg), ref("knee", sg))
            legs[x, side] = find(one, dg, point, part="leg")
    _body, dg, cache = joined(copies=[(2.0, 0.0, 1.0)])
    for x in (0.0, 2.0):
        away = Vector((x, 0.0, 0.0))
        tag = "two bodies, the one at %.0f" % x
        check(tag + ": the size of one body", size_at(cache, away + Vector((0.0, 0.0, 1.2))) == 1.0,
              size=size_at(cache, away + Vector((0.0, 0.0, 1.2))))
        xmid = drop.leg_side_limit(cache, None, away + Vector((0.1, 0.0, 0.7)), side="L")[0]
        check(tag + ": its own midline", abs(xmid - x) < 0.02, xmid=xmid)
        for side, sg in SIDES:
            r = find(cache, dg, away + between(ref("shoulder", sg), ref("elbow", sg)), part="arm")
            name = "%s, arm %s" % (tag, side)
            if check(name + ": found", r["ok"], reason=r["reason"]):
                err = errors(r, sg, ["shoulder", "elbow", "wrist"], to_world=Matrix.Translation(away))
                check(name + ": near", max(err.values()) <= TOL * 1000, mm=err)
            # the whole drop also decides which end is the root: the middle of both bodies is nearer to the hands that
            # face each other than their shoulders are
            aim = away + between(ref("shoulder", sg), ref("elbow", sg)) - Vector((0.0, 5.0, 0.0))
            st = kit.state(kit.definition("arm"), "arm", aim, Vector((0.0, 1.0, 0.0)), sockets=[])
            root = Vector(st["tube"]["joints"][0][1]) if st["kind"] == "ok" else None
            check(name + ": dropped, the root is the shoulder and nothing is asked", root is not None
                  and not st.get("needs_adjust") and (root - away - ref("shoulder", sg)).length <= TOL, root=root)
            r = find(cache, dg, away + between(ref("hip", sg), ref("knee", sg)), part="leg")
            name = "%s, leg %s" % (tag, side)
            if check(name + ": found", r["ok"], reason=r["reason"]):
                alone = joints_of(legs[x, side])
                off = {n: round((p - alone[n]).length * 1000) for n, p in joints_of(r).items()}
                check(name + ": as on one body", max(off.values()) <= TOL_PINNED * 1000, mm=off)


def reshaped(change, copies=()):
    """joined, then change(bm) on the mesh"""
    body, _dg, _cache = joined(copies=copies)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    change(bm)
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    return body, dg, limb.LimbCache(dg, body)


@section
def several_bodies_as_each_alone():
    """a limb of a clean body reads the same whatever stands beside it in the object: the share of the mesh a patch may
    take, the length of the steps along the limb and the start of the rays are those of its own body"""
    spots = [("arm", (s * x, 0.0, 1.405)) for s in (1, -1) for x in (0.3, 0.45, 0.6, 0.72, 0.76, 0.79, 0.82)]
    spots += [("leg", (s * 0.1, 0.0, z)) for s in (1, -1) for z in (0.05, 0.3, 0.6)]
    crate = [((1.3, -0.5, 0.0), (2.3, 0.5, 1.0))]
    for tag, x, size, kw in (("a large body beside a small one", 0.0, 1.0, dict(copies=[(1.7, 0.0, 0.6)])),
                             ("a small body beside a large one", 1.7, 0.6, dict(copies=[(1.7, 0.0, 0.6)])),
                             ("two alike", 2.0, 1.0, dict(copies=[(2.0, 0.0, 1.0)])),
                             ("a body beside a crate", 0.0, 1.0, dict(pieces=crate))):
        place = Matrix.Translation((x, 0.0, 0.0)) @ Matrix.Scale(size, 4)
        got = []
        for alone in (True, False):
            body, dg, cache = joined(**({} if alone else kw))
            if alone:
                body.data.transform(place)
                body.data.update()
                bpy.context.view_layer.update()
                dg = bpy.context.evaluated_depsgraph_get()
                cache = limb.LimbCache(dg, body)
            got.append([find(cache, dg, place @ Vector(at), part=kind) for kind, at in spots])
        off = [max([(p - q).length * 1000 for p, q in zip(joints_of(a).values(), joints_of(b).values())], default=0.0)
               if a["ok"] == b["ok"] else 9999.0 for a, b in zip(*got)]
        check(tag + ": every spot reads as on that body alone", max(off) <= TOL_PINNED * 1000 and got[0][0]["ok"],
              mm=[round(o, 1) for o in off])


@section
def shells_that_are_no_clean_bodies():
    """arms cut off a body look like bodies by their many finger vertices, and a body turned inside out like a clean
    one: both are read through a proxy"""
    def arms(bm):
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if abs(v.co.x) < 0.25], context='VERTS')
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)

    _body, dg, cache = reshaped(arms)
    check("two cut off arms: no bodies", cache.is_proxy and not cache.bodies, bodies=cache.bodies)
    for side, sg in SIDES:
        st = kit.state(kit.definition("arm"), "arm", Vector((sg * 0.5, -5.0, 1.41)), Vector((0.0, 1.0, 0.0)), sockets=[])
        xs = [sg * p.x for _n, p, _s in st["tube"]["joints"]]
        check("two cut off arms, %s: one arm is read, not both" % side, st["kind"] == "ok" and min(xs) > 0.2, x=xs)

    def inside_out(bm):
        bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.calc_center_median().x > 1.0])

    _body, dg, cache = reshaped(inside_out, copies=[(2.0, 0.0, 1.0)])
    for x in (0.0, 2.0):
        h = seed(dg, Vector((x, 0.0, 1.2)))
        cache.reset()
        r = limb.find_trunk(cache, h["face"], h["location"])
        check("the second body inside out: the trunk at %.0f is found" % x, r["ok"], reason=r["reason"])


@section
def several_bodies_are_kept():
    """the reading of several clean bodies is kept from drag to drag and made again when any vertex or edge changed"""
    body, dg, _cache = joined(copies=[(2.0, 0.0, 1.0)])
    kit.forget()
    first = drop.get_cache(dg, body)

    def next_drag():
        # what the end of a drag and the start of the next do to the caches
        window = drop.DropSession()
        window.begin(None)
        window.end()
        drop._verified.clear()
        return drop.get_cache(bpy.context.evaluated_depsgraph_get(), body)

    check("two clean bodies: read on the mesh, kept", not first.is_proxy and next_drag() is first)
    body.data.vertices[7].co.x += 0.001
    body.data.update()
    bpy.context.view_layer.update()
    second = next_drag()
    check("one vertex moved by a millimetre: read again", second is not first and next_drag() is second)


@section
def other_layouts():
    """which objects hold several bodies, and which are one body with loose parts"""
    eyes = [((sx - 0.01, -0.09, 1.64), (sx + 0.01, -0.07, 1.66)) for sx in (-0.03, 0.03)]
    for tag, kw in (("one body", dict()),
                    ("eyes and a button", dict(pieces=eyes + [((-0.01, -0.17, 1.2), (0.01, -0.15, 1.22))])),
                    ("a prop beyond the hand", dict(pieces=[((0.9, -0.02, 1.39), (1.7, 0.02, 1.43))])),
                    ("a long staff beside", dict(pieces=[((1.8, -0.02, 0.0), (1.84, 0.02, 2.0))])),
                    ("a cape on the back", dict(pieces=[((-1.2, 0.14, 0.2), (1.2, 0.3, 1.45))]))):
        _body, _dg, cache = joined(**kw)
        ext = float((cache.co.max(axis=0) - cache.co.min(axis=0)).max())
        whole = 1.0 if 0.85 <= ext / 1.8 <= 1.15 else ext / 1.8
        got = size_at(cache, Vector((0.0, 0.0, 1.2)))
        check(tag + ": the size of the whole mesh", abs(got - whole) < 1e-9 and not getattr(cache, "bodies", ()),
              got=got, whole=whole)
    # a jointed figure with 8 cm between its parts: torso, head, and each leg and arm in two
    body = K.open_body3d()
    bm = bmesh.new()
    for low, high in [((-0.17, -0.1, 1.0), (0.17, 0.1, 1.48)), ((-0.09, -0.1, 1.56), (0.09, 0.1, 1.8))] + [
            tuple(((min(s * x0, s * x1), -0.06, z0), (max(s * x0, s * x1), 0.06, z1)))
            for s in (1, -1) for x0, x1, z0, z1 in ((0.04, 0.16, 0.5, 0.92), (0.04, 0.16, 0.0, 0.42),
                                                    (0.25, 0.5, 1.35, 1.46), (0.58, 0.88, 1.35, 1.46))]:
        for v in bmesh.ops.create_cube(bm, size=1.0)["verts"]:
            v.co = Vector([low[i] + (v.co[i] + 0.5) * (high[i] - low[i]) for i in range(3)])
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    bpy.context.view_layer.update()
    cache = limb.LimbCache(bpy.context.evaluated_depsgraph_get(), body)
    check("a jointed figure with gaps is one body", size_at(cache, Vector((0.0, 0.0, 1.2))) == 1.0,
          size=size_at(cache, Vector((0.0, 0.0, 1.2))))
    for tag, copies, at, size in (
            ("front to back", [(0.0, 2.5, 1.0)], (0.0, 2.5), 1.0),
            ("overlapping boxes, apart", [(1.3, 0.25, 1.0)], (1.3, 0.25), 1.0),
            ("three bodies", [(2.0, 0.0, 1.0), (-2.0, 0.0, 1.0)], (-2.0, 0.0), 1.0),
            ("an adult and a child", [(1.6, 0.0, 1.0 / 1.8)], (1.6, 0.0), 1.0 / 1.8),
            ("a child under the adult's arm", [(0.75, 0.0, 0.5)], (0.75, 0.0), 0.5)):
        _body, _dg, cache = joined(copies=copies)
        first = size_at(cache, Vector((0.0, 0.0, 1.2)))
        other = size_at(cache, Vector((at[0], at[1], 1.2 * size)))
        check(tag + ": each body its own size", first == 1.0 and abs(other - size) < 0.02, first=first, other=other)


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


def tubes(*parts):
    """one object of separate tapered tubes (end, end, radius, radius) -> as scene_parts gives"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    for part in parts:
        piece = capsule("piece", *part)
        bm.from_mesh(piece.data)
        bpy.data.objects.remove(piece)
    body = bpy.data.objects.new("limbs", bpy.data.meshes.new("limbs"))
    bm.to_mesh(body.data)
    bm.free()
    bpy.context.scene.collection.objects.link(body)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    return body, dg, limb.LimbCache(dg, body)


@section
def limbs_only():
    """an object that holds limbs and no body is measured whole: the arms of a jointed figure joined in one object"""
    arms = [((s * 0.28, 0.0, 1.42), (s * 0.88, 0.0, 1.42), 0.055, 0.032) for s in (1, -1)]
    legs = [((s * 0.11, 0.0, 0.9), (s * 0.11, 0.0, 0.09), 0.08, 0.045) for s in (1, -1)]
    head = [((0.0, 0.0, 1.62), (0.0, 0.0, 1.66), 0.11, 0.11)]
    bent = [p for s in (1, -1) for p in (((s * 0.3, 0.0, 1.4), (s * 0.6, 0.0, 1.4), 0.05, 0.045),
                                         ((s * 0.6, 0.0, 1.4), (s * 0.6, -0.3, 1.4), 0.045, 0.032))]
    for tag, parts in (("both arms", arms), ("both legs", legs), ("four limbs", arms + legs),
                       ("four limbs and a head", arms + legs + head), ("two bent arms", bent)):
        _body, _dg, cache = tubes(*parts)
        ext = float((cache.co.max(axis=0) - cache.co.min(axis=0)).max())
        whole = 1.0 if 0.85 <= ext / 1.8 <= 1.15 else ext / 1.8
        got = size_at(cache, Vector(parts[0][0]).lerp(Vector(parts[0][1]), 0.5))
        check(tag + ": the size of the whole mesh", abs(got - whole) < 1e-9 and not cache.bodies, got=got,
              whole=whole, bodies=cache.bodies)
    # the joints the arm has at the size of the whole object, 1.0
    want = dict(shoulder=(0.2872, 0.0, 1.4197), elbow=(0.5128, 0.0104, 1.4199), wrist=(0.7012, 0.0, 1.42),
                hand_tip=(0.8614, 0.0, 1.42))
    _body, dg, cache = tubes(*arms)
    r = find(cache, dg, Vector((0.45, 0.0, 1.42)), part="arm")
    off = {n: round((p - Vector(want[n])).length * 1000, 1) for n, p, _s in r["joints"]}
    check("both arms in one object: an arm is read as of the whole", r["ok"] and len(off) == 4
          and max(off.values()) <= TOL_PINNED * 1000, reason=r["reason"], mm=off)
    # a column as tall as the figure beside it is no limb of it: the figure is still measured by itself
    _body, _dg, cache = joined(pieces=[((1.4, -0.15, 0.0), (1.7, 0.15, 2.5))])
    got = size_at(cache, Vector((0.0, 0.0, 1.2)))
    check("a column beside one figure: the figure's own size", got == 1.0, got=got, bodies=cache.bodies)
    # two figures with their arms down are slender too, and are bodies: a second leg and the arms branch off
    figure = [((0.0, 0.0, 0.92), (0.0, 0.0, 1.42), 0.063, 0.077), ((0.0, 0.0, 1.4), (0.0, 0.0, 1.66), 0.06, 0.08)]
    for s in (1, -1):
        figure.append(((s * 0.07, 0.0, 0.95), (s * 0.1, 0.0, 0.05), 0.045, 0.028))
        figure.append(((s * 0.1, 0.0, 1.38), (s * 0.24, 0.0, 0.75), 0.028, 0.02))
    body, _dg, _cache = tubes(*figure)
    body.data.remesh_voxel_size = 0.012          # one skin
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    bpy.ops.object.voxel_remesh()
    bm = bmesh.new()
    bm.from_mesh(body.data)
    made = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])["geom"]
    bmesh.ops.translate(bm, verts=[v for v in made if isinstance(v, bmesh.types.BMVert)], vec=(1.5, 0.0, 0.0))
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()
    bpy.context.view_layer.update()
    cache = limb.LimbCache(bpy.context.evaluated_depsgraph_get(), body)
    check("two very slim figures, arms down: two bodies", len(cache.bodies) == 2, bodies=cache.bodies)
    # two jointed figures, every piece a tube: the arms go through the torso, or the torso is short or slim
    for tag, low, wide, inner in (("arms through the torso", 0.93, 0.13, 0.05), ("short torso", 0.98, 0.09, 0.2),
                                  ("slim torso", 0.93, 0.07, 0.18)):
        parts = []
        for x in (0.0, 2.6):
            parts.append(((x, 0.0, low + wide), (x, 0.0, 1.42 - wide * 0.5), wide, wide))
            for s in (1, -1):
                parts.append(((x + s * 0.1, 0.0, low - 0.1), (x + s * 0.1, 0.0, 0.06), 0.055, 0.04))
                parts.append(((x + s * inner, 0.0, 1.36), (x + s * 0.8, 0.0, 1.36), 0.05, 0.032))
        _body, _dg, cache = tubes(*parts)
        check("two jointed figures, %s: two bodies" % tag, len(cache.bodies) == 2, bodies=cache.bodies)
    # arms that hang and legs, each of two stout pieces with a gap between them
    stout = []
    for s in (1, -1):
        stout += [((s * 0.27, 0.0, 1.4), (s * 0.33, 0.0, 1.17), 0.05, 0.042),
                  ((s * 0.38, 0.0, 0.97), (s * 0.44, 0.0, 0.74), 0.042, 0.032),
                  ((s * 0.1, 0.0, 0.86), (s * 0.1, 0.0, 0.53), 0.065, 0.055),
                  ((s * 0.1, 0.0, 0.4), (s * 0.1, 0.0, 0.06), 0.055, 0.04)]
    _body, _dg, cache = tubes(*stout)
    check("four limbs of two pieces each: no bodies", not cache.bodies, bodies=cache.bodies)
    # an arm in a sleeve and a glove has long pieces beside each other too: one lies around the other
    dressed = []
    for s in (1, -1):
        dressed += [((s * 0.28, 0.0, 1.42), (s * 0.82, 0.0, 1.42), 0.05, 0.03),
                    ((s * 0.3, 0.0, 1.42), (s * 0.7, 0.0, 1.42), 0.075, 0.055),
                    ((s * 0.88, 0.0, 1.42), (s * 1.0, 0.0, 1.42), 0.045, 0.045)]
    _body, _dg, cache = tubes(*dressed)
    check("two arms with sleeves and gloves: no bodies", not cache.bodies, bodies=cache.bodies)
    # loose limbs beside two bodies are none of them
    _body, _dg, cache = joined(copies=[(2.0, 0.0, 1.0)], pieces=[((x - 0.05, -0.05, 0.0), (x + 0.05, 0.05, 0.9))
                                                                  for x in (-1.3, 3.3)])
    check("two bodies and two loose legs: two bodies", len(cache.bodies) == 2
          and all(size == 1.0 for size, _xmid in cache.bodies), bodies=cache.bodies)


# the arm of a block figure: its length and width in metres
BAR_LENGTH, BAR_WIDTH = 0.25, 0.07


def bar_drop(size, **kw):
    """an arm dropped from the front on the middle of a lone bar of `size` (along X, across, up) -> the drop state"""
    kit.forget()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    x, y, z = size
    if y == z:
        K.box_bar("bar", (0.3, 0.0, 1.4), (0.3 + x, 0.0, 1.4), y, **kw)
    else:
        o = K.box_bar("bar", (0.3, 0.0, 1.4), (0.3 + x, 0.0, 1.4), 1.0, **kw)
        o.data.transform(Matrix.Translation((0, 0, 1.4)) @ Matrix.Diagonal((1.0, y, z, 1.0))
                         @ Matrix.Translation((0, 0, -1.4)))
    kit.new_armature()
    return kit.state(kit.definition("arm"), "arm", Vector((0.3 + x / 2, -5.0, 1.4)), Vector((0.0, 1.0, 0.0)),
                     sockets=[])


def spread_along(st, length):
    """True when the four joints are spread along a limb of `length`, with the lengths the joints between them"""
    at = [p for _n, p, _s in (st.get("tube") or {}).get("joints", ())]
    if len(at) != 4:
        return False, []
    parts = [(b - a).length for a, b in zip(at, at[1:])]
    return abs((at[-1] - at[0]).length - length) < 0.1 * length and min(parts) > 0.2 * length, \
        [round(p * 1000) for p in parts]


@section
def box_limbs():
    """a bar of square section is read along its length, however it is cut"""
    size = (BAR_LENGTH, BAR_WIDTH, BAR_WIDTH)
    for segs in (1, 2, 4, 8):
        for how, kw in (("capped", {}), ("open", dict(caps=False)), ("triangles", dict(triangles=True)),
                        ("beveled", dict(bevel=0.008))):
            ok, parts = spread_along(bar_drop(size, segs=segs, **kw), BAR_LENGTH)
            check("box arm of %d segments, %s: spread along the box" % (segs, how), ok, mm=parts)


@section
def boxes_that_are_no_limb():
    """a cube, a wall, a flat board and a crate are not read as a limb"""
    for name, size in (("cube", (0.3, 0.3, 0.3)), ("wall", (2.0, 0.2, 2.5)), ("board", (1.2, 0.3, 0.02)),
                       ("crate", (0.6, 0.4, 0.3))):
        for segs in (1, 4):
            st = bar_drop(size, segs=segs)
            kind = (st.get("guess") or {}).get("kind")
            check("%s of %d segments: no limb" % (name, segs), st["kind"] != "ok" or kind == "default",
                  state=st["kind"], guess=kind)


@section
def bars_with_other_pieces():
    """a small bar on a round arm does not hide the arm; two bars side by side are not one limb between them"""
    for one in (False, True):
        kit.forget()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        pieces = [K.box_bar("arm", (0.2, 0.0, 1.4), (0.7, 0.0, 1.4), 0.08, segs=12, sides=20),
                  K.box_bar("watch", (0.6, -0.06, 1.35), (0.6, -0.06, 1.45), 0.03)]
        if one:
            with bpy.context.temp_override(active_object=pieces[0], selected_editable_objects=pieces):
                bpy.ops.object.join()
        kit.new_armature()
        kind = "arm" if one else "leg"          # (the finder reads the arm of the separate one, a leg is guessed)
        st = kit.state(kit.definition(kind), kind, Vector((0.35, -5.0, 1.4)), Vector((0.0, 1.0, 0.0)), sockets=[])
        ok, parts = spread_along(st, 0.5)
        check("round arm with a small box on it, %s: read along the arm" % ("one object" if one else "two objects"),
              ok, mm=parts, guess=(st.get("guess") or {}).get("kind"))

    for one in (False, True):
        for segs in (1, 4):
            for x in (0.1, -0.1):
                kit.forget()
                bpy.ops.wm.read_factory_settings(use_empty=True)
                legs = [K.box_bar("leg", (at, 0.0, 0.8), (at, 0.0, 0.0), 0.13, segs=segs) for at in (0.1, -0.1)]
                if one:
                    with bpy.context.temp_override(active_object=legs[0], selected_editable_objects=legs):
                        bpy.ops.object.join()
                kit.new_armature()
                st = kit.state(kit.definition("leg"), "leg", Vector((x, -5.0, 0.4)), Vector((0.0, 1.0, 0.0)),
                               sockets=[])
                _ok, parts = spread_along(st, 0.8)
                at = [p.x for _n, p, _s in (st.get("tube") or {}).get("joints", ())]
                check("box legs of %d segments, %s, %+.1f: the leg under the drop" % (
                    segs, "one object" if one else "two objects", x),
                    bool(at) and max(abs(a - x) for a in at) < 0.02 and sum(parts) > 650, x=at, mm=parts)


@section
def welded_block_figure():
    """a figure of cubes in one mesh in a T pose, thin at its hands, is no bar from hand to hand"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    cells = {(x, 0, 6) for x in range(-7, 8)} | {(x, 0, z) for x in (-1, 0, 1) for z in range(9)}
    verts = {}
    for cell in cells:
        for axis in range(3):
            for side in (0, 1):
                beside = [c + (2 * side - 1) * (i == axis) for i, c in enumerate(cell)]
                if tuple(beside) in cells:
                    continue
                corners = []
                for e, f in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    at = list(cell)
                    at[axis] += side
                    at[(axis + 1) % 3] += e
                    at[(axis + 2) % 3] += f
                    if tuple(at) not in verts:
                        verts[tuple(at)] = bm.verts.new([c * 0.1 for c in at])
                    corners.append(verts[tuple(at)])
                bm.faces.new(corners if side else corners[::-1])
    me = bpy.data.meshes.new("figure")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("figure", me)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    P = guess.shape_points(bpy.context.evaluated_depsgraph_get(), [o])[0]
    check("a welded block figure is no bar", len(P) == len(me.vertices), points=len(P))


# a thing welded into the left hand of the test body: the middle of the hand, and where a bar of length L lies from it
HELD = Vector((0.745, -0.003, 1.41))
HELD_AS = dict(along=(Vector(), Vector((1.0, 0.0, 0.0))),                  # goes on the way the arm points
               sword=(Vector((0.0, 0.05, 0.0)), Vector((0.0, -1.0, 0.0))),   # forward
               staff=(Vector(), Vector((0.0, 0.0, 1.0))),                  # through the hand, half above it
               down=(Vector(), Vector((0.0, 0.0, -1.0))))


def welded(how=None, length=0.8, thick=0.015, union=False, remesh=0.012):
    """
    the test body with a round bar welded into its left hand (`how`: a key of HELD_AS; None: the body alone), one
    surface: a voxel remesh, or with `union` a Boolean union, which has vertices at the bar's two ends only
    """
    body = kit.open_body3d()
    bar = None
    if how is not None:
        start, way = HELD_AS[how]
        a = HELD + start - (way * length / 2 if how == "staff" else Vector())
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=thick / 2, radius2=thick / 2, depth=length)
        bm.transform(Matrix.Translation(a + way * length / 2) @ way.to_track_quat('Z', 'Y').to_matrix().to_4x4())
        me = bpy.data.meshes.new("held")
        bm.to_mesh(me)
        bm.free()
        bar = bpy.data.objects.new("held", me)
        bpy.context.scene.collection.objects.link(bar)
    if union:
        m = body.modifiers.new("union", 'BOOLEAN')
        m.operation, m.object = 'UNION', bar
    else:
        if bar is not None:
            bm = bmesh.new()
            bm.from_mesh(body.data)
            bm.from_mesh(bar.data)
            bm.to_mesh(body.data)
            bm.free()
            bpy.data.objects.remove(bar)
            bar = None
        m = body.modifiers.new("remesh", 'REMESH')
        m.mode, m.voxel_size = 'VOXEL', remesh
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    body.modifiers.clear()
    body.data = me
    if bar is not None:
        bpy.data.objects.remove(bar)
    bpy.context.view_layer.update()
    drop._caches.clear()
    drop._guess_memo.clear()
    drop._seed_memo.clear()
    return body


def arm_drop(x):
    """an arm dropped from the front at this distance from the middle -> the state"""
    return kit.state(kit.definition("arm"), "arm", Vector((x, -20.0, 1.41)), Vector((0.0, 1.0, 0.0)), sockets=[])


ARM_OF = ["shoulder", "elbow", "wrist", "hand_tip"]


@section
def prop_in_the_hand():
    """
    a bar welded into the hand: the arm is read as on the body without it. Thick and along the arm it swallows the
    fingers: the hand then ends where the bar comes out of it
    """
    welded()
    plain = arm_drop(0.45)
    check("prop: the remeshed body alone is read as before", plain["kind"] == "ok" and not plain["tube"].get("prop")
          and not plain["needs_adjust"], guess=plain["guess"]["text"])
    ref = joints_of(plain["tube"])
    for thick in (0.015, 0.06):
        for length in (0.4, 0.8, 1.5):
            for how in HELD_AS:
                welded(how, length, thick)
                st = arm_drop(0.45)
                j = joints_of(st["tube"])
                off = {n: round((j[n] - ref[n]).length * 1000) for n in ARM_OF}
                # the most a joint may be off, mm: shoulder, elbow, wrist, hand tip
                most = [15, 15, 15, 18]
                if how == "along":
                    most = [15, 25, 35, 40] if thick < 0.03 else [15, 25, 35, 125]
                name = "prop: %s, %.1f m, %.0f mm thick" % (how, length, thick * 1000)
                check(name + ": the arm is read", st["kind"] == "ok" and st["guess"]["kind"] == "mesh"
                      and all(off[n] <= m for n, m in zip(ARM_OF, most)), mm=off, guess=st["guess"]["kind"])
                check(name + ": to be checked", st["needs_adjust"] and st["tube"].get("prop"),
                      text=st["guess"]["text"])
    # on a socket the root is the socket's, and the hand's end is told from the bar all the same
    welded("along", 0.8, 0.06)
    socket = dict(pos=Vector((0.17, 0.0, 1.41)), label="shoulder.L", kind="limb_root", armature="", bone="", side="L",
                  dir=Vector((1.0, 0.0, 0.0)))
    st = kit.state(kit.definition("arm"), "arm", Vector((0.17, -20.0, 1.41)), Vector((0.0, 1.0, 0.0)), sockets=[socket])
    check("prop: to be checked on a socket too", st["guess"]["kind"] == "socket" and st["needs_adjust"]
          and not st["guess"]["confident"], text=st["guess"]["text"])
    # its flat ends too, where the ray inward runs the whole length of it
    for how, length, thick, axis in (("along", 1.5, 0.02, 0), ("sword", 0.8, 0.06, 1)):
        body = welded(how, length, thick)
        t = arm_drop(0.45)["tube"]
        cache = drop.get_cache(bpy.context.evaluated_depsgraph_get(), body)
        far = np.abs(cache.co[:, axis]) > np.abs(cache.co[:, axis]).max() - 0.03
        check("prop: the end of the bar is bound with the hand, %s" % how, bool(t["acc"][far].all()),
              left=int((~t["acc"][far]).sum()), of=int(far.sum()))
    # the bar stays in the patch: it is bound with the hand
    body = welded("staff")
    t = arm_drop(0.45)["tube"]
    cache = drop.get_cache(bpy.context.evaluated_depsgraph_get(), body)
    top = cache.co[t["acc"]][:, 2].max()
    check("prop: bound with the hand", top > HELD.z + 0.35, top=float(top))


@section
def prop_and_mirror():
    """with X-Axis Mirror on the twin is the other arm, read by itself; and a drop on that arm reads it"""
    for how, length in (("along", 0.8), ("staff", 0.8)):
        welded(how, length)
        st = arm_drop(-0.45)
        j = joints_of(st["tube"])
        check("prop %s: the other arm is read" % how, st["kind"] == "ok" and not st["tube"].get("prop")
              and abs(j["hand_tip"].x + 0.88) < 0.03 and abs(j["shoulder"].x + 0.14) < 0.03,
              x=[round(p.x, 3) for p in j.values()])
        welded(how, length)
        rig = kit.new_armature()
        rig.data.use_mirror_x = True
        d, st = kit.definition("arm"), arm_drop(0.45)
        st["attach"] = None
        drop.prepare_build(bpy.context, st)
        A.add_new(bpy.context, st, d)
        tips = {p["side"]: p["pos"]["hand_tip"].x for p in A.parts()}
        check("prop %s: mirrored pair on the two arms" % how, sorted(tips) == ["L", "R"]
              and abs(tips["L"] - 0.88) < 0.03 and abs(tips["R"] + 0.88) < 0.03, tips=tips)


@section
def prop_and_arms_apart():
    """the other arm hangs a little lower than the one that holds something: its twin is on it, not at the mirror"""
    body = welded("sword")
    turn = Matrix.Rotation(math.radians(15), 3, 'Y').inverted()
    at = Vector((-0.17, 0.0, 1.41))
    for v in body.data.vertices:
        if v.co.x < -0.13 and v.co.z > 1.2:
            share = min((-0.13 - v.co.x) / 0.1, 1.0)
            v.co = v.co.lerp(at + turn @ (v.co - at), share)
    bpy.context.view_layer.update()
    kit.forget()
    real = joints_of(kit.state(kit.definition("arm"), "arm", Vector((-0.4, -20.0, 1.35)), Vector((0.0, 1.0, 0.0)),
                               sockets=[])["tube"])
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    d, st = kit.definition("arm"), arm_drop(0.45)
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    A.add_new(bpy.context, st, d)
    twin = next((p for p in A.parts() if p["side"] == "R"), None)
    off = {n: round((twin["pos"][n] - real[n]).length * 1000) for n in ARM_OF} if twin else None
    check("prop, the other arm lower: its twin is on it", twin is not None and max(off.values()) <= 15, mm=off)


@section
def arm_not_read_points_outward():
    """
    a Boolean union leaves a thin bar without vertices along it, so it is not seen: the default shape points away from
    the middle of the body, though the bar moves the middle of the box past the arm
    """
    for how, length in (("along", 1.5), ("along", 0.8)):
        welded(how, length, union=True)
        for x in (0.22, 0.27, 0.35, -0.27):
            st = arm_drop(x)
            j = joints_of(st["tube"])
            check("union %s %.1f, drop at %+.2f: outward" % (how, length, x),
                  abs(j["hand_tip"].x) > abs(j["shoulder"].x) + 0.3 and j["hand_tip"].x * x > 0,
                  shoulder=round(j["shoulder"].x, 3), tip=round(j["hand_tip"].x, 3), guess=st["guess"]["kind"])
    # a left hand modelled finer than all the rest does not pull the middle to it
    body = kit.open_body3d()
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if all(v.co.x > 0.35 for v in e.verts)], cuts=6,
                              use_grid_fill=True)
    bm.to_mesh(body.data)
    bm.free()
    bpy.context.view_layer.update()
    kit.forget()
    cache = drop.get_cache(bpy.context.evaluated_depsgraph_get(), body)
    check("a finely modelled hand: the middle stays in the body", cache.xmid > 0.35
          and abs(cache.middle_x((0.3, 0.0, 1.41))) < 0.02, vertices=cache.xmid, area=cache.middle_x((0.3, 0.0, 1.41)))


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
