"""V61w (item 4c): Ctrl (rotate) and Alt (twist) on a joint dot, through the window's own invoke / modal. A press on a dot without a modifier stays a joint drag. -- <out>  env P61_KIND"""
import sys, os, json, math, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, ev61, scn61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_KIND", "plain")
G = rv.init(KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
P = C.joint_positions().copy(); cam = ev61.Cam(R, P, yaw=0.0); region, rv3d = ev61.install(PW, cam); ctx = ev61.Ctx(G, region, rv3d)
bpy.context.window_manager.puppet_w5.surface_drag = True; rv.autokey(False); RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:300])); rv.log("CA", "OK  " if ok else "FAIL", name, str(info)[:300])
    if not ok: FAIL.append(name)
names = {"plain": ("LeftArm", "RightUpLeg", "Spine1", "LeftHand"), "rigify": ("uarm_L", "thigh_R", "spine2", "hand_L"), "tentacle": ("t03", "t06", "t09", "t12.tip")}[KIND]
def jn(n): return next(s for s in S.names if s.split(":")[-1] == n)
rows = []
for n in names:
    j = S.idx[jn(n)]; x, y = [round(v) for v in cam.to2(P[j])]
    for tag, kw in (("plain", {}), ("ctrl", dict(ctrl=True)), ("alt", dict(alt=True))):
        C.restore_all(C.init_snap); C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate(); C.hover = None
        before = C.joint_positions().copy(); R.rebind(); _, D0 = R.joint_world(); D0 = np.array(D0).copy(); name, r, op, fin = ev61.run_drag(PW, ctx, x, y, (x + 60, y + 40), rest=rv.rest, **kw)
        after = C.joint_positions().copy(); moved = float(np.linalg.norm(after - before, axis=1).max() * 1e3); R.rebind(); _, D1 = R.joint_world(); D1 = np.array(D1); turn = max(float(np.degrees(np.arccos(np.clip((np.trace(D1[i] @ D0[i].T) - 1) / 2, -1, 1)))) for i in range(len(D0)))
        rows.append(dict(joint=n, mod=tag, key_goes_to=name, invoke=sorted(r) if r else None, surface=bool(getattr(op, "surface", False)) if op else None, mode=(op.d.surf.kind if op and getattr(op, "d", None) is not None and op.d.surf is not None else None), moved_mm=round(moved, 1), turned_deg=round(turn, 2)))
        rv.log("CA", rows[-1]); C.drag = None
    pl = [r for r in rows if r["joint"] == n]
    check("%s: press on the dot, no modifier = joint drag (not a surface drag), poses" % n, pl[0]["invoke"] == ["RUNNING_MODAL"] and not pl[0]["surface"] and pl[0]["moved_mm"] > 5, pl[0])
    for k in (1, 2): check("%s: %s on the dot starts a drag that poses" % (n, pl[k]["mod"]), pl[k]["invoke"] == ["RUNNING_MODAL"] and (pl[k]["moved_mm"] > 1 or pl[k]["turned_deg"] > 0.5), pl[k])
    rv.log("CA_INFO", n, "Ctrl/Alt surface drag:", [pl[1]["surface"], pl[2]["surface"]], "(False = the joint has no turnable section: plain pull)")
rv.dumpj("ctrlalt_%s.json" % KIND, dict(rows=rows, results=RES, failed=FAIL)); rv.log("CA_RESULT", KIND, "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
