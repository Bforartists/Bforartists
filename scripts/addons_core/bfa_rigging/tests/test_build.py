# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Building bones from recipes and from an asset's own armature (#7201).

Every recipe is built at three sizes and three rotations and compared with data/build_expected.json: bone names,
parents, constraints, drivers, bone collections and the rig description exactly, rest positions, rolls and posed
positions to 0.1 mm.
Rebuilding in place, the armature builder, sockets and name clashes are checked too.

Needs the IK solver: without it an IK constraint does nothing and a pose check could pass by mistake.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_build.py

BFA_RIG_TEST_RECORD=1 writes the expected values anew: only after a change that is meant to move bones.
"""

import json
import math
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the sources
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.kdtree import KDTree

import kit_test as T
from bfa_rigging import build, contract, proxy, refit

EXPECTED = os.path.join(T.DATA, "build_expected.json")
RECORD = os.environ.get("BFA_RIG_TEST_RECORD") == "1"
TOL = 1e-4          # metres, and the components of a bone's X axis
TOL_POLE = 0.1      # degrees

LANDMARKS = {
    "arm": dict(shoulder=(0.2, 0.02, 1.45), elbow=(0.47, 0.08, 1.44), wrist=(0.72, 0.0, 1.42),
                hand_tip=(0.9, -0.02, 1.41)),
    "leg": dict(hip=(0.1, 0.0, 0.95), knee=(0.11, -0.04, 0.52), ankle=(0.12, 0.02, 0.09), toe_tip=(0.13, -0.17, 0.02)),
    "spine": dict(pelvis=(0.0, 0.0, 1.0), spine_1=(0.0, 0.01, 1.13), spine_2=(0.0, 0.02, 1.27),
                  chest=(0.0, 0.01, 1.4), neck_base=(0.0, -0.01, 1.55), sock_shoulder_L=(0.18, 0.0, 1.45),
                  sock_shoulder_R=(-0.18, 0.0, 1.45), sock_hip_L=(0.1, 0.0, 0.95), sock_hip_R=(-0.1, 0.0, 0.95),
                  sock_neck=(0.0, -0.01, 1.56)),
    "chain2": dict(root=(0.2, 0.0, 1.4), e1=(0.45, 0.06, 1.41), e2=(0.68, -0.02, 1.38), wrist=(0.9, 0.01, 1.33),
                   hand_tip=(1.02, 0.0, 1.31)),
    "chain3": dict(root=(0.2, 0.0, 1.4), e1=(0.4, 0.05, 1.41), e2=(0.6, -0.03, 1.38), e3=(0.78, 0.04, 1.36),
                   wrist=(0.95, 0.0, 1.33), hand_tip=(1.07, 0.0, 1.31)),
}
SIZES = (0.5, 1.0, 1.7)
ROTATIONS = ((0, 0, 0), (0, 0, 35), (20, -50, 110))          # Euler XYZ, degrees
POSE_CASES = ((1.0, 0), (1.7, 2))          # (size, rotation) the poses are pinned at
# the joints of the arm and leg assets, in the order of the landmarks
JOINTS = {"arm": ("shoulder", "elbow", "wrist", "hand_tip"), "leg": ("hip", "knee", "ankle", "toe_tip")}


def placed(variant, size, rot):
    """the landmarks of a recipe, scaled, then turned and moved (not moved for the first rotation)"""
    R = Euler([math.radians(a) for a in ROTATIONS[rot]], 'XYZ').to_matrix()
    at = Vector((0.3, -0.2, 0.15)) if rot else Vector()
    return {k: R @ (Vector(v) * size) + at for k, v in LANDMARKS[variant].items()}


def empty_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def made(variant, size=1.0, rot=0, **kw):
    """builds a recipe -> (rig object, report)"""
    kw.setdefault("side", "C" if variant == "spine" else "L")
    rep = build.build_part(variant=variant, landmarks=placed(variant, size, rot), seed=1, **kw)
    bpy.context.view_layer.update()
    return bpy.data.objects[rep["armature"]], rep


def rounded(v):
    return [round(float(x), 5) + 0.0 for x in v]


def plain(v):
    if isinstance(v, float):
        return round(v, 5) + 0.0
    if hasattr(v, "to_dict"):
        return v.to_dict()
    return v if isinstance(v, (bool, int, str)) else [plain(x) for x in v]


def settings(owner, skip=()):
    """the settings of a constraint or pose bone that differ from their defaults"""
    out = {}
    for p in owner.bl_rna.properties:
        if p.is_readonly or p.identifier in skip:
            continue
        v = getattr(owner, p.identifier)
        if p.type == 'POINTER':
            if v is not None:
                out[p.identifier] = v.name
        elif p.type in ('BOOLEAN', 'INT', 'FLOAT', 'STRING', 'ENUM') and not getattr(p, "is_array", False):
            if plain(v) != plain(p.default):
                out[p.identifier] = plain(v)
    return out


def constraint_state(c):
    # the pole angle is fitted: see poles()
    return dict(settings(c, skip=("pole_angle", "active", "show_expanded")), type=c.type)


def description(owner):
    """the rig description on a bone, a bone collection or the armature: later steps find the limb by it"""
    return {k: plain(owner[k]) for k in owner.keys() if k.startswith("bfa_rig_")}


def sliders(p):
    """the custom properties of a control, with their range and tooltip"""
    return {k: [plain(p[k]), {a: plain(v) for a, v in p.id_properties_ui(k).as_dict().items()
                              if a in ("min", "max", "default", "description")}] for k in p.keys()}


def drivers_of(owner):
    if owner.animation_data is None:
        return []
    return sorted([d.data_path, d.driver.type, d.driver.expression,
                   [[v.name, v.type, [t.data_path for t in v.targets]] for v in d.driver.variables]]
                  for d in owner.animation_data.drivers)


def structure(rig):
    """everything about a built rig that does not depend on where it stands"""
    arm = rig.data
    return dict(
        bones={b.name: dict(parent=b.parent.name if b.parent else None, connect=b.use_connect, deform=b.use_deform,
                            inherit_scale=b.inherit_scale, description=description(b),
                            pose=settings(rig.pose.bones[b.name], skip=("name",)),
                            sliders=sliders(rig.pose.bones[b.name]),
                            constraints=[constraint_state(c) for c in rig.pose.bones[b.name].constraints])
               for b in arm.bones},
        description=description(arm),
        collections={c.name: dict(parent=c.parent.name if c.parent else None, visible=c.is_visible,
                                  description=description(c),
                                  bones=sorted(b.name for b in c.bones))
                     for c in arm.collections_all},
        drivers=drivers_of(rig), data_drivers=drivers_of(arm))


def rest(rig):
    """{bone: head, tail and X axis at rest}: the X axis pins the roll"""
    return {b.name: rounded(b.head_local) + rounded(b.tail_local) + rounded(b.matrix_local.col[0][:3])
            for b in rig.data.bones}


def poles(rig):
    return {p.name: round(math.degrees(c.pole_angle), 3) for p in rig.pose.bones for c in p.constraints
            if c.type == 'IK'}


def positions(rig):
    """{deform bone or IK pole: posed head and tail}"""
    bpy.context.view_layer.update()
    return {p.name: rounded(p.head) + rounded(p.tail) for p in rig.pose.bones
            if p.bone.use_deform or "pole" in p.name}


def set_slider(rig, value):
    for p in rig.pose.bones:
        if "ik" in p:
            p["ik"] = value
    rig.update_tag()
    bpy.context.view_layer.update()


def poses(variant, size, rot):
    """one FK pose and, where the recipe has IK, one IK pose -> {pose name: positions}"""
    empty_scene()
    rig, _rep = made(variant, size, rot)
    pb = rig.pose.bones
    fk = dict(arm=("fk_upper_arm.L", "fk_forearm.L"), leg=("fk_thigh.L", "fk_shin.L"), spine=("spine_1", "spine_2"),
              chain2=("seg1.L", "seg2.L"), chain3=("seg2.L", "seg3.L"))[variant]
    target = dict(arm="ik_hand.L", leg="ik_foot.L").get(variant)
    if target:
        set_slider(rig, 0.0)
    pb[fk[0]].rotation_euler = (0.6, 0.1, -0.2)
    pb[fk[1]].rotation_euler = (0.4, 0.0, 0.3)
    out = dict(fk=positions(rig))
    if target:
        for name in fk:
            pb[name].rotation_euler = (0.0, 0.0, 0.0)
        set_slider(rig, 1.0)
        pb[target].location = Vector((0.08, 0.12, -0.1)) * size
        out["ik"] = positions(rig)
    return out


def source_asset(variant):
    """an asset that carries its own bones, cut from a recipe build -> (source armature, contract)"""
    rig, rep = made(variant)
    collection = rig.data.collections_all[rep["part_collection"]]
    c = contract.guess_from_armature(rig, name=variant.capitalize())
    heads = {"arm": ("fk_upper_arm.L", "fk_forearm.L", "fk_hand.L"),
             "leg": ("fk_thigh.L", "fk_shin.L", "fk_foot.L")}[variant]
    joints = [dict(id=j, label=j, bone=b, end="head") for j, b in zip(JOINTS[variant], heads)]
    joints.append(dict(id=JOINTS[variant][3], label=JOINTS[variant][3], bone=heads[2], end="tail"))
    c["variants"][0]["joints"] = joints
    c["sides"] = dict(mode="LR", author="L", mirror=True)
    c["builder"].setdefault("payload", {})["description"] = refit.describe_source(rig)
    assert collection is not None
    return rig, c


def from_armature(variant, size, rot, side="L", keep=False):
    """the armature builder: the asset's own bones, fitted to the joints -> (rig, report)"""
    empty_scene()
    src, c = source_asset(variant)
    lm = placed(variant, size, rot)
    rep = refit.build_armature_part(c, c["variants"][0]["id"], src, lm, side=side, seed=2, name="Fitted")
    bpy.context.view_layer.update()
    rig = bpy.data.objects[rep["armature"]]
    if not keep:
        bpy.data.objects.remove(src)
    return rig, rep


