"""Review: why does the first evaluation with a Shrinkwrap constraint take ~14 s?
Run: bforartists.exe -b --factory-startup --python r_shrink.py"""
import bpy, time, json, os, sys
pc = time.perf_counter
HERE = os.path.dirname(os.path.abspath(__file__))
out = {}
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

def make_env(sub, subsurf, name):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=4, location=(0, 0, -4.0))
    env = bpy.context.active_object; env.name = name
    if subsurf: env.modifiers.new("s", 'SUBSURF').levels = 1
    return env

def make_rig():
    arm = bpy.data.armatures.new("a"); rig = bpy.data.objects.new("rig", arm); sc.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT'); b = arm.edit_bones.new("b"); b.head = (0, 0, 0.5); b.tail = (0, 0, 1); bpy.ops.object.mode_set(mode='OBJECT')
    return rig

def first_eval():
    a = pc(); bpy.context.view_layer.update(); return (pc() - a) * 1e3

def case(label, sub, subsurf, stype, target_mode=None, hidden_scene=False):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    env = make_env(sub, subsurf, "env"); rig = make_rig()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    nv = len(env.evaluated_get(dg).data.vertices); nf = len(env.evaluated_get(dg).data.polygons)
    t_env = first_eval()
    con = rig.pose.bones["b"].constraints.new('SHRINKWRAP'); con.target = env; con.shrinkwrap_type = stype
    t1 = first_eval()
    sc.frame_set(sc.frame_current + 1); a = pc(); sc.frame_set(sc.frame_current + 1); t2 = (pc() - a) * 1e3
    # same constraint in a second graph (hidden scene with only the rig)
    s2 = bpy.data.scenes.new("h"); s2.collection.objects.link(rig)
    a = pc(); s2.frame_set(5); t3 = (pc() - a) * 1e3
    a = pc(); s2.frame_set(6); t4 = (pc() - a) * 1e3
    bpy.data.scenes.remove(s2)
    r = dict(env_verts=nv, env_faces=nf, shrinkwrap_type=stype, first_eval_after_adding_ms=t1, frame_change_ms=t2,
             second_graph_first_ms=t3, second_graph_next_ms=t4)
    out[label] = r; print(label, json.dumps(r)); sys.stdout.flush()

case("ico6_nosub_surface", 6, False, 'NEAREST_SURFACE')
case("ico7_nosub_surface", 7, False, 'NEAREST_SURFACE')
case("ico6_sub_surface", 6, True, 'NEAREST_SURFACE')
case("ico7_nosub_vertex", 7, False, 'NEAREST_VERTEX')
case("ico7_sub_vertex", 7, True, 'NEAREST_VERTEX')
case("ico7_sub_surface", 7, True, 'NEAREST_SURFACE')
case("ico7_sub_project", 7, True, 'PROJECT')
# raw BVH builds from Python for comparison (different code path, same BLI_bvhtree)
from mathutils.bvhtree import BVHTree
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
env = make_env(7, True, "env"); bpy.context.view_layer.update()
a = pc(); t = BVHTree.FromObject(env, bpy.context.evaluated_depsgraph_get()); out["python_BVHTree_FromObject_ico7_sub_ms"] = (pc() - a) * 1e3
print(json.dumps(out, indent=1))
json.dump(out, open(os.path.join(HERE, "r_shrink.json"), "w"), indent=1)
