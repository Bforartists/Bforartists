# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Flat cutout characters (#7201): drop, correct, attach. Guards: a drop on a cutout reads the pieces and asks nothing of
the 3D finders; Build attaches every piece without moving it, Remove gives every piece back as it was; a piece belongs
to one limb; a flat thing of a 3D scene (wall, ground, cape, sash) is never read as a limb. The figure is
data/flat_body.blend (see test_flat_reading.py); pictures and the other variants of it are made here by script.

    bforartists -b --factory-startup --python-exit-code 1 --python test_flat_building.py
"""

import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kit_tool as kit
from kit_tool import A, DATA, Vector, bpy, check, drop, np, section

import bmesh
from mathutils import Matrix

from bfa_rigging import flat, flat_chain, flat_ui, keep, mirror

with open(os.path.join(DATA, "flat_expected.json"), encoding="utf-8") as _f:
    EXPECTED = json.load(_f)
KNOWN, READ = EXPECTED["known"], EXPECTED["read"]
TOL_KNOWN = 0.012          # metres, a handle against the joint the figure was made with
AT_REST = 1e-6          # metres: what float32 matrices leave of "did not move"
LIMBS = ("arm.L", "arm.R", "leg.L", "leg.R")
LOWER = dict(arm=("forearm", "hand"), leg=("shin", "foot"))


# --------------------------------------------------------------------------------------------- the scenes
def open_flat(mirrored=False, prepare=None):
    """a file with a window, the flat figure and a new armature with Build Rig from Assets -> the armature.
    prepare: changes the figure before the armature is made"""
    kit.open_file(kit._body_file())
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    with bpy.data.libraries.load(os.path.join(DATA, "flat_body.blend")) as (src, dst):
        dst.objects = src.objects
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    if prepare is not None:
        prepare()
        bpy.context.view_layer.update()
    rig = kit.new_armature()
    rig.data.use_mirror_x = mirrored
    return rig


def middle(limb, segment=0):
    a, b = list(KNOWN[limb].values())[segment:segment + 2]
    return (Vector(a) + Vector(b)) / 2


TORSO = Vector((0.0, 0.0, 1.2))


def look(kind, point, **kw):
    """the drop state of an asset at a point, seen from the front"""
    d = kit.definition(kind)
    rig = bpy.context.edit_object
    st = kit.state(d, kind, Vector((point.x, -20.0, point.z)), Vector((0.0, 1.0, 0.0)),
                   sockets=kit.sockets_of(rig, d) if rig is not None else None, **kw)
    return d, st


def add(limb, point=None):
    """a drop made the way the operator makes it: it waits for Build. -> the part"""
    kind = limb.split(".")[0]
    d, st = look(kind, point if point is not None else TORSO if kind == "spine" else middle(limb))
    if st.get("flat") is None:
        raise RuntimeError("no flat drop for %s: %s" % (limb, st.get("flat_refused") or st.get("reason")))
    drop.prepare_build(bpy.context, st)
    return A.add_new(bpy.context, st, d)[0]


def of(label):
    return next(p for p in A.parts() if p["label"] == label)


def pieces():
    return sorted((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: o.name)


def record():
    """everything about every mesh object that a Build may touch, exact"""
    out = {}
    for o in pieces():
        me = o.data
        names = [g.name for g in o.vertex_groups]
        out[o.name] = dict(
            parent=(o.parent.name if o.parent else None, o.parent_type, o.parent_bone),
            inverse=tuple(tuple(r) for r in o.matrix_parent_inverse), basis=tuple(tuple(r) for r in o.matrix_basis),
            world=tuple(tuple(r) for r in o.matrix_world), data=me.name,
            points=tuple(tuple(v.co) for v in me.vertices), faces=len(me.polygons), groups=names,
            weights=tuple((v.index, names[g.group], g.weight) for v in me.vertices for g in v.groups),
            mods=[(m.name, m.type) for m in o.modifiers], cons=[(c.name, c.mute) for c in o.constraints])
    return out


def differences(a, b):
    return ["%s.%s" % (n, k) for n in sorted(a) for k in a[n] if n not in b or a[n][k] != b[n][k]]


def corners():
    """{piece: its eight world bound corners as shown}: the same however a drawing is cut"""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in pieces():
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        P = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices])
        ev.to_mesh_clear()
        out[o.name] = np.array((P.min(0), P.max(0)))
    return out


def shown():
    return kit.points()


def far(a, b):
    return max(float(np.abs(a[n] - b[n]).max()) for n in a)


def posed_rig():
    """leave Edit Mode for Pose Mode on the built armature, every limb on its FK controls"""
    rig = bpy.context.edit_object or bpy.context.object
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for pb in rig.pose.bones:
        if "ik" in pb.keys():
            pb["ik"] = 0.0
    rig.update_tag()
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    bpy.context.view_layer.update()
    return rig


def turn(rig, name, degrees):
    """turn one bone in the picture plane about its head -> the head in world space"""
    pb = rig.pose.bones[name]
    head = rig.matrix_world @ pb.head
    M = Matrix.Translation(head) @ Matrix.Rotation(math.radians(degrees), 4, 'Y') @ Matrix.Translation(-head)
    pb.matrix = rig.matrix_world.inverted() @ M @ rig.matrix_world @ pb.matrix
    bpy.context.view_layer.update()
    return head, M


def forearm_turns(tag, moving=("forearm.L", "hand.L"), still=None):
    """the forearm's FK control turned 45 degrees: `moving` follow as one rigid part, everything else stays"""
    rig = posed_rig()
    base = shown()
    _head, M = turn(rig, "fk_forearm.L", 45.0)
    after = shown()
    R = np.array(M)
    rigid = max(float(np.abs(base[n] @ R[:3, :3].T + R[:3, 3] - after[n]).max()) for n in moving)
    moved = max(float(np.linalg.norm(after[n] - base[n], axis=1).max()) for n in moving)
    others = [n for n in base if n not in moving] if still is None else still
    rest = max(float(np.abs(after[n] - base[n]).max()) for n in others)
    check("%s: forearm turned 45 degrees: forearm and hand follow rigidly" % tag, rigid < 1e-4 and moved > 0.1,
          rigid_mm=round(rigid * 1000, 4), moved_mm=round(moved * 1000, 1))
    check("%s: the upper arm and every other piece stay" % tag, rest < 1e-5, mm=round(rest * 1000, 5))


