# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
From a target to a built rig (#7201): the drop state on the test body and the build of it.

Arm, leg and spine are built onto new armatures, onto an armature that is being edited and onto the sockets of a built
spine, and compared with data/drop_expected.json: bone names, parents, constraints, drivers, collections and the rig
description exactly, rest positions and rolls to 0.1 mm. Also checked: what a build leaves on the mesh (nothing), the
arrays of the target highlight, and the messages for a mesh that cannot be measured.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_drop_state.py

BFA_RIG_TEST_RECORD=1 writes the expected values anew: only after a change that is meant to move bones.
"""

import json
import math
import os
import sys
import types

sys.dont_write_bytecode = True          # no __pycache__ beside the sources
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np
from mathutils import Matrix, Vector

import kit_test as T
import test_build as B          # for the description of a built rig
import bfa_rigging
from bfa_rigging import drop, entry, limb, proxy, restore

T._SECTIONS.clear()          # the sections of test_build are not this test's

EXPECTED = os.path.join(T.DATA, "drop_expected.json")
RECORD = os.environ.get("BFA_RIG_TEST_RECORD") == "1"
PARTS = os.path.join(os.path.dirname(bfa_rigging.__file__), "parts.blend")
TOL = 1e-4          # metres, and the components of a bone's X axis
TOL_POLE = 0.1      # degrees
FRONT = Vector((0.0, 1.0, 0.0))          # the view direction: the body faces -Y

# points on the test body that a front view ray is aimed through
AIM = dict(arm_L=(0.33, 0.0, 1.41), arm_R=(-0.33, 0.0, 1.41), leg_L=(0.092, 0.0, 0.72), leg_R=(-0.092, 0.0, 0.72),
           spine=(0.0, 0.0, 1.20))

RECORDED = {}


# --------------------------------------------------------------------------------------------- the drop
def open_body():
    body = T.open_body3d()
    for memo in (drop._caches, drop._highlights, drop._guess_memo, drop._skin_memo, drop._seed_memo, drop._defs,
                 drop.LAST_BUILT):
        memo.clear()
    drop._verified.clear()
    return body


def definition(name):
    return drop.read_definition_from_file(PARTS, name)


def state(defn, point, rig=None, **kw):
    """the drop state for a front view ray through `point`; rig: only its sockets, as for a drop in its Edit Mode"""
    scene = bpy.context.scene
    if rig is not None:
        rig.update_from_editmode()
        kw["sockets"] = [s for s in drop.find_sockets(scene, defn["plug"]) if s["armature"] == rig.name]
    origin = Vector(point) - FRONT * 5.0
    return drop.make_state(bpy.context.evaluated_depsgraph_get(), scene, defn, defn["default"], origin, FRONT, **kw)


def build(name, point, rig=None, opts=None):
    """a drop of the asset `name`, seen from the front -> (state, report)"""
    d = definition(name)
    st = state(d, point, rig)
    if st.get("kind") != "ok":
        raise RuntimeError("no state for %s: %s" % (name, st.get("reason")))
    rep = drop.build_from_state(bpy.context, st, d, opts=dict(skin=False) if opts is None else opts)
    bpy.context.view_layer.update()
    return st, rep


def socket_point(rig_name, bone):
    rig = bpy.data.objects[rig_name]
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root"):
        if s["armature"] == rig_name and s["bone"] == bone:
            return s["pos"]
    raise RuntimeError("no socket %s on %s" % (bone, rig_name))


def socket_bones(rig_name):
    rig = bpy.data.objects[rig_name]
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    return {(b.get("bfa_rig_socket"), b.get("bfa_rig_socket_side", "")): b.name
            for b in rig.data.bones if "bfa_rig_socket" in b}


def ids_of(rig):
    """{random id: the name of the bone or collection that carries it}"""
    named = [("bone " + b.name, b) for b in rig.data.bones]
    named += [("collection " + c.name, c) for c in rig.data.collections_all]
    return {owner["bfa_rig_id"]: name for name, owner in named if "bfa_rig_id" in owner}


def named_ids(v, ids, key=""):
    """the ids of a build are random: every reference to one is written as the name it points at"""
    if isinstance(v, dict):
        return {k: named_ids(x, ids, k) for k, x in v.items() if k != "bfa_rig_id"}
    if isinstance(v, list):
        return [named_ids(x, ids, key) for x in v]
    if key.startswith("bfa_rig_") and isinstance(v, int) and v > 1000:
        return ids.get(v, "an id of nothing")
    return v


def record(rig_name, rep, st):
    """everything about a built rig that the expected file pins"""
    rig = bpy.data.objects[rig_name]
    mode = bpy.context.mode
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    out = dict(rest=B.rest(rig), poles=B.poles(rig),
               envelopes={b.name: B.rounded((b.envelope_distance, b.head_radius, b.tail_radius))
                          for b in rig.data.bones if b.use_deform}, structure=named_ids(B.structure(rig), ids_of(rig)),
               location=B.rounded(rig.location), in_front=rig.show_in_front,
               report=dict(armature=rep["armature"], new_armature=rep["new_armature"], bones=sorted(rep["bones"]),
                           deform=sorted(rep["deform_bones"]), collection=rep["part_collection"], attach=rep["attach"],
                           starter_removed=rep.get("starter_removed"), reparented=len(rep.get("reparented", []))),
               state=dict(socket=st.get("socket_index") is not None, target=st.get("target"),
                          guess=(st.get("guess") or {}).get("kind")),
               mode=mode, active=bpy.context.view_layer.objects.active.name,
               selected=sorted(o.name for o in bpy.context.view_layer.objects if o.select_get()),
               armatures=sorted(o.name for o in bpy.data.objects if o.type == 'ARMATURE'))
    return json.loads(json.dumps(out))


def differences(want, got, path="", out=None):
    out = [] if out is None else out
    if isinstance(want, dict) and isinstance(got, dict):
        for k in sorted(set(want) | set(got)):
            if k not in want or k not in got:
                out.append("%s/%s: %s" % (path, k, "missing" if k in want else "not expected"))
            else:
                differences(want[k], got[k], path + "/" + k, out)
    elif isinstance(want, list) and isinstance(got, list) and len(want) == len(got):
        for i, (a, b) in enumerate(zip(want, got)):
            differences(a, b, "%s/%d" % (path, i), out)
    elif isinstance(want, float) or isinstance(got, float):
        tol = TOL_POLE if path.startswith("/poles") else TOL
        if not isinstance(want, (int, float)) or not isinstance(got, (int, float)) or abs(want - got) > tol:
            out.append("%s: %s != %s" % (path, want, got))
    elif want != got:
        out.append("%s: %r != %r" % (path, want, got))
    return out


def compare(name, rig_name, rep, st):
    got = record(rig_name, rep, st)
    if RECORD:
        RECORDED[name] = got
        return
    with open(EXPECTED, encoding="utf-8") as f:
        want = json.load(f)
    if T.check(name + ": recorded", name in want):
        diff = differences(want[name], got)
        T.check(name + ": as recorded", not diff, count=len(diff), first=diff[:8])


def untouched(name, body):
    """nothing is skinned: no vertex group, modifier or parent on the mesh"""
    T.check(name + ": the mesh is not touched",
            not body.vertex_groups and not [m for m in body.modifiers if m.type == 'ARMATURE'] and body.parent is None,
            groups=[g.name for g in body.vertex_groups], modifiers=[m.name for m in body.modifiers])


def hand_made_rig():
    """an armature of the artist's own, away from the body, in Edit Mode"""
    arm = bpy.data.armatures.new("Own")
    rig = bpy.data.objects.new("Own", arm)
    bpy.context.scene.collection.objects.link(rig)
    rig.location = (0.3, 0.4, 0.0)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones.new("tail_of_my_own")
    eb.head, eb.tail = (0.0, 0.0, 0.2), (0.0, 0.3, 0.2)
    return rig


# --------------------------------------------------------------------------------------------- sections
@T.section
def new_armature():
    for name, asset, aim in (("arm L, new armature", "Arm", "arm_L"), ("arm R, new armature", "Arm", "arm_R"),
                             ("leg L, new armature", "Leg", "leg_L"), ("leg R, new armature", "Leg", "leg_R"),
                             ("spine, new armature", "Spine", "spine")):
        body = open_body()
        st, rep = build(asset, AIM[aim])
        T.check(name + ": a new armature", rep["new_armature"])
        compare(name, rep["armature"], rep, st)
        untouched(name, body)


@T.section
def edited_armature():
    """spine, then both kinds of limb on its sockets, into an armature that is being edited"""
    body = open_body()
    rig = hand_made_rig()
    name = rig.name
    st, rep = build("Spine", AIM["spine"], rig)
    compare("spine, edited armature", name, rep, st)
    socks = socket_bones(name)
    for label, asset, kind, side in (("arm L, spine socket", "Arm", "limb_root", "L"),
                                     ("leg R, spine socket", "Leg", "leg_root", "R")):
        bone = socks[(kind, side)]
        st, rep = build(asset, socket_point(name, bone), bpy.data.objects[name])
        T.check(label + ": taken from the socket", st.get("socket_index") is not None and bone in rep["attach"],
                attach=rep["attach"])
        root = next(n for n in rep["bones"] if bpy.data.objects[name].data.edit_bones[n].parent is not None
                    and bpy.data.objects[name].data.edit_bones[n].parent.name == bone)
        T.check(label + ": hangs on the socket bone", bool(root))
        compare(label, name, rep, st)
    T.check("edited armature: one armature, the own bone kept",
            [o.name for o in bpy.data.objects if o.type == 'ARMATURE'] == [name]
            and "tail_of_my_own" in bpy.data.objects[name].data.edit_bones and bpy.context.mode == 'EDIT_ARMATURE')
    untouched("edited armature", body)


@T.section
def object_mode_socket():
    body = open_body()
    _st, rep = build("Spine", AIM["spine"])
    name = rep["armature"]
    bone = socket_bones(name)[("limb_root", "R")]
    st, rep = build("Arm", socket_point(name, bone))
    T.check("object mode socket: into the spine's armature", rep["armature"] == name and not rep["new_armature"],
            attach=rep["attach"])
    compare("arm R, spine socket, Object Mode", name, rep, st)
    d = definition("Spine")
    st = state(d, AIM["spine"])
    try:
        st["socket_index"], st["attach"] = None, dict(kind="bone", rig=name, bone="root", point=None, dist=None)
        drop.build_from_state(bpy.context, st, d, opts=dict(skin=False))
        T.check("a second spine is refused", False)
    except RuntimeError as ex:
        T.check("a second spine is refused", "already has a spine" in str(ex), err=str(ex))
    untouched("object mode socket", body)


@T.section
def starter_bone():
    body = open_body()
    bpy.context.scene.cursor.location = (0, 0, 0)
    rig = entry.new_armature(bpy.context, "Armature")
    T.check("starter: made in Edit Mode", rig.mode == 'EDIT' and len(rig.data.edit_bones) == 1
            and entry.starter_untouched(rig.data))
    st, rep = build("Arm", AIM["arm_L"], rig)
    T.check("starter: removed by the first build", rep.get("starter_removed") == ["Bone"]
            and "Bone" not in rig.data.edit_bones and entry.STARTER_KEY not in rig.data)
    T.check("starter: the new bones are selected",
            {b.name for b in rig.data.edit_bones if b.select} == set(rep["bones"])
            and rig.data.edit_bones.active.name in rep["deform_bones"])
    compare("arm L, starter armature", rig.name, rep, st)
    untouched("starter", body)
    bpy.ops.object.mode_set(mode='OBJECT')
    open_body()
    rig = entry.new_armature(bpy.context, "Armature")
    rig.data.edit_bones["Bone"].tail.x += 0.05
    _st, rep = build("Arm", AIM["arm_L"], rig)
    T.check("starter: a moved one stays", not rep.get("starter_removed") and "Bone" in rig.data.edit_bones
            and entry.STARTER_KEY not in rig.data)


@T.section
def flipped():
    """Flip builds the limb from its other end"""
    open_body()
    d = definition("Arm")
    plain, turned = state(d, AIM["arm_L"]), state(d, AIM["arm_L"], flip=True)
    ends = [[st["tube"]["joints"][k][1] for k in (0, -1)] for st in (plain, turned)]
    T.check("flip: root and tip change places", plain["kind"] == turned["kind"] == "ok"
            and ends[0][0].x < 0.3 < 0.6 < ends[0][1].x and ends[1][1].x < 0.3 < 0.6 < ends[1][0].x, ends=str(ends))


@T.section
def refusals():
    """targets that are not built on, each with its reason"""
    def refused(name, words, st):
        T.check("refused: " + name, st.get("kind") != "ok" and words in (st.get("reason") or ""),
                kind=st.get("kind"), reason=st.get("reason"))
    body = open_body()
    d = definition("Arm")
    refused("beside the mesh", "hits no mesh", state(d, (3.0, 0.0, 1.0)))
    refused("a mesh that is not selected", "selected meshes only", state(d, AIM["arm_L"], allowed={"another"}))
    T.check("a selected mesh is taken", state(d, AIM["arm_L"], allowed={body.name}).get("kind") == "ok")
    body.modifiers.new("Mirror", 'MIRROR')
    bpy.context.view_layer.update()
    drop._caches.clear()
    refused("a Mirror modifier", "Mirror modifier", state(d, AIM["arm_L"]))
    body = open_body()
    _st, rep = build("Spine", AIM["spine"])
    body.modifiers.new("Armature", 'ARMATURE').object = bpy.data.objects[rep["armature"]]
    bpy.context.view_layer.update()
    refused("a second spine", "already has a spine", state(definition("Spine"), AIM["spine"]))


@T.section
def skin_option():
    """skin=False gives bones only; a caller that says nothing about skin gets the mesh bound"""
    body = open_body()
    _st, rep = build("Arm", AIM["arm_L"], opts=dict(skin=False))
    T.check("skin off: built", len(rep["deform_bones"]) > 0 and rep.get("bind") is None)
    untouched("skin off", body)
    body = open_body()
    _st, rep = build("Arm", AIM["arm_L"], opts={})
    T.check("no skin option: bound", rep.get("bind") is not None and body.vertex_groups
            and len([m for m in body.modifiers if m.type == 'ARMATURE']) == 1)
    body = open_body()
    other = body.copy()
    other.data = body.data.copy()
    other.name = "Second"
    bpy.context.scene.collection.objects.link(other)
    bpy.context.view_layer.update()
    d = definition("Arm")
    st = state(d, AIM["arm_L"])
    st["tube"]["objs"] = [body, other]
    rig = hand_made_rig()
    drop.build_from_state(bpy.context, st, d, opts={})
    T.check("a group of meshes: each is bound", all(o.vertex_groups and o.modifiers.get("Armature")
                                                    for o in (body, other)), rig=rig.name)
    info = drop.skin_info_of(bpy.context.evaluated_depsgraph_get(), body)
    T.check("skin info: offered", info["offered"] is True and info["refused"] is None, info=info)


@T.section
def definitions_and_highlight():
    body = open_body()
    for name, kind in (("Arm", "arm"), ("Leg", "leg"), ("Spine", "spine")):
        d = definition(name)
        T.check("definition %s" % name, d["asset"] == name and d["default"] == kind and d["path"] == PARTS
                and name not in bpy.data.objects and definition(name) is d)
        T.check("variant listed: %s" % kind, kind in [i[0] for i in drop._VARIANT_ITEMS])
    try:
        drop.resolve_definition(bpy.context)
        T.check("no asset is refused", False)
    except KeyError as ex:
        T.check("no asset is refused", "no asset to place" in str(ex))
    dg = bpy.context.evaluated_depsgraph_get()
    cache = drop.get_cache(dg, body)
    hl = drop._highlights[body.name]
    T.check("highlight of the cache", len(hl["w"]) == len(cache.co) and len(hl["tri_idx"]) == len(cache.tri)
            and hl["tris"].shape == (len(cache.tri) * 3, 3))
    off = np.linalg.norm(hl["w"] - (cache.co @ np.array(cache.M)[:3, :3].T + np.array(cache.M)[:3, 3]), axis=1)
    T.check("highlight lies 0.6 mm over the surface", abs(float(np.median(off)) - 0.0006) < 5e-5,
            off=float(np.median(off)))
    drop._highlights.clear()
    drop.ensure_highlights(dg, [body.name])
    light = drop._highlights[body.name]
    T.check("highlight without a cache", light["tris"].shape[0] == len(light["tri_idx"]) * 3)
    sil = drop.silhouette_prepare(light["w"], light["tri_idx"])
    T.check("silhouette arrays", sil["T"] == len(light["tri_idx"]) and len(sil["ea"]) == len(sil["f0"]) > sil["T"])
    T.check("cache is used again", drop.get_cache(dg, body) is cache)
    for _ in range(60):
        drop._caches.clear()
        drop.get_cache(dg, body)
    T.check("cache log is bounded", len(drop.CACHE_LOG) == 50, n=len(drop.CACHE_LOG))
    T.check("Remove Last is gone", not any(hasattr(drop, n) for n in (
        "remove_last_built", "last_built_valid", "BFA_RIG_OT_remove_last", "FINDER")))


def message_of(call):
    """-> (the report a caller would show, was anything printed for it)"""
    try:
        call()
    except Exception as ex:
        text = str(ex)
        return type(ex) is RuntimeError and restore.plain_error(ex) == text and "\n" not in text, text
    return False, "nothing raised"


@T.section
def unmeasurable():
    open_body()
    dg = bpy.context.evaluated_depsgraph_get()
    empty = bpy.data.objects.new("Empty Mesh", bpy.data.meshes.new("Empty Mesh"))
    bpy.context.scene.collection.objects.link(empty)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for name, call in (("cache", lambda: drop.get_cache(dg, empty)),
                       ("proxy cache", lambda: limb.LimbCache(dg, empty, proxy="always"))):
        ok, text = message_of(call)
        T.check("no vertices, %s: a sentence" % name, ok and "no vertices" in text, text=text)
    body = open_body()
    real = proxy.build

    def fail(*_args, **_kwargs):
        raise ValueError("operands could not be broadcast together\nwith shapes")

    proxy.build = fail
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        ok, text = message_of(lambda: limb.LimbCache(dg, body, proxy="always"))
        T.check("remesh fails: a sentence", ok and "remeshing it failed" in text, text=text)
        keep = proxy.PROXY_MIN_VERTS
        proxy.PROXY_MIN_VERTS = 10
        try:
            ok, text = message_of(lambda: state(definition("Arm"), AIM["arm_L"]))
        finally:
            proxy.PROXY_MIN_VERTS = keep
        T.check("remesh fails in a drop state: a sentence", ok and "remeshing it failed" in text, text=text)
    finally:
        proxy.build = real
    T.check("remesh fails: nothing left", sorted(o.name for o in bpy.data.objects) == [body.name]
            and not drop._caches)


@T.section
def released_on_nothing():
    """the default shape of an arm points away from the model, to whichever side of it the release was"""
    body = open_body()
    front = Matrix.Rotation(math.pi / 2, 4, 'X').inverted()          # the view matrix of the front view
    d = definition("Arm")
    # a wide ground off to one side, which the drop may not hit: it has no say in where the model's middle is
    ground = bpy.data.objects.new("ground", bpy.data.meshes.new("ground"))
    ground.data.from_pydata([(0, -1, 0), (40, -1, 0), (40, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    bpy.context.scene.collection.objects.link(ground)
    bpy.context.view_layer.update()
    for x, sign in ((0.9, 1.0), (-0.9, -1.0)):
        view = types.SimpleNamespace(view_location=Vector((0.0, 0.0, 1.0)), view_matrix=front, view_distance=3.4)
        op = types.SimpleNamespace(view_hit=(None, None, view), last_ray=(Vector((x, -20.0, 1.4)), Vector((0, 1, 0))),
                                   defn=d, sockets=[], state_variant=lambda context: "arm",
                                   allowed={body.name})
        st = drop.BFA_RIG_OT_asset_drop.default_for_empty(op, bpy.context, {})
        joints = [p for _n, p, _s in st["tube"]["joints"]]
        T.check("released at x %.1f: the hand points away from the body" % x,
                (joints[-1].x - joints[0].x) * sign > 0.3 and abs(joints[0].x - x) < 1e-3, root=joints[0].x,
                hand=joints[-1].x, body=body.name)


if __name__ == "__main__":
    T.main("test_drop_state")
    if RECORD:
        with open(EXPECTED, "w", encoding="utf-8", newline="\n") as f:
            json.dump(RECORDED, f, separators=(",", ":"), sort_keys=True)
            f.write("\n")
        print("wrote %d cases to %s" % (len(RECORDED), EXPECTED))
