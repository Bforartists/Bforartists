# SPDX-License-Identifier: GPL-2.0-or-later
"""Spike #7325, bridge: a part whose recipe says  "builder": {"kind": "graph", ...}  is built by executing a Mantis graph
instead of by the recipe's own bone list.

What the kit sends to the graph: the landmarks the artist placed (shoulder, elbow, wrist, hand tip, in the rig's own space), the
side suffix, the name and the world matrix of the new armature. What it takes back: the armature Mantis made. After that the kit does
what it does for every part: writes the rig description (bfa_rig_*) and the adjust data (bfa_rigging_*), and skins the mesh with its own
weights code. Mantis cannot write those tags itself (see AUDIT.md): its custom properties go to pose bones and the armature object,
the kit reads bones, the armature data and bone collections.

Why this module is separate: build.py only gets a three-line hook (build_part and rebuild_part call in here), so the weekly merge
of upstream code does not collide with the bridge.
Measured limits that shape the code:
  * Mantis executes a whole armature: it removes every bone, constraint, driver and bone collection of the armature named by the graph's
    Armature node and makes them again. A part cannot be added to a character armature that already holds other parts. So a graph part
    makes its own armature (the same as a drop with nothing under it); a rebuild restores what the kit stored (ids, tags) by bone name.
  * It needs the add-on loaded; the check is mantis_ready().
"""
import json
import os
import random
import time

import bpy
from mathutils import Vector, Matrix

_HERE = os.path.dirname(os.path.abspath(__file__))
DESCRIPTION_KEYS = ("bfa_rig_", "bfa_rigging_")


def mantis_ready():
    return bpy.types.NodeTree.bl_rna_get_subclass_py("MantisTree") is not None


def graph_recipe_for(rec):
    """the graph version of a recipe: same part, same finder limits, bones left to the graph"""
    with open(os.path.join(_HERE, "recipes", rec["part"] + "_graph.json")) as fh:
        return json.load(fh)


def _tree(builder):
    name = builder["tree"]
    tree = bpy.data.node_groups.get(name)
    if tree is None:
        from . import graph_arm
        tree, _g, _b = graph_arm.build_arm_tree(name=name)
    return tree


def _execute(tree):
    """parse + execute without a node editor (update_tree(None): display_update needs an editor space). Live updates are switched off
    for the call so the editor's depsgraph handler cannot run the graph a second time."""
    live = tree.do_live_update
    tree.do_live_update = False
    t0 = time.perf_counter()
    try:
        tree.update_tree(None, force=True)
        tree.execute_tree(bpy.context)
    finally:
        tree.do_live_update = live
    return time.perf_counter() - t0


def _run(rec, lm_local, suffix, matrix_world, armature_name):
    """feeds the graph's input nodes and executes it. lm_local: {landmark: Vector in the armature's space}"""
    if not mantis_ready():
        raise RuntimeError("the part is built by a Mantis graph but the Mantis add-on is not loaded")
    b = rec["builder"]
    tree = _tree(b)
    for node_name, lm in b["inputs"].items():
        tree.nodes[node_name].outputs[0].default_value = tuple(lm_local[lm])
    tree.nodes[b["side_node"]].outputs[0].default_value = suffix
    an = tree.nodes[b["armature_node"]]
    an.inputs["Name"].default_value = armature_name
    an.inputs["Matrix"].default_value = [matrix_world[r][c] for r in range(4) for c in range(4)]
    return _execute(tree)


def _new_id(used, rng):
    while True:
        i = rng.randint(1, 2147483647)
        if i not in used:
            used.add(i)
            return i