def cases():
    return [(v, s, r) for v in LANDMARKS for s in SIZES for r in range(len(ROTATIONS))]


def collect():
    """all the values the expected file holds, from the builders as they are now"""
    out = dict(structure={}, rest={}, poles={}, poses={}, fitted={})
    for v, s, r in cases():
        key = "%s %g %d" % (v, s, r)
        empty_scene()
        rig, _rep = made(v, s, r)
        out["structure"].setdefault(v, structure(rig))
        out["rest"][key] = rest(rig)
        out["poles"][key] = poles(rig)
    for v in LANDMARKS:
        for s, r in POSE_CASES:
            out["poses"]["%s %g %d" % (v, s, r)] = poses(v, s, r)
    for v in JOINTS:
        for s, r in ((1.0, 0), (1.7, 2)):
            for side in ("L", "R"):
                rig, _rep = from_armature(v, s, r, side)
                out["fitted"]["%s %g %d %s" % (v, s, r, side)] = dict(structure=structure(rig), rest=rest(rig),
                                                                      poles=poles(rig))
    return out


def write_expected():
    data = collect()
    lines = []
    for section, entries in data.items():
        inner = ",\n".join('%s:%s' % (json.dumps(k), json.dumps(v, separators=(",", ":"), sort_keys=True))
                           for k, v in entries.items())
        lines.append('%s:{\n%s}' % (json.dumps(section), inner))
    with open(EXPECTED, "w", encoding="utf-8", newline="\n") as f:
        f.write("{\n%s}\n" % ",\n".join(lines))