# --------------------------------------------------------------------------------------------- the drop
@section
def drop_states():
    open_flat()
    for limb in LIMBS:
        kind = limb[:3]
        _d, st = look(kind, middle(limb))
        m = st.get("flat")
        if not check("%s: a flat state" % limb, st["kind"] == "ok" and m is not None, reason=st.get("reason")):
            continue
        check("%s: its pieces" % limb, sorted(m["chosen"]) == sorted(READ[limb]["chosen"]), chosen=m["chosen"])
        pts = flat_ui.world_joints(m)
        off = max(math.hypot(p.x - k[0], p.z - k[2]) for p, k in zip(pts, KNOWN[limb].values()))
        check("%s: a joint at each overlap" % limb, len(pts) == 4 and off <= TOL_KNOWN, mm=round(off * 1000, 2))
        front = min((bpy.data.objects[n].matrix_world @ v.co).y for n in m["chosen"]
                    for v in bpy.data.objects[n].data.vertices)
        check("%s: the handles lie in front of the pieces" % limb, all(p.y < front for p in pts))
        fills = flat_ui.fills(m)
        lit = {c for t, c in fills if c != flat_ui.DIM}
        check("%s: filled areas, a colour a segment, the rest dim" % limb,
              len(lit) == 3 and any(c == flat_ui.DIM for _t, c in fills)
              and all(len(t) and len(t) % 3 == 0 for t, _c in fills), colours=len(lit), fills=len(fills))
    d, st = look("spine", TORSO)
    m = st.get("flat") or {}
    check("spine: torso and head", st["kind"] == "ok" and sorted(m.get("chosen", ())) == ["head", "torso"],
          chosen=m.get("chosen"), reason=st.get("reason"))
    check("spine: four sockets for the limbs and one for the neck", len(st["tube"].get("socket_points", ())) == 5)
    _d, st = look("arm", TORSO)
    check("arm on the torso: refused in words, the piece filled", st["kind"] != "ok" and st.get("flat_refused")
          == "this is the body: drop on an arm piece" and len(st["flat_fills"]) == 1, reason=st.get("flat_refused"))
    _d, st = look("arm", Vector((1.5, 0.0, 1.0)))
    check("arm beside the figure: refused, no default shape", st.get("flat_refused") == flat_ui.NOTHING,
          reason=st.get("reason"))


# --------------------------------------------------------------------------------------------- build and pose
def all_five():
    add("spine")
    for limb in LIMBS:
        add(limb)


@section
def drawn_as_areas():
    """what draw_fills hands to the graphics card: triangles, never lines (without a window: a stand-in for gpu)"""
    from types import ModuleType, SimpleNamespace
    from unittest import mock
    made = []

    def batch_for_shader(_shader, kind, content, **_kw):
        made.append((kind, len(content["pos"])))
        return SimpleNamespace(draw=lambda _shader: None)
    open_flat()
    _d, st = look("arm", middle("arm.L"))
    fake, batch = mock.MagicMock(), ModuleType("gpu_extras.batch")
    batch.batch_for_shader = batch_for_shader
    with mock.patch.dict(sys.modules, {"gpu": fake, "gpu_extras.batch": batch}):
        flat_ui.draw_state(st)
    flat_ui._batches.clear()
    check("the highlight is drawn as filled triangles", len(made) >= 3 and all(
        k == 'TRIS' and n and n % 3 == 0 for k, n in made), made=made[:4])


@section
def guide_words():
    """the guide says what Build and the keys do on a drawing"""
    from types import SimpleNamespace
    from bfa_rigging import hint, tool

    def status():
        named = []
        tool._status_keys(SimpleNamespace(label=lambda text, icon='NONE': named.append(text)), bpy.context)
        return named
    open_flat()
    add("spine")
    check("the status bar names no flip key for a torso", "Remove asset" in status()
          and "Flip root end" not in status(), status=status())
    text = " ".join(str(t) for _k, t in hint._session(bpy.context)["lines"])
    check("a waiting torso: attached to bones, no word of a flip or of no weights", "attaches the pieces" in text
          and "flip root" not in text and "no weights" not in text, text=text)
    add("arm.L")
    text = " ".join(str(t) for _k, t in hint._session(bpy.context)["lines"])
    check("a waiting arm: the flip key", "flip root" in text and "Flip root end" in status()
          and "no weights" not in text, text=text)


@section
def build_and_pose():
    open_flat()
    all_five()
    check("five wait, nothing blocks", len(A.pending_new()) == 5 and flat_ui.blocked() is None,
          why=flat_ui.blocked())
    check("every piece is in an asset", flat_ui.loose_words() == "" and len(flat_ui.held()) == 14,
          loose=flat_ui.loose_words(), held=len(flat_ui.held()))
    before, depth = shown(), corners()
    words = kit.build_all()
    rig = bpy.context.edit_object
    check("built", not A.pending_new() and len(A.asset_colls(rig)) == 5 and "14 pieces attached" in words,
          words=words)
    check("no .001 names", not [b.name for b in rig.data.bones if b.name.endswith(".001")])
    after = shown()
    rest = max(float(np.linalg.norm(before[n] - after[n], axis=1).max()) for n in before if n != "torso")
    box = far(depth, corners())
    check("no piece moved at Build", rest < AT_REST and box < AT_REST, mm=round(rest * 1000, 5),
          box_mm=round(box * 1000, 5))
    ys = {n: c[0][1] for n, c in depth.items()}
    now = {n: c[0][1] for n, c in corners().items()}
    check("the depth order is kept", sorted(ys, key=lambda n: (round(ys[n], 4), n))
          == sorted(now, key=lambda n: (round(now[n], 4), n)))
    how = {o.name: (o.parent_type, o.parent_bone) for o in pieces() if o.parent == rig}
    single = [n for n in how if n not in ("torso", "head")]
    check("a whole piece of one segment is parented to that segment's bone",
          len(single) == 12 and all(how[n] == ('BONE', "DEF-" + n) for n in single), how=how)
    check("the head follows the chest bone", how.get("head") == ('BONE', "spine_chest"), head=how.get("head"))
    torso = bpy.data.objects["torso"]
    check("the torso, over four segments, is weighted to four bones",
          [m.type for m in torso.modifiers] == ['ARMATURE']
          and sorted(g.name for g in torso.vertex_groups) == sorted(
              ["spine_hips", "spine_1", "spine_2", "spine_chest"])
          and all(abs(sum(g.weight for g in v.groups) - 1.0) < 1e-4 for v in torso.data.vertices),
          groups=[g.name for g in torso.vertex_groups])
    pairs = {tuple(sorted(torso.vertex_groups[g.group].name for g in v.groups if g.weight > 0.1))
             for v in torso.data.vertices}
    check("... and bends softly: vertices shared by the two bones at each joint", {
        ("spine_1", "spine_hips"), ("spine_1", "spine_2"), ("spine_2", "spine_chest")} <= pairs, pairs=sorted(pairs))
    bones = rig.data.bones
    for limb, socket in (("upper_arm.L", "SOCK-shoulder.L"), ("upper_arm.R", "SOCK-shoulder.R"),
                         ("thigh.L", "SOCK-hip.L"), ("thigh.R", "SOCK-hip.R")):
        root = bones.get("fk_" + limb)
        check("%s plugs into the spine" % limb, root is not None and root.parent is not None
              and root.parent.name == socket, parent=root and root.parent and root.parent.name)
    forearm_turns("separate pieces")


