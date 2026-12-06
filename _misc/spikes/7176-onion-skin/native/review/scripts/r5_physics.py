"""Does a private fill touch the user's physics caches? Run: bforartists -b --factory-startup --python r5_physics.py -- <variant> <workdir>
variant: cloth_write (disk cache, ghosts past the cached range) | cloth_cap (Subsurf before Cloth, ghosts with subdiv cap 0)
         | rigid (rigid body world in the scene; ghosts at startframe and startframe+1 with an outdated cache)"""
import sys, os, hashlib, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
import bmesh

variant, work = args()[0], args()[1]
os.makedirs(work, exist_ok=True)
bpy.ops.wm.read_homefile(use_factory_startup=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
vl = bpy.context.view_layer
sc.frame_start, sc.frame_end = 1, 60
out = dict(variant=variant, steps=[])


def S(name, **kw):
    kw["step"] = name
    out["steps"].append(kw)
    print("STEP", json.dumps(kw, default=str)); sys.stdout.flush()


# Armature with one bone, rotating.
arm = bpy.data.armatures.new("rig")
rig = bpy.data.objects.new("rig", arm)
sc.collection.objects.link(rig)
vl.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
b = arm.edit_bones.new("b"); b.head = (0, 0, 0); b.tail = (0, 0, 1)
bpy.ops.object.mode_set(mode='OBJECT')
pb = rig.pose.bones["b"]; pb.rotation_mode = 'XYZ'
for f, v in ((1, 0.0), (20, 0.6), (40, -0.6), (60, 0.0)):
    pb.rotation_euler[1] = v; pb.keyframe_insert("rotation_euler", index=1, frame=f)

# Cloth sheet hanging from the bone.
me = bpy.data.meshes.new("sheet")
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=24, y_segments=24, size=0.5)
bm.to_mesh(me); bm.free()
cl = bpy.data.objects.new("sheet", me)
sc.collection.objects.link(cl)
cl.rotation_euler[0] = 1.5708
cl.location = (0, 0, 0.6)
vg = cl.vertex_groups.new(name="b"); vg.add(list(range(len(me.vertices))), 1.0, 'REPLACE')
pin = cl.vertex_groups.new(name="pin")
pin.add([v.index for v in me.vertices if v.co.y > 0.49], 1.0, 'REPLACE')
m = cl.modifiers.new("arm", 'ARMATURE'); m.object = rig
if variant == "cloth_cap":
    sub = cl.modifiers.new("sub", 'SUBSURF'); sub.levels = 1
c = cl.modifiers.new("cloth", 'CLOTH')
c.settings.vertex_group_mass = "pin"
c.point_cache.frame_start, c.point_cache.frame_end = 1, 60

if variant == "rigid":
    cm = bpy.data.meshes.new("cube")
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.3); bm.to_mesh(cm); bm.free()
    cube = bpy.data.objects.new("cube", cm); sc.collection.objects.link(cube); cube.location = (1.5, 0, 3)
    vl.objects.active = cube; cube.select_set(True)
    with bpy.context.temp_override(object=cube, active_object=cube, selected_objects=[cube]):
        bpy.ops.rigidbody.object_add(type='ACTIVE')
    gm = bpy.data.meshes.new("ground")
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=4); bm.to_mesh(gm); bm.free()
    ground = bpy.data.objects.new("ground", gm); sc.collection.objects.link(ground)
    with bpy.context.temp_override(object=ground, active_object=ground, selected_objects=[ground]):
        bpy.ops.rigidbody.object_add(type='PASSIVE')
    print('RBW', sc.rigidbody_world, bpy.context.scene.rigidbody_world)
    sc.rigidbody_world.point_cache.frame_start, sc.rigidbody_world.point_cache.frame_end = 1, 60

path = os.path.join(work, "phys_%s.blend" % variant)
bpy.ops.wm.save_as_mainfile(filepath=path)
if variant != "rigid":
    bpy.data.objects["sheet"].modifiers["cloth"].point_cache.use_disk_cache = True
    bpy.ops.wm.save_mainfile()
cache_dir = os.path.join(work, "blendcache_phys_%s" % variant)
rig = bpy.data.objects["rig"]; cl = bpy.data.objects["sheet"]


def files():
    if not os.path.isdir(cache_dir):
        return {}
    d = {}
    for n in sorted(os.listdir(cache_dir)):
        p = os.path.join(cache_dir, n)
        d[n] = hashlib.md5(open(p, "rb").read()).hexdigest()[:10]
    return d


