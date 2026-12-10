"""Reviewer (Q4): which bones the writer cannot predict (constraint it does not know -> first-order guess + extra write rounds), rounds and rig-vs-solver gap per move, pin slip on the rig.
Optional: mute named constraints first (bone:constraint name,...) to prove the cause.
usage: -- <map json> <dragged joint> <pins joint:kind,...> <offset fwd,up,left metres> <moves> <out json> [mute=bone:cname,...] [label=...]"""
import sys, os, json
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy, numpy as np
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]
MAP, DJ, PINS, OFF, NM, OUT = A[:6]; OPT = dict(a.split("=", 1) for a in A[6:] if "=" in a)
R = pp.Rig(MAP, os.environ.get("TEMP", ".")); S = R.S
muted = []
for bc in [x for x in OPT.get("mute", "").split(",") if x]:
    b, c = bc.split(":", 1); k = R.pb[b].constraints[c]; muted.append((b, c, k.type, k.influence)); k.mute = True
R.vl.update()
miss = {}
orig = pp.Rig._predict_constrained
def spy(self, name, act, M_t, st):
    out = orig(self, name, act, M_t, st)
    if out is None: miss[name] = miss.get(name, 0) + 1
    return out
pp.Rig._predict_constrained = spy
sol = R.make_solver("puppet")
MODE = OPT.get("mode", "fk")
if MODE == "fk": R.reset_pose("fk")
sw0 = {"%s/%s" % bp: float(R.pb[bp[0]][bp[1]]) for bp in R.switches}
P_start, _ = R.joint_world(); pose = R.read_pose()[0]
read_gap = float(np.linalg.norm(pose.P - P_start, axis=1).max() / R.K * 1e3)
pins = []
for pk in PINS.split(","):
    j, k = pk.split(":"); pins.append(dict(joint=j, kind=k))
dj = S.idx[DJ]
f, u, l = [float(x) for x in OFF.split(",")]
off = (f * R.fwd + u * R.up + l * R.lat) * R.K
sess = pp.DragSession(R, sol, MODE, pinned=[]).press(pose.copy(), dj, pin_specs=pins, authored=False)
P0, _ = R.joint_world(); pj = [S.idx[p["joint"]] for p in pins if p["kind"] in ("loc", "both")]
rows = []
n = int(NM)
for k in range(1, n + 1):
    t = pose.P[dj] + off * k / n
    sess.move(t); sess.write_step()
    P, _ = R.joint_world()
    slip = float(max([np.linalg.norm(P[j] - P0[j]) for j in pj], default=0.0) / R.K * 1e3)
    sol_slip = float(max([np.linalg.norm(sess.pose.P[j] - P0[j]) for j in pj], default=0.0) / R.K * 1e3)
    gap = np.linalg.norm(P - sess.pose.P, axis=1) / R.K * 1e3
    rows.append(dict(move=k, rounds=int(R.last_rounds), gaps_per_round=[round(g, 2) for g in R.last_gaps], gap_max=round(float(gap.max()), 2), gap_joint=S.names[int(np.argmax(gap))],
                     rig_pin_slip=round(slip, 2), solver_pin_slip=round(sol_slip, 2), dragged_miss=round(float(np.linalg.norm(P[dj] - t) / R.K * 1e3), 1)))
fr = sess.release()
P, _ = R.joint_world()
sw1 = {"%s/%s" % bp: float(R.pb[bp[0]][bp[1]]) for bp in R.switches}
out = dict(mode=MODE, switches_before=sw0, switches_after=sw1, read_vs_rig_at_press_mm=round(read_gap, 2), map=MAP, label=OPT.get("label"), muted=muted, unknown_constraint_bones=miss, moves=rows, release_unfollowed=fr.get("unfollowed"),
           release_rig_pin_slip=round(float(max([np.linalg.norm(P[j] - P0[j]) for j in pj], default=0.0) / R.K * 1e3), 2))
json.dump(out, open(OUT, "w"), indent=1)
print("MODE", MODE, "switches", sw0, "->", sw1, "read vs rig at press mm", round(read_gap, 2))
print("UNKNOWN", miss); print("MUTED", muted)
for r in rows: print("MOVE", r)
print("RELEASE", out["release_unfollowed"], "pin slip", out["release_rig_pin_slip"])
