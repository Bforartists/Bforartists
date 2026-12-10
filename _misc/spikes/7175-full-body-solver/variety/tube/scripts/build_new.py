"""Builds the two new subjects: T12 (12-bone tapering tentacle, 2 m) and SN (snake spine of 16 bones + 3-bone head/jaw fork).
Plain deform bones, tube mesh, automatic weights, no constraints, no drivers. usage: bforartists -b --factory-startup --python build_new.py -- <T12|SN>"""
import bpy, sys, json, math
import numpy as np
from mathutils import Vector, Matrix
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/")
subj = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def make_armature(name, specs):
    ad = bpy.data.armatures.new(name); ob = bpy.data.objects.new(name, ad); scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); eb = ad.edit_bones
    for s in specs:
        b = eb.new(s["name"]); b.head = s["head"]; b.tail = s["tail"]; b.roll = 0.0; b.use_deform = True
    for s in specs:
        if s.get("parent"):
            b = eb[s["name"]]; b.parent = eb[s["parent"]]; b.use_connect = True
    bpy.ops.object.mode_set(mode='OBJECT')
    for s in specs: ob.pose.bones[s["name"]].rotation_mode = "QUATERNION"
    return ob


def tube(points, radii, sides=12):
    P = [Vector(p) for p in points]; n = len(P); co = []; faces = []
    for i in range(n):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized(); v = t.cross(u).normalized()
        for k in range(sides):
            a = 2 * math.pi * k / sides; co.append(P[i] + radii[i] * (math.cos(a) * u + math.sin(a) * v))
    for i in range(n - 1):
        for k in range(sides):
            a = i * sides + k; b = i * sides + (k + 1) % sides; faces.append((a, b, b + sides, a + sides))
    for end, rev in ((0, True), (n - 1, False)):
        c = len(co); co.append(P[end]); base = end * sides
        for k in range(sides):
            a = base + k; b = base + (k + 1) % sides; faces.append((c, b, a) if rev else (c, a, b))
    return co, faces


def chain_pts(joints, per_bone, r0, r1):
    """dense polyline through joints with radius interpolated by arc length from r0 to r1"""
    seg = [(Vector(joints[i + 1]) - Vector(joints[i])).length for i in range(len(joints) - 1)]; tot = sum(seg); pts = []; rad = []; acc = 0.0
    for i in range(len(joints) - 1):
        a = Vector(joints[i]); b = Vector(joints[i + 1])
        for k in range(per_bone + (1 if i == len(joints) - 2 else 0)):
            t = k / per_bone; pts.append(a.lerp(b, t)); rad.append(r0 + (r1 - r0) * (acc + t * seg[i]) / tot)
        acc += seg[i]
    return pts, rad


def join(parts):
    co = []; faces = []
    for c, f in parts:
        o = len(co); co += [tuple(x) for x in c]; faces += [tuple(i + o for i in fc) for fc in f]
    return co, faces


specs = []; parts = []
if subj == "T12":
    # 12 bones along +X at z = 1.0, lengths taper 0.26 -> 0.08 (sum 2.0), radius 0.07 -> 0.012
    lens = np.linspace(0.26, 0.08, 12); lens = lens / lens.sum() * 2.0
    J = [(0.0, 0.0, 1.0)]
    for L in lens: J.append((J[-1][0] + float(L), 0.0, 1.0))
    parent = None
    for i in range(12):
        nm = "t%02d" % (i + 1); specs.append(dict(name=nm, parent=parent, head=J[i], tail=J[i + 1])); parent = nm
    pts, rad = chain_pts(J, 6, 0.07, 0.012); parts.append(tube(pts, rad))
elif subj == "SN":
    # spine of 16 bones of 0.15 m from the tail end (y = +1.2) to the neck (y = -1.2), at z = 0.3, radius 0.05 -> 0.045; head bone then a fork: upper jaw (15 deg up) and lower jaw (25 deg down)
    J = [(0.0, 1.2 - 0.15 * i, 0.3) for i in range(17)]; parent = None
    for i in range(16):
        nm = "s%02d" % (i + 1); specs.append(dict(name=nm, parent=parent, head=J[i], tail=J[i + 1])); parent = nm
    hd0 = Vector(J[16]); hd1 = hd0 + Vector((0, -0.14, 0.02))
    specs.append(dict(name="head", parent="s16", head=tuple(hd0), tail=tuple(hd1)))
    up_d = Vector((0, -math.cos(math.radians(15)), math.sin(math.radians(15)))); lo_d = Vector((0, -math.cos(math.radians(25)), -math.sin(math.radians(25))))
    uj1 = hd1 + up_d * 0.10; lj1 = hd1 + lo_d * 0.10
    specs.append(dict(name="jaw_up", parent="head", head=tuple(hd1), tail=tuple(uj1)))
    specs.append(dict(name="jaw_low", parent="head", head=tuple(hd1), tail=tuple(lj1)))
    pts, rad = chain_pts(J + [tuple(hd1)], 6, 0.05, 0.05); parts.append(tube(pts, rad))
    pts, rad = chain_pts([tuple(hd1), tuple(uj1)], 6, 0.04, 0.012); parts.append(tube(pts, rad))
    pts, rad = chain_pts([tuple(hd1), tuple(lj1)], 6, 0.035, 0.010); parts.append(tube(pts, rad))
arm = make_armature("PLAIN ARMATURE " + subj, specs)
co, faces = join(parts)
me = bpy.data.meshes.new("PLAIN MESH " + subj); me.from_pydata([tuple(c) for c in co], [], [tuple(f) for f in faces]); me.update()
mesh = bpy.data.objects.new("PLAIN MESH " + subj, me); scene.collection.objects.link(mesh)
bpy.ops.object.select_all(action='DESELECT'); mesh.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg)
ev_co = np.array([list(v.co) for v in ev.data.vertices]); base = np.array([list(v.co) for v in mesh.data.vertices])
info = dict(subject=subj, bones=len(arm.data.bones), constraints=sum(len(p.constraints) for p in arm.pose.bones), drivers=len(arm.animation_data.drivers) if arm.animation_data else 0,
            verts=len(base), rest_eval_vs_base_mm=float(np.abs(ev_co - base).max() * 1e3), unweighted=sum(1 for v in mesh.data.vertices if sum(g.weight for g in v.groups) < 1e-6),
            vgroups=len(mesh.vertex_groups), root=[b.name for b in arm.data.bones if b.parent is None])
bpy.ops.wm.save_as_mainfile(filepath=W + "rig/%s.blend" % subj, check_existing=False)
json.dump(info, open(W + "results/build_%s.json" % subj, "w"), indent=1); print("BUILD", json.dumps(info))
