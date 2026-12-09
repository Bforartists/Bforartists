"""What else gets evaluated: scene-size growth (F1 vs F2) and outside dependencies (constraint/driver targets) in the hidden scene.
Run: ... --python p1_deps.py -- M"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
size = args()[0]
rig, ch = load_size(size)
sc = bpy.context.scene
pc = time.perf_counter
frames = [CUR_FRAME + o for o in GHOST_OFFSETS]
out = {}

def touch(o):
    return len(o.data.vertices)   # forces the evaluated mesh to exist without copying it

def hidden_times(link=(rig, ch), reps=5):
    firsts, nexts, idsets = [], [], None
    for _ in range(reps):
        s2 = bpy.data.scenes.new("_ghost_tmp")
        for o in link: s2.collection.objects.link(o)
        a = pc(); s2.frame_set(frames[0])
        touch(ch.evaluated_get(s2.view_layers[0].depsgraph))
        b = pc()
        for f in frames[1:]:
            s2.frame_set(f); touch(ch.evaluated_get(s2.view_layers[0].depsgraph))
        c = pc()
        firsts.append((b - a) * 1e3); nexts.append((c - b) * 1e3 / 4)
        dg = s2.view_layers[0].depsgraph
        idsets = {}
        for i in dg.ids:
            idsets[type(i).__name__] = idsets.get(type(i).__name__, 0) + 1
        names_obj = sorted(i.name for i in dg.ids if isinstance(i, bpy.types.Object))
        bpy.data.scenes.remove(s2)
    return dict(first_frame_set_ms=med(firsts), next_frame_set_ms=med(nexts), ids_by_type=idsets, objects_in_graph=len(names_obj), extra_objects=[n for n in names_obj if not n.startswith("WGT") and n not in ("rig", "character")][:10])

def real_times(reps=5):
    ts = []
    for _ in range(reps):
        a = pc()
        for f in frames:
            sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
            for o in sc.objects:
                if o.type == 'MESH' and not o.name.startswith("WGT"): touch(o.evaluated_get(dg))
        sc.frame_set(CUR_FRAME)
        ts.append((pc() - a) * 1e3 / 5)
    return med(ts)

sc.frame_set(CUR_FRAME)
out["baseline_hidden"] = hidden_times()
out["baseline_real_ms_per_frame_set"] = real_times()

# E: bigger scene: 20 animated subdivided monkeys not related to the character
import bmesh
for i in range(20):
    bpy.ops.mesh.primitive_monkey_add(location=(5 + i, 0, 0))
    m = bpy.context.active_object
    w = m.modifiers.new("w", 'WAVE')            # time-dependent, so it re-evaluates on every frame change
    md = m.modifiers.new("s", 'SUBSURF'); md.levels = 2
    m.keyframe_insert("location", frame=1); m.location.z = 3; m.keyframe_insert("location", frame=41)
    if i == 0: out["monkey_eval_verts"] = None
sc.frame_set(CUR_FRAME)
out["scene_with_20_animated_monkeys_real_ms_per_frame_set"] = real_times()
out["scene_with_20_animated_monkeys_hidden"] = hidden_times()

# B / C: outside dependency: heavy ground object that a rig bone constrains to
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=4, location=(0, 0, -4.0))
env = bpy.context.active_object; env.name = "env_ground"
md = env.modifiers.new("s", 'SUBSURF'); md.levels = 1
dgn = bpy.context.evaluated_depsgraph_get()
out["env_eval_verts"] = len(env.evaluated_get(dgn).data.vertices)
pbL = rig.pose.bones["foot_ik.L"]
con = pbL.constraints.new('COPY_LOCATION'); con.target = env; con.influence = 1.0
sc.frame_set(CUR_FRAME)
out["B_copy_location_target_transform_only_hidden"] = hidden_times()
pbL.constraints.remove(con)
con = pbL.constraints.new('SHRINKWRAP'); con.target = env; con.influence = 1.0; con.shrinkwrap_type = 'NEAREST_SURFACE'
sc.frame_set(CUR_FRAME)
out["C_shrinkwrap_target_geometry_hidden"] = hidden_times()
out["C_shrinkwrap_real_ms_per_frame_set"] = real_times()
# C2: shrinkwrap with env linked in the hidden scene too (what happens if the user wants it)
out["C2_shrinkwrap_env_linked_hidden"] = hidden_times(link=(rig, ch, env))
# D: driver on a rig custom prop reading another object
pbL.constraints.remove(con)
d = rig.pose.bones["torso"].driver_add('["neck_follow"]')
v = d.driver.variables.new(); v.type = 'TRANSFORMS'; v.targets[0].id = env; v.targets[0].transform_type = 'LOC_Z'
d.driver.expression = "0.5 + 0.0*" + v.name
sc.frame_set(CUR_FRAME)
out["D_driver_reads_other_object_hidden"] = hidden_times()
save_result("p1_deps_" + size, out)
print(json.dumps(out, indent=1))
