"""Review: the cost a temporary hidden scene pushes onto the user's own graph (relations rebuild on the next
evaluation), versus scene size; and a hidden scene kept alive between fills.
Run: ... --python r_catchup.py"""
import bpy, sys, os, time, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
pc = time.perf_counter
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "rerun", "char_M.blend"))
sc = bpy.context.scene
rig = bpy.data.objects["rig"]; ch = bpy.data.objects["character"]
frames = [10, 15, 25, 30, 35]
sc.frame_set(20)
med = lambda a: float(np.median(a))
out = {}
def fill_temp():
    a = pc()
    s2 = bpy.data.scenes.new("_g"); s2.collection.objects.link(rig); s2.collection.objects.link(ch)
    for f in frames:
        s2.frame_set(f); _ = len(ch.evaluated_get(s2.view_layers[0].depsgraph).data.vertices)
    bpy.data.scenes.remove(s2)
    t_fill = (pc() - a) * 1e3
    a = pc(); bpy.context.evaluated_depsgraph_get(); t_catch = (pc() - a) * 1e3
    return t_fill, t_catch
def measure(label):
    r = [fill_temp() for _ in range(6)][1:]
    a = pc(); bpy.context.evaluated_depsgraph_get(); base = (pc() - a) * 1e3
    # cost of a relations rebuild on the user's graph alone (no hidden scene): tag and evaluate
    ts = []
    for _ in range(5):
        bpy.context.view_layer.depsgraph  # noqa
        from bpy import context as C
        C.view_layer.update()
        a = pc(); bpy.data.scenes.new("_x"); bpy.data.scenes.remove(bpy.data.scenes["_x"]); b = pc()
        bpy.context.evaluated_depsgraph_get(); ts.append((pc() - b) * 1e3)
    out[label] = dict(objects=len(sc.objects), fill_ms=med([x[0] for x in r]), main_graph_catchup_ms=med([x[1] for x in r]),
                      catchup_baseline_ms=base, catchup_after_empty_scene_new_remove_ms=med(ts))
    print(label, out[label]); sys.stdout.flush()
measure("character_only")
def add_monkeys(n, start):
    for i in range(n):
        bpy.ops.mesh.primitive_monkey_add(location=(5 + (start + i) % 20, (start + i) // 20, 0))
        m = bpy.context.active_object
        m.modifiers.new("w", 'WAVE'); md = m.modifiers.new("s", 'SUBSURF'); md.levels = 2
        m.keyframe_insert("location", frame=1); m.location.z = 3; m.keyframe_insert("location", frame=41)
add_monkeys(20, 0); sc.frame_set(20); measure("plus_20_animated_subdivided")
add_monkeys(80, 20); sc.frame_set(20); measure("plus_100_animated_subdivided")
# static, many simple objects (a set)
for i in range(400):
    o = bpy.data.objects.new("prop%d" % i, bpy.data.meshes["Suzanne"] if "Suzanne" in bpy.data.meshes else ch.data.copy()); sc.collection.objects.link(o)
sc.frame_set(20); measure("plus_100_animated_plus_400_static")
# hidden scene kept alive between fills: only frame_set per fill
s2 = bpy.data.scenes.new("_keep"); s2.collection.objects.link(rig); s2.collection.objects.link(ch)
s2.frame_set(1); bpy.context.evaluated_depsgraph_get()
r = []
for _ in range(6):
    a = pc()
    for f in frames:
        s2.frame_set(f); _ = len(ch.evaluated_get(s2.view_layers[0].depsgraph).data.vertices)
    t = (pc() - a) * 1e3
    a = pc(); bpy.context.evaluated_depsgraph_get(); r.append((t, (pc() - a) * 1e3))
out["kept_alive_hidden_scene"] = dict(fill_ms=med([x[0] for x in r[1:]]), main_graph_catchup_ms=med([x[1] for x in r[1:]]))
# edits on the user's side reach the kept-alive scene? unkeyed pose change on an unkeyed bone
pb = [p for p in rig.pose.bones if p.name.startswith("DEF-") is False and p.name == "torso"][0]
s2.frame_set(10); v0 = np.array(ch.evaluated_get(s2.view_layers[0].depsgraph).data.vertices[0].co)
pb.scale = (1.3, 1.3, 1.3)   # torso scale is not keyed by the test walk
bpy.context.view_layer.update()
s2.frame_set(10); v1 = np.array(ch.evaluated_get(s2.view_layers[0].depsgraph).data.vertices[0].co)
out["kept_alive_sees_user_edit"] = bool(np.abs(v1 - v0).max() > 1e-6)
pb.scale = (1, 1, 1)
print("RESULT", json.dumps(out, indent=1))
json.dump(out, open(os.path.join(HERE, "r_catchup.json"), "w"), indent=1)
