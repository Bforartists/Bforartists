"""Builds one test subject as a .blend (empty scene, plain armature, mesh, armature modifier, no constraints, no drivers).
usage: -- <A|B|C1|C2|C3|C4>   writes blends/<subject>.blend and results/build_<subject>.json"""
import bpy, bmesh, sys, json, math
import numpy as np
from mathutils import Vector, Matrix
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/")
subj = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def make_armature(name, specs):
    """specs: list of dict(name,parent,head,tail,roll or matrix,connect,rotation_mode); parents before children"""
    ad = bpy.data.armatures.new(name); ob = bpy.data.objects.new(name, ad); scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = ad.edit_bones
    for s in specs:
        b = eb.new(s["name"]); b.head = s["head"]; b.tail = s["tail"]
        if "matrix" in s:
            M3 = Matrix(s["matrix"]).to_3x3()
            _, roll = bpy.types.Bone.AxisRollFromMatrix(M3, axis=(Vector(s["tail"]) - Vector(s["head"])).normalized())
            b.roll = roll
        else: b.roll = s.get("roll", 0.0)
        b.use_deform = True
    for s in specs:
        if s.get("parent"):
            b = eb[s["name"]]; b.parent = eb[s["parent"]]; b.use_connect = bool(s.get("connect", False)) and (Vector(s["head"]) - eb[s["parent"]].tail).length < 1e-6
    bpy.ops.object.mode_set(mode='OBJECT')
    for s in specs: ob.pose.bones[s["name"]].rotation_mode = s.get("rotation_mode", "QUATERNION")
    return ob

def make_mesh(name, co, faces):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(c) for c in co], [], [tuple(f) for f in faces]); me.update()
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob); return ob

def tube(points, radius, sides=12, per_seg=1):
    """points: polyline (list of 3-vectors, dense). Returns (co, faces) with end caps"""
    P = [Vector(p) for p in points]; n = len(P); co = []; faces = []
    for i in range(n):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized(); v = t.cross(u).normalized()
        for k in range(sides):
            a = 2 * math.pi * k / sides; co.append(P[i] + radius * (math.cos(a) * u + math.sin(a) * v))
    for i in range(n - 1):
        for k in range(sides):
            a = i * sides + k; b = i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    for end, rev in ((0, True), (n - 1, False)):
        c = len(co); co.append(P[end]); base = end * sides
        for k in range(sides):
            a = base + k; b = base + (k + 1) % sides
            faces.append((c, b, a) if rev else (c, a, b))
    return co, faces

def join(parts):
    co = []; faces = []
    for c, f in parts:
        o = len(co); co += [tuple(x) for x in c]; faces += [tuple(i + o for i in fc) for fc in f]
    return co, faces

def densify(a, b, n):
    a = Vector(a); b = Vector(b); return [a.lerp(b, i / n) for i in range(n + 1)]

def chain_path(joints, per_bone=6):
    pts = []
    for i in range(len(joints) - 1):
        seg = densify(joints[i], joints[i + 1], per_bone)
        pts += seg if i == 0 else seg[1:]
    return pts

def auto_bind(arm, mesh):
    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')

info = dict(subject=subj)
if subj in ("A", "B"):
    src = json.load(open(W + "blends/src_%s.json" % ("mixamo" if subj == "A" else "meta")))
    specs = [dict(name=b["name"], parent=b["parent"], head=b["head"], tail=b["tail"], matrix=b["matrix"], connect=b["connect"], rotation_mode=b["rotation_mode"]) for b in src["bones"]]
    arm = make_armature("PLAIN ARMATURE " + subj, specs)
    mesh = make_mesh("PLAIN MESH " + subj, src["co"], src["faces"])
    if subj == "A":
        gnames = sorted(set(g for ws in src["weights"] for g, _ in ws), key=lambda x: [b["name"] for b in src["bones"]].index(x))
        for g in gnames: mesh.vertex_groups.new(name=g)
        for vi, ws in enumerate(src["weights"]):
            for g, w in ws: mesh.vertex_groups[g].add([vi], w, 'REPLACE')
        mesh.parent = arm; md = mesh.modifiers.new("Armature", 'ARMATURE'); md.object = arm
    else:
        auto_bind(arm, mesh)
