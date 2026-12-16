# SPDX-License-Identifier: GPL-2.0-or-later
"""Build one rig part into a scene (round 2 of #7178; the #7179 builder turned from a script into a function).

build_part(recipe, landmarks, ...) adds the bones of a part (recipe JSON) to an existing armature, or to a new armature at the
mesh's frame, and writes pose settings, constraints, properties, drivers, the rig description (note anim-rig-08, version 1) and
the part's own sockets. It binds the mesh: a new armature gets automatic weights for the whole mesh; a part added to an armature
the mesh is already bound to gets automatic weights for its own deform bones only, blended in around the part so the weights of
the rest of the body stay.

The builder holds no limb-specific logic: names, parents, roles and sockets all come from the recipe. Changes against the #7179
builder are marked `# 7178v2:`.
"""
import bpy
import os
import json
import math
import copy
import random
import time
import numpy as np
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


import ast
import operator

_BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _ev(expr, env):
    """Recipe expressions come from a part asset's custom properties, i.e. from a file that may not be ours. They are parsed with the
    ast module and only numbers, names from `env`, + - * /, unary minus and calls of names in `env` (the vector helpers) are
    evaluated; anything else raises. (Round 3 review: an empty __builtins__ eval is not a sandbox.)"""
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
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in env and callable(env[n.func.id]) and not n.keywords:
            return env[n.func.id](*[run(a) for a in n.args])
        raise ValueError("recipe expression not allowed: %s" % ast.dump(n)[:80])
    return run(ast.parse(expr.strip(), mode="eval"))


def load_recipe(variant):
    with open(os.path.join(RECIPES, variant + ".json")) as fh:
        return json.load(fh)


def _unique_suffix(arm, rec, s, S):
    """7178v2: a second arm on the first arm's wrist, or two arms on one side, must not collide with existing bone names"""
    names = [b["name"] for b in rec["bones"] if not b.get("shared")]
    k = 0
    while True:
        s2, S2 = (s, S) if k == 0 else (s + ".%03d" % k, S + ".%03d" % k)
        if not any(n.replace("{s}", s2) in arm.bones for n in names):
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