@section
def build_leaning():
    """a figure lying in its plane builds the same bones, parented the same way, and its pieces follow the same bones"""
    made = {}
    for degrees in (0, 20, -90):
        M = Matrix.Rotation(math.radians(degrees), 4, 'Y')

        def lean():
            for o in pieces():
                o.matrix_world = M @ o.matrix_world
        open_flat(prepare=lean)
        add("spine", M @ TORSO)
        for limb in LIMBS:
            add(limb, M @ middle(limb))
        # what a file keeps of a waiting limb brings it back on the same grid
        part = of(A.pending_new()[1]["label"])
        back = keep._part_from(bpy.context, json.loads(json.dumps(keep._part_record(part))))
        flat_chain.recompute(back["model"])
        miss = max(float(np.linalg.norm(a - b)) for a, b in zip(flat_ui.world_joints(back["model"]),
                                                                flat_ui.world_joints(part["model"])))
        check("%d degrees: a waiting limb read back from the file has its joints" % degrees, miss < 1e-5,
              mm=round(miss * 1000, 3))
        kit.build_all()
        rig = bpy.context.edit_object
        bones = {b.name: b.parent.name if b.parent else None for b in rig.data.edit_bones}
        how = {o.name: (o.parent == rig, o.parent_type, o.parent_bone, sorted(g.name for g in o.vertex_groups))
               for o in pieces()}
        made[degrees] = bones, how
    bones, how = made[0]
    for degrees in (20, -90):
        other, held = made[degrees]
        check("%d degrees: the same bone names and parenting as upright" % degrees, other == bones,
              differ=sorted(set(other.items()) ^ set(bones.items()))[:8])
        check("%d degrees: every piece follows the same bone" % degrees, held == how,
              differ=[n for n in how if how[n] != held.get(n)])


@section
def follow():
    """the IK controls a click gives move the pieces of their limb"""
    open_flat()
    all_five()
    kit.build_all()
    rig = bpy.context.edit_object
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for name, limb in (("ik_hand.L", "arm.L"), ("ik_hand.R", "arm.R"), ("ik_foot.L", "leg.L"),
                       ("ik_foot.R", "leg.R")):
        base = shown()
        pb = rig.pose.bones[name]
        pb.matrix = Matrix.Translation((0.05, 0.0, 0.12)) @ pb.matrix
        bpy.context.view_layer.update()
        after = shown()
        moved = {n for n in after if np.abs(after[n] - base[n]).max() > 0.005}
        check("%s moves the pieces of its limb and no others" % name,
              len(moved) >= 2 and moved <= set(READ[limb]["chosen"]), moved=sorted(moved))
        pb.matrix_basis.identity()
        bpy.context.view_layer.update()


def own_things():
    """what the artist had on the pieces before: a parent, a group, a modifier, a group named like a bone"""
    empty = bpy.data.objects.new("holder", None)
    bpy.context.scene.collection.objects.link(empty)
    empty.location = (0.3, 0.2, 0.1)
    bpy.context.view_layer.update()
    for name in ("hand.L", "torso"):
        o = bpy.data.objects[name]
        mw = o.matrix_world.copy()
        o.parent = empty
        o.matrix_parent_inverse = empty.matrix_world.inverted()
        o.matrix_world = mw
    g = bpy.data.objects["torso"].vertex_groups.new(name="mine")
    g.add([0, 1, 2], 0.25, 'REPLACE')
    bpy.data.objects["torso"].vertex_groups.new(name="spine_1").add([3], 0.5, 'REPLACE')
    bpy.data.objects["shin.L"].modifiers.new("my subdivision", 'SUBSURF').levels = 1


def remove_all():
    rig = bpy.context.edit_object
    A.sync_built(bpy.context, rig)
    names = [p["coll"] for p in A.parts() if p["kind"] == "built"]
    mirror.remove_built(bpy.context, rig, names)


@section
def groups_of_the_artist():
    """a drawing that is weighted keeps the artist's groups that are named like the asset's bones"""
    def paint():
        torso = bpy.data.objects["torso"]
        torso.vertex_groups.new(name="spine_1").add(list(range(len(torso.data.vertices))), 0.37, 'REPLACE')
    open_flat(prepare=paint)
    add("spine")
    kit.build_all()
    torso = bpy.data.objects["torso"]
    names = {g.index: g.name for g in torso.vertex_groups}
    mine = [g.weight for v in torso.data.vertices for g in v.groups if names[g.group] == "spine_1"]
    bones = bpy.context.edit_object.data.edit_bones
    sums = [sum(g.weight for g in v.groups if names[g.group] in bones) for v in torso.data.vertices]
    check("a group named like a bone: the artist's weights stay, the drawing is weighted beside it",
          len(mine) == len(sums) and max(abs(w - 0.37) for w in mine) < 1e-6
          and max(abs(s - 1.0) for s in sums) < 1e-4, groups=sorted(names.values()), sums=(min(sums), max(sums)))


@section
def remove_gives_back():
    open_flat(prepare=own_things)
    before = record()
    all_five()
    check("a parent the artist gave is asked about", sorted(q[0] for q in flat_ui.parent_questions()) == ["hand.L"],
          q=flat_ui.parent_questions())
    at = shown()
    kit.build_all()
    hand = bpy.data.objects["hand.L"]
    check("Replace: the piece hangs from the bone", hand.parent == bpy.context.edit_object)
    moved = max(float(np.linalg.norm(at[n] - shown()[n], axis=1).max()) for n in at
                if len(at[n]) == len(shown()[n]))
    check("... and stayed where it was", moved < AT_REST, mm=moved * 1000)
    remove_all()
    bpy.context.view_layer.update()
    diff = differences(before, record())
    check("Remove gives every piece back: parent, matrices, groups, weights, modifiers, mesh", not diff, diff=diff[:10])


