"""Own recipe v2: generic builder. Recipe (JSON) + landmarks -> armature, bound to the source mesh.

The builder holds no limb-specific logic. It reads:
  spec    : which parts, which recipe file each uses, how landmark names map to bones of the source rig,
            which host bone fills each socket, which mesh to bind.
  recipe  : landmarks, derived vectors (expressions), bones, pose settings, constraints, props, drivers, fits.
  patch   : optional JSON that adds/removes/changes recipe entries (used for the cost experiments).

  bforartists -b --factory-startup <rigify split file> --python build_rig.py -- \
      --spec specs/leg_single.json --switch zero|driver --out blend/x.blend [--patch p.json ...] [--name N] [--seed N]
"""
import bpy
import sys
import os
import json
import math
import copy
import random
import bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:]


def arg(name, default=None, multi=False):
    vals = []
    i = 0
    while i < len(argv):
        if argv[i] == name:
            vals.append(argv[i + 1])
            i += 1
        i += 1
    if multi:
        return vals
    return vals[0] if vals else default


SPEC = json.load(open(os.path.join(HERE, arg("--spec"))))
SWITCH = arg("--switch", "zero")           # zero = no drivers; driver = one property + drivers
OUT = arg("--out")
PATCHES = [json.load(open(os.path.join(HERE, p))) for p in arg("--patch", multi=True)]
NAME = arg("--name", SPEC.get("armature_name", "own2"))
# 7179: seed of the random ids of the rig description (fixed so a rebuild gives the same file; ids stay random-looking)
SEED = int(arg("--seed", "7179"))
assert SWITCH in ("zero", "driver")

# ------------------------------------------------------------------------------------------
# expression helpers (the only "language" in the recipe)
# ------------------------------------------------------------------------------------------


def _norm(v):
    return Vector(v).normalized()


HELP = {
    "V": lambda x, y, z: Vector((x, y, z)),
    "mid": lambda a, b: (Vector(a) + Vector(b)) / 2,
    "lerp": lambda a, b, t: Vector(a).lerp(Vector(b), t),
    "ground": lambda p: Vector((p[0], p[1], 0.0)),
    "norm": _norm,
    "dot": lambda a, b: Vector(a).dot(Vector(b)),
    "cross": lambda a, b: Vector(a).cross(Vector(b)),
    "length": lambda a: Vector(a).length,
}


def sub_names(obj, rep):
    """replace {s}, {S} in every string of a nested structure"""
    if isinstance(obj, str):
        for k, v in rep.items():
            obj = obj.replace("{%s}" % k, v)
        return obj
    if isinstance(obj, list):
        return [sub_names(o, rep) for o in obj]
    if isinstance(obj, dict):
        return {sub_names(k, rep): sub_names(v, rep) for k, v in obj.items()}
    return obj


def conv(v):
    if isinstance(v, dict) and "deg" in v:
        return math.radians(v["deg"])
    return v


# ------------------------------------------------------------------------------------------
# patches: generic edits of a recipe
# ------------------------------------------------------------------------------------------


def apply_patch(rec, patch, part_id):
    """patch keys: remove_bones, add_bones, remove_constraints [[bone,name]], add_constraints, set_bone {name:{field:val}},
    set_pose {bone:{attr:val}}, set_constraint [[bone,name,{set}]], add_props, add_drivers, add_fit, only_parts [ids]"""
    if "only_parts" in patch and part_id not in patch["only_parts"]:
        return rec
    rec = copy.deepcopy(rec)
    rb = set(patch.get("remove_bones", []))
    rec["bones"] = [b for b in rec["bones"] if b["name"] not in rb]
    rc = {tuple(x) for x in patch.get("remove_constraints", [])}
    rec["constraints"] = [c for c in rec["constraints"] if (c["bone"], c["name"]) not in rc and c["bone"] not in rb]
    rec["drivers"] = [d for d in rec.get("drivers", []) if d["bone"] not in rb]
    for n, f in patch.get("set_bone", {}).items():
        for b in rec["bones"]:
            if b["name"] == n:
                b.update(f)
    for n, f in patch.get("set_pose", {}).items():
        rec.setdefault("pose", {}).setdefault(n, {}).update(f)
    for bn, cn, st in patch.get("set_constraint", []):
        for c in rec["constraints"]:
            if c["bone"] == bn and c["name"] == cn:
                c.setdefault("set", {}).update(st)
    # 7179: a patch can change one control entry of the rig description (the parent switch adds a follow property)
    for n, f in patch.get("set_description", {}).items():
        for c_ in rec.get("description", {}).get("controls", []):
            if c_["bone"] == n:
                c_.update(f)
    rec["bones"] += patch.get("add_bones", [])
    rec["constraints"] += patch.get("add_constraints", [])
    rec.setdefault("props", []).extend(patch.get("add_props", []))
    rec.setdefault("drivers", []).extend(patch.get("add_drivers", []))
    rec.setdefault("fit", []).extend(patch.get("add_fit", []))
    return rec