def build_part(recipe=None, landmarks=None, *, armature=None, socket_bone=None, side="L", mesh=None, variant="arm", seed=None,
               switch="driver", mask_radius=None, name=None, region=None, bind_mode="auto", proxy=None):
    """-> report dict. landmarks: {name: world position} for the landmarks the recipe names.
    armature: an existing armature object to add to (Edit Mode on it); None = a new armature at the mesh's frame.
    socket_bone: name of the bone the root bones are parented to (the socket); None = the recipe's shared root bone.
    mesh: the object to bind (None = no binding). mask_radius: metres; with an armature the mesh is already bound to, the new
    weights are blended in within this distance of the new bones (None = 0.05)."""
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
            rig.matrix_world = mesh.matrix_world.copy()        # the rig stands in the mesh's frame: the mesh's local space is the rig's
    else:
        rig = armature
        arm = rig.data
    for o in ctx.view_layer.objects:
        o.select_set(False)
    ctx.view_layer.objects.active = rig
    rig.select_set(True)
    W2L = rig.matrix_world.inverted()
    s0, S0 = {"L": (".L", "L"), "R": (".R", "R"), "C": ("", "C")}.get(side, (".L", "L"))
    s, S = _unique_suffix(arm, rec, s0, S0)
    rec = _sub(rec, {"s": s, "S": S})
    lm = {k: W2L @ Vector(v) for k, v in landmarks.items()}
    env = dict(HELP)
    env.update(lm)
    for k, expr in rec["derive"].items():
        env[k] = _ev(expr, env)
    for need in rec["landmarks"]:
        assert need in lm, "missing landmark %s for part %s" % (need, rec["part"])
    first_new = len(arm.bones)
    before = set(b.name for b in arm.bones)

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
            raise RuntimeError("duplicate bone " + b["name"])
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
    # 7178v2: the recipe's "@socket" parents go to the socket bone the part was dropped on (else to the shared root bone)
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
    cols = {c.name: c for c in arm.collections_all}
    for n, cname in coll_of.items():
        if cname not in cols:
            cols[cname] = arm.collections.new(cname)
            if cname in ("Deform", "Mechanism", "Sockets"):          # round 4: the spine's socket bones are not controls: hidden like Deform and Mechanism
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
            ui.update(min=0, max=len(pr["enum"]) - 1, description=pr.get("doc", ""), items=[tuple(i) for i in pr["enum"]], default=pr["value"])
        else:
            ui.update(min=pr.get("min", 0.0), max=pr.get("max", 1.0), description=pr.get("doc", ""), default=pr["value"])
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

    # --- the rig description (anim-rig-08 version 1) ---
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
            part_collection["bfa_rig_plug"] = D["plug"]           # 7178v2: proposed, the socket kind this part plugs into
        if D.get("pin"):
            part_collection["bfa_rig_pin"] = bone_id(D["pin"])
        if D.get("body") and "bfa_rig_body" not in arm:
            arm["bfa_rig_body"] = bone_id(D["body"])          # round 4: the spine's hips bone is the character's body bone (note anim-rig-08)
        sw = D.get("switch")
        if sw and not (sw.get("only") and sw["only"] != switch):
            part_collection["bfa_rig_switch_bone"] = bone_id(sw["bone"])
            part_collection["bfa_rig_switch_path"], part_collection["bfa_rig_switch_fk"], part_collection["bfa_rig_switch_reset"] = sw["path"], sw["fk"], sw["reset"]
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
    # 7178v2: the part's own sockets (kind and a point offset from the bone's head, in the bone's rest space)
    sockets_out = []
    for so in rec.get("sockets_out", []):
        if so["bone"] in arm.bones:
            arm.bones[so["bone"]]["bfa_rig_socket"] = so["kind"]
            arm.bones[so["bone"]]["bfa_rig_socket_offset"] = list(so.get("offset", [0, 0, 0]))
            if so.get("side"):
                arm.bones[so["bone"]]["bfa_rig_socket_side"] = so["side"]        # round 4: L / R / C, read by the drop to name the side of a part plugged in
            if so.get("dir"):
                arm.bones[so["bone"]]["bfa_rig_socket_dir"] = list(so["dir"])     # round 4: where a part dropped on this socket with no mesh under it points
            sockets_out.append(so["bone"])

    # --- fits (pole angle) ---
    report = {"part": rec["part"], "variant": variant, "suffix": s, "new_armature": new_armature, "fits": []}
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
            report["fits"].append({"bone": f["bone"], "pole_angle_deg": round(best[1], 3), "rest_error_mm": round(err() * 1000, 5)})

    # --- bind the mesh ---
    deform_new = [n for n in made if arm.bones[n].use_deform]
    report["bones"] = made
    report["deform_bones"] = deform_new
    report["sockets_out"] = sockets_out
    report["part_collection"] = part_collection.name if part_collection else None
    if mesh is not None and deform_new:
        if bind_mode == "proxy" and proxy is not None:
            report["bind"] = bind_via_proxy(mesh, rig, deform_new, new_armature, mask_radius if mask_radius else 0.05, region, proxy)
        else:
            report["bind"] = bind_mesh(mesh, rig, deform_new, new_armature, mask_radius if mask_radius else 0.05, region)
    report["ms"] = (time.perf_counter() - t_start) * 1000.0
    report["armature"] = rig.name
    return report


def _is_bound(mesh, rig):
    return any(m.type == 'ARMATURE' and m.object == rig for m in mesh.modifiers)


