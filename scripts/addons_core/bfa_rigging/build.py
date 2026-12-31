# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Builds one armature asset from a recipe (the JSON files in recipes/, or a dict of the same shape).

build_part() adds the bones of the recipe to an existing armature, or to a new one, and writes the pose settings,
constraints, custom properties, drivers, the rig description and the asset's own sockets. It holds no limb-specific
logic: names, parents, roles and sockets all come from the recipe. rebuild_part() moves the bones of a built asset to
new landmarks, in place. refit.py, which copies an asset's own armature, writes the same data through this module.
With a `mesh` the new deform bones are bound to it: bone heat weights (on a voxel proxy for a dense mesh), limited to
the neighbourhood of the asset, then made to sum to one. Vertex groups that are not named after a bone of the armature,
and groups the artist locked, are never written.
"""
import ast
import copy
import json
import math
import operator
import os
import random
import re
import time

import bpy
import numpy as np
from bpy.app.translations import pgettext_rpt as rpt_
from mathutils import Vector, Matrix

from . import limb

HERE = os.path.dirname(os.path.abspath(__file__))
RECIPES = os.path.join(HERE, "recipes")

HELP = {
    "V": lambda x, y, z: Vector((x, y, z)),
    "mid": lambda a, b: (Vector(a) + Vector(b)) / 2,
    "lerp": lambda a, b, t: Vector(a).lerp(Vector(b), t),
    "ground": lambda p: Vector((p[0], p[1], 0.0)),
    "norm": lambda v: Vector(v).normalized(),
    "dot": lambda a, b: Vector(a).dot(Vector(b)),
    "cross": lambda a, b: Vector(a).cross(Vector(b)),
    "length": lambda a: Vector(a).length,
}


def _sub(obj, rep):
    if isinstance(obj, str):
        for k, v in rep.items():
            obj = obj.replace("{%s}" % k, v)
        return obj
    if isinstance(obj, list):
        return [_sub(o, rep) for o in obj]
    if isinstance(obj, dict):
        return {_sub(k, rep): _sub(v, rep) for k, v in obj.items()}
    return obj


def _conv(v):
    return math.radians(v["deg"]) if isinstance(v, dict) and "deg" in v else v


_BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _ev(expr, env):
    """Recipe expressions come from an asset's custom properties, i.e. from a file that may not be ours. They are parsed
    with the ast module and only numbers, names from `env`, + - * /, unary minus and calls of names in `env` (the vector
    helpers) are evaluated; anything else raises. (An empty __builtins__ eval is not a sandbox.)"""
    def run(n):
        if isinstance(n, ast.Expression):
            return run(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.Name) and n.id in env:
            return env[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in _BINOPS:
            return _BINOPS[type(n.op)](run(n.left), run(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = run(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in env and callable(env[n.func.id])
                and not n.keywords):
            return env[n.func.id](*[run(a) for a in n.args])
        raise ValueError(rpt_("recipe expression not allowed: %s") % ast.dump(n)[:80])
    return run(ast.parse(expr.strip(), mode="eval"))


def load_recipe(variant):
    with open(os.path.join(RECIPES, variant + ".json")) as fh:
        return json.load(fh)


def _unique_suffix(arm, rec, s, S, avoid=()):
    """A second arm on the first arm's wrist, or two arms on one side, must not collide with existing bone names, nor
    with `avoid` (the vertex group names of the mesh the asset is skinned to: a group of another rig named
    DEF-forearm.L would be taken over by the new bone)"""
    names = [b["name"] for b in rec["bones"] if not b.get("shared")]
    k = 0
    while True:
        s2, S2 = (s, S) if k == 0 else (s + ".%03d" % k, S + ".%03d" % k)
        if not any(n.replace("{s}", s2) in arm.bones or n.replace("{s}", s2) in avoid for n in names):
            return s2, S2
        k += 1


def _used_ids(arm):
    used = set()
    for b in arm.bones:
        if "bfa_rig_id" in b:
            used.add(int(b["bfa_rig_id"]))
    for c in arm.collections_all:
        if "bfa_rig_id" in c:
            used.add(int(c["bfa_rig_id"]))
    return used


def build_part(recipe=None, landmarks=None, *, armature=None, socket_bone=None, side="L", mesh=None, variant="arm",
               seed=None, switch="driver", mask_radius=None, name=None, region=None, bind_mode="auto", proxy=None,
               frame=None, meta=None, avoid_names=(), fresh_skin=False):
    """
    -> report dict. landmarks: {name: world position} for the landmarks the recipe names.
    armature: an existing armature object to add to (Edit Mode on it); None = a new armature at the mesh's frame.
    socket_bone: name of the bone the root bones are parented to (the socket); None = the recipe's shared root bone.
    mesh: the target object; a new armature stands in its frame and goes into its collection. region, bind_mode,
    proxy, mask_radius (metres) and fresh_skin are for binding the mesh (bind_mesh, bind_via_proxy). frame = the world
    matrix of a NEW armature when there is no mesh to bind (bones only: the rig then stands in the frame of the single
    target object, or at the origin); meta = dict stored on the asset's collection as bfa_rigging_* (anchors, options,
    guess), so the asset can be adjusted again.