def expected():
    with open(EXPECTED, encoding="utf-8") as f:
        return json.load(f)


def worst(got, want):
    """the largest difference between two {name: numbers}; infinite when the names differ"""
    if sorted(got) != sorted(want):
        return float("inf")
    flat = [abs(a - b) for k in got for a, b in zip(*[x if isinstance(x, list) else [x] for x in (got[k], want[k])])]
    return max(flat, default=0.0)


def first_difference(got, want, path=""):
    if isinstance(got, dict) and isinstance(want, dict):
        for k in sorted(set(got) | set(want)):
            if got.get(k) != want.get(k):
                return first_difference(got.get(k), want.get(k), "%s/%s" % (path, k))
    return "%s: got %.200r, want %.200r" % (path, got, want)


def check_same(name, got, want):
    got = json.loads(json.dumps(got))
    T.check(name, got == want, first="" if got == want else first_difference(got, want))


def check_close(name, got, want, tol=TOL):
    d = worst(got, want)
    T.check(name, d <= tol, worst=d)


@T.section
def recipes():
    want = expected()
    for v, s, r in cases():
        key = "%s %g %d" % (v, s, r)
        empty_scene()
        rig, rep = made(v, s, r)
        check_same("%s structure" % key, structure(rig), want["structure"][v])
        check_close("%s rest" % key, rest(rig), want["rest"][key])
        check_close("%s pole angle" % key, poles(rig), want["poles"][key], TOL_POLE)
        T.check("%s pole fit" % key, all(f["rest_error_mm"] < 0.1 for f in rep["fits"]), fits=rep["fits"])


