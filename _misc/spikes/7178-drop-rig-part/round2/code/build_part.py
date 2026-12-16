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


def _ev(expr, env):
    return eval(expr, {"__builtins__": {}}, env)


def load_recipe(variant):
    return json.load(open(os.path.join(RECIPES, variant + ".json")))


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
               switch="driver", mask_radius=None, name=None):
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
            if cname in ("Deform", "Mechanism"):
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
    if new_armature and "bfa_rig_body" not in arm and "root" in arm.bones:
        arm["bfa_rig_body"] = bone_id("root")                  # 7178v2 (review): anim-rig-08 marks the body bone as required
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
        report["bind"] = bind_mesh(mesh, rig, deform_new, new_armature, mask_radius if mask_radius else 0.05)
    report["ms"] = (time.perf_counter() - t_start) * 1000.0
    report["armature"] = rig.name
    return report


def _is_bound(mesh, rig):
    return any(m.type == 'ARMATURE' and m.object == rig for m in mesh.modifiers)


WHOLE_SIZE_RATIO = 2.8      # 7178v2 (review): ... or the mesh's bounding box diagonal is under this x the length of the new deform bones (a limb mesh, not a body)
WHOLE_FRACTION = 0.7        # 7178v2 (review): a new armature binds the whole mesh only when the part's region already covers this share of it


def _nearest_bone(p, segs):
    return min(segs, key=lambda sg: (p - (sg[1] + (sg[2] - sg[1]) * max(0.0, min(1.0, (p - sg[1]).dot(sg[2] - sg[1]) / max((sg[2] - sg[1]).length_squared, 1e-12))))).length)[0]


def _region_mask(mesh, rig, new_deform, r1):
    """per vertex: 1 within r1 of the new bones, falling to 0 at 1.6 x r1 (distance to the bone segments, rig space)"""
    Mi = rig.matrix_world.inverted() @ mesh.matrix_world
    sc = rig.matrix_world.to_scale().x            # rig space -> metres (the rig stands in the mesh's frame, which may be scaled)
    segs = [(Vector(rig.data.bones[n].head_local), Vector(rig.data.bones[n].tail_local)) for n in new_deform]
    r2 = 1.6 * r1
    out = []
    for v in mesh.data.vertices:
        p = Mi @ v.co
        d = 1e9
        for a, b in segs:
            ab = b - a
            tt = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
            d = min(d, (p - (a + ab * tt)).length)
        d *= sc
        out.append(1.0 if d <= r1 else (max(0.0, (r2 - d) / (r2 - r1)) if d < r2 else 0.0))
    return out


def _heat_weights(mesh, rig, new_deform):
    """automatic weights of the new deform bones alone, computed on a temporary armature and a copy of the mesh: [{bone: weight}] per vertex"""
    ctx = bpy.context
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
    try:
        with ctx.temp_override(active_object=tmp_rig, object=tmp_rig, selected_objects=[tmp_mo, tmp_rig], selected_editable_objects=[tmp_mo, tmp_rig]):
            bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        gname = {g.index: g.name for g in tmp_mo.vertex_groups}
        newW = [dict((gname[g.group], g.weight) for g in v.groups if g.weight > 1e-4) for v in tmp_me.vertices]
    finally:
        bpy.data.objects.remove(tmp_mo)
        bpy.data.objects.remove(tmp_rig)
        bpy.data.meshes.remove(tmp_me)
        bpy.data.armatures.remove(tmp_arm)
    return newW