"""
    t_start = time.perf_counter()
    rec = copy.deepcopy(recipe) if isinstance(recipe, dict) else load_recipe(recipe or variant)
    ctx = bpy.context
    new_armature = armature is None
    if new_armature:
        arm = bpy.data.armatures.new(name or "Rig")
        rig = bpy.data.objects.new(name or "Rig", arm)
        coll = (mesh.users_collection[0] if mesh is not None and mesh.users_collection else ctx.scene.collection)
        coll.objects.link(rig)
        if mesh is not None:
            # the rig stands in the mesh's frame: the mesh's local space is the rig's
            rig.matrix_world = mesh.matrix_world.copy()
        elif frame is not None:
            # bones only, no mesh to bind: the frame of the single target (else the origin)
            rig.matrix_world = Matrix(frame)
    else:
        rig = armature
        arm = rig.data
    for o in ctx.view_layer.objects:
        o.select_set(False)
    ctx.view_layer.objects.active = rig
    rig.select_set(True)
    W2L = rig.matrix_world.inverted()
    s0, S0 = {"L": (".L", "L"), "R": (".R", "R"), "C": ("", "C")}.get(side, (".L", "L"))
    # the legs of a body on all fours: Leg.Front.L, thigh.Hind.R (the .L / .R stays last, so mirroring knows them)
    if side.startswith(("Front.", "Hind.")):
        s0, S0 = "." + side, side
    s, S = _unique_suffix(arm, rec, s0, S0, avoid_names)
    # kept on the asset so it can be rebuilt in place (the substitution below is not reversible)
    rec_raw = copy.deepcopy(rec)
    rec = _sub(rec, {"s": s, "S": S})
    lm = {k: W2L @ Vector(v) for k, v in landmarks.items()}
    env = dict(HELP)
    env.update(lm)
    for k, expr in rec["derive"].items():
        env[k] = _ev(expr, env)
    for need in rec["landmarks"]:
        assert need in lm, rpt_("missing landmark %s for asset %s") % (need, rec["part"])

    # --- bones ---
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    coll_of, roll_from, deferred, made = {}, [], [], []
    for b in rec["bones"]:
        if b.get("only") and b["only"] != switch:
            continue
        if b["name"] in eb:
            if b.get("shared"):
                continue
            raise RuntimeError(rpt_("duplicate bone %s") % b["name"])
        e = eb.new(b["name"])
        e.head, e.tail = _ev(b["head"], env), _ev(b["tail"], env)
        y = (e.tail - e.head).normalized()
        x = env[b.get("x", "hinge")] if b.get("x", "hinge") in env else Vector((1, 0, 0))
        z = x.cross(y)
        if z.length > 1e-6:
            e.align_roll(z.normalized())
        e.use_deform = bool(b.get("deform"))
        for k, v in b.get("set", {}).items():
            if isinstance(v, str) and v.startswith("bone:"):
                deferred.append((b["name"], k, v[5:]))
            else:
                setattr(e, k, _conv(v))
        coll_of[b["name"]] = b.get("coll", "Controls")
        made.append(b["name"])
        if b.get("roll_from"):
            roll_from.append((b["name"], b["roll_from"]))
    # the recipe's "@socket" parents go to the socket bone the asset was dropped on (else to the shared root bone)
    for b in rec["bones"]:
        if b["name"] not in made:
            continue
        par = b.get("parent")
        if par and par.startswith("@"):
            par = socket_bone if socket_bone else "root"
        if par and par in eb:
            eb[b["name"]].parent = eb[par]
            eb[b["name"]].use_connect = bool(b.get("connect"))
    for n, src in roll_from:
        eb[n].roll = eb[src].roll
    for n, k, ref in deferred:
        setattr(eb[n], k, eb[ref])
    bpy.ops.object.mode_set(mode='OBJECT')
    # remember which bones hang from the asset's socket (or from the root bone when there is none) so a spine built
    # later can take them over
    for b in rec["bones"]:
        if b["name"] in made and (b.get("parent") or "").startswith("@") and b["name"] in arm.bones:
            arm.bones[b["name"]]["bfa_rig_attach"] = (rec.get("description") or {}).get("plug", "")
            arm.bones[b["name"]]["bfa_rig_attach_side"] = S
    cols = {c.name: c for c in arm.collections_all}
    for n, cname in coll_of.items():
        if cname not in cols:
            cols[cname] = arm.collections.new(cname)
            cols[cname][MADE] = 1
            # the spine's socket bones are not controls: hidden like Deform and Mechanism
            if cname in ("Deform", "Mechanism", "Sockets"):
                cols[cname].is_visible = False
        cols[cname].assign(arm.bones[n])
    pb = rig.pose.bones
    for n in made:
        pb[n].rotation_mode = 'XYZ'

    # --- pose settings, props, constraints, drivers ---
    for bn, attrs in rec.get("pose", {}).items():
        if bn in pb:
            for k, v in attrs.items():
                setattr(pb[bn], k, _conv(v))
    for pr in rec.get("props", []):
        if (pr.get("only") and pr["only"] != switch) or pr["bone"] not in pb:
            continue
        pb[pr["bone"]][pr["name"]] = pr["value"]
        ui = pb[pr["bone"]].id_properties_ui(pr["name"])
        if pr.get("enum"):
            ui.update(min=0, max=len(pr["enum"]) - 1, description=pr.get("doc", ""),
                      items=[tuple(i) for i in pr["enum"]], default=pr["value"])
        else:
            ui.update(min=pr.get("min", 0.0), max=pr.get("max", 1.0), description=pr.get("doc", ""),
                      default=pr["value"])
    for c in rec["constraints"]:
        if (c.get("only") and c["only"] != switch) or c["bone"] not in pb:
            continue
        con = pb[c["bone"]].constraints.new(c["type"])
        con.name = c["name"]
        if c.get("subtarget") is not None or c.get("targets"):
            if c["type"] != 'ARMATURE':
                con.target, con.subtarget = rig, c["subtarget"]
        if c.get("pole_subtarget"):
            con.pole_target, con.pole_subtarget = rig, c["pole_subtarget"]
        if c["type"] == 'ARMATURE':
            for t in c["targets"]:
                tt = con.targets.new()
                tt.target, tt.subtarget, tt.weight = rig, t["subtarget"], t.get("weight", 0.0)
        for k, v in c.get("set", {}).items():
            setattr(con, k, _conv(v))
        if c.get("switch"):
            con.influence = 1.0
    if switch == "driver":
        for d in rec.get("drivers", []):
            if (d.get("only") and d["only"] != switch) or d["bone"] not in pb:
                continue
            fc = rig.driver_add('pose.bones["%s"].constraints["%s"].%s' % (d["bone"], d["constraint"], d["path"]))
            drv = fc.driver
            drv.type = d.get("type", "SUM")
            if d.get("expression"):
                drv.type, drv.expression = 'SCRIPTED', d["expression"]
            var = drv.variables.new()
            var.name, var.type = "v", 'SINGLE_PROP'
            var.targets[0].id = rig
            var.targets[0].data_path = 'pose.bones["%s"]["%s"]' % (d["prop_bone"], d["prop"])
    ctx.view_layer.update()

    # --- the rig description and the asset's own sockets
    part_collection, sockets_out = write_description(arm, rec, switch, seed)
    sw = (rec.get("description") or {}).get("switch")
    # after the description: the controls are in the limb's collection now
    if switch == "driver" and sw and part_collection is not None:
        show_chain_in_use(rig, part_collection, sw, made)
        ctx.view_layer.update()

    if part_collection is not None and side.startswith(("Front.", "Hind.")):
        part_collection["bfa_rig_side"] = side[-1]          # the description knows L, R and C only

    # what is needed to adjust this asset again: the recipe as given, the suffixes, and (meta) the anchors, the options
    # used, the guess
    if part_collection is not None:
        part_collection["bfa_rigging_recipe"] = json.dumps(rec_raw)
        part_collection["bfa_rigging_suffix"], part_collection["bfa_rigging_suffix_cap"] = s, S
        part_collection["bfa_rigging_variant"] = variant
        part_collection["bfa_rigging_bones"] = json.dumps(made)
        meta = dict(meta or {})
        aw = meta.pop("anchors_world", None)
        if aw is not None:
            # stored in the rig's own space: moving the rig object does not break them
            meta["anchors"] = {k_: list(W2L @ Vector(v_)) for k_, v_ in aw.items()}
        for k_, v_ in meta.items():
            part_collection["bfa_rigging_" + k_] = v_ if isinstance(v_, (int, float, str)) else json.dumps(v_)
        arm["bfa_rigging_kit"] = 1            # the tag: this armature was made by the kit

    # --- fits (pole angle) ---
    report = {"part": rec["part"], "variant": variant, "suffix": s, "suffix_cap": S, "new_armature": new_armature,
              "fits": []}
    if rec["part"] == "spine":
        report["reparented"] = adopt_attached_parts(rig, sockets_out)
    report["fits"] = fit_poles(rec, rig, env)

    # --- bind the mesh ---
    deform_new = [n for n in made if arm.bones[n].use_deform]
    # fresh_skin = the mesh is skinned to this armature for the first time (a drop in Armature Edit Mode builds into an
    # existing armature): its weights are limited around the asset like those of a new armature, else the whole body
    # follows the arm
    new_skin = new_armature or fresh_skin
    report["bones"] = made
    report["deform_bones"] = deform_new
    report["sockets_out"] = sockets_out
    report["part_collection"] = part_collection.name if part_collection else None
    if mesh is not None and deform_new:
        if bind_mode == "proxy" and proxy is not None:
            report["bind"] = bind_via_proxy(mesh, rig, deform_new, new_skin, mask_radius if mask_radius else 0.05,
                                            region, proxy)
        else:
            report["bind"] = bind_mesh(mesh, rig, deform_new, new_skin, mask_radius if mask_radius else 0.05, region)
        report["weights"] = finalize_weights(mesh, rig, deform_new, new_skin, rec["part"] == "spine",
                                             (report["bind"] or {}).pop("dense", None),
                                             reach=1.6 * (mask_radius if mask_radius else 0.05))
    report["ms"] = (time.perf_counter() - t_start) * 1000.0
    report["armature"] = rig.name
    return report


def show_chain_in_use(rig, part_collection, sw, made=()):
    """Of an IK/FK limb only the chain in use is shown: the other one stays on the rest pose as a grey chain and reads
    as broken. The limb's FK and IK controls go into two bone collections of its own, inside the limb's collection (a
    bone shows while ANY of its collections does, so the armature-wide FK and IK collections cannot tell limbs apart),
    and one driver on each collection's visibility reads the switch property: it follows the slider and keys, also
    without the add-on, and H on a single control stays in force. Both chains show in between (a blend uses both)."""
    arm = rig.data
    ik = sw["reset"] if sw["reset"] != sw["fk"] else 1.0 - sw["fk"]
    for kind, hidden_at in (("FK", ik), ("IK", sw["fk"])):
        shared = arm.collections_all.get(kind)
        if shared is None:
            continue
        # every control this build made, not only the tagged ones in the limb's collection: else the toe and the foot
        # roll of a leg stay on screen with the wrong chain
        mine = [b for b in shared.bones if b.name in made or any(c == part_collection for c in b.collections)]
        if not mine:
            continue
        child = arm.collections.new("%s %s" % (part_collection.name, kind), parent=part_collection)
        child[MADE] = 1
        for b in mine:
            child.assign(b)
            part_collection.unassign(b)
            shared.unassign(b)
        # an artist's own collection of that name stays
        if MADE in shared and not len(shared.bones) and not len(shared.children):
            arm.collections.remove(shared)
        fc = arm.driver_add('collections_all["%s"].is_visible' % bpy.utils.escape_identifier(child.name))
        drv = fc.driver
        # a simple expression: runs without script permission
        drv.type, drv.expression = 'SCRIPTED', "abs(v - %g) >= 0.001" % hidden_at
        var = drv.variables.new()
        var.name, var.type = "v", 'SINGLE_PROP'
        var.targets[0].id = rig
        var.targets[0].data_path = 'pose.bones["%s"]%s' % (sw["bone"], sw["path"])


def remove_part_collection(arm, coll):
    """A limb's collection goes with its FK and IK collections and their visibility drivers (on the armature data)"""
    for child in list(coll.children):
        # the artist's own, put in here: it moves up a level
        if MADE not in child and not child.name.endswith((" FK", " IK")):
            continue
        if arm.animation_data:
            path = 'collections_all["%s"].is_visible' % bpy.utils.escape_identifier(child.name)
            for fc in [f for f in arm.animation_data.drivers if f.data_path == path]:
                arm.animation_data.drivers.remove(fc)
        arm.collections.remove(child)
    arm.collections.remove(coll)


MADE = "bfa_rigging_made"          # on a bone collection the kit created for an asset's bones
# the shipped assets' names: rigs of earlier versions have no MADE mark
SHARED = ("Controls", "FK", "IK", "Sockets", "Mechanism", "Deform")


def made_by_kit(arm, c):
    """The mark decides. The name only counts on a rig of an earlier version (no baseline record): elsewhere it is a
    collection the artist named like that"""
    from . import restore
    return MADE in c or (c.name in SHARED and restore.BASE not in arm)


def remove_emptied(arm, names, keep=()):
    """After an asset's bones are gone: of the collections `names` they were in, the kit's own that are empty now go
    too. `keep` = the armature's own from before"""
    for name in names:
        c = arm.collections_all.get(name)
        if c is not None and name not in keep and made_by_kit(arm, c) and not len(c.bones) and not len(c.children):
            arm.collections.remove(c)