def without_notes(recipe):
    """a recipe without its two notes for readers; the "doc" of a slider stays, it is the slider's tooltip"""
    out = {k: v for k, v in recipe.items() if k != "doc"}
    if isinstance(out.get("description"), dict):
        out["description"] = {k: v for k, v in out["description"].items() if k != "doc"}
    return out


@T.section
def recipes_in_the_assets():
    """the shipped assets carry their own copy of the recipes: it must not drift from the files"""
    empty_scene()
    with bpy.data.libraries.load(os.path.join(os.path.dirname(build.__file__), "parts.blend")) as (src, dst):
        dst.objects = src.objects
    held = {}
    for ob in dst.objects:
        held.update(contract.read(ob)["builder"]["payload"]["recipes"])
    T.check("the assets hold every recipe", sorted(held) == sorted(LANDMARKS), held=sorted(held))
    for v in held:
        T.check("%s: the asset's recipe is the file's" % v,
                without_notes(held[v]) == without_notes(build.load_recipe(v)))


@T.section
def joints_on_landmarks():
    """independent of the expected file: the named bones start and end on the joints they were given"""
    on = dict(arm=[("fk_upper_arm.L", "shoulder", "elbow"), ("ik_forearm.L", "elbow", "wrist"),
                   ("DEF-hand.L", "wrist", "hand_tip")],
              leg=[("fk_thigh.L", "hip", "knee"), ("ik_shin.L", "knee", "ankle"), ("fk_toe.L", None, "toe_tip")],
              spine=[("spine_hips", "pelvis", "spine_1"), ("spine_chest", "chest", "neck_base")],
              chain2=[("seg2.L", "e1", "e2"), ("hand.L", "wrist", "hand_tip")],
              chain3=[("seg3.L", "e2", "e3"), ("hand.L", "wrist", "hand_tip")])
    for v, rows in on.items():
        empty_scene()
        rig, _rep = made(v, 1.7, 2)
        lm = placed(v, 1.7, 2)
        for name, a, b in rows:
            bone = rig.data.bones[name]
            d = max((bone.tail_local - lm[b]).length, (bone.head_local - lm[a]).length if a else 0.0)
            T.check("%s %s on its joints" % (v, name), d < TOL, distance=d)


@T.section
def posing():
    want = expected()["poses"]
    for v in LANDMARKS:
        for s, r in POSE_CASES:
            key = "%s %g %d" % (v, s, r)
            got = poses(v, s, r)
            T.check("%s poses" % key, sorted(got) == sorted(want[key]), got=sorted(got))
            for name in got:
                check_close("%s %s pose" % (key, name), got[name], want[key][name])
            empty_scene()
            rig, _rep = made(v, s, r)
            still = positions(rig)
            for name in got:
                T.check("%s %s pose moves bones" % (key, name), worst(got[name], still) > 0.02 * s)


@T.section
def in_place():
    """rebuild_part moves a built asset to other joints and ends where a new build would be"""
    want = expected()
    for v in LANDMARKS:
        empty_scene()
        rig, rep = made(v, 1.0, 0)
        names = sorted(b.name for b in rig.data.bones)
        report = build.rebuild_part(rig, rig.data.collections_all[rep["part_collection"]], placed(v, 1.7, 2))
        key = "%s 1.7 2" % v
        got, ref = rest(rig), dict(want["rest"][key])
        got.pop("root"), ref.pop("root")          # the shared root bone is not the asset's: it stays where it was
        T.check("%s rebuild keeps the bones" % v, sorted(b.name for b in rig.data.bones) == names)
        T.check("%s rebuild moves the bones" % v, len(report["really_moved"]) == len(report["moved"]) > 0)
        check_close("%s rebuild rest" % v, got, ref)
        check_close("%s rebuild pole angle" % v, poles(rig), want["poles"][key], TOL_POLE)


