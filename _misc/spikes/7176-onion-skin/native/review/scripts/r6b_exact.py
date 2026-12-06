"""Exactness on a synthetic character built to have what the stand-ins lack: IK + Copy Rotation constraints, a bone
driver, a shape key driven by a bone, Armature + Subdivision + Shrinkwrap (to an animated, non-character object).
Run: bforartists -b --factory-startup --python r6_exact.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
import bmesh

bpy.ops.wm.read_homefile(use_factory_startup=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene; vl = bpy.context.view_layer
sc.frame_start, sc.frame_end = 1, 41
arm = bpy.data.armatures.new("rig"); rig = bpy.data.objects.new("rig", arm); sc.collection.objects.link(rig)
vl.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.edit_bones
root = eb.new("root"); root.head = (0, 0, 0); root.tail = (0, 0, 0.5)
up = eb.new("upper"); up.head = (0, 0, 0.5); up.tail = (0, 0.05, 1.5); up.parent = root; up.use_connect = True
lo = eb.new("lower"); lo.head = (0, 0.05, 1.5); lo.tail = (0, 0, 2.5); lo.parent = up; lo.use_connect = True
ctrl = eb.new("ctrl"); ctrl.head = (0.6, 0, 2.3); ctrl.tail = (0.6, 0, 2.6); ctrl.use_deform = False
aux = eb.new("aux"); aux.head = (-0.6, 0, 1); aux.tail = (-0.6, 0, 1.3); aux.use_deform = False
bpy.ops.object.mode_set(mode='POSE')
bpy.ops.object.mode_set(mode='OBJECT')
P = rig.pose.bones
ik = P["lower"].constraints.new('IK'); ik.target = rig; ik.subtarget = "ctrl"; ik.chain_count = 2
cr = P["root"].constraints.new('COPY_ROTATION'); cr.target = rig; cr.subtarget = "aux"; cr.influence = 0.5
# Bone driver: upper's Y scale from aux Z location.
fc = P["upper"].driver_add("scale", 1); d = fc.driver; d.type = 'SCRIPTED'
v = d.variables.new(); v.name = "z"; v.type = 'TRANSFORMS'
v.targets[0].id = rig; v.targets[0].bone_target = "aux"; v.targets[0].transform_type = 'LOC_Z'; v.targets[0].transform_space = 'LOCAL_SPACE'
d.expression = "1 + 0.5*z"
for f, (x, z, az) in ((1, (0, 0, 0)), (10, (0.3, -0.4, 0.3)), (20, (-0.2, -0.8, -0.2)), (30, (0.4, 0.2, 0.5)), (41, (0, 0, 0))):
    P["ctrl"].location = (x, 0, z); P["ctrl"].keyframe_insert("location", frame=f)
    P["aux"].location = (0, 0, az); P["aux"].keyframe_insert("location", frame=f)
    P["aux"].rotation_mode = 'XYZ'; P["aux"].rotation_euler = (az, 0, 0); P["aux"].keyframe_insert("rotation_euler", frame=f)

me = bpy.data.meshes.new("body")
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.25, radius2=0.2, depth=2.5)
for vtx in bm.verts: vtx.co.z += 1.25
bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.5], cuts=12)
bm.to_mesh(me); bm.free()
body = bpy.data.objects.new("body", me); sc.collection.objects.link(body)
for n in ("root", "upper", "lower"):
    body.vertex_groups.new(name=n)
for vt in me.vertices:
    z = vt.co.z
    body.vertex_groups["root"].add([vt.index], max(0.0, 1 - abs(z - 0.25) / 0.5), 'REPLACE')
    body.vertex_groups["upper"].add([vt.index], max(0.0, 1 - abs(z - 1.0) / 0.6), 'REPLACE')
    body.vertex_groups["lower"].add([vt.index], max(0.0, 1 - abs(z - 2.0) / 0.6), 'REPLACE')
body.shape_key_add(name="Basis"); sk = body.shape_key_add(name="bulge")
for i, vt in enumerate(me.vertices):
    sk.data[i].co = vt.co * 1.15 if 1.2 < vt.co.z < 1.8 else vt.co
fk = sk.driver_add("value"); dk = fk.driver; dk.type = 'SCRIPTED'
vk = dk.variables.new(); vk.name = "r"; vk.type = 'TRANSFORMS'
vk.targets[0].id = rig; vk.targets[0].bone_target = "lower"; vk.targets[0].transform_type = 'ROT_X'; vk.targets[0].transform_space = 'WORLD_SPACE'
dk.expression = "abs(r)"
ma = body.modifiers.new("arm", 'ARMATURE'); ma.object = rig
ms = body.modifiers.new("sub", 'SUBSURF'); ms.levels = 1
sph_me = bpy.data.meshes.new("sph"); bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=0.5); bm.to_mesh(sph_me); bm.free()
sph = bpy.data.objects.new("wrap_target", sph_me); sc.collection.objects.link(sph)
for f, x in ((1, 0.2), (20, 0.5), (41, 0.2)):
    sph.location = (x, 0, 1.8); sph.keyframe_insert("location", frame=f)
mw = body.modifiers.new("wrap", 'SHRINKWRAP'); mw.target = sph; mw.wrap_mode = 'OUTSIDE'; mw.wrap_method = 'NEAREST_SURFACEPOINT'
mw.vertex_group = "lower"
sc.frame_set(CUR)
out = dict(steps=[])
def S(name, **kw):
    kw["step"] = name; out["steps"].append(kw); print("STEP", json.dumps(kw, default=str)); sys.stdout.flush()
frames = [CUR + o for o in (-10, -5, 5, 10, 15)]
b = op("BUILD", object="rig")
r = op("FILL", object="rig", mode="MESH")
got = dump("rig", tag="ex1"); tr = truth([body])
S("first_fill", targets=b.get("targets"), verts=r.get("verts_per_frame"), diff=compare(got, tr),
  shape_key_value_varies=len({round(float(body.data.shape_keys.key_blocks["bulge"].value), 4)}) )
# Unkeyed pose edit (rotation of ctrl is not keyed).
P["ctrl"].rotation_mode = 'XYZ'; P["ctrl"].rotation_euler[2] = 0.7; vl.update()
r = op("FILL", object="rig", mode="MESH")
got = dump("rig", tag="ex2"); tr = truth([body])
S("after_unkeyed_edit", diff=compare(got, tr))
# Shrinkwrap target edit (non-character object in the graph).
sph.scale = (1.2, 1.2, 1.2); vl.update()
r = op("FILL", object="rig", mode="MESH")
got = dump("rig", tag="ex3"); tr = truth([body])
S("after_wrap_target_edit", diff=compare(got, tr))
r = op("FILL", object="rig", mode="MESH")
got = dump("rig", tag="ex4"); tr = truth([body])
S("second_fill_after_wrap_edit", diff=compare(got, tr))
st = op("STATUS", object="rig")
S("status", fully=st.get("private_fully_evaluated"), rel=st.get("private_relations_need_update"))
op("FREE", object="rig"); op("BUILD", object="rig"); r = op("FILL", object="rig", mode="MESH")
got = dump("rig", tag="ex5"); tr = truth([body])
S("fresh_graph_after_wrap_edit", diff=compare(got, tr))
sph.scale = (1.0, 1.0, 1.0); vl.update()
r = op("FILL", object="rig", mode="MESH")
got = dump("rig", tag="ex6"); tr = truth([body])
S("kept_graph_after_wrap_scale_back", diff=compare(got, tr))
sph.data.vertices[0].co.x += 0.3; sph.data.update(); vl.update()
r = op("FILL", object="rig", mode="MESH")
got = dump("rig", tag="ex7"); tr = truth([body])
S("kept_graph_after_wrap_mesh_edit", diff=compare(got, tr))
save("r6b_exact.json", out)
print("CASE_DONE")
