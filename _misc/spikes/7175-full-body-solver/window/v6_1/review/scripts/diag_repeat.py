"""REVIEW v6.1: why does a frame show two poses (steps, 'first' scenario: 1.2 mm at frame 6)? -- <out>
Repeats the rt61 'first' steps, then visits frame 6 after different neighbours and dumps the pose-bone channels that differ, the solve count and S['static']."""
import sys, os, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]
G = rv.init("steps", OUT); C, R, S, V60, PW = G["C"], G["R"], G["S"], G["V60"], G["PW"]
import puppet_v61_live as LIVE
rs = random.Random(1)
def tick(): PW.tool_sync()
def chans():
    return {pb.name: np.concatenate([np.array(pb.location), np.array(pb.rotation_quaternion), np.array(pb.rotation_euler), np.array(pb.scale)]) for pb in R.ob.pose.bones}
# the rt61 'first' sequence (same random draws)
rv.enter(); rv.autokey(True); rv.at(6); tick()
v = np.array([rs.uniform(-1, 1), rs.uniform(-1, 1), rs.uniform(-0.5, 0.5)]); v = v / np.linalg.norm(v) * 0.05 * R.height_world
rv.drag(S.names[S.N // 2], v, ak=True); tick(); tick()
rv.leave(); rv.at(1); tick(); rv.rot_ctrl("mixamorig:LeftUpLeg", (1, 0, 0), 10); rv.key_bone("mixamorig:LeftUpLeg", 1); R.vl.update(); tick(); tick()
anim = set(LIVE.S["anim"]); rows = []
seen = {}
for prev in [5, 7, 1, 20, 6.5, 3, 6, 30, 5.75, 6.25, 2]:
    rv.at(prev); c0 = LIVE.S["solved"]; rv.at(6); solved = LIVE.S["solved"] - c0; P = rv.Pw().copy(); ch = chans()
    for k, (Pk, chk) in seen.items():
        d = float(np.linalg.norm(P - Pk, axis=1).max() * 1e3)
        if d > 0.05:
            diff = sorted([(round(float(np.abs(ch[b] - chk[b]).max()), 6), b, ((b, 0) in anim or (b, 1) in anim)) for b in ch if float(np.abs(ch[b] - chk[b]).max()) > 1e-6], reverse=True)[:6]
            rows.append(dict(prev=prev, vs_prev=k, mm=round(d, 3), solved_now=solved, chans=diff)); break
    seen[prev] = (P, ch)
static = {"%s|%d" % k: [round(x, 5) for x in v] for k, v in LIVE.S["static"].items()}
rv.log("DIAG", json.dumps(dict(rows=rows, n_static=len(static), lw=len(LIVE.S["lw"]), anim_n=len(anim)), default=str))
rv.dumpj("diag_repeat.json", dict(rows=rows, static=static))
