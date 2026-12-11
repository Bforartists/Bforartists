"""v6.0b P2/P3: Rigify foot contact from an IK start and from an FK start; one method per process. Usage: -- <out> <method AUTO|LAYER|KEYS|RIG_IK> <start ik|fk>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60"))
import h60, json, numpy as np, bpy
import puppet_v60 as V60, puppet_v60_layer as LAY
from h60 import G, at, mm
A_ = sys.argv[sys.argv.index("--")+1:]; OUT, METHOD, START = A_[0], A_[1], A_[2]; G.update(h60.init("rigify", OUT)); C, R, E, S, V57 = G["C"], G["R"], G["E"], G["S"], G["V57"]; sc = h60.sc(); sc.frame_start = 1; sc.frame_end = 32; h60.autokey(True); RES = dict(method=METHOD, start=START)
if METHOD == "AUTO": V60.MECHANISM[0] = "AUTO"; V60.set_force(None)
else: V60.set_force(METHOD)
if START == "ik": R.set_mode("ik"); R.vl.update()
FOOT = "foot_L"; BODY = "torso"; fwd = lambda d: np.array(R.fwd, float) * d
at(1); h60.move_ctrl(BODY, -np.array(R.up, float) * 0.10)
for f in (1, 12, 32): at(f); h60.key_all(f)
import time; t0 = time.time(); at(1); C.toggle(FOOT, "PIN_LOC")
for f, dx in ((6, 0.08), (12, 0.14)):
    at(f); h60.move_ctrl(BODY, fwd(dx)); h60.key_bone(BODY, f); h60.drag(([n for n in S.names if "spine" in n.lower() and n != FOOT] or [S.names[2]])[0], (0, 0.004, 0))
at(12); C.toggle(FOOT, "PIN_LOC"); RES["build_s"] = round(time.time() - t0, 1)
cl = E.read(); c = [x for x in cl if x["jn"] == FOOT][0]; RES["contact"] = (c["a"], c["b"], c["e"], E.methods.get(c.key())); pl = E.plant_of(c)["loc"]; j = h60.jidx(FOOT)
def d(f, sub=0.0): sc.frame_set(f, subframe=sub); R.rebind(); R.vl.update(); return mm(R.to_world(R.joint_world()[0][j]), R.to_world(pl))
RES["hold_whole_max_mm"] = round(max(d(f) for f in range(c["a"], c["e"] + 1)), 3); RES["hold_sub_max_mm"] = round(max(d(f, s) for f in range(c["a"], c["e"]) for s in (0.25, 0.5, 0.75)), 3)
RES["counts"] = h60.counts(); RES["limb_mode_found"] = {ln: R.limb_mode_found(ln) for ln in R.limbs}
RES["last_report"] = {m: {k: v for k, v in dd.items() if k in ("failed", "hold_mm", "keys", "layer_keys", "visible_vs_solve_max_mm")} for m, dd in (E.last_report.get("methods") or {}).items()}
Ph = h60.eval_series(range(1, 33)); Pr = h60.raw_series(range(1, 33)); RES["held_vs_raw_max_mm"] = round(max(float(np.linalg.norm(Ph[f] - Pr[f], axis=1).max()) * 1e3 for f in Ph), 1)
RES["playback_identical_mm"] = round(h60.playback_check(list(range(1, 33, 3))), 5)
h60.dump("tH_%s_%s.json" % (METHOD, START), RES); print("TH DONE", json.dumps(RES)[:1500])
