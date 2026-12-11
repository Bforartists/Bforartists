"""v6.0b P5: live evaluation experiment. Usage: -- <out> <kind tube|plain|rigify>"""
import sys, os, time; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h60, json, numpy as np, bpy, random
import puppet_v60 as V60, puppet_v60_live as LIVE
from h60 import G, at, mm
OUT, KIND = sys.argv[sys.argv.index("--")+1], sys.argv[sys.argv.index("--")+2]; G.update(h60.init(KIND, OUT)); C, R, E, S, V57 = G["C"], G["R"], G["E"], G["S"], G["V57"]; sc = h60.sc(); sc.frame_end = 32; h60.autokey(True); RES = dict(kind=KIND)
V60.set_force("KEYS")   # only to make the contact keys; the layer / generated keys are removed again below
if KIND == "tube": JN, ROOT = "t12.tip", "t01"
elif KIND == "plain": JN, ROOT = "mixamorig:LeftFoot", "mixamorig:Hips"
else: JN, ROOT = "foot_L", "torso"
for f in (1, 32): at(f); h60.key_all(f)
at(32); h60.move_ctrl(ROOT, (0.3, 0, 0)); h60.key_bone(ROOT, 32); at(4); C.toggle(JN, "PIN_LOC"); at(20); C.toggle(JN, "PIN_LOC")
# strip everything the tool generated: raw animation + contact keys only
import puppet_v60_build as B, puppet_v60_ik as IKM, puppet_v60_layer as LAY
ctx = B.make_ctx(C, 1, [], [], []); B.take_out_generated(ctx, -1e6, 1e6); IKM.remove_all_records(C); RES["generated_keys_left"] = h60.counts()["generated"]
c = E.read()[0]; E.compute_plants(E.holding()); pl = E.plants[c.key()]["loc"].copy(); j = h60.jidx(JN); FR = list(range(1, 33))
def d(f): sc.frame_set(f); R.rebind(); R.vl.update(); return mm(R.to_world(R.joint_world()[0][j]), R.to_world(pl))
def loop(n=5):
    t = time.perf_counter()
    for _ in range(n):
        for f in FR: sc.frame_set(f)
    return (time.perf_counter() - t) / (n * len(FR)) * 1e3
RES["frame_set_ms_off"] = round(loop(), 3); RES["hold_off_max_mm"] = round(max(d(f) for f in range(c["a"], c["e"] + 1)), 2)
print("TKSTEP enable live", flush=True); LIVE.enable(True); LIVE.STATS.update(calls=0, solved=0, ms=0.0); RES["frame_set_ms_live"] = round(loop(2), 2); RES["live_solve_ms_per_solved_frame"] = round(LIVE.STATS["ms"] / max(LIVE.STATS["solved"], 1), 2)
RES["hold_live_max_mm"] = round(max(d(f) for f in range(c["a"], c["e"] + 1)), 3)
print("TKSTEP looped", flush=True)
# scrub-order independence: sequential vs random order, same frames
seq = {}; 
for f in FR: sc.frame_set(f); R.rebind(); seq[f] = R.to_world(R.joint_world()[0]).copy()
order = FR[:]; random.Random(7).shuffle(order); rnd = {}
for f in order: sc.frame_set(f); R.rebind(); rnd[f] = R.to_world(R.joint_world()[0]).copy()
RES["scrub_order_max_diff_mm"] = round(max(float(np.linalg.norm(seq[f] - rnd[f], axis=1).max()) * 1e3 for f in FR), 4)
# what keying in normal mode stores at a corrected frame
at(12); mid = [n for n in R.pb.keys()][3]; pb = R.pb[mid]; raw_before = list(pb.location)
LIVE.enable(False); at(12); raw = np.array(R.pb[ROOT].location).copy(); raw_tip = h60.Pw()[j].copy(); LIVE.enable(True); at(12); live_tip = h60.Pw()[j].copy()
RES["tip_raw_vs_live_at_12_mm"] = round(mm(raw_tip, live_tip), 2)
kk = [p.name for p in R.pb][2]; pbk = R.pb[kk]; v_live = list(pbk.rotation_quaternion); LIVE.enable(False); at(12); v_raw = list(pbk.rotation_quaternion); LIVE.enable(True); at(12)
pbk.keyframe_insert("rotation_quaternion", frame=12, group=kk); fc = [f for f, _ in V57.all_fcurves(R.ob) if f.data_path == 'pose.bones["%s"].rotation_quaternion' % kk and f.array_index == 1][0]
kv = [k.co.y for k in fc.keyframe_points if abs(k.co.x - 12) < 1e-3][0]; RES["keyed_value_is_live_not_raw"] = bool(abs(kv - v_live[1]) < 1e-5 and abs(kv - v_raw[1]) > 1e-5)
print("TKSTEP keyed", flush=True)
# a tiny render: what does the render see
import mathutils
if not sc.camera:
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); cam.location = (0, -6, 1.2); cam.rotation_euler = (1.5708, 0, 0); sc.camera = cam
sc.render.resolution_x = 16; sc.render.resolution_y = 16; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.cycles.device = 'CPU'; sc.render.filepath = OUT + "/r_"; sc.frame_start = 10; sc.frame_end = 12
seen = []
def rp(scene, dg=None):
    ev = R.ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); seen.append((scene.frame_current, float(np.linalg.norm(np.array(ev.matrix_world @ ev.pose.bones[[b for b in R.org if b][0] if False else list(R.pb.keys())[-1]].tail) - 0))))
bpy.app.handlers.render_pre.append(rp)
try: bpy.ops.render.render(animation=True); RES["render"] = "ran, frames seen by render_pre: %s" % [(f, round(v, 4)) for f, v in seen]
except Exception as e: RES["render"] = "failed %r" % (e,)
bpy.app.handlers.render_pre.remove(rp)
# what a file saved in this state shows in plain Blender: the raw animation (no handler, no layer)
LIVE.enable(False); RES["plain_blender_hold_max_mm"] = round(max(d(f) for f in range(c["a"], c["e"] + 1)), 2)
h60.dump("tK_%s.json" % KIND, RES); print("TK DONE", json.dumps(RES))