# ------------------------------------------------------------------------------------------
# source file access (landmarks, mesh)
# ------------------------------------------------------------------------------------------
src_rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith(SPEC["source"]["rig_prefix"])][0]
src_mesh = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(SPEC["source"]["mesh_prefix"])][0]
metas = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith('META')]
MW = src_rig.matrix_world.copy()
SB = src_rig.data.bones


def _find_meta(n):
    for m in metas:
        if n in m.data.bones:
            return m.data.bones[n]
    raise KeyError(n)


LM_ENV = dict(HELP)
LM_ENV.update({
    "head": lambda n: Vector(SB[n].head_local), "tail": lambda n: Vector(SB[n].tail_local),
    "mhead": lambda n: Vector(_find_meta(n).head_local), "mtail": lambda n: Vector(_find_meta(n).tail_local),
})


def ev(expr, env):
    return eval(expr, {"__builtins__": {}}, env)


# ------------------------------------------------------------------------------------------
# build
# ------------------------------------------------------------------------------------------
arm = bpy.data.armatures.new(NAME)
rig = bpy.data.objects.new(NAME, arm)
coll = bpy.data.collections.new("OWN2")
bpy.context.scene.collection.children.link(coll)
coll.objects.link(rig)
rig.matrix_world = MW
bpy.context.view_layer.objects.active = rig
rig.select_set(True)

parts = []   # resolved instances
for pe in SPEC["parts"]:
    rec = json.load(open(os.path.join(HERE, pe["recipe"])))
    rep = {"s": pe.get("suffix", ""), "S": pe.get("S", "")}
    rec = sub_names(rec, rep)
    for p in PATCHES:
        rec = apply_patch(rec, sub_names(p, rep), pe["id"])
    lm = {}
    for k, expr in sub_names(pe["landmarks"], rep).items():
        lm[k] = ev(expr, LM_ENV)
    env = dict(HELP)
    env.update(lm)
    for k, expr in rec["derive"].items():
        env[k] = ev(expr, env)
    for need in rec["landmarks"]:
        assert need in lm, "missing landmark %s for part %s" % (need, pe["id"])
    parts.append({"id": pe["id"], "rec": rec, "env": env, "sockets": sub_names(pe.get("sockets", {}), rep), "rep": rep})

bpy.ops.object.mode_set(mode='EDIT')
eb = arm.edit_bones
coll_of = {}
roll_from = []
deferred = []
for P in parts:
    rec, env = P["rec"], P["env"]
    for b in rec["bones"]:
        if b.get("only") and b["only"] != SWITCH:
            continue
        if b["name"] in eb:
            if b.get("shared"):
                continue
            raise RuntimeError("duplicate bone " + b["name"])
        e = eb.new(b["name"])
        e.head, e.tail = ev(b["head"], env), ev(b["tail"], env)
        y = (e.tail - e.head).normalized()
        x = env[b.get("x", "hinge")] if b.get("x", "hinge") in env else Vector((1, 0, 0))
        z = x.cross(y)
        if z.length > 1e-6:
            e.align_roll(z.normalized())
        e.use_deform = bool(b.get("deform"))
        for k, v in b.get("set", {}).items():
            if isinstance(v, str) and v.startswith("bone:"):
                deferred.append((b["name"], k, v[5:]))     # reference to another bone, set once all exist
            else:
                setattr(e, k, conv(v))
        coll_of[b["name"]] = b.get("coll", "Controls")
        if b.get("roll_from"):
            roll_from.append((b["name"], b["roll_from"]))
    for b in rec["bones"]:
        if b["name"] not in eb or (b.get("only") and b["only"] != SWITCH):
            continue
        par = b.get("parent")
        if par and par.startswith("@"):
            par = P["sockets"].get(par[1:], "root")
        if par:
            if b.get("shared") and eb[b["name"]].parent:
                continue
            eb[b["name"]].parent = eb[par]
            eb[b["name"]].use_connect = bool(b.get("connect"))