@section
def remove_at_any_size():
    """a piece gets its own location, rotation and scale back whatever its size, also with a mirrored scale; one the
    artist has moved since stays where it was put"""
    def scaled(s):
        def f():
            for o in pieces():
                o.matrix_world = Matrix.Scale(s, 4) @ o.matrix_world
        return f

    def mirrored():
        o = bpy.data.objects["hand.L"]
        M = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))
        o.data.transform(M)
        o.matrix_world = o.matrix_world @ M

    for name, prepare, s in (("100 times", scaled(100.0), 100.0), ("a hundredth", scaled(0.01), 0.01),
                             ("a mirrored scale", mirrored, 1.0)):
        open_flat(prepare=prepare)
        before = record()
        for limb in ("arm.L", "leg.L"):
            d = kit.definition(limb[:3])
            at = middle(limb) * s
            st = kit.state(d, limb[:3], Vector((at.x, -20.0 * s, at.z)), Vector((0.0, 1.0, 0.0)), sockets=[])
            drop.prepare_build(bpy.context, st)
            A.add_new(bpy.context, st, d)
        kit.build_all()
        kit.back_to_edit()
        # the artist's own small move: a thousandth of the figure's height
        o = bpy.data.objects["foot.L"]
        o.location.x += 0.0017 * s
        bpy.context.view_layer.update()
        put = o.matrix_world.translation.copy()
        remove_all()
        bpy.context.view_layer.update()
        diff = [x for x in differences(before, record()) if not x.startswith("foot.L")]
        check("Remove at %s: every other piece exact" % name, not diff, diff=diff[:6])
        off = (bpy.data.objects["foot.L"].matrix_world.translation - put).length / s
        check("Remove at %s: a piece moved since stays there" % name, off < 5e-5, mm=off * 1000)

    def on_vertices():
        """hung on three vertices of another mesh"""
        me = bpy.data.meshes.new("frame")
        me.from_pydata([(0.0, 0.5, 0.0), (1.0, 0.5, 0.0), (0.0, 0.5, 1.0)], [], [])
        frame = bpy.data.objects.new("frame", me)
        bpy.context.scene.collection.objects.link(frame)
        o = bpy.data.objects["hand.L"]
        o.parent, o.parent_type, o.parent_vertices = frame, 'VERTEX_3', (0, 1, 2)
        bpy.context.view_layer.update()
        o.matrix_parent_inverse = (o.matrix_world @ o.matrix_basis.inverted()).inverted()

    open_flat(prepare=on_vertices)
    before = record()
    add("arm.L")
    kit.build_all()
    kit.back_to_edit()
    remove_all()
    bpy.context.view_layer.update()
    diff = differences(before, record())
    check("Remove: a parent by three vertices, and the piece in its place", not diff and tuple(
        bpy.data.objects["hand.L"].parent_vertices) == (0, 1, 2), diff=diff[:6])


@section
def keep_parents():
    open_flat(prepare=own_things)
    add("arm.L")
    r = bpy.ops.bfa_rig.build_apply(parents='KEEP')
    hand = bpy.data.objects["hand.L"]
    check("Keep: the piece keeps its parent", r == {'FINISHED'} and hand.parent.name == "holder", ret=list(r))
    check("... and the others follow", bpy.data.objects["forearm.L"].parent_type == 'BONE')


@section
def build_again():
    """a built arm, posed, its elbow handle moved in Edit Mode and applied: the drawing stands as it was drawn"""
    for posed in (False, True):
        open_flat()
        add("arm.L")
        before = corners()
        kit.build_all()
        rig = bpy.context.edit_object
        if posed:
            bpy.context.view_layer.objects.active = rig
            bpy.ops.object.mode_set(mode='POSE')
            rig.pose.bones["ik_hand.L"].location = (0.0, 0.15, 0.2)
            bpy.context.view_layer.update()
            bpy.ops.object.mode_set(mode='EDIT')
        kit.back_to_edit()
        kit.tool().sync(force=True)
        p = next(x for x in A.parts() if x["kind"] == "built")
        A.select(p["uid"])
        elbow = p["joint_names"][1]
        A.move_anchor(p["uid"], elbow, p["pos"][elbow] + Vector((0.02, 0.0, 0.0)))
        check("posed %s: the change waits" % posed, len(A.pending()) == 1)
        kit.build_all()
        rig = bpy.context.edit_object or bpy.context.object
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='POSE')
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix()
        bpy.context.view_layer.update()
        off = far(before, corners())
        check("posed %s: at rest every piece stands where it was drawn" % posed, off < 1e-4, mm=round(off * 1000, 4))
        check("posed %s: the hand still follows" % posed, bpy.data.objects["hand.L"].parent_bone == "DEF-hand.L")


