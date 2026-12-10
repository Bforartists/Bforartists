"""v5.9: the timer path driven by hand: the state machine of V59.tick (hint, stable digest, slices, guards) with simulated time. Not the real timer. -- <out>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/p59")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/scenes"))
import h59, json, time, numpy as np, bpy
import tentacle_wall as TW
from h59 import G, at, mm
OUT = sys.argv[sys.argv.index("--") + 1]; G.update(h59.init("tube", OUT)); C, R, S, E, V59 = G["C"], G["R"], G["S"], G["E"], G["V59"]
TW.build(G); RES = {}
c = E.list()[0]; pl = E.plants[c.key()]["loc"]; jt = h59.jidx("t12.tip")
def hold(): return max(mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl)) for f in range(15, 41) if (at(f) or True))
h59.autokey(False); at(28); h59.rot_ctrl("t06", (0, 1, 0), 25.0); h59.key_bone("t06", 28); at(28)
E.dirty_hint = True; log = []; t = 0.0
for i in range(300):
    t0 = time.perf_counter(); nxt = V59.tick(C, now=t); dt = (time.perf_counter() - t0) * 1e3; log.append((i, round(dt, 1), E.status, E.job is not None)); t += 0.1
    if i > 3 and E.job is None and E.status == "up to date": break
RES["ticks"] = len(log); RES["tick_ms_max"] = max(l[1] for l in log); RES["tick_ms_median"] = float(np.median([l[1] for l in log])); RES["first_ticks"] = log[:6]; RES["status_texts"] = sorted({l[2] for l in log if l[2].startswith("updating")})[:4]; RES["status_last"] = log[-1][2]
RES["hold_after_ticks_mm"] = round(hold(), 3)
# guards: a running tool drag, playback
E.dirty_hint = True; C.drag = object(); r1 = V59.tick(C, now=t, force=False); RES["tick_during_tool_drag_returns"] = r1; C.drag = None
print("TI", json.dumps(RES)); h59.dump("ti.json", RES)