def bind_mesh(mesh, rig, new_deform, new_armature, mask_radius, region=None):
    """7178v2: a new armature: automatic weights for the whole mesh. An armature the mesh is bound to: automatic weights computed
    for the new deform bones alone (on a temporary copy), blended into the mesh within mask_radius of the new bones (full inside,
    falling to nothing at 1.6 x), and the old weights scaled down by what the new bones took, so the rest of the body keeps its weights."""
    ctx = bpy.context
    info = {}
    sc = sum(rig.matrix_world.to_scale()) / 3.0       # BFA round 3: rig-local distances to metres (the sculpted arm object is scaled 0.46)
    if new_armature or not _is_bound(mesh, rig):
        for o in ctx.view_layer.objects:
            o.select_set(False)
        mesh.select_set(True)
        rig.select_set(True)
        ctx.view_layer.objects.active = rig
        t = time.perf_counter()
        with ctx.temp_override(active_object=rig, object=rig, selected_objects=[mesh, rig], selected_editable_objects=[mesh, rig]):
            bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        info.update(mode="whole mesh", ms=(time.perf_counter() - t) * 1000.0)
        # 7178v2: bone heat fails on parts of a bad mesh (open or self-touching surfaces) and leaves vertices without any weight;
        # those take the nearest new deform bone with weight 1, so the whole mesh follows the part
        segs = [(n, Vector(rig.data.bones[n].head_local), Vector(rig.data.bones[n].tail_local)) for n in new_deform]
        Mi = rig.matrix_world.inverted() @ mesh.matrix_world
        fixed = 0
        # review patch: only the new bones' groups count; the user's own groups (masks, pins) say nothing about the bind
        bone_groups = {mesh.vertex_groups[n].index for n in new_deform if n in mesh.vertex_groups}
        for v in mesh.data.vertices:
            if any(g.weight > 0.0 and g.group in bone_groups for g in v.groups):
                continue
            p = Mi @ v.co
            best = min(segs, key=lambda sg: (p - (sg[1] + (sg[2] - sg[1]) * max(0.0, min(1.0, (p - sg[1]).dot(sg[2] - sg[1]) / max((sg[2] - sg[1]).length_squared, 1e-12))))).length)
            if best[0] not in mesh.vertex_groups:
                mesh.vertex_groups.new(name=best[0])
            mesh.vertex_groups[best[0]].add([v.index], 1.0, 'REPLACE')
            fixed += 1
        info["vertices_without_heat_weights_fixed"] = fixed
        if new_armature and mask_radius:
            # BFA round 3 (#7178): a new armature must not take the whole body along. Weights fall off from full inside mask_radius of the
            # new bones to nothing at 1.6 x; vertices beyond have no weight and stay still (the body keeps its place when the arm moves).
            # `region` (the limb patch the finder grew, one bool per vertex) keeps full weight whatever the distance: a limb mesh with thick parts
            # (the sculpted arm) is bound whole.
            Mi2 = rig.matrix_world.inverted() @ mesh.matrix_world
            segs2 = [(Vector(rig.data.bones[n].head_local), Vector(rig.data.bones[n].tail_local)) for n in new_deform]
            r1, r2 = mask_radius, 1.6 * mask_radius
            unweighted = 0
            # review patch: the falloff touches only the new bones' groups; the user's own vertex groups were removed on every far vertex
            bone_groups = {mesh.vertex_groups[n].index for n in new_deform if n in mesh.vertex_groups}
            for v in mesh.data.vertices:
                p = Mi2 @ v.co
                d = 1e9
                for a, b in segs2:
                    ab = b - a
                    tt = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
                    d = min(d, (p - (a + ab * tt)).length)
                d *= sc
                m = 1.0 if (d <= r1 or (region is not None and region[v.index])) else (max(0.0, (r2 - d) / (r2 - r1)) if d < r2 else 0.0)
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
            # review patch: the report said "mesh bound (whole mesh)" while only the part's neighbourhood keeps weights
            info["mode"] = "around the part: %d of %d vertices" % (len(mesh.data.vertices) - unweighted, len(mesh.data.vertices))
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
    with ctx.temp_override(active_object=tmp_rig, object=tmp_rig, selected_objects=[tmp_mo, tmp_rig], selected_editable_objects=[tmp_mo, tmp_rig]):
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
    m_all = _mask(mesh, rig, new_deform, mask_radius, None, share=True)         # round 4: numpy, and shared with the rig's other deform bones by who is nearer
    for v in mesh.data.vertices:
        m = float(m_all[v.index])
        if m <= 0.0 or not newW[v.index]:
            continue
        took = min(1.0, m * sum(newW[v.index].values()))
        for gi, gw in [(g.group, g.weight) for g in v.groups]:       # scale the old weights down by what the new bones take
            if mesh.vertex_groups[gi].name not in new_deform:
                mesh.vertex_groups[gi].add([v.index], gw * (1.0 - took), 'REPLACE')
        for n, w in newW[v.index].items():
            mesh.vertex_groups[n].add([v.index], w * m, 'REPLACE')
        changed += 1
    info.update(mode="new bones only, blended", vertices_changed=changed, vertices=nv, ms=(time.perf_counter() - t) * 1000.0)
    return info


# ----------------------------------------------------------------------------------------------------------- round 4: bind from the proxy
BIND_PROXY_MIN_VERTS = 40000        # a mesh with more vertices than this is bound from its proxy (build_from_state); tests force it on small meshes
WEIGHT_STEPS = 64                   # weights are written in steps of 1/64 (one vertex-group call per step and group instead of one per vertex)