# --------------------------------------------------------------------------------------------- correcting
def click_on(piece, shift=False, at=None):
    o = bpy.data.objects[piece]
    c = at or sum((o.matrix_world @ v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
    return flat_ui.click(bpy.context, Vector((c.x, -20.0, c.z)), Vector((0.0, 1.0, 0.0)), shift=shift)


@section
def clicks():
    open_flat()
    p = add("arm.L")
    said = click_on("hand.L")
    check("a click takes a piece out", said == "hand.L out" and "hand.L" not in p["model"]["chosen"], said=said)
    said = click_on("hand.L")
    check("... and in again", said == "hand.L in" and "hand.L" in p["model"]["chosen"], said=said)
    said = click_on("hand.L", shift=True)
    check("Shift+click: the next segment", said == "hand.L is now in segment 1", said=said)
    A.history_undo()
    check("Ctrl+Z puts it back", "hand.L" in of("Arm.L")["model"]["slots"][2], slots=of("Arm.L")["model"]["slots"])


@section
def flip_keeps_places():
    open_flat()
    p = add("arm.L")
    names = p["joint_names"]
    was = [p["pos"][n].copy() for n in names]
    A.push_history()
    A.move_anchor(p["uid"], names[1], was[1] + Vector((0.03, 0.0, 0.02)))
    moved_to = p["pos"][names[1]].copy()
    bpy.ops.bfa_rig.build_flip()
    p = of(p["label"])
    check("Flip Root: the root is at the hand", (p["pos"][names[0]] - was[3]).length < 0.06,
          mm=(p["pos"][names[0]] - was[3]).length * 1000)
    check("... and a joint the artist moved keeps its place", (p["pos"][names[2]] - moved_to).length < 1e-6
          and names[2] in p["moved"] and names[1] not in p["moved"], moved=sorted(p["moved"]))
    bpy.ops.bfa_rig.build_flip()
    p = of(p["label"])
    check("twice: as before", all((p["pos"][n] - q).length < 1e-6 for n, q in zip(names, (
        was[0], moved_to, was[2], was[3]))) and p["moved"] == {names[1]}, moved=sorted(p["moved"]))
    from bfa_rigging import tool_ui
    offered = [e[1] for e in tool_ui.flip_entries()]
    add("spine")
    check("Flip Root is offered for a limb, and not for a torso, where it does nothing", "Flip Root" in offered
          and "Flip Root" not in [e[1] for e in tool_ui.flip_entries()], offered=offered)


@section
def flip_a_pair():
    """with X-Axis Mirror on both sides turn: a joint moved later used to put the other limb's shoulder on its hand"""
    def places(label):
        p = of(label)
        return [p["pos"][n].copy() for n in p["joint_names"]]

    def pair():
        """the largest distance of a joint of Arm.R from the mirrored one of Arm.L"""
        return max((Vector((-a.x, a.y, a.z)) - b).length for a, b in zip(places("Arm.L"), places("Arm.R")))

    def shortest(label):
        pts = places(label)
        return min((a - b).length for a, b in zip(pts, pts[1:]))

    open_flat(mirrored=True)
    p = add("arm.L")
    A.select(p["uid"])
    was = places("Arm.L"), places("Arm.R")
    root = p["joint_names"][0]
    bpy.ops.bfa_rig.build_flip()
    check("Flip Root with X-Axis Mirror: both sides turn", (places("Arm.R")[0] - was[1][3]).length < 0.06
          and pair() < 1e-5, mm=pair() * 1000)
    A.push_history()
    A.move_anchor(of("Arm.L")["uid"], root, of("Arm.L")["pos"][root] + Vector((0.02, 0.0, 0.03)))
    check("... a joint moved then keeps both limbs whole", pair() < 1e-5 and shortest("Arm.R") > 0.05,
          mm=pair() * 1000, shortest=shortest("Arm.R"))
    A.history_undo()
    A.history_undo()
    check("... two steps back: as before", max((a - b).length for a, b in zip(
        was[0] + was[1], places("Arm.L") + places("Arm.R"))) < 1e-6 and not of("Arm.R").get("turned"))
    bpy.ops.bfa_rig.build_flip()
    kit.build_all()
    check("... and both are built onto their own pieces", all(
        bpy.data.objects["hand." + s].parent_bone == "DEF-upper_arm." + s for s in "LR"),
        how=[bpy.data.objects["hand." + s].parent_bone for s in "LR"])

    open_flat()
    A.select(add("arm.L")["uid"])
    bpy.ops.bfa_rig.build_flip()
    bpy.ops.bfa_rig.asset_mirror()
    check("Mirror to Other Side of a turned limb finds the other arm", [q["label"] for q in A.pending_new()]
          == ["Arm.L", "Arm.R"] and pair() < 1e-5, waiting=[q["label"] for q in A.pending_new()])

    open_flat()
    add("arm.R")
    kit.build_all()
    kit.back_to_edit()
    kit.tool().sync(force=True)
    A.select(A.parts()[0]["uid"])
    bpy.ops.bfa_rig.asset_mirror()
    bpy.context.edit_object.data.use_mirror_x = True
    A.select(of("Arm.L")["uid"])
    was = places("Arm.R")
    bpy.ops.bfa_rig.build_flip()
    A.move_anchor(of("Arm.L")["uid"], root, of("Arm.L")["pos"][root] + Vector((0.02, 0.0, 0.0)))
    check("a built twin keeps its root and is not folded up", (places("Arm.R")[0] - was[0]).length < 1e-6
          and shortest("Arm.R") > 0.05, x=[round(q.x, 3) for q in places("Arm.R")])


@section
def shared_piece():
    """a shoulder pad over the upper arm and the torso belongs to the limb that was dropped first"""
    def pad():
        me = bpy.data.meshes.new("pad")
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, radius=0.075, segments=16,
                                matrix=Matrix.Translation((0.19, -0.06, 1.44)) @ Matrix.Rotation(math.pi / 2, 4, 'X'))
        bm.to_mesh(me)
        bm.free()
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("pad", me))

    open_flat(prepare=pad)
    a = add("arm.L")
    check("the pad goes with the arm dropped first", "pad" in a["model"]["chosen"], chosen=a["model"]["chosen"])
    s = add("spine")
    check("the spine dropped after it does not take it", "pad" not in s["model"]["chosen"],
          chosen=s["model"]["chosen"])
    _d, st = look("arm", Vector((0.19, 0.0, 1.47)))
    check("a second arm on it is refused, naming the holder", "Arm.L" in (st.get("flat_refused") or ""),
          reason=st.get("flat_refused"))
    open_flat(prepare=pad)
    s = add("spine")
    a = add("arm.L")
    holder = [p["label"] for p in (s, a) if "pad" in p["model"]["chosen"]]
    check("spine first: one limb holds the pad", len(holder) == 1, holder=holder)


def joined():
    """every piece in one mesh object"""
    obs = pieces()
    for o in bpy.context.view_layer.objects:
        o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    obs[0].name = "Body"


@section
def one_mesh():
    open_flat(prepare=joined)
    body = bpy.data.objects["Body"]
    p = add("arm.L")
    check("the arm is three loose parts of the mesh", len(p["model"]["chosen"]) == 3
          and all(i.startswith("Body#") for i in p["model"]["chosen"]), chosen=p["model"]["chosen"])
    before = shown()
    words = kit.build_all()
    check("built, weighted: groups and one Armature modifier", "3 pieces attached" in words
          and [m.type for m in body.modifiers] == ['ARMATURE']
          and sorted(g.name for g in body.vertex_groups) == sorted(
              ["DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L"]), groups=[g.name for g in body.vertex_groups])
    check("nothing moved", far(before, shown()) < AT_REST, mm=far(before, shown()) * 1000)
    weighted = {v.index for v in body.data.vertices if v.groups}
    check("no vertex outside the limb has a weight", len(weighted) == 60, vertices=len(weighted))
    rig = posed_rig()
    base = shown()["Body"]
    turn(rig, "fk_forearm.L", 45.0)
    d = np.linalg.norm(shown()["Body"] - base, axis=1)
    groups = {g.index: g.name for g in body.vertex_groups}
    low = np.array([bool(v.groups) and groups[v.groups[0].group] != "DEF-upper_arm.L" for v in body.data.vertices])
    check("forearm turned: its two parts move, every other vertex stays", d[low].min() > 0.01
          and d[~low].max() < 1e-5, least=float(d[low].min()), others=float(d[~low].max()))