for n, src in roll_from:
    eb[n].roll = eb[src].roll
for n, k, ref in deferred:
    setattr(eb[n], k, eb[ref])
bpy.ops.object.mode_set(mode='OBJECT')

# bone collections
cols = {}
for n, cname in coll_of.items():
    if cname not in cols:
        cols[cname] = arm.collections.new(cname)
    cols[cname].assign(arm.bones[n])
for cn in ("Deform", "Mechanism"):
    if cn in cols:
        cols[cn].is_visible = False

pb = rig.pose.bones
for p in pb:
    p.rotation_mode = 'XYZ'

# pose settings, props, constraints, drivers
for P in parts:
    rec = P["rec"]
    for bn, attrs in rec.get("pose", {}).items():
        if bn not in pb:
            continue
        for k, v in attrs.items():
            setattr(pb[bn], k, conv(v))
    for pr in rec.get("props", []):
        if pr.get("only") and pr["only"] != SWITCH:
            continue
        pb[pr["bone"]][pr["name"]] = pr["value"]
        ui = pb[pr["bone"]].id_properties_ui(pr["name"])
        if pr.get("enum"):
            # 7179: an integer property with named choices; the Custom Properties panel shows it as a dropdown
            ui.update(min=0, max=len(pr["enum"]) - 1, description=pr.get("doc", ""), items=[tuple(i) for i in pr["enum"]], default=pr["value"])
        else:
            # 7179: D9, also store the value as the UI default so "Reset to Default Value" gives IK, not 0
            ui.update(min=pr.get("min", 0.0), max=pr.get("max", 1.0), description=pr.get("doc", ""), default=pr["value"])
    for c in rec["constraints"]:
        if c.get("only") and c["only"] != SWITCH:
            continue
        if c["bone"] not in pb:
            continue
        con = pb[c["bone"]].constraints.new(c["type"])
        con.name = c["name"]
        if c.get("subtarget") is not None or c.get("targets"):
            if c["type"] != 'ARMATURE':
                con.target = rig
                con.subtarget = c["subtarget"]
        if c.get("pole_subtarget"):
            con.pole_target, con.pole_subtarget = rig, c["pole_subtarget"]
        if c["type"] == 'ARMATURE':
            for t in c["targets"]:
                tt = con.targets.new()
                tt.target, tt.subtarget, tt.weight = rig, t["subtarget"], t.get("weight", 0.0)
        for k, v in c.get("set", {}).items():
            setattr(con, k, conv(v))
        if c.get("switch"):
            con.influence = 1.0
    if SWITCH == "driver":
        for d in rec.get("drivers", []):
            if d.get("only") and d["only"] != SWITCH:
                continue
            fc = rig.driver_add('pose.bones["%s"].constraints["%s"].%s' % (d["bone"], d["constraint"], d["path"]))
            drv = fc.driver
            drv.type = d.get("type", "SUM")
            if d.get("expression"):
                drv.type = 'SCRIPTED'
                drv.expression = d["expression"]
            var = drv.variables.new()
            var.name = "v"
            var.type = 'SINGLE_PROP'
            var.targets[0].id = rig
            var.targets[0].data_path = 'pose.bones["%s"]["%s"]' % (d["prop_bone"], d["prop"])
bpy.context.view_layer.update()


