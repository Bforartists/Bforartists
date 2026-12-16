"""Q2 cost: what does B-Bone evaluation cost? 1, 10 and 50 units of 8, 16 and 32 segments on a bound 20 000 vertex tube.
Time = view_layer.update() after every control (or bone) got a new small random rotation, i.e. the dependency graph
evaluating the armature, its constraints and the mesh deformation, like a frame change on an animated rig. Median of 50 repeats,
milliseconds, headless (CPU only). Also the plain chain with the same number of bones as the baseline.
Run: run_bfa.sh - tests/q2_cost.py"""
import os, sys, time, random, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
RINGS, SIDES = 2500, 8       # 20 000 vertices
REPEATS = 50
out = []


def build(n_bones):
    clear_scene()
    path = path_points('straight', length=3.0, n=60)
    pts = resample(path, n_bones)
    names = ["B.%03d" % (i + 1) for i in range(n_bones)]
    arm = make_armature("Rig", [(names, pts)])
    tube = make_tube("Tube", path, 0.1, RINGS, SIDES)
    # own simple weights (the heat solver on 20 000 vertices and 50 bones is slow and not what is measured):
    # each ring blends linearly between the two nearest bone centres
    vgs = [tube.vertex_groups.new(name=n) for n in names]
    for r in range(RINGS):
        f = r / (RINGS - 1) * n_bones - 0.5
        i0 = int(math.floor(f)); t = f - i0
        idx = list(range(r * SIDES, (r + 1) * SIDES))
        a, b = max(i0, 0), min(i0 + 1, n_bones - 1)
        if a == b:
            vgs[a].add(idx, 1.0, 'REPLACE')
        else:
            vgs[a].add(idx, 1.0 - t, 'REPLACE'); vgs[b].add(idx, t, 'REPLACE')
    tube.parent = arm
    md = tube.modifiers.new("Armature", 'ARMATURE'); md.object = arm
    return arm, tube


def time_updates(arm, bones):
    to_mode(arm, 'POSE')
    rnd = random.Random(1)
    for pb in bones:
        pb.rotation_mode = 'XYZ'
    ts = []
    bpy.context.view_layer.update()
    for _ in range(REPEATS):
        for pb in bones:
            pb.rotation_euler = (rnd.uniform(-.05, .05), rnd.uniform(-.05, .05), rnd.uniform(-.05, .05))
        t0 = time.perf_counter()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()      # makes sure the graph is evaluated, including the mesh
        ts.append((time.perf_counter() - t0) * 1000)
    # proof that the deformed mesh was really evaluated: it must differ from the rest mesh
    tube = bpy.data.objects["Tube"]
    moved = float(np.abs(eval_verts(tube) - orig_verts(tube)).max())
    assert moved > 1e-3, "the mesh was not evaluated"
    return statistics.median(ts), min(ts), max(ts), moved


for n in (1, 10, 50):
    arm, tube = build(n)
    med, lo, hi, mv = time_updates(arm, list(arm.pose.bones))
    out.append(dict(kind="plain chain", units=n, segments=1, bones=n, median_ms=med, min_ms=lo, max_ms=hi, mesh_moved_m=mv))
    print("plain", n, "bones: median %.2f ms (min %.2f max %.2f)" % (med, lo, hi))
    for seg in (8, 16, 32):
        arm, tube = build(n)
        convert(arm, units='PER_BONE', segments_mode='FIXED', segments=seg, keep_weights=True)
        ctrls = [pb for pb in arm.pose.bones if not pb.bone.use_deform]
        med, lo, hi, mv = time_updates(arm, ctrls)
        nb = len(arm.pose.bones)
        out.append(dict(kind="bendy with controls", units=n, segments=seg, bones=nb, median_ms=med, min_ms=lo, max_ms=hi, mesh_moved_m=mv))
        print("bendy", n, "units x", seg, "seg (%d bones): median %.2f ms (min %.2f max %.2f)" % (nb, med, lo, hi))
# split of the cost: the same 50 x 32 rig with the Armature modifier switched off (bones and constraints only)
arm, tube = build(50)
convert(arm, units='PER_BONE', segments_mode='FIXED', segments=32, keep_weights=True)
ctrls = [pb for pb in arm.pose.bones if not pb.bone.use_deform]
tube.modifiers["Armature"].show_viewport = False
to_mode(arm, 'POSE')
rnd = random.Random(1); ts = []
for pb in ctrls:
    pb.rotation_mode = 'XYZ'
for _ in range(REPEATS):
    for pb in ctrls:
        pb.rotation_euler = (rnd.uniform(-.05, .05), rnd.uniform(-.05, .05), rnd.uniform(-.05, .05))
    t0 = time.perf_counter(); bpy.context.view_layer.update(); bpy.context.evaluated_depsgraph_get(); ts.append((time.perf_counter() - t0) * 1000)
out.append(dict(kind="bendy with controls, Armature modifier off", units=50, segments=32, bones=len(arm.pose.bones), median_ms=statistics.median(ts), min_ms=min(ts), max_ms=max(ts)))
print("50 x 32, modifier off: median %.2f ms" % statistics.median(ts))
save_json("q2_cost.json", out)