# --------------------------------------------------------------------------------------------- pictures
def textured(ob):
    """an opaque picture on a card: it says nothing about the outline"""
    img = bpy.data.images.new(ob.name, 8, 8, alpha=True)
    img.pixels.foreach_set(np.ones(8 * 8 * 4, np.float32))
    img.pack()
    uv = ob.data.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    mat = bpy.data.materials.new(ob.name)
    mat.use_nodes = True
    mat.node_tree.nodes.new('ShaderNodeTexImage').image = img
    ob.data.materials.append(mat)


def silhouette(names, image):
    """one plane with a generated picture whose alpha shows the outlines of the named pieces, in their place"""
    polys, pts = [], []
    for n in names:
        o = bpy.data.objects[n]
        me = o.data
        for f in me.polygons:
            polys.append(np.array([(o.matrix_world @ me.vertices[i].co).xz for i in f.vertices]))
        pts += [o.matrix_world @ v.co for v in me.vertices]
    y = min(q.y for q in pts)
    lo = np.array((min(q.x for q in pts), min(q.z for q in pts))) - 0.02
    hi = np.array((max(q.x for q in pts), max(q.z for q in pts))) + 0.02
    size = ((hi - lo) / 0.004).astype(int) + 1
    X, Y = np.meshgrid(lo[0] + (np.arange(size[0]) + 0.5) / size[0] * (hi[0] - lo[0]),
                       lo[1] + (np.arange(size[1]) + 0.5) / size[1] * (hi[1] - lo[1]))
    alpha = np.zeros(X.shape, bool)
    for P in polys:
        inside = np.zeros(X.shape, bool)
        for a, b in zip(P, np.roll(P, -1, axis=0)):
            if a[1] != b[1]:
                cross = (a[1] > Y) != (b[1] > Y)
                inside ^= cross & (X < (b[0] - a[0]) * (Y - a[1]) / (b[1] - a[1]) + a[0])
        alpha |= inside
    img = bpy.data.images.new(image, int(size[0]), int(size[1]), alpha=True)
    rgba = np.zeros(X.shape + (4,), np.float32)
    rgba[..., :3] = (0.8, 0.5, 0.3)
    rgba[..., 3] = alpha
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    me = bpy.data.meshes.new(image)
    me.from_pydata([(lo[0], y, lo[1]), (hi[0], y, lo[1]), (hi[0], y, hi[1]), (lo[0], y, hi[1])], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    mat = bpy.data.materials.new(image)
    mat.use_nodes = True
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = img
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mat.node_tree.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    me.materials.append(mat)
    for n in names:
        bpy.data.objects.remove(bpy.data.objects[n])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(image, me))


@section
def picture_pieces():
    def two():
        silhouette(["forearm.L"], "forearm_picture")
        silhouette(["hand.L"], "hand_picture")

    open_flat(prepare=two)
    p = add("arm.L")
    check("pictures: the pieces of the arm", sorted(p["model"]["chosen"])
          == ["forearm_picture", "hand_picture", "upper_arm.L"], chosen=p["model"]["chosen"])
    pts = flat_ui.world_joints(p["model"])
    off = max(math.hypot(q.x - k[0], q.z - k[2]) for q, k in zip(pts, KNOWN["arm.L"].values()))
    check("pictures: the joints", off < 0.025 and flat_ui.blocked() is None, mm=round(off * 1000, 1),
          why=flat_ui.blocked())
    before = shown()
    kit.build_all()
    check("pictures: parented to their bones, nothing moved", far(before, shown()) < AT_REST
          and bpy.data.objects["forearm_picture"].parent_bone == "DEF-forearm.L", mm=far(before, shown()) * 1000)
    forearm_turns("pictures", moving=("forearm_picture", "hand_picture"))


@section
def one_picture():
    """a whole arm drawn on one plane: cut into a grid on a copy of its mesh, weighted, given back by Remove"""
    open_flat(prepare=lambda: silhouette(["upper_arm.L", "forearm.L", "hand.L"], "arm_picture"))
    before = record()
    p = add("arm.L")
    check("one drawing, three segments", p["model"]["chosen"] == ["arm_picture"]
          and all(s == ["arm_picture"] for s in p["model"]["slots"]), slots=p["model"]["slots"])
    for _ in range(3):          # the artist's clicks where the drawing shows no joint: a click on the ring keeps it
        for k in flat_ui.pending(p):
            q = list(KNOWN["arm.L"].values())[k]
            click_on("arm_picture", at=Vector((q[0], q[1], q[2])))
    check("the asked joints are answered", flat_ui.blocked() is None, why=flat_ui.blocked())
    box = corners()
    kit.build_all()
    ob = bpy.data.objects["arm_picture"]
    check("cut and weighted", len(ob.data.vertices) > 100 and [m.type for m in ob.modifiers] == ['ARMATURE']
          and ob.data.name != before["arm_picture"]["data"], vertices=len(ob.data.vertices))
    check("its outline did not move", far(box, corners()) < 1e-5, mm=far(box, corners()) * 1000)
    rig = posed_rig()
    base = shown()["arm_picture"]
    head, _M = turn(rig, "fk_forearm.L", 45.0)
    d = np.linalg.norm(shown()["arm_picture"] - base, axis=1)
    hand = np.linalg.norm(base - np.array(KNOWN["arm.L"]["hand_tip"]), axis=1) < 0.12
    upper = np.linalg.norm(base - np.array(KNOWN["arm.L"]["shoulder"]), axis=1) < 0.12
    check("forearm turned: the hand end follows, the shoulder end stays", d[hand].min() > 0.1 and d[upper].max() < 1e-5,
          hand=float(d[hand].min()), shoulder=float(d[upper].max()))
    bpy.ops.object.mode_set(mode='EDIT')
    kit.back_to_edit()
    remove_all()
    bpy.context.view_layer.update()
    diff = differences(before, record())
    check("Remove gives the drawing's own mesh back", not diff, diff=diff[:8])