# 7179: the rig description (note anim-rig-08, version 1), written from the `description` block of each recipe.
# Plain custom properties on the armature data, on bone collections (one per part) and on bones. References are random ids.
_rng, _used, ID_OF = random.Random(SEED), set(), {}


def bone_id(name):
    """id of a bone; a bone that is only referenced gets just bfa_rig_id and bfa_rig_id_name"""
    if name not in ID_OF:
        while True:
            i = _rng.randint(1, 2147483647)
            if i not in _used:
                break
        _used.add(i)
        ID_OF[name] = i
        arm.bones[name]["bfa_rig_id"] = i
        arm.bones[name]["bfa_rig_id_name"] = name
    return ID_OF[name]


def new_part_id():
    while True:
        i = _rng.randint(1, 2147483647)
        if i not in _used:
            _used.add(i)
            return i


arm["bfa_rig_version"] = 1
arm["bfa_rig_prov"] = "kit"
arm["bfa_rig_source"] = "kit"
if SPEC.get("description", {}).get("body"):
    arm["bfa_rig_body"] = bone_id(SPEC["description"]["body"])
for P in parts:
    D = P["rec"].get("description")
    if not D:
        continue
    col = arm.collections.new(D["collection"])
    pid = new_part_id()
    col["bfa_rig_id"], col["bfa_rig_id_name"], col["bfa_rig_kind"], col["bfa_rig_prov"] = pid, D["collection"], D["kind"], "kit"
    col["bfa_rig_side"] = D.get("side", "C")
    if D.get("pin"):
        col["bfa_rig_pin"] = bone_id(D["pin"])
    sw = D.get("switch")
    if sw and not (sw.get("only") and sw["only"] != SWITCH):
        col["bfa_rig_switch_bone"] = bone_id(sw["bone"])
        col["bfa_rig_switch_path"], col["bfa_rig_switch_fk"], col["bfa_rig_switch_reset"] = sw["path"], sw["fk"], sw["reset"]
    for c_ in D["controls"]:
        if c_.get("only") and c_["only"] != SWITCH:
            continue
        b = arm.bones[c_["bone"]]
        bone_id(c_["bone"])
        col.assign(b)
        b["bfa_rig_part"], b["bfa_rig_joint"], b["bfa_rig_deform"] = pid, c_["joint"], bone_id(c_["deform"])
        b["bfa_rig_index"], b["bfa_rig_takes"], b["bfa_rig_prov"] = c_["index"], c_["takes"], "kit"
        if c_.get("mode"):
            b["bfa_rig_mode"] = c_["mode"]
        if c_.get("role"):
            b["bfa_rig_role"] = c_["role"]
        if c_.get("ik_target"):       # 7179: proposed extra field (additions note, #27): the bone the IK really targets, the snap's "via" bone
            b["bfa_rig_ik_target"] = bone_id(c_["ik_target"])
        if c_.get("follow_path") and not (c_.get("follow_only") and c_["follow_only"] != SWITCH):
            b["bfa_rig_follow_bone"], b["bfa_rig_follow_path"] = bone_id(c_["bone"]), c_["follow_path"]

# fits (pole angle)
def fit_pole(P, f):
    con = pb[f["bone"]].constraints[f["constraint"]]
    env = P["env"]
    targets = [(pb[b], end, env[lmk]) for b, end, lmk in f["match"]]
    # all constraint influences that would disturb the check stay as they are; only IK chain bones are read

    def err():
        bpy.context.view_layer.update()
        return sum((getattr(p, end) - pt).length for p, end, pt in targets)
    best = (1e9, 0.0)
    for deg in range(-180, 180, 2):
        con.pole_angle = math.radians(deg)
        e = err()
        if e < best[0]:
            best = (e, deg)
    for step in (0.5, 0.1, 0.02):
        base = best[1]
        for k in range(-25, 26):
            deg = base + k * step
            con.pole_angle = math.radians(deg)
            e = err()
            if e < best[0]:
                best = (e, deg)
    con.pole_angle = math.radians(best[1])
    return best[1], err() * 1000