def write_description(arm, rec, switch="driver", seed=None):
    """The rig description (version 1) and the asset's own sockets, written from a recipe-shaped dict:
    rec["description"] (the asset's collection, the control tags, the switch) and rec["sockets_out"]. Names in `rec` are
    final bone names (the caller has substituted {s} / {S}). The recipe builder and the armature builder (refit.py) both
    write through this, so the data is the same. -> (collection or None, [socket bone names])"""
    used = _used_ids(arm)
    rng = random.Random(seed if seed is not None else int(time.time() * 1000) % 2147483647)
    ID_OF = {b.name: int(b["bfa_rig_id"]) for b in arm.bones if "bfa_rig_id" in b}

    def new_id():
        while True:
            i = rng.randint(1, 2147483647)
            if i not in used:
                used.add(i)
                return i

    def bone_id(n):
        if n not in ID_OF:
            ID_OF[n] = new_id()
            arm.bones[n]["bfa_rig_id"] = ID_OF[n]
            arm.bones[n]["bfa_rig_id_name"] = n
        return ID_OF[n]

    if "bfa_rig_version" not in arm:
        arm["bfa_rig_version"], arm["bfa_rig_prov"], arm["bfa_rig_source"] = 1, "kit", "kit"
    D = rec.get("description")
    part_collection = None
    if D:
        part_collection = arm.collections.new(D["collection"])
        pid = new_id()
        part_collection["bfa_rig_id"], part_collection["bfa_rig_id_name"] = pid, D["collection"]
        part_collection["bfa_rig_kind"], part_collection["bfa_rig_prov"] = D["kind"], "kit"
        part_collection["bfa_rig_side"] = D.get("side", "C")
        if D.get("plug"):
            part_collection["bfa_rig_plug"] = D["plug"]           # the socket kind this asset plugs into
        if D.get("pin"):
            part_collection["bfa_rig_pin"] = bone_id(D["pin"])
        if D.get("body") and "bfa_rig_body" not in arm:
            arm["bfa_rig_body"] = bone_id(D["body"])          # the spine's hips bone is the character's body bone
        sw = D.get("switch")
        if sw and not (sw.get("only") and sw["only"] != switch):
            part_collection["bfa_rig_switch_bone"] = bone_id(sw["bone"])
            part_collection["bfa_rig_switch_path"] = sw["path"]
            part_collection["bfa_rig_switch_fk"], part_collection["bfa_rig_switch_reset"] = sw["fk"], sw["reset"]
        for c_ in D["controls"]:
            if c_.get("only") and c_["only"] != switch:
                continue
            b = arm.bones[c_["bone"]]
            bone_id(c_["bone"])
            part_collection.assign(b)
            b["bfa_rig_part"], b["bfa_rig_joint"], b["bfa_rig_deform"] = pid, c_["joint"], bone_id(c_["deform"])
            b["bfa_rig_index"], b["bfa_rig_takes"], b["bfa_rig_prov"] = c_["index"], c_["takes"], "kit"
            if c_.get("mode"):
                b["bfa_rig_mode"] = c_["mode"]
            if c_.get("role"):
                b["bfa_rig_role"] = c_["role"]
            if c_.get("ik_target"):
                b["bfa_rig_ik_target"] = bone_id(c_["ik_target"])
            if c_.get("follow_path") and not (c_.get("follow_only") and c_["follow_only"] != switch):
                b["bfa_rig_follow_bone"], b["bfa_rig_follow_path"] = bone_id(c_["bone"]), c_["follow_path"]
    # the asset's own sockets (kind and a point offset from the bone's head, in the bone's rest space)
    sockets_out = []
    for so in rec.get("sockets_out", []):
        if so["bone"] in arm.bones:
            arm.bones[so["bone"]]["bfa_rig_socket"] = so["kind"]
            arm.bones[so["bone"]]["bfa_rig_socket_offset"] = list(so.get("offset", [0, 0, 0]))
            if so.get("side"):
                # L / R / C: names the side of an asset plugged in
                arm.bones[so["bone"]]["bfa_rig_socket_side"] = so["side"]
            if so.get("dir"):
                # where an asset dropped on this socket with no mesh under it points
                arm.bones[so["bone"]]["bfa_rig_socket_dir"] = list(so["dir"])
            sockets_out.append(so["bone"])
    return part_collection, sockets_out


def fit_poles(rec, rig, env):
    """_fit_poles with the meshes the rig deforms hidden, and shown again whatever happens"""
    # The search updates the scene some 170 times. A dense mesh the rig already deforms (a Multires body getting its
    # second limb) would be evaluated again every time, 30 seconds for one limb. The pose bones do not depend on the
    # meshes, so those sit the search out, hidden (a disabled modifier is not enough).
    # try/finally: an error in the search must not leave the character hidden.
    held = [o for o in bpy.context.scene.objects
            if o.type == 'MESH' and not o.hide_viewport
            and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)] if rec.get("fit") else []
    try:
        for o in held:
            o.hide_viewport = True
        return _fit_poles(rec, rig, env)
    finally:
        for o in held:
            o.hide_viewport = False


def _fit_poles(rec, rig, env):
    """the pole angle of each IK constraint the recipe asks to fit: the angle at which the IK chain's joints land on
    the recipe's landmarks (rest error in mm)"""
    ctx = bpy.context
    pb = rig.pose.bones
    out = []
    for f in rec.get("fit", []):
        if f["kind"] == "pole_angle" and f["bone"] in pb:
            con = pb[f["bone"]].constraints[f["constraint"]]
            targets = [(pb[b], end, env[lmk]) for b, end, lmk in f["match"]]

            def err():
                ctx.view_layer.update()
                return sum((getattr(p, end) - pt).length for p, end, pt in targets)
            best = (1e9, 0.0)
            for deg in range(-180, 180, 4):
                con.pole_angle = math.radians(deg)
                e = err()
                if e < best[0]:
                    best = (e, deg)
            for step in (1.0, 0.2, 0.04):
                base = best[1]
                for k in range(-12, 13):
                    deg = base + k * step
                    con.pole_angle = math.radians(deg)
                    e = err()
                    if e < best[0]:
                        best = (e, deg)
            con.pole_angle = math.radians(best[1])
            out.append({"bone": f["bone"], "pole_angle_deg": round(best[1], 3),
                        "rest_error_mm": round(err() * 1000, 5)})
    return out


def rebuild_part(rig, collection, landmarks):
    """Move the bones of a built asset to new landmarks, in place. Same bones, same names and ids, constraints,
    drivers and custom properties; only the rest positions (head, tail, roll) are evaluated again from the recipe the
    asset was built from, and the pole angles are fitted again. Weights and the pieces parented to the bones are not
    touched here (the caller redoes them where the options say so). `landmarks` = {name: world position}. -> report
    dict."""
    if collection.get("bfa_rigging_builder") == "armature":
        # an asset built from an armature is refitted from its stored frames, not evaluated from a recipe
        from . import refit
        return refit.rebuild(rig, collection, landmarks)
    ctx = bpy.context
    arm = rig.data
    rec = json.loads(collection["bfa_rigging_recipe"])
    s, S = collection["bfa_rigging_suffix"], collection["bfa_rigging_suffix_cap"]
    rec = _sub(rec, {"s": s, "S": S})
    W2L = rig.matrix_world.inverted()
    lm = {k: W2L @ Vector(v) for k, v in landmarks.items()}
    env = dict(HELP)
    env.update(lm)
    for k, expr in rec["derive"].items():
        env[k] = _ev(expr, env)
    mode0 = rig.mode
    ctx.view_layer.objects.active = rig
    if mode0 != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    made = json.loads(collection["bfa_rigging_bones"]) if "bfa_rigging_bones" in collection else []
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    moved = []
    really = []
    for b in rec["bones"]:
        if b["name"] not in made or b["name"] not in eb:
            continue
        e = eb[b["name"]]
        h0, t0 = e.head.copy(), e.tail.copy()
        e.head, e.tail = _ev(b["head"], env), _ev(b["tail"], env)
        if (e.head - h0).length > 1e-6 or (e.tail - t0).length > 1e-6:
            really.append(b["name"])         # `moved` counts every bone written, this one the bones that moved
        y = (e.tail - e.head).normalized()
        x = env[b.get("x", "hinge")] if b.get("x", "hinge") in env else Vector((1, 0, 0))
        z = x.cross(y)
        if z.length > 1e-6:
            e.align_roll(z.normalized())
        moved.append(b["name"])
    for b in rec["bones"]:
        if b.get("roll_from") and b["name"] in moved and b["roll_from"] in eb:
            eb[b["name"]].roll = eb[b["roll_from"]].roll
    bpy.ops.object.mode_set(mode='OBJECT')
    ctx.view_layer.update()
    fits = fit_poles(rec, rig, env)
    if mode0 not in ('OBJECT',):
        try:
            bpy.ops.object.mode_set(mode=mode0)
        except RuntimeError:          # the mode cannot be entered again in this context: the rig stays in Object Mode
            pass
    return dict(moved=moved, really_moved=really, fits=fits, deform_bones=[n for n in moved if arm.bones[n].use_deform])


def _is_bound(mesh, rig):
    return any(m.type == 'ARMATURE' and m.object == rig for m in mesh.modifiers)


def locked_groups(mesh):
    """names of the vertex groups the artist locked: a bind never writes them"""
    return {g.name for g in mesh.vertex_groups if g.lock_weight}


def _keep_place(mesh, rig):
    """The bind operator swaps the mesh's parent without keeping its place: a character under a moved, turned or scaled
    parent (an import with an empty on top) would jump away. Taken out of the old parent first, where it stands."""
    if mesh.parent is not None and mesh.parent != rig:
        world = mesh.matrix_world.copy()
        mesh.parent = None
        mesh.matrix_world = world
        bpy.context.view_layer.update()


