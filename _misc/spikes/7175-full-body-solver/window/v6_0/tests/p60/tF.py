"""v6.0 cost model: per-frame costs of evaluation, puppet solve, write-back rounds, key writing; layer playback cost; 2000 dummy channels. Usage: -- <out> <kind tube|plain>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h60, json, time, numpy as np, bpy, os
import puppet_v60 as V60, puppet_v60_build as B, puppet_v60_layer as LAY
from h60 import G, at
KIND = sys.argv[sys.argv.index("--")+2]; OUT = sys.argv[sys.argv.index("--")+1]; G.update(h60.init(KIND, OUT)); C, R, E, S, V57 = G["C"], G["R"], G["E"], G["S"], G["V57"]; RES = dict(kind=KIND, joints=S.N, bones=len(R.pb), constraints=sum(len(p.constraints) for p in R.pb)); sc = h60.sc(); sc.frame_end = 40; h60.autokey(True)
V60.set_force("LAYER")
for f in (1, 40): at(f); h60.key_all(f)
ROOT = "t01" if KIND == "tube" else "mixamorig:Hips"; at(40); h60.move_ctrl(ROOT, (0.3, 0, 0)); h60.key_bone(ROOT, 40)
JN = "t12.tip" if KIND == "tube" else "mixamorig:LeftFoot"
def tm(fn, n=1):
    t = time.perf_counter()
    for _ in range(n): fn()
    return (time.perf_counter() - t) / n * 1e3
RES["frame_set_ms_no_layer"] = round(tm(lambda: [sc.frame_set(f) for f in range(1, 41)], 3) / 40, 3)
at(5); C.toggle(JN, "PIN_LOC"); at(24); C.toggle(JN, "PIN_LOC"); 
t = time.perf_counter(); rep = V60.rebuild_all(C); RES["rebuild_all_ms_19_frames_whole_and_half"] = round((time.perf_counter() - t) * 1e3, 1)
RES["layer_keys"] = LAY.n_keys(C); RES["frames_in_contact"] = 19
RES["layer_keys_per_100_contact_frames"] = round(LAY.n_keys(C) / 19 * 100)
RES["frame_set_ms_with_layer"] = round(tm(lambda: [sc.frame_set(f) for f in range(1, 41)], 3) / 40, 3)
LAY.set_hold(C, False); RES["frame_set_ms_layer_muted"] = round(tm(lambda: [sc.frame_set(f) for f in range(1, 41)], 3) / 40, 3); LAY.set_hold(C, True)
# solve cost: one frame
ctx = B.make_ctx(C, 14, E.holding(), E.holding(), []); E.compute_plants(force=False)
RES["solve_at_ms_per_frame"] = round(tm(lambda: B.solve_at(ctx, 14.0), 5), 2); B.restore_view(ctx)
# eval cost inside solve: one frame_set + view_layer update, and one rig evaluation after a write
RES["frame_set_plus_vl_update_ms"] = round(tm(lambda: (sc.frame_set(14), R.vl.update()), 20), 3)
def writeback(): R.pb[list(R.pb.keys())[3]].location = (0, 0, 0.0001); R.vl.update()
RES["write_back_one_rig_evaluation_ms"] = round(tm(writeback, 20), 3)
def keywrite():
    fc = [f for f, _ in V57.all_fcurves(R.ob)][0]; 
    for i in range(20): fc.keyframe_points.insert(30.0 + i * 0.01, 0.0, options={'FAST'}, keyframe_type='GENERATED')
    fc.update()
    V60.remove_points(fc, lambda k: k.co.x > 30 and k.type == 'GENERATED')
RES["write_20_keys_and_remove_ms"] = round(tm(keywrite, 3), 3)
# 2000 dummy keyed channels
ob = R.ob; act = ob.animation_data.action
for i in range(2000):
    ob["dummy%d" % i] = 0.0; ob.keyframe_insert('["dummy%d"]' % i, frame=1); ob["dummy%d" % i] = 1.0; ob.keyframe_insert('["dummy%d"]' % i, frame=40)
RES["curves_total_after_dummy"] = len(V57.all_fcurves(ob))
RES["frame_set_ms_with_layer_and_2000_dummy_curves"] = round(tm(lambda: [sc.frame_set(f) for f in range(1, 41)], 2) / 40, 3)
t = time.perf_counter(); V60.rebuild_all(C); RES["rebuild_all_ms_with_2000_dummy_curves"] = round((time.perf_counter() - t) * 1e3, 1)
t = time.perf_counter(); LAY.dirty_contacts(C); RES["dirty_scan_ms_with_2000_dummy_curves"] = round((time.perf_counter() - t) * 1e3, 1)
bpy.ops.wm.save_as_mainfile(filepath=OUT + "/cost_with_layer.blend", copy=True); RES["file_bytes_with_layer_and_dummy"] = os.path.getsize(OUT + "/cost_with_layer.blend")
h60.dump("tF_%s.json" % KIND, RES); print("TF DONE")