@T.section
def armature_builder():
    want = expected()["fitted"]
    for v in JOINTS:
        for s, r in ((1.0, 0), (1.7, 2)):
            for side in ("L", "R"):
                key = "%s %g %d %s" % (v, s, r, side)
                rig, rep = from_armature(v, s, r, side)
                check_same("%s fitted structure" % key, structure(rig), want[key]["structure"])
                check_close("%s fitted rest" % key, rest(rig), want[key]["rest"])
                check_close("%s fitted pole angle" % key, poles(rig), want[key]["poles"], TOL_POLE)
                T.check("%s fitted drivers copied" % key, rep["stats"]["drivers"] >= 3, stats=rep["stats"])
        rig, rep = from_armature(v, 1.0, 0)
        before = rest(rig)
        refit.rebuild(rig, rig.data.collections_all[rep["part_collection"]], placed(v, 1.7, 2))
        fresh, _rep = from_armature(v, 1.7, 2)
        after_fresh = rest(fresh)
        rig, rep = from_armature(v, 1.0, 0)
        build.rebuild_part(rig, rig.data.collections_all[rep["part_collection"]], placed(v, 1.7, 2))
        T.check("%s fitted rebuild moves" % v, worst(rest(rig), before) > 0.05)
        check_close("%s fitted rebuild rest" % v, rest(rig), after_fresh)


@T.section
def an_asset_with_its_own_bones_binds():
    """the armature builder binds the mesh as the recipe builder does, directly and through a proxy"""
    for how in ("auto", "proxy"):
        empty_scene()
        src, c = source_asset("arm")
        lm = placed("arm", 1.0, 0)
        a, b = lm[JOINTS["arm"][0]], lm[JOINTS["arm"][3]]
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=48, location=(a + b) / 2)
        body = bpy.context.object
        body.rotation_euler = (b - a).to_track_quat('Z', 'Y').to_euler()
        body.scale = (0.08, 0.08, 0.6 * (b - a).length)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        px = None
        if how == "proxy":
            px = proxy.build(bpy.context.evaluated_depsgraph_get(), body)
            tree = KDTree(len(px["co"]))
            for i, co in enumerate(px["co"]):
                tree.insert(co, i)
            tree.balance()
            px["nn"] = np.array([tree.find(v.co)[1] for v in body.data.vertices])
        rep = refit.build_armature_part(c, c["variants"][0]["id"], src, lm, side="L", seed=2, name="Fitted", mesh=body,
                                        bind_mode=how, proxy=px, mask_radius=0.15)
        rig = bpy.data.objects[rep["armature"]]
        own = {g.index for g in body.vertex_groups if g.name in rig.data.bones}
        sums = [sum(g.weight for g in v.groups if g.group in own) for v in body.data.vertices]
        T.check("own bones, %s: the mesh is bound, the weights sum to one" % how,
                [m.object for m in body.modifiers if m.type == 'ARMATURE'] == [rig]
                and 0.98 < min(sums) and max(sums) < 1.02 and ("proxy" in rep["bind"]["mode"]) == (how == "proxy"),
                sums=(min(sums), max(sums)), bind=rep.get("bind"))


