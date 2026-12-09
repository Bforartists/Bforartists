"""F3: native motion path operator as the proxy of a private depsgraph. Run: ... --python p1_paths.py -- S"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
size = args()[0]
rig, ch = load_size(size)
sc = bpy.context.scene
pc = time.perf_counter
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='POSE')
for c in rig.data.collections_all: c.is_visible = True      # test file only, never saved
arm = rig.data
print("bone enum:", [e.identifier for e in bpy.ops.pose.paths_calculate.get_rna_type().properties['range'].enum_items])
def select(names):
    for pb in rig.pose.bones: pb.select = pb.name in names
def n_paths():
    return sum(1 for pb in rig.pose.bones if pb.motion_path)
def run(label, names, f0, f1, reps=5):
    sc.frame_start, sc.frame_end = f0, f1
    select(names)
    ts = []
    for i in range(reps + 1):
        bpy.ops.pose.paths_clear(only_selected=False)
        a = pc(); r = bpy.ops.pose.paths_calculate(display_type='RANGE', range='SCENE', bake_location='HEADS'); ts.append((pc() - a) * 1e3)
    n = n_paths(); frames = f1 - f0 + 1
    out = dict(label=label, frames=frames, bones_with_path=n, result=str(r), first_ms=ts[0], median_ms=med(ts[1:]), ms_per_frame=med(ts[1:]) / frames,
               ms_per_frame_per_path=med(ts[1:]) / frames / max(n, 1))
    print(out); return out
allb = [b.name for b in arm.bones]
defb = [b.name for b in arm.bones if b.name.startswith("DEF-")]
res = []
fp0 = fingerprint()
for (f0, f1) in ((1, 41), (1, 21)):
    res.append(run("1 bone hand_ik.L", ["hand_ik.L"], f0, f1))
    res.append(run("DEF bones (160)", defb, f0, f1))
    res.append(run("all bones (706)", allb, f0, f1))
bpy.ops.pose.paths_clear(only_selected=False)
bpy.ops.object.mode_set(mode='OBJECT')
sc.frame_start, sc.frame_end = 1, 41
fp1 = fingerprint()
save_result("p1_paths_" + size, dict(runs=res, fingerprint_diff=[(k, str(a)[:100], str(b)[:100]) for k, a, b in fp_diff(fp0, fp1)], frame_unchanged=sc.frame_current == CUR_FRAME))
# marginal ms per frame from the two ranges
for lab in ("1 bone hand_ik.L", "DEF bones (160)", "all bones (706)"):
    a = [r for r in res if r["label"] == lab]
    print(lab, "marginal ms/frame (41f-21f)/20:", (a[0]["median_ms"] - a[1]["median_ms"]) / 20)