def _bone_dist(p, rig, names):
    """distance (rig-local metres times the rig's scale) of every point p (n x 3, rig local) to the nearest of the named bones"""
    d = np.full(len(p), np.inf)
    for nm in names:
        a = np.array(rig.data.bones[nm].head_local)
        ab = np.array(rig.data.bones[nm].tail_local) - a
        t = np.clip(((p - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        d = np.minimum(d, np.linalg.norm(p - (a + t[:, None] * ab), axis=1))
    return d * (sum(rig.matrix_world.to_scale()) / 3.0)


def _mask(mesh, rig, new_deform, mask_radius, region, share=False):
    """per vertex of `mesh` (original coordinates) the factor m in [0, 1]: 1 within mask_radius of the new deform bones (or inside `region`, a bool
    array), falling to 0 at 1.6 x mask_radius (distances in metres: the rig's scale is applied). numpy.
    share (round 4, a part added to a rig that already has deform bones): the factor is also scaled by who is nearer, the new bones or the rig's other deform
    bones: 1 where the new bones are nearer by at least mask_radius, 0.5 where equally near, 0 where the others are nearer by that much. Without it the part
    built LAST takes the weights of the neighbourhood both parts reach (the inner thighs of two legs that touch: the first leg kept half its vertices)."""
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
            m = m * np.clip(0.5 + (_bone_dist(p, rig, others) - d) / (2.0 * r1), 0.0, 1.0)
    if region is not None:
        m[region] = 1.0
    return m


def _set_weights(mesh, gname, idx, w):
    """write weights w (float array) at vertex indices idx into group gname, in steps of 1/WEIGHT_STEPS: one call per distinct step"""
    vg = mesh.vertex_groups[gname] if gname in mesh.vertex_groups else mesh.vertex_groups.new(name=gname)
    q = np.rint(np.clip(w, 0.0, 1.0) * WEIGHT_STEPS).astype(int)
    for k in np.unique(q):
        if k > 0:
            vg.add(idx[q == k].tolist(), float(k) / WEIGHT_STEPS, 'REPLACE')


def bind_via_proxy(mesh, rig, new_deform, new_armature, mask_radius, region, proxy):
    """Round 4: automatic (bone heat) weights computed on the PROXY mesh (watertight, a few thousand vertices: 100 to 200 ms instead of 20 s on a
    198k-vertex mesh) and written to the real mesh at the nearest proxy vertex. The same falloff as bind_mesh (full within mask_radius of the new
    bones or inside the part's patch, nothing beyond 1.6 x); on an armature the mesh is already bound to, the old weights are scaled down by what
    the new bones took. proxy = dict(co, tris, nn (real vertex -> nearest proxy vertex index)). Returns the same kind of info dict as bind_mesh."""
    ctx = bpy.context
    t0 = time.perf_counter()
    co, tris, nn = proxy["co"], proxy["tris"], proxy["nn"]
    info = {}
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
    with ctx.temp_override(active_object=tmp_rig, object=tmp_rig, selected_objects=[po, tmp_rig], selected_editable_objects=[po, tmp_rig]):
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
    # bone heat fails on some meshes ("failed to find solution": the light biped's proxy, all five bones) and leaves vertices without weight: those take the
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
        with ctx.temp_override(active_object=rig, object=rig, selected_objects=[mesh, rig], selected_editable_objects=[mesh, rig]):
            bpy.ops.object.parent_set(type='ARMATURE_NAME')        # the Armature modifier, the parent and empty groups: the weights come from below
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
        # the old weights give way to what the new bones took (the rest of the body keeps its weights)
        new_g = {mesh.vertex_groups[n].index for n in names if n in mesh.vertex_groups}
        idx = np.nonzero(took > 0)[0]
        for vi in idx.tolist():
            tk = float(took[vi])
            for g in [(g.group, g.weight) for g in mesh.data.vertices[vi].groups if g.group not in new_g]:
                mesh.vertex_groups[g[0]].add([vi], g[1] * (1.0 - tk), 'REPLACE')
    info.update(mode="from proxy (%d vertices): %d of %d real vertices weighted" % (len(co), changed, len(m)), vertices_changed=changed, vertices=len(m),
                heat_ms=heat_ms, ms=(time.perf_counter() - t0) * 1000.0)
    return info