def bind_mesh(mesh, rig, new_deform, new_armature, mask_radius):
    """7178v2: automatic weights for the new deform bones alone (computed on a temporary armature and a copy of the mesh), blended into
    the mesh within mask_radius of the new bones (full inside, falling to nothing at 1.6 x). Vertices outside stay as they were: with an
    armature the mesh is already bound to, they keep their weights (and the old weights inside are scaled down by what the new bones
    take); with a NEW armature (review: a whole body bound to one arm moved with it) they stay unweighted and still. Exception: when
    the region already covers WHOLE_FRACTION of a mesh that gets a new armature, or the mesh is no bigger than WHOLE_SIZE_RATIO x the new
    bones (the mesh is the limb, a sculpted arm), the whole mesh is bound with automatic weights as before."""
    ctx = bpy.context
    info = {}
    t = time.perf_counter()
    mask = _region_mask(mesh, rig, new_deform, mask_radius)
    nv = len(mask)
    frac = sum(1 for m in mask if m > 0.0) / max(nv, 1)
    segs = [(n, Vector(rig.data.bones[n].head_local), Vector(rig.data.bones[n].tail_local)) for n in new_deform]
    Mi = rig.matrix_world.inverted() @ mesh.matrix_world
    bound = _is_bound(mesh, rig)
    limb_len = rig.matrix_world.to_scale().x * sum((Vector(rig.data.bones[n].tail_local) - Vector(rig.data.bones[n].head_local)).length for n in new_deform)
    diag = mesh.dimensions.length
    whole = frac >= WHOLE_FRACTION or diag < WHOLE_SIZE_RATIO * limb_len
    if (new_armature or not bound) and whole:
        for o in ctx.view_layer.objects:
            o.select_set(False)
        mesh.select_set(True)
        rig.select_set(True)
        ctx.view_layer.objects.active = rig
        with ctx.temp_override(active_object=rig, object=rig, selected_objects=[mesh, rig], selected_editable_objects=[mesh, rig]):
            bpy.ops.object.parent_set(type='ARMATURE_AUTO')
        info.update(mode="whole mesh (the part's region covers %.0f %% of it; mesh diagonal %.2f m, new bones %.2f m long)" % (frac * 100, diag, limb_len), ms=(time.perf_counter() - t) * 1000.0)
        # bone heat fails on parts of a bad mesh (open or self-touching surfaces) and leaves vertices without any weight;
        # those take the nearest new deform bone with weight 1, so the whole mesh follows the part
        fixed = 0
        for v in mesh.data.vertices:
            if any(g.weight > 0.0 for g in v.groups):
                continue
            best = _nearest_bone(Mi @ v.co, segs)
            if best not in mesh.vertex_groups:
                mesh.vertex_groups.new(name=best)
            mesh.vertex_groups[best].add([v.index], 1.0, 'REPLACE')
            fixed += 1
        info["vertices_without_heat_weights_fixed"] = fixed
        return info
    if not bound:
        for o in ctx.view_layer.objects:
            o.select_set(False)
        mesh.select_set(True)
        rig.select_set(True)
        ctx.view_layer.objects.active = rig
        with ctx.temp_override(active_object=rig, object=rig, selected_objects=[mesh, rig], selected_editable_objects=[mesh, rig]):
            bpy.ops.object.parent_set(type='ARMATURE_NAME')         # the modifier and empty groups: no weights yet
    newW = _heat_weights(mesh, rig, new_deform)
    for n in new_deform:
        if n not in mesh.vertex_groups:
            mesh.vertex_groups.new(name=n)
    changed = fixed = 0
    undo_weights = {}
    for v in mesh.data.vertices:
        m = mask[v.index]
        if m <= 0.0:
            continue
        old = [(g.group, g.weight) for g in v.groups]
        nw = newW[v.index]
        if not nw:
            nw = {_nearest_bone(Mi @ v.co, segs): 1.0}           # bone heat gave this vertex nothing: the nearest new bone
            fixed += 1
        took = min(1.0, m * sum(nw.values()))
        for gi, gw in old:                                       # scale the old weights down by what the new bones take
            if mesh.vertex_groups[gi].name not in new_deform:
                mesh.vertex_groups[gi].add([v.index], gw * (1.0 - took), 'REPLACE')
        for n, w in nw.items():
            mesh.vertex_groups[n].add([v.index], w * m, 'REPLACE')
        changed += 1
    info.update(mode="region (new bones only, blended; the rest of the mesh is untouched)", vertices_changed=changed, vertices=nv, region_share=round(frac, 4),
                vertices_without_heat_weights_fixed=fixed, size_ratio=round(diag / max(limb_len, 1e-9), 2), ms=(time.perf_counter() - t) * 1000.0)
    return info