@section
def line_art():
    """Grease Pencil and curves have no area to read: one line that says so"""
    for kind in ("GREASEPENCIL", "CURVE"):
        kit.open_file(kit._body_file())
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        if kind == "CURVE":
            data = bpy.data.curves.new("line", 'CURVE')
            data.dimensions = '3D'
            s = data.splines.new('POLY')
            s.points.add(1)
            s.points[0].co, s.points[1].co = (0.2, 0.0, 1.4, 1.0), (0.6, 0.0, 0.9, 1.0)
        else:
            data = bpy.data.grease_pencils.new("line")
            drawing = data.layers.new("lines").frames.new(1).drawing
            drawing.add_strokes([2])
            pos = drawing.strokes[0].points
            pos[0].position, pos[1].position = (0.2, 0.0, 1.4), (0.6, 0.0, 0.9)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("line", data))
        bpy.context.view_layer.update()
        kit.new_armature()
        _d, st = look("arm", Vector((0.4, 0.0, 1.15)))
        check("%s: refused in words" % kind, st.get("flat_refused") == flat_ui.LINE_REASON and st["kind"] != "ok",
              reason=st.get("reason"))


# --------------------------------------------------------------------------------------------- mirror
def mirrored_legs():
    return [p for p in A.pending_new() if p["variant"] == "leg"]


@section
def x_mirror():
    open_flat(mirrored=True)
    add("spine")
    add("leg.L")
    legs = mirrored_legs()
    check("X-Axis Mirror gives both sides", sorted(p["side"] for p in legs) == ["L", "R"],
          sides=[p["side"] for p in legs])
    a, b = of("Leg.L"), of("Leg.R")
    knee = a["joint_names"][1]
    was = b["pos"][knee].copy()
    A.push_history()
    A.move_anchor(a["uid"], knee, a["pos"][knee] + Vector((0.02, 0.0, 0.0)))
    d = of("Leg.R")["pos"][knee] - was
    check("a moved knee is mirrored", abs(d.x + 0.02) < 2e-3 and abs(d.z) < 1e-4, d=tuple(d))
    A.remove_new(of("Leg.L")["uid"])
    check("Remove takes both", not mirrored_legs())
    A.history_undo()
    check("Ctrl+Z brings both back", len(mirrored_legs()) == 2)
    add("arm.L")
    check("the arms too", sorted(p["label"] for p in A.pending_new()) == ["Arm.L", "Arm.R", "Leg.L", "Leg.R", "Spine"],
          labels=[p["label"] for p in A.pending_new()])
    before = corners()
    words = kit.build_all()
    rig = bpy.context.edit_object
    check("built, each side its own pieces", len(A.asset_colls(rig)) == 5 and "14 pieces attached" in words
          and all(bpy.data.objects[n].parent_bone == "DEF-" + n for n in
                  ("thigh.R", "foot.L", "upper_arm.R", "hand.L"))
          and not [x.name for x in rig.data.bones if x.name.endswith(".001")], words=words)
    check("nothing moved", far(before, corners()) < AT_REST, mm=far(before, corners()) * 1000)


@section
def mirror_to_other_side():
    open_flat()
    add("leg.L")
    kit.build_all()
    kit.back_to_edit()
    kit.tool().sync(force=True)
    p = next(x for x in A.parts() if x["kind"] == "built")
    A.select(p["uid"])
    r = bpy.ops.bfa_rig.asset_mirror()
    check("Mirror to Other Side of a built flat leg: the other leg waits",
          r == {'FINISHED'} and [q["label"] for q in A.pending_new()] == ["Leg.R"], ret=list(r),
          waiting=[q["label"] for q in A.pending_new()])
    kit.build_all()
    rig = bpy.context.edit_object
    check("... and is built onto its own pieces", len(A.asset_colls(rig)) == 2
          and bpy.data.objects["shin.R"].parent_bone == "DEF-shin.R", parent=bpy.data.objects["shin.R"].parent_bone)


@section
def one_by_one_beside_the_middle():
    """a cutout 0.5 m beside the armature's middle, its arms dropped one by one and paired by the second drop: a drag of
    either hand moves the other as its mirror across the figure's middle, so nothing jumps"""
    beside = 0.5

    def aside():
        for o in pieces():
            o.location.x += beside

    open_flat(prepare=aside)
    add("arm.L", middle("arm.L") + Vector((beside, 0, 0)))
    bpy.context.edit_object.data.use_mirror_x = True
    add("arm.R", middle("arm.R") + Vector((beside, 0, 0)))
    p, q = of("Arm.L"), of("Arm.R")
    check("beside, one by one: a pair", mirror.twin_of(p) is q, parts=kit.labels())
    off = 0.0
    for a, b in ((p, q), (q, p)):
        for n in a["joint_names"][1:]:
            was_a, was_b = a["pos"][n].copy(), b["pos"][n].copy()
            move = Vector((0.03, 0.0, 0.02))
            A.move_anchor(a["uid"], n, was_a + move)
            off = max(off, (b["pos"][n] - was_b - Vector((-move.x, 0.0, move.z))).length)
            A.move_anchor(a["uid"], n, was_a)
            off = max(off, (b["pos"][n] - was_b).length)
    check("beside, one by one: a dragged handle moves the other arm as its mirror", off < 1e-4,
          off_mm=round(off * 1000, 2))


@section
def same_kind_pair():
    open_flat()
    add("leg.L")
    add("leg.R")
    check("two legs dropped one by one: one L, one R", sorted(p["side"] for p in A.pending_new()) == ["L", "R"],
          sides=[p["side"] for p in A.pending_new()])
    kit.build_all()
    check("no .001 names", not [b.name for b in bpy.context.edit_object.data.edit_bones if b.name.endswith(".001")])


