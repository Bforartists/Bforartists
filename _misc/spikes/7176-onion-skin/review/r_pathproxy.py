"""Review: does a private graph built from IDs (motion path operator) evaluate mesh geometry?
Object motion paths on the deformed mesh vs on the rig. Run: ... --python r_pathproxy.py -- <M|L>"""
import bpy, sys, os, time, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
size = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "rerun", "char_%s.blend" % size))
sc = bpy.context.scene; pc = time.perf_counter
rig = bpy.data.objects["rig"]; ch = bpy.data.objects["character"]
sc.frame_set(20)
out = dict(size=size)
def run(obj, f0, f1, reps=4):
    for o in sc.objects: o.select_set(False)
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    sc.frame_start, sc.frame_end = f0, f1
    ts = []
    for i in range(reps + 1):
        bpy.ops.object.paths_clear(only_selected=False)
        a = pc(); bpy.ops.object.paths_calculate(display_type='RANGE', range='SCENE'); ts.append((pc() - a) * 1e3)
    return med(ts[1:])
def med(a): return float(np.median(a))
for name, obj in (("rig_object_path", rig), ("mesh_object_path", ch)):
    a41 = run(obj, 1, 41); a21 = run(obj, 1, 21)
    per = (a41 - a21) / 20.0
    out[name] = dict(ms_41_frames=a41, ms_21_frames=a21, marginal_ms_per_frame=per, fixed_ms=a41 - 41 * per)
bpy.ops.object.paths_clear(only_selected=False)
# compare: hidden scene, same objects linked, per frame
s2 = bpy.data.scenes.new("h"); s2.collection.objects.link(rig); s2.collection.objects.link(ch)
s2.frame_set(1); ts = []
for f in range(2, 42):
    a = pc(); s2.frame_set(f); _ = len(ch.evaluated_get(s2.view_layers[0].depsgraph).data.vertices); ts.append((pc() - a) * 1e3)
out["hidden_scene_rig_plus_mesh_ms_per_frame"] = med(ts)
s2.collection.objects.unlink(ch); s2.frame_set(1); ts = []
for f in range(2, 42):
    a = pc(); s2.frame_set(f); ts.append((pc() - a) * 1e3)
out["hidden_scene_rig_only_ms_per_frame"] = med(ts)
bpy.data.scenes.remove(s2)
print("RESULT", json.dumps(out, indent=1))
json.dump(out, open(os.path.join(HERE, "r_pathproxy_%s.json" % size), "w"), indent=1)