def world_sheet():
    dg = bpy.context.evaluated_depsgraph_get()
    return world_verts(cl.evaluated_get(dg))


# Main session simulates 1..20 frame by frame (fills the user's cache).
truth = {}
for f in range(1, 21):
    sc.frame_set(f)
    truth[f] = world_sheet()
rb_loc = {}
if variant == "rigid":
    cube = bpy.data.objects["cube"]
    for f in (5, 10, 15, 20):
        sc.frame_set(f); rb_loc[f] = tuple(cube.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation)
    S("rigid_cache_before", info=sc.rigidbody_world.point_cache.info, outdated=sc.rigidbody_world.point_cache.is_outdated,
      loc=rb_loc)
sc.frame_set(20)
f0 = files()
S("user_cache_after_main_sim", n_files=len(f0), files=list(f0)[-4:],
  cloth_info=cl.modifiers["cloth"].point_cache.info)

if variant == "cloth_write":
    op("BUILD", object="rig")
    r = op("FILL", object="rig", mode="MESH", frame=20, offsets="-2 -1 0 1 2 3")
    f1 = files()
    S("after_private_fill_18_to_23", rebuilt=r.get("rebuilt"), new_files=sorted(set(f1) - set(f0)),
      deleted=sorted(set(f0) - set(f1)), changed=sorted(k for k in f0 if k in f1 and f0[k] != f1[k]))
    got = dump("rig", frames=[18, 19, 20, 21, 22, 23], tag="cw")
    S("private_vs_main_cached_frames", diff={f: (float(np.abs(got[f] - truth[f]).max()) if got[f] is not None and got[f].shape == truth[f].shape else str(None if got[f] is None else got[f].shape)) for f in (18, 19, 20)})
    # The user now plays on: does the main session read the frames the private graph wrote?
    sc.frame_set(21); main21 = world_sheet()
    S("main_frame_21_vs_private_21", diff=float(np.abs(main21 - got[21]).max()) if got[21] is not None else None)
    r = op("FILL", object="rig", mode="MESH", frame=40, offsets="-5 0 5")
    f2 = files()
    S("after_private_fill_35_40_45", new_files=sorted(set(f2) - set(f1)), deleted=sorted(set(f1) - set(f2)))

elif variant == "cloth_cap":
    op("BUILD", object="rig")
    r = op("FILL", object="rig", mode="MESH", frame=15, offsets="-5 0 3", subdiv_cap=-1)
    f1 = files()
    S("after_uncapped_private_fill", new=sorted(set(f1) - set(f0)), deleted=sorted(set(f0) - set(f1)), n_files=len(f1))
    r = op("FILL", object="rig", mode="MESH", frame=15, offsets="-5 0 3", subdiv_cap=0)
    f2 = files()
    S("after_capped_private_fill", verts=r.get("verts_per_frame"), new=sorted(set(f2) - set(f1)),
      deleted=sorted(set(f1) - set(f2)), n_files=len(f2), cloth_info_user=cl.modifiers["cloth"].point_cache.info)
    sc.frame_set(12); x = world_sheet()
    S("main_frame_12_after", diff_vs_before=float(np.abs(x - truth[12]).max()) if x.shape == truth[12].shape else "shape",
      cloth_info_user=cl.modifiers["cloth"].point_cache.info)

elif variant == "rigid":
    op("BUILD", object="rig")
    r = op("FILL", object="rig", mode="MESH", frame=20, offsets="-10 -5 0")
    S("after_private_fill_cached_frames", info=sc.rigidbody_world.point_cache.info,
      outdated=sc.rigidbody_world.point_cache.is_outdated)
    loc2 = {}
    for f in (5, 10, 15, 20):
        sc.frame_set(f); loc2[f] = tuple(cube.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation)
    S("main_rigid_after_fill", same=all(np.allclose(loc2[f], rb_loc[f]) for f in rb_loc), loc=loc2)
    # Make the user's cache outdated (a rigid body setting edit), then ghosts at startframe and startframe + 1.
    sc.frame_set(20)
    cube.rigid_body.mass = 2.0
    vl.update()
    S("outdated_set", info=sc.rigidbody_world.point_cache.info, outdated=sc.rigidbody_world.point_cache.is_outdated)
    r = op("FILL", object="rig", mode="MESH", frame=2, offsets="-1 0")
    S("after_private_fill_frames_1_2", rebuilt=r.get("rebuilt"), info=sc.rigidbody_world.point_cache.info,
      outdated=sc.rigidbody_world.point_cache.is_outdated)

save("r5_%s.json" % variant, out)
print("CASE_DONE")