@T.section
def sockets_and_names():
    empty_scene()
    rig, _rep = made("arm")
    lm = placed("leg", 1.0, 0)
    build.build_part(variant="leg", landmarks=lm, armature=rig, seed=3)
    spine = build.build_part(variant="spine", landmarks=placed("spine", 1.0, 0), armature=rig, side="C", seed=4)
    bones = rig.data.bones
    T.check("a spine takes the arm over", bones["fk_upper_arm.L"].parent.name == "SOCK-shoulder.L")
    T.check("a spine takes the leg over", bones["fk_thigh.L"].parent.name == "SOCK-hip.L")
    T.check("the takeover is reported", len(spine["reparented"]) > 0)
    build.build_part(variant="arm", landmarks=placed("arm", 1.0, 0), armature=rig, socket_bone="SOCK-neck", seed=5)
    T.check("a second arm gets its own names", "fk_upper_arm.L.001" in bones)
    T.check("an asset built on a socket hangs from it",
            bones["fk_upper_arm.L.001"].parent.name == "SOCK-neck")
    rep = build.build_part(variant="chain2", landmarks=placed("chain2", 1.0, 0), armature=rig, side="R",
                           avoid_names={"seg1.R"}, seed=6)
    T.check("a taken vertex group name is avoided", rep["suffix"] == ".R.001", suffix=rep["suffix"])

    empty_scene()
    mesh = bpy.data.meshes.new("body")
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [], [(0, 1, 2)])
    body = bpy.data.objects.new("body", mesh)
    body.location = (0.5, 0.0, 0.0)
    bpy.context.scene.collection.objects.link(body)
    bpy.context.view_layer.update()
    rig, rep = made("arm", mesh=body)
    T.check("a mesh gives the new armature its frame",
            (rig.matrix_world.translation - Vector((0.5, 0, 0))).length < TOL)
    d = ((rig.matrix_world @ rig.data.bones["fk_upper_arm.L"].head_local) - placed("arm", 1.0, 0)["shoulder"]).length
    T.check("and the joints stay where they were given", d < TOL, distance=d)
    modifiers = [m for m in body.modifiers if m.type == 'ARMATURE']
    T.check("the mesh is bound", len(modifiers) == 1 and modifiers[0].object == rig and body.parent == rig)
    T.check("the bind is in the report", "bind" in rep and abs(rep["weights"]["sum_min"] - 1.0) < 1e-3, report=rep)

    body.vertex_groups.clear()
    hold = build.ensure_hold(rig)
    build._write_group(body, "DEF-hand.L", [0, 1], [0.5, 0.0])
    build._write_group(body, hold, list(range(3)) * 7000, [1.0] * 21000)          # the path for many vertices
    T.check("the hold bone is made once", build.ensure_hold(rig) == "DEF-hold" and hold == "DEF-hold")
    T.check("weights are written", [g.weight for g in body.data.vertices[0].groups] == [0.5, 1.0]
            and len(body.data.vertices[1].groups) == 1)

    empty_scene()
    rig, rep = made("leg")
    arm = rig.data
    held = [c.name for c in arm.collections_all]
    bpy.ops.object.mode_set(mode='EDIT')
    for name in rep["bones"]:
        if name != "root":
            arm.edit_bones.remove(arm.edit_bones[name])
    bpy.ops.object.mode_set(mode='OBJECT')
    build.remove_part_collection(arm, arm.collections_all[rep["part_collection"]])
    build.remove_emptied(arm, held)
    left = sorted(c.name for c in arm.collections_all)
    T.check("removing an asset's collections leaves only the root's", left == ["Controls"], left=left)
    paths = [d[0] for d in drivers_of(arm)]
    T.check("their visibility drivers go too", not paths, paths=paths)


def ik_solver_works():
    """an IK constraint on a two bone chain pulls its tip to a target"""
    empty_scene()
    arm = bpy.data.armatures.new("ik")
    rig = bpy.data.objects.new("ik", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    a = arm.edit_bones.new("a")
    a.head, a.tail = (0, 0, 0), (1, 0.1, 0)
    b = arm.edit_bones.new("b")
    b.head, b.tail, b.parent = a.tail, (2, 0, 0), a
    t = arm.edit_bones.new("t")
    t.head, t.tail = (1, 1, 0), (1, 1.2, 0)
    bpy.ops.object.mode_set(mode='OBJECT')
    con = rig.pose.bones["b"].constraints.new('IK')
    con.target, con.subtarget, con.chain_count = rig, "t", 2
    bpy.context.view_layer.update()
    return (rig.pose.bones["b"].tail - Vector((1, 1, 0))).length < 0.05


if __name__ == "__main__":
    if not ik_solver_works():
        print("test_build: FAILED, this build has no IK solver (an IK constraint moves nothing). "
              "Build with WITH_IK_SOLVER and WITH_IK_ITASC on.", flush=True)
        sys.exit(1)
    if RECORD:
        write_expected()
    T.main("test_build")