# --------------------------------------------------------------------------------------------- walls, grounds, capes
def card(name, x0, x1, z0, z1, y, flat_ground=False):
    me = bpy.data.meshes.new(name)
    if flat_ground:
        P = [(x0, z0, y), (x1, z0, y), (x1, z1, y), (x0, z1, y)]          # in the XY plane at height y
    else:
        P = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
    me.from_pydata(P, [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def body_scene(*cards):
    kit.open_body3d()
    for c in cards:
        card(*c)
    bpy.context.view_layer.update()
    kit.new_armature()


WALL = ("wall", -2.0, 2.0, 0.0, 3.0, 0.6)
GROUND = ("ground", -3.0, 3.0, -3.0, 3.0, -0.001, True)
CAPE = ("cape", -0.3, 0.3, 0.55, 1.5, 0.25)
SASH = ("sash", -0.06, 0.06, 0.45, 1.1, -0.3)


def flat_free(kind, origin, direction):
    """no flat path and no refusal of the flat path"""
    d = kit.definition(kind)
    st = kit.state(d, kind, origin, direction)
    t = st.get("tube") or {}
    ok = st.get("flat") is None and not st.get("flat_refused") and t.get("finder") != "flat"
    return ok, dict(kind=st["kind"], reason=st.get("reason") or st.get("flat_refused"), target=st.get("target"),
                    length=round(t.get("length") or 0.0, 2))


@section
def guard():
    front, above = Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, -1.0))
    for name, cards, spots in (
            ("wall", (WALL,), ((0.45, 1.43), (0.45, 1.75), (0.95, 1.43), (0.3, 0.3), (1.6, 2.5))),
            ("wall and ground", (WALL, GROUND), ((0.45, 1.75), (0.3, 0.4))),
            ("cape", (CAPE,), ((0.0, 0.65), (0.25, 0.7), (-0.25, 1.2))),
            ("sash", (SASH,), ((0.0, 0.8), (0.0, 0.5))),
            ("cape before a wall, sash", (WALL, CAPE, SASH), ((0.25, 0.7), (0.0, 0.8), (0.9, 1.9)))):
        body_scene(*cards)
        for x, z in spots:
            for kind in ("arm", "leg", "spine"):
                ok, info = flat_free(kind, Vector((x, -20.0, z)), front)
                check("%s: %s at %.2f %.2f takes the 3D path" % (name, kind, x, z), ok, **info)
    body_scene(GROUND)
    for kind in ("arm", "leg"):
        ok, info = flat_free(kind, Vector((0.9, 0.3, 20.0)), above)
        check("ground from above: %s takes the 3D path" % kind, ok, **info)
    body_scene(("cape_back", -0.3, 0.3, 0.55, 1.5, 0.25))
    for kind in ("arm", "spine"):
        ok, info = flat_free(kind, Vector((0.25, 20.0, 0.7)), Vector((0.0, -1.0, 0.0)))
        check("cape seen from behind: %s takes the 3D path" % kind, ok, **info)


@section
def guard_with_pictures():
    """a wall, a ground and a cape with a picture on them, and the floor of a room at a low angle"""
    front, above = Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, -1.0))
    body_scene(("wall", -6.0, 6.0, 0.0, 3.0, 0.6), ("ground", -8.0, 8.0, -3.0, 3.0, -0.001, True))
    for name in ("wall", "ground"):
        textured(bpy.data.objects[name])
    for kind in ("arm", "leg", "spine"):
        ok, info = flat_free(kind, Vector((0.6, -20.0, 1.75)), front)
        check("a wall with a picture: %s takes the 3D path" % kind, ok, **info)
        ok, info = flat_free(kind, Vector((0.9, 0.3, 20.0)), above)
        check("a ground with a picture: %s takes the 3D path" % kind, ok, **info)
    body_scene(WALL, GROUND, ("wall_2", -2.0, 2.0, 0.0, 3.0, 2.0), ("wall_3", -2.0, 2.0, 0.0, 3.0, 3.0))
    eye = Vector((0.0, -8.0, 1.4))
    for kind in ("arm", "leg"):
        ok, info = flat_free(kind, eye, (Vector((0.8, -0.5, 0.0)) - eye).normalized())
        check("the floor of a room at a low angle: %s is not refused as a drawing" % kind, ok, **info)


@section
def guard_keeps_cutouts():
    backdrop = ("backdrop", -3.0, 3.0, -0.5, 3.0, 0.3)
    open_flat(prepare=lambda: card(*backdrop))
    for limb in ("arm.L", "leg.R"):
        _d, st = look(limb[:3], middle(limb))
        check("cutout before a backdrop: %s is flat" % limb, st.get("flat") is not None and sorted(
            st["flat"]["chosen"]) == sorted(READ[limb]["chosen"]), reason=st.get("reason"))

    def with_body():
        with bpy.data.libraries.load(os.path.join(DATA, "body3d.blend")) as (src, dst):
            dst.objects = src.objects
        bpy.context.scene.collection.objects.link(dst.objects[0])
        dst.objects[0].location = (2.5, 0.0, 0.0)
        card("wall", -2.0, 4.5, 0.0, 3.0, 0.6)

    open_flat(prepare=with_body)
    for limb in LIMBS:
        _d, st = look(limb[:3], middle(limb))
        check("a cutout beside a 3D body and a wall: %s is flat" % limb, st.get("flat") is not None and sorted(
            st["flat"]["chosen"]) == sorted(READ[limb]["chosen"]), reason=st.get("reason"))
    _d, st = look("spine", TORSO)
    check("... and its spine", st.get("flat") is not None, reason=st.get("reason"))

    def wide():
        with_body()
        bpy.data.objects["torso"].scale.x = 4.0

    open_flat(prepare=wide)
    _d, st = look("spine", TORSO)
    check("a body much larger than its limbs beside a 3D body: the spine is flat", st.get("flat") is not None,
          reason=st.get("reason"))
    front = min((bpy.data.objects["upper_arm.L"].matrix_world @ v.co).y
                for v in bpy.data.objects["upper_arm.L"].data.vertices)
    d = Matrix.Rotation(math.radians(80.0), 3, 'Z') @ Vector((0.0, 1.0, 0.0))
    at = middle("arm.L")
    st = kit.state(kit.definition("arm"), "arm", Vector((at.x, front, at.z)) - 5.0 * d, d, sockets=[])
    check("the cutout seen from the edge is still refused in words", "edge-on" in (st.get("flat_refused") or ""),
          reason=st.get("reason"))
    d = kit.definition("arm")
    st = kit.state(d, "arm", Vector((2.95, -20.0, 1.43)), Vector((0.0, 1.0, 0.0)))
    check("... the 3D body takes the 3D path", st.get("flat") is None and not st.get("flat_refused")
          and st["kind"] == "ok" and st["target"] not in READ["arm.L"]["chosen"], reason=st.get("reason"))


kit.main("test_flat_building")