def write_description(rec, rig, s, S, seed, made, existing=None):
    """the rig description of anim-rig-08 (version 1) for the bones the graph made: the same fields the recipe path writes (build.py), from the
    recipe's description block. existing = {bone name: id, collection name: id} to keep ids stable on a rebuild."""
    arm = rig.data
    existing = existing or {}
    rng = random.Random(seed if seed is not None else int(time.time() * 1000) % 2147483647)
    used = set(existing.values())
    ID_OF = {}

    def bone_id(n):
        if n not in ID_OF:
            ID_OF[n] = existing.get(n) or _new_id(used, rng)
            arm.bones[n]["bfa_rig_id"] = ID_OF[n]
            arm.bones[n]["bfa_rig_id_name"] = n
        return ID_OF[n]

    def sub(x):
        return x.replace("{s}", s).replace("{S}", S) if isinstance(x, str) else x

    if "bfa_rig_version" not in arm:
        arm["bfa_rig_version"], arm["bfa_rig_prov"], arm["bfa_rig_source"] = 1, "kit", "kit"
    D = rec["description"]
    cname = sub(D["collection"])
    pc = arm.collections.new(cname)
    pid = existing.get(cname) or _new_id(used, rng)
    pc["bfa_rig_id"], pc["bfa_rig_id_name"] = pid, cname
    pc["bfa_rig_kind"], pc["bfa_rig_prov"] = D["kind"], "kit"
    pc["bfa_rig_side"] = sub(D.get("side", "C"))
    if D.get("plug"):
        pc["bfa_rig_plug"] = D["plug"]
    if D.get("pin"):
        pc["bfa_rig_pin"] = bone_id(sub(D["pin"]))
    sw = D.get("switch")
    if sw:
        pc["bfa_rig_switch_bone"] = bone_id(sub(sw["bone"]))
        pc["bfa_rig_switch_path"], pc["bfa_rig_switch_fk"], pc["bfa_rig_switch_reset"] = sw["path"], sw["fk"], sw["reset"]
    for c_ in D["controls"]:
        b = arm.bones[sub(c_["bone"])]
        bone_id(b.name)
        pc.assign(b)
        b["bfa_rig_part"], b["bfa_rig_joint"], b["bfa_rig_deform"] = pid, c_["joint"], bone_id(sub(c_["deform"]))
        b["bfa_rig_index"], b["bfa_rig_takes"], b["bfa_rig_prov"] = c_["index"], c_["takes"], "kit"
        if c_.get("mode"):
            b["bfa_rig_mode"] = c_["mode"]
        if c_.get("role"):
            b["bfa_rig_role"] = c_["role"]
    return pc


def build_graph_part(rec, landmarks, *, armature=None, socket_bone=None, side="L", mesh=None, variant="arm", seed=None, mask_radius=None, name=None,
                     region=None, bind_mode="auto", proxy=None, frame=None, meta=None, avoid_names=()):
    """-> the same report dict build_part returns. Only a NEW armature (armature=None): see the module note."""
    from . import build as B
    t_start = time.perf_counter()
    if armature is not None:
        raise RuntimeError("graph builder: Mantis rebuilds a whole armature, so a graph part cannot be added to an existing kit rig (spike limit)")
    ctx = bpy.context
    s0, S0 = {"L": (".L", "L"), "R": (".R", "R"), "C": ("", "C")}.get(side, (".L", "L"))
    names = [n for n in ("DEF-upper_arm", "DEF-forearm", "DEF-hand")]
    s, S = (s0, S0)
    k = 0
    while any((n + s) in avoid_names for n in names):
        k += 1
        s, S = s0 + ".%03d" % k, S0 + ".%03d" % k
    frame_m = (mesh.matrix_world.copy() if mesh is not None else (Matrix(frame) if frame is not None else Matrix.Identity(4)))
    W2L = frame_m.inverted()
    lm = {kk: W2L @ Vector(v) for kk, v in landmarks.items()}
    rec_raw = json.loads(json.dumps(rec))
    arm_name = name or "Rig"
    # review patch (#7325): Mantis executes INTO any object that already has the Armature node's name, removing all its bones. The recipe path
    # gets a fresh ".001" name from Blender; a kit rig built bones-only does not deform the mesh, so the drop does not see it and asks for the
    # same "<mesh> Rig" name (measured: a spine stand-in of that name lost all its bones). A new graph part therefore takes a free name.
    base, k = arm_name, 0
    while arm_name in bpy.data.objects:
        k += 1
        arm_name = "%s.%03d" % (base, k)
    t_graph = _run(rec, lm, s, frame_m, arm_name)
    rig = bpy.data.objects[arm_name]
    # Mantis links the armature into the active collection; the kit puts the rig where the mesh is
    if mesh is not None and mesh.users_collection:
        for c in list(rig.users_collection):
            c.objects.unlink(rig)
        mesh.users_collection[0].objects.link(rig)
    arm = rig.data
    for o in ctx.view_layer.objects:
        o.select_set(False)
    ctx.view_layer.objects.active = rig
    rig.select_set(True)
    made = [b.name for b in arm.bones]
    pc = write_description(rec, rig, s, S, seed, made)
    pc["bfa_rigging_recipe"] = json.dumps(rec_raw)
    pc["bfa_rigging_suffix"], pc["bfa_rigging_suffix_cap"] = s, S
    pc["bfa_rigging_variant"] = variant
    pc["bfa_rigging_bones"] = json.dumps(made)
    meta = dict(meta or {})
    aw = meta.pop("anchors_world", None)
    if aw is not None:
        meta["anchors"] = {k_: list(W2L @ Vector(v_)) for k_, v_ in aw.items()}
    for k_, v_ in meta.items():
        pc["bfa_rigging_" + k_] = v_ if isinstance(v_, (int, float, str)) else json.dumps(v_)
    arm["bfa_rigging_kit"] = 1
    ctx.view_layer.update()
    report = {"part": rec["part"], "variant": variant, "suffix": s, "suffix_cap": S, "new_armature": True, "fits": [], "builder": "graph",
              "graph_s": round(t_graph, 4), "bones": made, "deform_bones": [n for n in made if arm.bones[n].use_deform], "sockets_out": [],
              "part_collection": pc.name}
    deform_new = report["deform_bones"]
    if mesh is not None and deform_new:
        if bind_mode == "proxy" and proxy is not None:
            report["bind"] = B.bind_via_proxy(mesh, rig, deform_new, True, mask_radius if mask_radius else 0.05, region, proxy)
        else:
            report["bind"] = B.bind_mesh(mesh, rig, deform_new, True, mask_radius if mask_radius else 0.05, region)
        report["weights"] = B.finalize_weights(mesh, rig, deform_new, True, False, (report["bind"] or {}).pop("dense", None),
                                               reach=1.6 * (mask_radius if mask_radius else 0.05))
    report["ms"] = (time.perf_counter() - t_start) * 1000.0
    report["armature"] = rig.name
    return report


