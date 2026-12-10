"""v6.0 table B: plain biped, hips keyed moving, left foot contact 1-12, right foot 10-22 (overlapping), right hand on a wall 5-18. One method per process. Usage: -- <out> <method HOLDER|KEYS|LAYER> [kind=plain]"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60"))
import h60, json, math, time, numpy as np, bpy
import puppet_v60 as V60, puppet_v60_build as B, puppet_v60_layer as LAY, puppet_v60_ik as IKM
from h60 import G, at, mm
A_ = sys.argv[sys.argv.index("--") + 1:]; OUT = A_[0]; METHOD = A_[1]; KIND = A_[2] if len(A_) > 2 else "plain"; RES = dict(method=METHOD, kind=KIND)
OPT = dict(x.split('=',1) for x in A_ if '=' in x); TAG = OPT.get('tag', METHOD)
G.update(h60.init(KIND, OUT)); C, R, S, E, V57 = G["C"], G["R"], G["S"], G["E"], G["V57"]; V60.set_force(METHOD); LAY.INTERP[0] = OPT.get('interp', 'LINEAR'); LAY.STEP[0] = float(OPT.get('step', 0.5)); V60.REFINE = int(OPT.get('refine', 2)); sc = h60.sc(); sc.frame_start = 1; sc.frame_end = 32; h60.autokey(True)
J = dict(foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot", hand_R="mixamorig:RightHand"); BODY = "mixamorig:Hips"; SPINE = "mixamorig:Spine"; SHIN_L = "mixamorig:LeftLeg"
FR = list(range(1, 33)); chg = {}; pre = {}; orig = V60.after_action
def wrap(core, frame, what="drag", **kw):
    at(frame); pre[frame] = h60.Pw().copy(); fs = sorted(f for f in pre if f != frame); b = {f: h60.eval_series([f])[f] for f in fs}
    r = orig(core, frame, what, **kw); dd = {f: float(np.linalg.norm(h60.eval_series([f])[f] - b[f], axis=1).max() * 1e3) for f in fs}; chg[frame] = round(max(dd.values() or [0.0]), 3); chg[str(frame) + "_at"] = max(dd, key=dd.get) if dd else None
    at(frame); chg[str(frame) + "_self"] = round(float(np.linalg.norm(h60.Pw() - pre[frame], axis=1).max() * 1e3), 4); return r
V60.after_action = wrap
fwd = lambda d: np.array(R.fwd, float) * d
def key_body(f, dx):
    at(f); h60.move_ctrl(BODY, fwd(dx)); h60.key_bone(BODY, f); h60.drag(SPINE, (0, 0.004, 0))   # the hips move (plain keys), then a small puppet pose = the puppet action
def press(jn, f): at(f); return C.toggle(jn, "PIN_LOC")
t0 = time.time()
at(1); h60.move_ctrl(BODY, -np.array(R.up, float) * 0.10)
for f in (1, 12, 22, 32): at(f); h60.key_all(f)
at(1); press(J["foot_L"], 1)
at(5); target = h60.Pw()[h60.jidx(J["hand_R"])] + fwd(0.28) + np.array(R.up, float) * 0.12; h60.drag_to(J["hand_R"], target); press(J["hand_R"], 5)
key_body(10, 0.10); press(J["foot_R"], 10); key_body(12, 0.14); press(J["foot_L"], 12); key_body(18, 0.22); press(J["hand_R"], 18); key_body(22, 0.30); press(J["foot_R"], 22); key_body(32, 0.40)
V60.after_action = orig; RES["build_s"] = round(time.time() - t0, 1)
cl = E.read(); RES["contacts"] = [(c["jn"].split(":")[-1], c["a"], c["b"], c["e"], E.methods.get(c.key())) for c in cl]; RES["counts"] = h60.counts()
SPEC = {c["jn"].split(":")[-1]: c for c in cl if c["kind"] == "loc"}
def dist(c, f, sub=0.0):
    sc.frame_set(f, subframe=sub); R.rebind(); R.vl.update(); pl = E.plant_of(c)["loc"]; return mm(R.to_world(R.joint_world()[0][R.S.idx[c["jn"]]]), R.to_world(pl))
RES["hold"] = {n: dict(whole_max=round(max(dist(c, f) for f in range(c["a"], c["e"] + 1)), 3), sub_max=round(max(dist(c, f, s) for f in range(c["a"], c["e"]) for s in (0.25, 0.5, 0.75)), 3)) for n, c in SPEC.items()}
Ph = h60.eval_series(FR)
def raw(): return h60.raw_series(FR)
Pr = raw(); st = lambda P: {f: np.linalg.norm(P[f] - P[f - 1], axis=1) * 1e3 for f in FR[1:]}; sh, sr = st(Ph), st(Pr)
RES["pops"] = {n: dict(pop_in=round(max(float(np.abs(sh[f] - sr[f]).max()) for f in range(max(c["a"], 2), c["a"] + 2)), 2), pop_out=round(max(float(np.abs(sh[f] - sr[f]).max()) for f in range(c["e"], min(c["e"] + 4, 32))), 2)) for n, c in SPEC.items()}
RES["held_vs_raw_in_contact_max_mm"] = round(max(float(np.linalg.norm(Ph[f] - Pr[f], axis=1).max()) * 1e3 for f in FR), 1)
Ang = h60.bone_angles(FR); sd = []
for c in list(Ang[1]):
    q = np.array([Ang[f][c] for f in FR]); d = np.einsum('ij,ij->i', q[1:], q[:-1]); sd.append(float(np.abs(np.diff(2 * np.degrees(np.arccos(np.clip(np.abs(d), 0, 1))))).max()))
RES["jitter_max_deg"] = round(max(sd), 3); RES["keypose_change_by_write_down_mm"] = chg
def lay(): 
    cb = LAY.cb_of(C); return {} if cb is None else {(fc.data_path, fc.array_index): [(round(k.co.x, 6), k.co.y) for k in fc.keyframe_points] for fc in cb.fcurves}
h60.refresh(); d0 = h60.curve_dump(); l0 = lay(); h60.refresh(); d1 = h60.curve_dump(); l1 = lay()
RES["idempotent_curve_values_differ"] = h60.curve_diff(d0, d1) + sum(1 for k in set(l0) | set(l1) if l0.get(k) != l1.get(k))
RES["playback_identical_mm"] = round(h60.playback_check(list(range(1, 33, 3))), 5); RES["objects"] = [o.name for o in bpy.data.objects if o.name.startswith("Puppet")]; RES["counts_final"] = h60.counts()
if "save" in A_:
    import os; sd = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"); at(1); bpy.ops.wm.save_as_mainfile(filepath=sd + "/biped_steps.blend", copy=True); print("ARMATURE", R.ob.name)
# item 1 acceptance
V60.after_action = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("write-down from normal mode")); h60.autokey(False); before = h60.curve_dump(); l_b = lay()
at(6); h60.rot_ctrl(SHIN_L, (1, 0, 0), 20.0); h60.key_bone(SHIN_L, 6); RES["item1_other_curve_values_differ"] = h60.curve_diff(before, h60.curve_dump(), skip_bones=(SHIN_L,)); RES["item1_layer_values_differ"] = int(l_b != lay())
RES["item1_left_foot_drift_mm"] = round(dist(SPEC["LeftFoot"], 6), 2)
np.save(OUT + "/tB_%s_P.npy" % TAG, np.array([Ph[f] for f in FR]))
h60.dump("tB_%s.json" % TAG, RES); print("TB DONE", METHOD)
