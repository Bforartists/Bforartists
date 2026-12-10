"""V61w (item 4a): the chest pulled back through the spine axis with the hips pinned, through the window's own Drag (skin grab): the largest jump of the SHOWN pose per mouse step, guard off / on. -- <out>   env P61_KIND plain|rigify"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_KIND", "plain")
G = rv.init(KIND, OUT); C, R, S, E, PW, V57 = G["C"], G["R"], G["S"], G["E"], G["PW"], G["V57"]
rv.autokey(False); hips = scn61.jname(S, "hips"); chest = scn61.jname(S, "chest")
up = np.array(R.up, float); fwd = np.array(R.fwd, float); MM = R.K * 1e-3
def rotup(v, deg): th = math.radians(deg); return math.cos(th) * v + math.sin(th) * np.cross(up, v) + (1 - math.cos(th)) * (up @ v) * up
C.toggle(hips, "PIN_LOC")   # hips pinned (timeless pin)
def case(off_mm, L_mm, theta, guard):
    PW.FLIP_GUARD[0] = guard; C.restore_all(C.init_snap); C.mem = None; C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate()
    P = C.joint_positions(); J = S.idx[chest]; hit = P[J] + fwd * off_mm * 1e-3
    plan = V57.plan_surface(S, P, J, hit, "auto", grab_ok=True); surf = dict(J=J, hit=hit, view=np.array(-fwd), plan=plan, mode="auto")
    d = C.begin_drag(plan["dj"], surf=surf); off_solver = R.to_world(d.offP[J]); dirv = rotup(-fwd, theta); n = int(L_mm / 5.0); prev = d.pose.P.copy(); big = 0.0; hits0 = getattr(d, "guard_hits", 0)
    for k in range(1, n + 1):
        d.surface_move(hit + dirv * 5e-3 * k + off_solver, "auto"); rv.rest(d) if False else None
        now = d.sess.pose.P.copy(); big = max(big, float(np.linalg.norm(now - prev, axis=1).max()) / MM); prev = now
    miss = float(np.linalg.norm(R.to_world(d.sess._pt(d.sess.pose)) - (hit + dirv * 5e-3 * n + off_solver)) * 1e3)
    hits = getattr(d, "guard_hits", 0) - hits0; d.cancel(); C.end_drag(); return dict(off=off_mm, L=L_mm, theta=theta, guard=guard, largest_step_mm=round(big, 1), end_miss_mm=round(miss, 1), guard_hits=hits)
rows = []
for off in (0, 30, 60):
    for th in (0, 5, -5, 10, -10, 20, -20, 30, -30):
        for g in (False, True): rows.append(case(off, 120, th, g)); rv.log("FLIP", rows[-1])
def agg(g):
    r = [x for x in rows if x["guard"] == g]; return dict(n=len(r), over100=sum(x["largest_step_mm"] > 100 for x in r), worst=max(x["largest_step_mm"] for x in r), median_end_miss=float(np.median([x["end_miss_mm"] for x in r])), hits=sum(x["guard_hits"] for x in r))
RES = dict(kind=KIND, off=agg(False), on=agg(True), rows=rows); rv.log("FLIP_RESULT", KIND, "guard off", RES["off"], "guard on", RES["on"]); rv.dumpj("flip_%s.json" % KIND, RES)