def rebuild_graph_part(rig, collection, landmarks):
    """Adjust > Apply for a graph part: move the joints = run the graph again. Mantis removes and makes every bone and bone collection of the
    armature; the kit tags are therefore saved by name first and written back (same ids), so the part is the same part afterwards.
    Keyed actions resolve because the bone names are the same (measured, AUDIT.md). -> the same report shape as rebuild_part."""
    arm = rig.data
    rec = json.loads(collection["bfa_rigging_recipe"])
    s, S = collection["bfa_rigging_suffix"], collection["bfa_rigging_suffix_cap"]
    # review patch (#7325): the graph run removes EVERY bone of the armature. Bones the part does not own (another part built by a recipe into
    # this armature: measured, a right arm of 13 bones vanished with its keys and left 5 vertex groups without bones) would be lost without a word.
    # Refuse before anything is touched. The kit's hold bone is put back below, so it does not count.
    own_list = json.loads(collection["bfa_rigging_bones"])
    foreign = sorted(b.name for b in arm.bones if b.name not in own_list and b.name != "DEF-hold")
    if foreign:
        raise RuntimeError("graph part %s: the armature also holds %d bones of other parts (%s...); running its graph would remove them"
                           % (collection.name, len(foreign), ", ".join(foreign[:3])))
    saved_bones = {b.name: {k: (v.to_dict() if hasattr(v, "to_dict") else (v.to_list() if hasattr(v, "to_list") else v)) for k, v in b.items()} for b in arm.bones}
    saved_arm = {k: v for k, v in arm.items()}
    saved_colls = {c.name: ({k: (v.to_dict() if hasattr(v, "to_dict") else (v.to_list() if hasattr(v, "to_list") else v)) for k, v in c.items()}, [b.name for b in c.bones])
                   for c in arm.collections_all if "bfa_rig_id" in c}
    before = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in arm.bones}
    mode0 = rig.mode
    if mode0 != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    W2L = rig.matrix_world.inverted()
    lm = {k: W2L @ Vector(v) for k, v in landmarks.items()}
    t = _run(rec, lm, s, rig.matrix_world.copy(), rig.name)
    arm = bpy.data.objects[rig.name].data
    for k, v in saved_arm.items():
        arm[k] = v
    for bn, props in saved_bones.items():
        if bn in arm.bones:
            for k, v in props.items():
                arm.bones[bn][k] = v
    for cn, (props, members) in saved_colls.items():
        c = arm.collections_all.get(cn) or arm.collections.new(cn)
        for k, v in props.items():
            c[k] = v
        for bn in members:
            if bn in arm.bones:
                c.assign(arm.bones[bn])
    if "DEF-hold" in saved_bones:
        # the kit's hold bone is not in the graph, so Mantis removed it with everything else; the mesh's DEF-hold group needs it
        from . import build as B
        B.ensure_hold(bpy.data.objects[rig.name])
        for k, v in saved_bones["DEF-hold"].items():
            arm.bones["DEF-hold"][k] = v
    bpy.context.view_layer.update()
    moved = [b.name for b in arm.bones]
    really = [b.name for b in arm.bones if b.name in before and ((b.head_local - before[b.name][0]).length > 1e-6 or (b.tail_local - before[b.name][1]).length > 1e-6)]
    # review patch (#7325): only the part's own deform bones, as rebuild_part returns them. The list of every deform bone included DEF-hold; Adjust >
    # Apply with "Skin the mesh" on (the default for a skinned part) then re-skinned the hold bone as part of the arm, which put 7-11 % arm weight on
    # 64 vertices of the feet (measured live: 73 far vertices moved up to 41 mm under the IK probe, 66 up to 87.5 mm under the FK probe).
    return dict(moved=moved, really_moved=really, fits=[], graph_s=round(t, 4),
                deform_bones=[n for n in own_list if n in arm.bones and arm.bones[n].use_deform])