def _order_modifier(mesh, rig):
    """the Armature modifier of the rig before a Subdivision modifier: the subdivided surface follows the posed cage"""
    mods = mesh.modifiers
    ours = next((i for i, m in enumerate(mods) if m.type == 'ARMATURE' and m.object == rig), None)
    subsurf = next((i for i, m in enumerate(mods) if m.type in ('SUBSURF', 'MULTIRES')), None)
    if ours is not None and subsurf is not None and ours > subsurf and mods[subsurf].type == 'SUBSURF':
        mods.move(ours, subsurf)


def bind_mesh(mesh, rig, new_deform, new_armature, mask_radius, region=None, held=None):
    """A new armature: automatic weights for the whole mesh. An armature the mesh is bound to: automatic weights
    computed for the new deform bones alone (on a temporary copy), blended into the mesh within mask_radius of the new
    bones (full inside, falling to nothing at 1.6 x), and the weights of the rig's other bones scaled down by what the
    new bones took, so the rest of the body keeps its weights. held = held_by() from before the bones moved, for an
    asset that is built again (_rebind)"""
    ctx = bpy.context
    info = {}
    sc = sum(rig.matrix_world.to_scale()) / 3.0       # rig-local distances to metres
    locked = locked_groups(mesh)
    if new_armature or not _is_bound(mesh, rig):
        for o in ctx.view_layer.objects:
            o.select_set(False)
        mesh.select_set(True)
        rig.select_set(True)
        ctx.view_layer.objects.active = rig
        t = time.perf_counter()
        _keep_place(mesh, rig)
        with ctx.temp_override(active_object=rig, object=rig, selected_objects=[mesh, rig],
                               selected_editable_objects=[mesh, rig]):
            bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        info.update(mode="whole mesh", ms=(time.perf_counter() - t) * 1000.0)
        # bone heat fails on parts of a bad mesh (open or self-touching surfaces) and leaves vertices without any
        # weight: those take the nearest new deform bone with weight 1, so the whole mesh follows the asset
        segs = [(n, Vector(rig.data.bones[n].head_local), Vector(rig.data.bones[n].tail_local)) for n in new_deform]
        Mi = rig.matrix_world.inverted() @ mesh.matrix_world
        fixed = 0
        # only the new bones' groups count; the user's own groups (masks, pins) say nothing about the bind
        bone_groups = {mesh.vertex_groups[n].index for n in new_deform if n in mesh.vertex_groups}
        for v in mesh.data.vertices:
            if any(g.weight > 0.0 and g.group in bone_groups for g in v.groups):
                continue
            p = Mi @ v.co

            def dist(sg):
                ab = sg[2] - sg[1]
                along = max(0.0, min(1.0, (p - sg[1]).dot(ab) / max(ab.length_squared, 1e-12)))
                return (p - (sg[1] + ab * along)).length

            best = min(segs, key=dist)
            if best[0] in locked:
                continue
            if best[0] not in mesh.vertex_groups:
                mesh.vertex_groups.new(name=best[0])
            mesh.vertex_groups[best[0]].add([v.index], 1.0, 'REPLACE')
            fixed += 1
        info["vertices_without_heat_weights_fixed"] = fixed
        if new_armature and mask_radius:
            # a new armature must not take the whole body along. Weights fall off from full inside mask_radius of the
            # new bones to nothing at 1.6 x; vertices beyond have no weight and stay still (the body keeps its place
            # when the arm moves). `region` (the limb patch the finder grew, one bool per vertex) keeps full weight
            # whatever the distance: a limb mesh with thick parts is bound whole.
            Mi2 = rig.matrix_world.inverted() @ mesh.matrix_world
            segs2 = [(Vector(rig.data.bones[n].head_local), Vector(rig.data.bones[n].tail_local)) for n in new_deform]
            r1, r2 = mask_radius, 1.6 * mask_radius
            unweighted = 0
            # the falloff touches only the new bones' groups, not the artist's own
            bone_groups = {mesh.vertex_groups[n].index for n in new_deform
                           if n in mesh.vertex_groups and n not in locked}
            for v in mesh.data.vertices:
                p = Mi2 @ v.co
                d = 1e9
                for a, b in segs2:
                    ab = b - a
                    tt = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
                    d = min(d, (p - (a + ab * tt)).length)
                d *= sc
                if d <= r1 or (region is not None and region[v.index]):
                    m = 1.0
                else:
                    m = max(0.0, (r2 - d) / (r2 - r1)) if d < r2 else 0.0
                if m >= 1.0:
                    continue
                for g in [(g.group, g.weight) for g in v.groups if g.group in bone_groups]:
                    if m <= 0.0:
                        mesh.vertex_groups[g[0]].remove([v.index])
                    else:
                        mesh.vertex_groups[g[0]].add([v.index], g[1] * m, 'REPLACE')
                if m <= 0.0:
                    unweighted += 1
            info["vertices_unweighted_beyond_mask"] = unweighted
            # only the asset's neighbourhood keeps weights: the report must not say "whole mesh"
            info["mode"] = "around the part: %d of %d vertices" % (len(mesh.data.vertices) - unweighted,
                                                                   len(mesh.data.vertices))
        _order_modifier(mesh, rig)
        return info
    # a temporary armature with the new deform bones only, and a copy of the mesh without groups
    t = time.perf_counter()
    tmp_arm = bpy.data.armatures.new("tmp_part")
    tmp_rig = bpy.data.objects.new("tmp_part", tmp_arm)
    ctx.scene.collection.objects.link(tmp_rig)
    tmp_rig.matrix_world = rig.matrix_world.copy()
    ctx.view_layer.objects.active = tmp_rig
    for o in ctx.view_layer.objects:
        o.select_set(False)
    tmp_rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for n in new_deform:
        b = rig.data.bones[n]
        e = tmp_arm.edit_bones.new(n)
        e.head, e.tail = b.head_local, b.tail_local
        e.roll = 0.0
        e.matrix = b.matrix_local
        e.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    tmp_me = mesh.data.copy()
    tmp_me.name = "tmp_part_mesh"
    tmp_mo = bpy.data.objects.new("tmp_part_mesh", tmp_me)
    ctx.scene.collection.objects.link(tmp_mo)
    tmp_mo.matrix_world = mesh.matrix_world.copy()
    tmp_mo.vertex_groups.clear()
    tmp_mo.select_set(True)
    tmp_rig.select_set(True)
    ctx.view_layer.objects.active = tmp_rig
    with ctx.temp_override(active_object=tmp_rig, object=tmp_rig, selected_objects=[tmp_mo, tmp_rig],
                           selected_editable_objects=[tmp_mo, tmp_rig]):
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    gname = {g.index: g.name for g in tmp_mo.vertex_groups}
    nv = len(tmp_me.vertices)
    newW = [dict((gname[g.group], g.weight) for g in v.groups if g.weight > 1e-4) for v in tmp_me.vertices]
    bpy.data.objects.remove(tmp_mo)
    bpy.data.objects.remove(tmp_rig)
    bpy.data.meshes.remove(tmp_me)
    bpy.data.armatures.remove(tmp_arm)
    # mask: distance of each vertex (mesh local) to the new bones
    Mi = rig.matrix_world.inverted() @ mesh.matrix_world       # mesh local -> rig local
    segs = [(Vector(rig.data.bones[n].head_local), Vector(rig.data.bones[n].tail_local)) for n in new_deform]
    r1, r2 = mask_radius, 1.6 * mask_radius
    for n in new_deform:
        if n not in mesh.vertex_groups:
            mesh.vertex_groups.new(name=n)
    changed = 0
    # shared with the rig's other deform bones by who is nearer
    m_all = _mask(mesh, rig, new_deform, mask_radius, region, share=True)
    if held is not None:
        changed = _rebind(mesh, rig, new_deform, newW, m_all, mask_radius, *held)
        info.update(mode="the same share, new weights", vertices_changed=changed,
                    vertices=nv, ms=(time.perf_counter() - t) * 1000.0)
        return info
    for v in mesh.data.vertices:
        m = float(m_all[v.index])
        if m <= 0.0 or not newW[v.index]:
            continue
        took = min(1.0, m * sum(newW[v.index].values()))
        # the other bones' weights give way to what the new bones take. Groups that are not bones of the rig are the
        # artist's (masks, pins)
        for gi, gw in [(g.group, g.weight) for g in v.groups]:
            name = mesh.vertex_groups[gi].name
            if name not in new_deform and name in rig.data.bones and name not in locked:
                mesh.vertex_groups[gi].add([v.index], gw * (1.0 - took), 'REPLACE')
        for n, w in newW[v.index].items():
            if n not in locked:
                mesh.vertex_groups[n].add([v.index], w * m, 'REPLACE')
        changed += 1
    info.update(mode="new bones only, blended", vertices_changed=changed,
                vertices=nv, ms=(time.perf_counter() - t) * 1000.0)
    return info


def _points_of(mesh, rig):
    c = np.empty(len(mesh.data.vertices) * 3, np.float32)
    mesh.data.vertices.foreach_get("co", c)
    Mi = np.array(rig.matrix_world.inverted() @ mesh.matrix_world)
    return c.reshape(-1, 3).astype(np.float64) @ Mi[:3, :3].T + Mi[:3, 3]