report = {"switch": SWITCH, "fits": []}
for P in parts:
    for f in P["rec"].get("fit", []):
        if f["kind"] == "pole_angle" and f["bone"] in pb:
            deg, e = fit_pole(P, f)
            report["fits"].append({"part": P["id"], "bone": f["bone"], "pole_angle_deg": round(deg, 3), "rest_error_mm": round(e, 5)})

# ------------------------------------------------------------------------------------------
# mesh
# ------------------------------------------------------------------------------------------
M = SPEC["mesh"]
bm = bmesh.new()
bm.from_mesh(src_mesh.data)
bmesh.ops.transform(bm, matrix=src_mesh.matrix_world, verts=bm.verts)
if M["mode"] == "cut":
    gidx = {src_mesh.vertex_groups[n].index for n in M["groups"] if n in src_mesh.vertex_groups}
    keep = set()
    for v in src_mesh.data.vertices:
        w = sum(g.weight for g in v.groups if g.group in gidx)
        if w >= M.get("threshold", 0.5):
            keep.add(v.index)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context='VERTS')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
# 7179: F9 fix. The copy kept the source rig's deform-weight layer; automatic weights only overwrite the groups they
# make, so stale entries (and a new vertex group starting non-empty) stayed behind. Drop the layer before the bind.
for _l in list(bm.verts.layers.deform):
    bm.verts.layers.deform.remove(_l)
me = bpy.data.meshes.new(NAME + " mesh")
bm.to_mesh(me)
bm.free()
mo = bpy.data.objects.new(NAME + " mesh", me)
coll.objects.link(mo)
for o in bpy.context.view_layer.objects:
    o.select_set(False)
mo.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[mo, rig], selected_editable_objects=[mo, rig]):
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
# same modifier setup as the engine files: Armature (as made by the bind, Preserve Volume as in source) then the others
for m in src_mesh.modifiers:
    if m.type == 'ARMATURE':
        am = [x for x in mo.modifiers if x.type == 'ARMATURE'][0]
        am.use_deform_preserve_volume = m.use_deform_preserve_volume
        am.use_vertex_groups, am.use_bone_envelopes = m.use_vertex_groups, m.use_bone_envelopes
        am.show_viewport, am.show_render = m.show_viewport, m.show_render
        continue
    n = mo.modifiers.new(m.name, m.type)
    for prop in m.bl_rna.properties:
        k = prop.identifier
        if prop.is_readonly or k in ("name", "type", "is_override_data", "persistent_uid"):
            continue
        try:
            setattr(n, k, getattr(m, k))
        except Exception:
            pass
for p in me.polygons:
    pass
report["mesh"] = {"vertices": len(me.vertices), "vertex_groups": len(mo.vertex_groups),
                  "modifiers": [(m.name, m.type, m.show_viewport, getattr(m, "levels", None)) for m in mo.modifiers],
                  "unweighted_vertices": sum(1 for v in me.vertices if not any(g.weight > 0 for g in v.groups))}

# remove everything from the source file
for o in list(bpy.data.objects):
    if o not in (rig, mo):
        bpy.data.objects.remove(o, do_unlink=True)
for t in list(bpy.data.texts):
    bpy.data.texts.remove(t)
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
for c_ in list(bpy.data.collections):
    if c_ is not coll:
        bpy.data.collections.remove(c_)
for _ in range(3):
    bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.context.view_layer.update()

# rest check: every deform bone against its rest position
mx = 0.0
for b in arm.bones:
    if b.use_deform:
        m = rig.pose.bones[b.name].matrix
        mx = max(mx, (m.translation - b.matrix_local.translation).length)
        mx = max(mx, (rig.pose.bones[b.name].tail - b.tail_local).length)
report["deform_rest_error_mm"] = round(mx * 1000, 5)
report["bones"] = len(arm.bones)
report["deform_bones"] = sum(1 for b in arm.bones if b.use_deform)
report["constraints"] = sum(len(p.constraints) for p in pb)
report["drivers"] = len(rig.animation_data.drivers) if rig.animation_data else 0
report["parts"] = [P["id"] for P in parts]
report["description_ids"] = len(ID_OF)
print("BUILD_REPORT", json.dumps(report))
json.dump(report, open(OUT.replace(".blend", ".build.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