else:
    if subj == "C1":
        J = [(0, 0, 1.4), (0.30, 0, 1.4), (0.58, 0, 1.4), (0.70, 0, 1.4)]; names = ["upper", "fore", "hand"]; rad = 0.04
        paths = [J]
    elif subj == "C2":
        J = [(0, 0.0 + 0.15 * i, 1.0) for i in range(7)]; names = ["tail%d" % (i + 1) for i in range(6)]; rad = 0.035
        paths = [J]
    elif subj == "C3":
        d1 = Vector((0, 0.5, 0.866)); d2 = Vector((0, 0.94, 0.342)).normalized()
        j0 = Vector((0, 0, 0.1)); j1 = j0 + d1 * 0.4; j2 = j1 + d2 * 0.4
        J = [tuple(j0), tuple(j1), tuple(j2)]; names = ["arm1", "arm2"]; rad = 0.02
        paths = [J]
    elif subj == "C4":
        r0 = Vector((0, 0, 1.0)); r1 = Vector((0, 0, 1.25))
        dA = Vector((0.7, 0, 0.7)).normalized(); dB = Vector((-0.7, 0, 0.7)).normalized()
        A = [r1 + dA * 0.25 * i for i in range(4)]; B = [r1 + dB * 0.25 * i for i in range(4)]
        J = None; paths = [[tuple(r0), tuple(r1)], [tuple(p) for p in A], [tuple(p) for p in B]]; rad = 0.04
    specs = []
    def add_chain(path, pre, parent):
        for i in range(len(path) - 1):
            nm = "%s%d" % (pre, i + 1)
            specs.append(dict(name=nm, parent=parent, head=tuple(path[i]), tail=tuple(path[i + 1]), roll=0.0, connect=True)); parent = nm
        return parent
    if subj == "C4":
        add_chain(paths[0], "root", None)
        # root is one bone "root1"; limbs hang under it
        for pre, path in (("A", paths[1]), ("B", paths[2])): add_chain(path, pre, "root1")
    else:
        add_chain(paths[0], "" , None) if False else None
        parent = None
        for i in range(len(paths[0]) - 1):
            nm = names[i]; specs.append(dict(name=nm, parent=parent, head=tuple(paths[0][i]), tail=tuple(paths[0][i + 1]), roll=0.0, connect=True)); parent = nm
    arm = make_armature("PLAIN ARMATURE " + subj, specs)
    parts = [tube(chain_path(p, 6), rad if subj != "C4" else rad) for p in paths]
    co, faces = join(parts)
    mesh = make_mesh("PLAIN MESH " + subj, co, faces)
    auto_bind(arm, mesh)

bpy.context.view_layer.update()
# --- rest checks
dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg)
ev_co = np.array([list(v.co) for v in ev.data.vertices]); base = np.array([list(v.co) for v in mesh.data.vertices])
info["bones"] = len(arm.data.bones); info["deform"] = sum(b.use_deform for b in arm.data.bones)
info["constraints"] = sum(len(p.constraints) for p in arm.pose.bones); info["drivers"] = len(arm.animation_data.drivers) if arm.animation_data else 0
info["verts"] = len(base)
info["rest_eval_vs_base_mm"] = float(np.abs(ev_co - base).max() * 1e3)
unw = sum(1 for v in mesh.data.vertices if sum(g.weight for g in v.groups) < 1e-6); info["unweighted_verts"] = unw
info["vgroups"] = len(mesh.vertex_groups)
if subj in ("A", "B"):
    info["rest_eval_vs_source_mesh_coords_mm"] = float(np.abs(ev_co - np.array(src["co"])).max() * 1e3)
    if subj == "A":
        info["rest_eval_vs_source_rig_evaluated_mm"] = float(np.abs(ev_co - np.array(src["orig_eval_rest"])).max() * 1e3)
    # bone geometry check against the source
    mx = 0.0
    for b in src["bones"]:
        bb = arm.data.bones[b["name"]]; M = np.array(bb.matrix_local); mx = max(mx, float(np.abs(M - np.array(b["matrix"])).max() * 1e3), float(np.linalg.norm(np.array(bb.tail_local) - np.array(b["tail"])) * 1e3))
    info["bone_matrix_vs_source_max_mm"] = mx
    # weights
    if subj == "A":
        wd = 0.0
        for vi, ws in enumerate(src["weights"]):
            mine = {mesh.vertex_groups[g.group].name: g.weight for g in mesh.data.vertices[vi].groups}
            for g, w in ws: wd = max(wd, abs(mine.get(g, 0.0) - w))
        info["weight_diff_max"] = wd
mesh["_note"] = "built by script"
out = W + "blends/%s.blend" % subj
bpy.ops.wm.save_as_mainfile(filepath=out, check_existing=False)
json.dump(info, open(W + "results/build_%s.json" % subj, "w"), indent=1)
print("BUILD", json.dumps(info))