def held_by(mesh, rig, names):
    """before a built asset's bones move: how much of every vertex its deform bones hold, and how far the vertex is from
    them"""
    own = {mesh.vertex_groups[n].index for n in names if n in mesh.vertex_groups}
    share = np.array([sum(g.weight for g in v.groups if g.group in own) for v in mesh.data.vertices])
    return np.clip(share, 0.0, 1.0), _bone_dist(_points_of(mesh, rig), rig, names)


def _rebind(mesh, rig, names, new, mask, r, share, was):
    """the weights of an asset whose bones moved. The asset keeps the share of every vertex it had (what the finder read
    as the limb, which the distance alone does not know: the sole of a foot) and only spreads it again over its bones,
    by the automatic weights `new` of their new places. It lets go of vertices its bones went away from by more than the
    reach `r`, and takes vertices they came nearer to. Blending the new weights over the old ones, as for an added
    asset, would keep part of the old ones on the bones that have left and twist the skin. What it lets go stands still
    (the hold bone) where no other bone has a part of it. -> vertices changed"""
    now = _bone_dist(_points_of(mesh, rig), rig, names)
    kept = share * np.clip(1.0 - (now - np.maximum(was, r) - r) / (0.6 * r), 0.0, 1.0)
    take = kept + np.clip(mask - kept, 0.0, None) * np.clip((was - now) / r, 0.0, 1.0)
    rows = np.nonzero((share > 1e-6) | (take > 1e-6))[0]
    W = np.array([[new[i].get(n, 0.0) for n in names] for i in rows]).reshape(len(rows), len(names))
    lost = np.nonzero(W.sum(axis=1) < 1e-4)[0]          # bone heat gave nothing: the nearest bone
    if len(lost):
        W[lost, _nearest_index(_points_of(mesh, rig)[rows[lost]], rig, names)] = 1.0
    W /= W.sum(axis=1)[:, None]
    # softened where the bones meet, as after a first bind; the share is soft already
    if len(mesh.data.vertices) <= SMOOTH_MAX_VERTS:
        M = np.zeros((len(mesh.data.vertices), len(names) + 1))
        M[:, -1] = 1.0
        M[rows] = np.hstack([W, np.zeros((len(rows), 1))])
        _smooth_seams(M, mesh, names)
        held_ = M[rows, :-1].sum(axis=1)
        W = np.where((held_ > 1e-4)[:, None], M[rows, :-1] / np.maximum(held_, 1e-9)[:, None], W)
    W *= take[rows][:, None]
    for k, n in enumerate(names):
        _write_group(mesh, n, rows, W[:, k])
    others = {g.index: g.name for g in mesh.vertex_groups
              if g.name not in names and g.name in rig.data.bones and rig.data.bones[g.name].use_deform}
    rest, hold = {}, hold_of(rig.data)
    for i in rows:
        groups = mesh.data.vertices[i].groups
        free, had = 1.0 - take[i], [(g.group, g.weight) for g in groups if g.group in others and g.weight > 1e-6]
        total = sum(w for _g, w in had)
        if total > 1e-4:
            for g, w in had:
                rest.setdefault(others[g], []).append((i, w * free / total))
        elif free > 1e-4 and hold is not None:
            rest.setdefault(hold, []).append((i, free))
    for n, pairs in rest.items():
        _write_group(mesh, n, [i for i, _w in pairs], [w for _i, w in pairs])
    return len(rows)


BIND_PROXY_MIN_VERTS = 40000        # a mesh with more vertices than this is bound from its proxy
# weights are written in steps of 1/64 (one vertex-group call per step and group instead of one per vertex)
WEIGHT_STEPS = 64


