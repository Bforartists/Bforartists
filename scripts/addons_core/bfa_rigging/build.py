# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Builds one armature asset from a recipe (the JSON files in recipes/, or a dict of the same shape).

build_part() adds the bones of the recipe to an existing armature, or to a new one, and writes the pose settings,
constraints, custom properties, drivers, the rig description and the asset's own sockets. It holds no limb-specific
logic: names, parents, roles and sockets all come from the recipe. rebuild_part() moves the bones of a built asset to
new landmarks, in place. refit.py, which copies an asset's own armature, writes the same data through this module.
Binding a mesh to the new bones is not part of the add-on yet: a `mesh` only gives the new armature its frame.
"""
import ast
import copy
import json
import math
import operator
import os
import random
import time

import bpy
import numpy as np
from bpy.app.translations import pgettext_rpt as rpt_
from mathutils import Vector, Matrix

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
    proxy, mask_radius (metres) and fresh_skin are for binding the mesh and have no effect yet. frame = the world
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
    if False:          # BFA - slice 7 (#7201): if mesh is not None and deform_new:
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


BIND_PROXY_MIN_VERTS = 40000        # a mesh with more vertices than this is bound from its proxy
# weights are written in steps of 1/64 (one vertex-group call per step and group instead of one per vertex)
WEIGHT_STEPS = 64


DILATE_HOPS = 14


def _set_weights(mesh, gname, idx, w):
    """write weights w (float array) at vertex indices idx into group gname, in steps of 1/WEIGHT_STEPS: one call per
    distinct step"""
    vg = mesh.vertex_groups[gname] if gname in mesh.vertex_groups else mesh.vertex_groups.new(name=gname)
    q = np.rint(np.clip(w, 0.0, 1.0) * WEIGHT_STEPS).astype(int)
    for k in np.unique(q):
        if k > 0:
            vg.add(idx[q == k].tolist(), float(k) / WEIGHT_STEPS, 'REPLACE')


# --------------------------------------------------------------------------------------------- weights that sum to 1
# The Armature modifier divides by the total weight of a vertex, so a vertex with 0.04 of one bone moves FULLY with it,
# and a vertex with no weight does not move at all: both tear the mesh when a control is posed. What an asset does not
# take of a vertex therefore has to belong to somebody: the hold bone, a deform bone that never moves.
HOLD = "DEF-hold"


def ensure_hold(rig):
    """the hold bone: a deform bone at the rig's origin that is never posed and has no parent. Created once per rig
    (Edit Mode on the rig)."""
    arm = rig.data
    if HOLD in arm.bones:
        return HOLD
    ctx = bpy.context
    ctx.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    e = arm.edit_bones.new(HOLD)
    e.head, e.tail = Vector((0, 0, 0)), Vector((0, 0.05, 0))
    e.use_deform = True
    bpy.ops.object.mode_set(mode='OBJECT')
    col = arm.collections_all.get("Mechanism")
    if col is None:
        col = arm.collections.new("Mechanism")
        col[MADE] = 1
    col.is_visible = False
    col.assign(arm.bones[HOLD])
    return HOLD


PRUNE_K, PRUNE_SLACK = 4.0, 0.10
SMOOTH_MAX_VERTS, SMOOTH_ITER, SMOOTH_HOPS = 60000, 30, 5
# metres either side of the midline where a vertex may carry the weights of both sides' bones
SIDE_MARGIN = 0.04


def arg_head(rig, nm):
    return rig.data.bones[nm].head_local


def arg_tail(rig, nm):
    return rig.data.bones[nm].tail_local


def _write_group(mesh, gname, idx, w):
    """set the weight of group gname at vertex indices idx to w (a weight of 0 removes the vertex from the group).
    Exact per vertex up to 20,000 vertices, in steps otherwise."""
    vg = mesh.vertex_groups[gname] if gname in mesh.vertex_groups else mesh.vertex_groups.new(name=gname)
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