def _bone_dist(p, rig, names):
    """distance (rig-local metres times the rig's scale) of every point p (n x 3, rig local) to the nearest of the named
    bones"""
    d = np.full(len(p), np.inf)
    for nm in names:
        a = np.array(rig.data.bones[nm].head_local)
        ab = np.array(rig.data.bones[nm].tail_local) - a
        t = np.clip(((p - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        d = np.minimum(d, np.linalg.norm(p - (a + t[:, None] * ab), axis=1))
    return d * (sum(rig.matrix_world.to_scale()) / 3.0)


DILATE_HOPS = 14


def _dilate(mesh, mask, hops):
    """bool mask grown by `hops` steps over the mesh edges (returned as 0/1 floats)"""
    ne = len(mesh.data.edges)
    ed = np.empty(ne * 2, np.int32)
    mesh.data.edges.foreach_get("vertices", ed)
    ed = ed.reshape(ne, 2)
    m = mask.copy()
    for _ in range(hops):
        new = m.copy()
        new[ed[:, 0]] |= m[ed[:, 1]]
        new[ed[:, 1]] |= m[ed[:, 0]]
        m = new
    return m.astype(float)


def _mask(mesh, rig, new_deform, mask_radius, region, share=False):
    """per vertex of `mesh` (original coordinates) the factor m in [0, 1]: 1 within mask_radius of the new deform bones
    (or inside `region`, a bool array), falling to 0 at 1.6 x mask_radius (distances in metres: the rig's scale is
    applied).
    share (an asset added to a rig that already has deform bones): the factor is also scaled by who is nearer, the new
    bones or the rig's other deform bones: 1 where the new bones are nearer by at least mask_radius, 0.5 where equally
    near, 0 where the others are nearer by that much. Without it the asset built LAST takes the weights of the
    neighbourhood both reach (the inner thighs of two legs that touch)."""
    n = len(mesh.data.vertices)
    c = np.empty(n * 3, np.float32)
    mesh.data.vertices.foreach_get("co", c)
    Mi = np.array(rig.matrix_world.inverted() @ mesh.matrix_world)
    p = c.reshape(n, 3).astype(np.float64) @ Mi[:3, :3].T + Mi[:3, 3]
    d = _bone_dist(p, rig, new_deform)
    r1, r2 = mask_radius, 1.6 * mask_radius
    m = np.where(d <= r1, 1.0, np.clip((r2 - d) / (r2 - r1), 0.0, 1.0))
    if share:
        others = [b.name for b in rig.data.bones if b.use_deform and b.name not in new_deform]
        if others:
            do = _bone_dist(p, rig, others)
            # a vertex much nearer to the new bones than to any old one is the asset's even beyond the falloff radius
            # (the fingertips of a hand lying against a thigh: the finder's patch stops at the thigh and the hand bone
            # ends short of the fingers)
            own_only = np.clip((do - d - 2.0 * r1) / r1, 0.0, 1.0)
            if region is not None:
                # only within a few edges of the patch: the other foot is not this leg's
                own_only = own_only * _dilate(mesh, region, DILATE_HOPS)
            else:
                own_only = 0.0
            m = np.maximum(m * np.clip(0.5 + (do - d) / (2.0 * r1), 0.0, 1.0), own_only)
    if region is not None:
        m[region] = 1.0
    return m


def _set_weights(mesh, gname, idx, w):
    """write weights w (float array) at vertex indices idx into group gname, in steps of 1/WEIGHT_STEPS: one call per
    distinct step. What rounds to 0 leaves the group: an old weight left there would hold the vertex back"""
    vg = mesh.vertex_groups[gname] if gname in mesh.vertex_groups else mesh.vertex_groups.new(name=gname)
    if vg.lock_weight:
        return
    q = np.rint(np.clip(w, 0.0, 1.0) * WEIGHT_STEPS).astype(int)
    for k in np.unique(q):
        if k > 0:
            vg.add(idx[q == k].tolist(), float(k) / WEIGHT_STEPS, 'REPLACE')
        else:
            vg.remove(idx[q == k].tolist())


def bind_via_proxy(mesh, rig, new_deform, new_armature, mask_radius, region, proxy):
    """Automatic (bone heat) weights computed on the PROXY mesh (watertight, a few thousand vertices: a fraction of the
    time a dense mesh takes) and written to the real mesh at the nearest proxy vertex. The same falloff as bind_mesh
    (full within mask_radius of the new bones or inside the asset's patch, nothing beyond 1.6 x); on an armature the
    mesh is already bound to, the weights of the rig's other bones are scaled down by what the new bones took. proxy =
    dict(co, tris, nn (real vertex -> nearest proxy vertex index)). Returns the same kind of info dict as bind_mesh."""
    ctx = bpy.context
    t0 = time.perf_counter()
    co, tris, nn = proxy["co"], proxy["tris"], proxy["nn"]
    info = {}
    locked = locked_groups(mesh)
    # 1. heat weights on the proxy: a temporary mesh object and a temporary armature with the new deform bones
    pm = bpy.data.meshes.new("tmp_proxy_mesh")
    pm.from_pydata(co.tolist(), [], tris.tolist())
    pm.update()
    po = bpy.data.objects.new("tmp_proxy_mesh", pm)
    ctx.scene.collection.objects.link(po)
    po.matrix_world = mesh.matrix_world.copy()
    tmp_arm = bpy.data.armatures.new("tmp_part")
    tmp_rig = bpy.data.objects.new("tmp_part", tmp_arm)
    ctx.scene.collection.objects.link(tmp_rig)
    tmp_rig.matrix_world = rig.matrix_world.copy()
    ctx.view_layer.objects.active = tmp_rig
    for o in ctx.view_layer.objects:
        o.select_set(False)
    tmp_rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for n in new_deform:
        b = rig.data.bones[n]
        e = tmp_arm.edit_bones.new(n)
        e.head, e.tail = b.head_local, b.tail_local
        e.roll = 0.0
        e.matrix = b.matrix_local
        e.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    po.select_set(True)
    tmp_rig.select_set(True)
    ctx.view_layer.objects.active = tmp_rig
    t1 = time.perf_counter()
    with ctx.temp_override(active_object=tmp_rig, object=tmp_rig, selected_objects=[po, tmp_rig],
                           selected_editable_objects=[po, tmp_rig]):
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    heat_ms = (time.perf_counter() - t1) * 1000.0
    names = list(new_deform)
    info["heat_groups"] = [g.name for g in po.vertex_groups]
    W = np.zeros((len(names), len(co)), np.float32)
    gidx = {g.index: names.index(g.name) for g in po.vertex_groups if g.name in names}
    for v in pm.vertices:
        for g in v.groups:
            k = gidx.get(g.group)
            if k is not None:
                W[k, v.index] = g.weight
    # bone heat fails on some meshes ("failed to find solution") and leaves vertices without weight: those take the
    # nearest new deform bone with weight 1 (the same fallback bind_mesh has), counted in the report
    nob = W.sum(axis=0) <= 1e-6
    info["proxy_vertices_without_heat_weights"] = int(nob.sum())
    if nob.any():
        a_ = np.array([np.array(rig.data.bones[n].head_local) for n in names])
        b_ = np.array([np.array(rig.data.bones[n].tail_local) for n in names])
        Mi_ = np.array(rig.matrix_world.inverted() @ mesh.matrix_world)
        pv = co[nob] @ Mi_[:3, :3].T + Mi_[:3, 3]
        dd = np.empty((len(pv), len(names)))
        for k in range(len(names)):
            ab = b_[k] - a_[k]
            tt = np.clip(((pv - a_[k]) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
            dd[:, k] = np.linalg.norm(pv - (a_[k] + tt[:, None] * ab), axis=1)
        W[dd.argmin(axis=1), np.nonzero(nob)[0]] = 1.0
    bpy.data.objects.remove(po)
    bpy.data.objects.remove(tmp_rig)
    bpy.data.meshes.remove(pm)
    bpy.data.armatures.remove(tmp_arm)
    # 2. mask and transfer
    m = _mask(mesh, rig, new_deform, mask_radius, region, share=not (new_armature or not _is_bound(mesh, rig)))
    if new_armature or not _is_bound(mesh, rig):
        for o in ctx.view_layer.objects:
            o.select_set(False)
        mesh.select_set(True)
        rig.select_set(True)
        ctx.view_layer.objects.active = rig
        _keep_place(mesh, rig)
        with ctx.temp_override(active_object=rig, object=rig, selected_objects=[mesh, rig],
                               selected_editable_objects=[mesh, rig]):
            # the Armature modifier, the parent and empty groups: the weights come from below
            bpy.ops.object.parent_set(type='ARMATURE_NAME')
        _order_modifier(mesh, rig)
        bound_before = False
    else:
        bound_before = True
    WR = W[:, nn] * m[None, :]
    took = np.minimum(1.0, WR.sum(axis=0))
    for k, nme in enumerate(names):
        sel = np.nonzero(WR[k] >= 0.5 / WEIGHT_STEPS)[0]
        if len(sel):
            _set_weights(mesh, nme, sel, WR[k][sel])
        elif nme not in mesh.vertex_groups:
            mesh.vertex_groups.new(name=nme)
    changed = int((took > 0).sum())
    if bound_before:
        # the other bones' weights give way to what the new bones took (the rest of the body keeps its weights). Groups
        # that are not bones of the rig are the artist's
        new_g = {mesh.vertex_groups[n].index for n in names if n in mesh.vertex_groups}
        idx = np.nonzero(took > 0)[0]
        for vi in idx.tolist():
            tk = float(took[vi])
            for g in [(g.group, g.weight) for g in mesh.data.vertices[vi].groups if g.group not in new_g]:
                name = mesh.vertex_groups[g[0]].name
                if name in rig.data.bones and name not in locked:
                    mesh.vertex_groups[g[0]].add([vi], g[1] * (1.0 - tk), 'REPLACE')
    info.update(mode="from proxy (%d vertices): %d of %d real vertices weighted" % (len(co), changed, len(m)),
                vertices_changed=changed, vertices=len(m), heat_ms=heat_ms, ms=(time.perf_counter() - t0) * 1000.0)
    if not bound_before:
        # a new armature has no other weights: finalize_weights needs no read of the mesh
        info["dense"] = (names, WR.T)
    return info


# --------------------------------------------------------------------------------------------- weights that sum to 1
# The Armature modifier divides by the total weight of a vertex, so a vertex with 0.04 of one bone moves FULLY with it,
# and a vertex with no weight does not move at all: both tear the mesh when a control is posed. What an asset does not
# take of a vertex therefore has to belong to somebody. finalize_weights() makes every vertex of the bound mesh sum to 1
# over the rig's deform bones:
#   first asset of a rig: the spine gives the rest to its own nearest bone (the whole body follows the trunk until limbs
#     take over); any other asset gives it to the hold bone, a deform bone that never moves, also to vertices it does
#     not reach at all;
#   later asset: its weights were blended in over the old ones (old scaled by 1 - taken), so sums stay 1; vertices still
#     short of 1 (never reached) go to the nearest deform bone of the rig; a spine built into a rig that has a hold bone
#     takes the hold weight over to the nearest bone (a trunk now exists).
# A hold bone's vertex group is named like the bone, on the mesh, which other armatures and the artist write to as well:
# so the name is HOLD only while the mesh has no group of that name yet, else HOLD.001 and so on. Two armatures on one
# mesh would otherwise overwrite each other's hold weights. Read the name with hold_of() / is_hold(), never compare
# with HOLD.
HOLD = "DEF-hold"


def is_hold(name):
    """a hold bone of an armature, or its vertex group"""
    return re.fullmatch(re.escape(HOLD) + r"(\.\d{3})?", name) is not None


def hold_of(arm):
    """the name of the armature's hold bone, or None"""
    return next((b.name for b in arm.bones if is_hold(b.name)), None)


def ensure_hold(rig, taken=()):
    """the hold bone: a deform bone at the rig's origin that is never posed and has no parent. Created once per rig
    (Edit Mode on the rig), with a name that is none of `taken` (the vertex groups of the meshes it will hold).
    -> its name"""
    arm = rig.data
    hold = hold_of(arm)
    if hold is not None:
        return hold
    hold, k = HOLD, 0
    while hold in taken:
        k += 1
        hold = "%s.%03d" % (HOLD, k)
    ctx = bpy.context
    ctx.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    e = arm.edit_bones.new(hold)
    e.head, e.tail = Vector((0, 0, 0)), Vector((0, 0.05, 0))
    e.use_deform = True
    bpy.ops.object.mode_set(mode='OBJECT')
    col = arm.collections_all.get("Mechanism")
    if col is None:
        col = arm.collections.new("Mechanism")
        col[MADE] = 1
    col.is_visible = False
    col.assign(arm.bones[hold])
    return hold


def _nearest_index(p, rig, names, with_dist=False):
    """index into `names` of the bone nearest to each point p (n x 3, rig local) (and that distance with with_dist)"""
    best = np.full(len(p), np.inf)
    arg = np.zeros(len(p), np.int64)
    for k, nm in enumerate(names):
        a = np.array(rig.data.bones[nm].head_local)
        ab = np.array(rig.data.bones[nm].tail_local) - a
        t = np.clip(((p - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        d = np.linalg.norm(p - (a + t[:, None] * ab), axis=1)
        better = d < best
        best[better] = d[better]
        arg[better] = k
    return (arg, best) if with_dist else arg


PRUNE_K, PRUNE_SLACK = 4.0, 0.10
SMOOTH_MAX_VERTS, SMOOTH_ITER, SMOOTH_HOPS = 60000, 30, 5
# metres either side of the midline where a vertex may carry the weights of both sides' bones
SIDE_MARGIN = 0.04


def _smooth_seams(W, mesh, dnames):
    """in place: where neighbouring vertices belong mainly to different bones (the crotch between two legs that touch,
    the root of an arm) the weights are averaged over the mesh edges a few times, within SMOOTH_HOPS edges of the seam,
    so the owner changes over a few edges and not over one (which would stretch badly when a foot is lifted). Weights
    below 1 % are dropped. -> number of vertices smoothed"""
    n = len(W)
    ne = len(mesh.data.edges)
    ed = np.empty(ne * 2, np.int32)
    mesh.data.edges.foreach_get("vertices", ed)
    ed = ed.reshape(ne, 2)
    own = W.argmax(axis=1)
    seam = np.zeros(n, bool)
    diff = own[ed[:, 0]] != own[ed[:, 1]]
    seam[ed[diff, 0]] = True
    seam[ed[diff, 1]] = True
    for _ in range(SMOOTH_HOPS):
        new = seam.copy()
        new[ed[:, 0]] |= seam[ed[:, 1]]
        new[ed[:, 1]] |= seam[ed[:, 0]]
        seam = new
    if not seam.any():
        return 0
    cnt = np.zeros(n)
    np.add.at(cnt, ed[:, 0], 1.0)
    np.add.at(cnt, ed[:, 1], 1.0)
    cnt = np.maximum(cnt, 1.0)
    rows = np.nonzero(seam)[0]
    for _ in range(SMOOTH_ITER):
        acc = np.zeros_like(W)
        np.add.at(acc, ed[:, 0], W[ed[:, 1]])
        np.add.at(acc, ed[:, 1], W[ed[:, 0]])
        W[rows] = 0.5 * W[rows] + 0.5 * acc[rows] / cnt[rows, None]
    sub = W[rows]
    sub[sub < 0.01] = 0.0
    tot = sub.sum(axis=1)
    sub[tot > 0] /= tot[tot > 0, None]
    W[rows] = sub
    return int(len(rows))


def _prune_far(W, p, rig, dnames, scale=1.0):
    """in place: weights of bones farther than PRUNE_K x (distance to the nearest deform bone) + PRUNE_SLACK metres are
    moved to the vertex's other bones (in proportion); a vertex that would be left with nothing goes wholly to its
    nearest bone. -> number of weights pruned"""
    idx = [k for k, nm in enumerate(dnames) if not is_hold(nm)]
    A = np.array([np.array(rig.data.bones[dnames[k]].head_local) for k in idx])
    B = np.array([np.array(rig.data.bones[dnames[k]].tail_local) for k in idx])
    AB = B - A
    L2 = np.maximum((AB * AB).sum(axis=1), 1e-12)
    pruned = 0
    for a0 in range(0, len(p), 4000):
        pc = p[a0:a0 + 4000]
        t = np.clip(((pc[:, None, :] - A[None]) * AB[None]).sum(axis=2) / L2[None], 0.0, 1.0)
        D = np.linalg.norm(pc[:, None, :] - (A[None] + t[..., None] * AB[None]), axis=2) * scale
        near = D.min(axis=1)
        far = D > (PRUNE_K * near + PRUNE_SLACK)[:, None]
        sub = W[a0:a0 + 4000][:, idx]
        kill = far & (sub > 1e-6)
        if not kill.any():
            continue
        rows = np.nonzero(kill.any(axis=1))[0]
        total = sub[rows].sum(axis=1)
        sub[kill] = 0.0
        left = sub[rows].sum(axis=1)
        for j, r in enumerate(rows):
            if left[j] > 1e-6:
                sub[r] *= total[j] / left[j]
            else:
                sub[r, D[r].argmin()] = total[j]
        W[a0:a0 + 4000][:, idx] = sub
        pruned += int(kill.sum())
    return pruned


# (what was asked, the answer) of the last _mesh_bodies
_last_bodies = [None, None]


def _mesh_bodies(mesh, co):
    """limb._bodies of the mesh's own vertices (co), in the mesh's space. The reading's bodies (LimbCache.body_at) are
    those of the evaluated mesh or of a proxy, whose vertices are numbered differently"""
    edges = np.empty(len(mesh.data.edges) * 2, np.int32)
    mesh.data.edges.foreach_get("vertices", edges)
    M3 = np.array(mesh.matrix_world.to_3x3())
    # every limb of a Build asks again about the same surface, and a dense mesh of several bodies takes a good part of a
    # second to tell apart. The question is compared by its content, so an edited mesh is read again
    asked = (hash(co.tobytes()), hash(edges.tobytes()), hash(M3.tobytes()))
    if _last_bodies[0] != asked:
        scale = float(np.cbrt(abs(np.linalg.det(M3)))) or 1.0
        _last_bodies[:] = asked, limb._bodies(co, co @ (M3 / scale).T, edges.reshape(-1, 2))
    return _last_bodies[1]


def _bone_side(name):
    """0 for a bone of the left side by its name, 1 for the right, else None"""
    for k, side in enumerate("LR"):
        if re.search(r"\.%s(\.\d+)?$" % side, name) or ".%s." % side in name:
            return k
    return None


def _pieces_middle(mesh, co, rig):
    """x of the midline for a mesh that does not hold bones of both sides (an arm, a leg or one segment as an object of
    its own), else None. Such a mesh has no middle of its own: its median runs down the limb, and the side lock would
    then take the bones' weights off one half of it. co = the vertices in the mesh's space"""
    mids = {b.name: (b.head_local + b.tail_local) / 2 for b in rig.data.bones
            if b.use_deform and _bone_side(b.name) is not None}
    to_mesh = mesh.matrix_world.inverted() @ rig.matrix_world
    lo, hi = co.min(axis=0), co.max(axis=0)
    # as arrays: a Vector compared with an array compares their lengths
    inside = [n for n, at in mids.items() for q in [np.array(to_mesh @ at)] if np.all((lo <= q) & (q <= hi))]
    held = {_bone_side(n) for n in inside}
    if len(held) == 2:
        return None
    # half way between two bones that are a pair: the figure's middle wherever it stands. The pair nearest to the mesh:
    # an armature may hold several figures
    centre = to_mesh.inverted() @ Vector((lo + hi) / 2)
    pairs = [(at + mids[other]) / 2 for n, at in mids.items() if _bone_side(n) == 0
             for other in [re.sub(r"\.L(?=\.|$)", ".R", n)] if other != n and other in mids]
    sign = -1.0 if 1 in held else 1.0
    if pairs:
        middle = min(pairs, key=lambda at: (at - centre).length).x
        margin = SIDE_MARGIN / max(sum(rig.matrix_world.to_scale()) / 3.0, 1e-9)
        if all((mids[n].x - middle) * sign > margin for n in inside):
            return middle
    # no pair, or one the armature's X does not tell apart (a figure turned a quarter): all of the mesh counts as the
    # side whose bones it holds
    return -np.inf * sign if held else None


def _midline(mesh, co, p, rig):
    """x of the midline between left and right in the rig's space: one number for a mesh of one body, else one for every
    vertex, that of the body it is on (with the middle of the whole mesh a limb of one body counted as the other side's
    and lost its weights). co = the vertices in the mesh's space, p = the same in the rig's"""
    middle = _pieces_middle(mesh, co, rig) if len(co) else None
    if middle is not None:
        return middle
    found = _mesh_bodies(mesh, co)
    trunk = float(rig.data["bfa_rig_trunk_xc"]) if "bfa_rig_trunk_xc" in rig.data else None
    if found is None:
        return trunk if trunk is not None else float(np.median(p[:, 0]))
    body_of, masks = found
    mid = np.array([np.median(p[m, 0]) for m in masks])
    # a body that holds bones of one side only has no midline to keep them to: a glove or a cut off arm is told apart as
    # a body of its own, and half of it lies beyond its own middle. All of it counts as that side
    sides = np.zeros((len(masks), 2), bool)
    for b in rig.data.bones:
        side = _bone_side(b.name) if b.use_deform else None
        if side is not None:
            at = np.array((b.head_local + b.tail_local) / 2)
            sides[body_of[((p - at) ** 2).sum(axis=1).argmin()], side] = True
    mid[sides[:, 0] & ~sides[:, 1]] = -np.inf
    mid[sides[:, 1] & ~sides[:, 0]] = np.inf
    # the spine's centre line holds for the body the spine stands in (that of the vertex nearest to its bones) and for
    # no other
    spine = [tuple(b.head_local) for b in rig.data.bones
             if any(c.get("bfa_rig_kind") == "spine" for c in b.collections)]
    if trunk is not None and spine:
        mid[body_of[((p - np.median(spine, axis=0)) ** 2).sum(axis=1).argmin()]] = trunk
    return mid[body_of]


def _side_lock(W, p, xc, dnames, scale=1.0):
    """in place: a vertex more than SIDE_MARGIN to the left of the body's midline keeps no weight of a bone whose name
    says .R (and the other way round): the smoothing and the heat solve let one foot take the other's weights where the
    feet touch. The weight goes to the vertex's remaining bones (a vertex left with none keeps what it had). xc is the
    midline (_midline); nothing is done for a rig with no side bones."""
    L = [k for k, nm in enumerate(dnames) if _bone_side(nm) == 0]
    Rr = [k for k, nm in enumerate(dnames) if _bone_side(nm) == 1]
    if not L or not Rr:
        return 0
    m = SIDE_MARGIN / max(scale, 1e-9)
    left = p[:, 0] > xc + m
    right = p[:, 0] < xc - m
    n = 0
    for rows, kill in ((left, Rr), (right, L)):
        sub = W[rows]
        tot = sub.sum(axis=1)
        sub2 = sub.copy()
        sub2[:, kill] = 0.0
        left_ = sub2.sum(axis=1)
        ok = left_ > 1e-6
        sub2[ok] *= (tot[ok] / left_[ok])[:, None]
        sub2[~ok] = sub[~ok]
        n += int(((sub[:, kill] > 1e-6).any(axis=1) & ok).sum())
        W[rows] = sub2
    return n


def arg_head(rig, nm):
    return rig.data.bones[nm].head_local


def arg_tail(rig, nm):
    return rig.data.bones[nm].tail_local


def _write_group(mesh, gname, idx, w):
    """set the weight of group gname at vertex indices idx to w (a weight of 0 removes the vertex from the group).
    Exact per vertex up to 20,000 vertices, in steps otherwise."""
    vg = mesh.vertex_groups[gname] if gname in mesh.vertex_groups else mesh.vertex_groups.new(name=gname)
    if vg.lock_weight:
        return
    idx = np.asarray(idx)
    if len(idx) > 20000:
        _set_weights(mesh, gname, idx, np.asarray(w))
        return
    for i, x in zip(idx.tolist(), np.asarray(w).tolist()):
        if x <= 1e-6:
            try:
                vg.remove([i])
            except RuntimeError:          # the vertex is not in the group: nothing to take out
                pass
        else:
            vg.add([i], x, 'REPLACE')


def _keep_locked(W, p, mesh, rig, dnames, locked):
    """in place: the locked groups' columns of W are what the mesh holds, and the other deform bones of a vertex share
    what is left of 1. A vertex with nothing to share it gives the rest to its nearest free bone"""
    vg = mesh.vertex_groups
    column = {vg[nm].index: dnames.index(nm) for nm in locked}
    kept = list(column.values())
    W[:, kept] = 0.0
    for v in mesh.data.vertices:
        for g in v.groups:
            k = column.get(g.group)
            if k is not None:
                W[v.index, k] = g.weight
    free = [k for k in range(len(dnames)) if k not in kept]
    if not free:
        return
    target = np.clip(1.0 - W[:, kept].sum(axis=1), 0.0, 1.0)
    have = W[:, free].sum(axis=1)
    some = have > 1e-6
    W[np.ix_(some, free)] *= (target[some] / have[some])[:, None]
    rows = np.nonzero(~some & (target > 1e-6))[0]
    cand = [dnames[k] for k in free if not is_hold(dnames[k])] or [dnames[k] for k in free]
    if len(rows):
        arg = _nearest_index(p[rows], rig, cand)
        for i, nm in enumerate(cand):
            at = rows[arg == i]
            W[at, dnames.index(nm)] = target[at]


def finalize_weights(mesh, rig, new_deform, new_armature, is_spine, dense=None, reach=0.0, taken=()):
    """Make every vertex of `mesh` sum to 1 over the deform bones of `rig` (see the block comment above). dense =
    (names, matrix n x len(names)) when the caller has the whole weight matrix already (the first asset of a dense
    mesh). Locked groups keep their weights; the other bones of a vertex share what is left. taken = vertex group names
    of further meshes the same armature is about to hold: a new hold bone takes none of them. Returns a report dict."""
    t0 = time.perf_counter()
    arm = rig.data
    n = len(mesh.data.vertices)
    dnames = [b.name for b in arm.bones if b.use_deform]
    c = np.empty(n * 3, np.float32)
    mesh.data.vertices.foreach_get("co", c)
    Mi = np.array(rig.matrix_world.inverted() @ mesh.matrix_world)
    co = c.reshape(n, 3).astype(np.float64)
    p = co @ Mi[:3, :3].T + Mi[:3, 3]
    if dense is not None:
        names0, M0 = dense
        W = np.zeros((n, len(dnames)))
        for k, nm in enumerate(names0):
            if nm in dnames:
                W[:, dnames.index(nm)] = M0[:, k]
    else:
        col = {g.index: dnames.index(g.name) for g in mesh.vertex_groups if g.name in dnames}
        W = np.zeros((n, len(dnames)))
        for v in mesh.data.vertices:
            for g in v.groups:
                k = col.get(g.group)
                if k is not None:
                    W[v.index, k] = g.weight
    W0 = W.copy()
    s = W.sum(axis=1)
    short = s < 1.0 - 1e-3
    out = dict(vertices=n, short_before=int(short.sum()), unreached_before=int((s < 1e-4).sum()), hold_used=False)
    hold = hold_of(arm)
    hold_i = dnames.index(hold) if hold in dnames else None
    if new_armature and not is_spine:
        hold = ensure_hold(rig, {g.name for g in mesh.vertex_groups} | set(taken))
        dnames = [b.name for b in arm.bones if b.use_deform]
        unread = dense is not None or W.shape[1] < len(dnames)
        if W.shape[1] < len(dnames):                      # the hold bone is a new column
            W = np.hstack([W, np.zeros((n, len(dnames) - W.shape[1]))])
            W0 = np.hstack([W0, np.zeros((n, len(dnames) - W0.shape[1]))])
        hold_i = dnames.index(hold)
        old = mesh.vertex_groups.get(hold)
        if unread and old is not None:
            # the hold group is on the mesh already (the armature had its hold bone before): its weights are replaced.
            # Unseen, they would stay on the new limb and hold it back
            for v in mesh.data.vertices:
                for g in v.groups:
                    if g.group == old.index:
                        W0[v.index, hold_i] = g.weight
        W[short, hold_i] += 1.0 - s[short]
        out["hold_used"] = True
    elif short.any():
        cand = [nm for nm in (new_deform if (new_armature and is_spine) else dnames)
                if not is_hold(nm) and nm in dnames]
        arg = _nearest_index(p[short], rig, cand)
        for k, nm in enumerate(cand):
            rows = np.nonzero(short)[0][arg == k]
            W[rows, dnames.index(nm)] += 1.0 - s[rows]
    if is_spine and not new_armature and hold_i is not None and W[:, hold_i].any():
        cand = [nm for nm in dnames if not is_hold(nm)]
        hv = np.nonzero(W[:, hold_i] > 1e-6)[0]
        arg = _nearest_index(p[hv], rig, cand)
        for k, nm in enumerate(cand):
            rows = hv[arg == k]
            W[rows, dnames.index(nm)] += W[rows, hold_i]
        W[hv, hold_i] = 0.0
        out["hold_moved_vertices"] = int(len(hv))
    # vertices that belong wholly to one bone but lie much nearer to another one (a sole left on the hips by the spine's
    # "nearest own bone" rule, before a leg existed) go to the nearer bone; the hold bone's vertices stay (they are held
    # on purpose). Only to a bone of THIS asset and only within its reach (1.6 x the mask radius): a vertex of the other
    # foot must not go to the first leg just because that is the only leg there is yet
    cand = [nm for nm in new_deform if not is_hold(nm) and nm in dnames]
    single = np.nonzero(W.max(axis=1) >= 0.99)[0]
    if len(single) and cand and reach > 0:
        own = W[single].argmax(axis=1)
        arg, dn = _nearest_index(p[single], rig, cand, with_dist=True)
        do = np.zeros(len(single))
        for k in np.unique(own):
            sel = own == k
            nm = dnames[k]
            if is_hold(nm):
                do[sel] = 0.0
                continue
            a = np.array(arg_head(rig, nm))
            ab = np.array(arg_tail(rig, nm)) - a
            t = np.clip(((p[single][sel] - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
            do[sel] = np.linalg.norm(p[single][sel] - (a + t[:, None] * ab), axis=1)
        scl = sum(rig.matrix_world.to_scale()) / 3.0
        other = np.array([cand[i] for i in arg]) != np.array([dnames[k] for k in own])
        move = (do > 0) & (dn < 0.5 * do) & (dn * scl <= reach) & other
        for j in np.nonzero(move)[0]:
            r = single[j]
            W[r, :] = 0.0
            W[r, dnames.index(cand[arg[j]])] = 1.0
        out["rehomed_single_owner_vertices"] = int(move.sum())
    # locality: a bone much farther from a vertex than the nearest bone is should not move it (a sole keeping the hips'
    # weight because the foot's falloff is thin there). Its weight goes to the other bones in proportion; the hold bone
    # is exempt.
    out["pruned_far_weights"] = _prune_far(W, p, rig, dnames, scale=sum(rig.matrix_world.to_scale()) / 3.0)
    out["seam_vertices_smoothed"] = _smooth_seams(W, mesh, dnames) if n <= SMOOTH_MAX_VERTS else 0
    if not new_armature and not is_spine and reach > 0 and new_deform:
        # an asset added later changes weights only around itself (the smoothing and the pruning above looked at the
        # whole mesh): the rest keeps what it had
        far_rows = _bone_dist(p, rig, [nm for nm in new_deform if nm in arm.bones]) > 2.5 * reach
        W[far_rows] = W0[far_rows][:, :W.shape[1]] if W0.shape[1] == W.shape[1] else W[far_rows]
    out["side_locked"] = _side_lock(W, p, _midline(mesh, co, p, rig), dnames,
                                    scale=sum(rig.matrix_world.to_scale()) / 3.0)
    locked = [nm for nm in dnames if nm in locked_groups(mesh)]
    if locked:
        _keep_locked(W, p, mesh, rig, dnames, locked)
    changed = np.nonzero(np.abs(W - W0).max(axis=1) > 1e-6)[0]
    for k in range(W.shape[1]):
        rows = changed[np.abs(W[changed, k] - W0[changed, k]) > 1e-6]
        if len(rows):
            _write_group(mesh, dnames[k], rows, W[rows, k])
    s2 = W.sum(axis=1)
    out.update(changed_vertices=int(len(changed)), sum_min=round(float(s2.min()), 4),
               sum_max=round(float(s2.max()), 4), ms=(time.perf_counter() - t0) * 1000.0)
    return out


def adopt_attached_parts(rig, sockets_out):
    """A spine built into a rig that already has assets: every bone that hangs from a socket (or the root bone) of an
    earlier asset is parented to the new socket of the same kind and side (by position when there are several).
    -> list of (bone, new parent)."""
    arm = rig.data
    new = [(n, arm.bones[n]) for n in sockets_out if n in arm.bones]
    todo = []
    for b in arm.bones:
        if "bfa_rig_attach" in b and (b.parent is None or not b.parent.name.startswith("SOCK-")):
            kind, side = b["bfa_rig_attach"], b.get("bfa_rig_attach_side", "")
            # on all fours: the socket of that side, front or hind by position
            if side.startswith(("Front.", "Hind.")):
                side = side.split(".")[1]
            cands = [(n, nb) for n, nb in new
                     if nb.get("bfa_rig_socket") == kind
                     and (not side or nb.get("bfa_rig_socket_side", "") in (side, ""))]
            if side in ("L", "R"):
                cands = [x for x in cands if x[1].get("bfa_rig_socket_side") == side] or cands
            if cands:
                best = min(cands, key=lambda x: (x[1].head_local - b.head_local).length)
                todo.append((b.name, best[0], b.parent.name if b.parent else None))
    if not todo:
        return []
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for bn, pn, _old in todo:
        eb = arm.edit_bones[bn]
        eb.parent = arm.edit_bones[pn]
        eb.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    return todo
