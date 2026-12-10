"""REVIEW v6.2 (A.3): the spike of a free limb on quarter frames after a 45 degree edit (delivered rule). Logs per quarter frame: did the root give (second attempt), the miss, the free hand position.
args: out kind ctrl frame deg joint_to_watch"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p62"))
import h62
from h62 import *
import puppet_v60_build as B

OUT, KIND, CTRL, F, DEG, WJ = A[0], A[1], A[2], float(A[3]), float(A[4]), A[5]
open_scene(KIND, OUT); rv.autokey(False); f = int(F)
LOG = {}
orig = B.solve_at


def spy(c, t, pins=None, here=False, _noedit=False, **kw):
    rep0 = dict(c.rep.get("root_gave", {})) if hasattr(c, "rep") else {}
    r = orig(c, t, pins=pins, here=here, _noedit=_noedit, **kw)
    if r is not None:
        e = LOG.setdefault(round(float(t), 4), [])
        e.append(dict(noedit=_noedit, root_gave=(round(float(t), 4) in {round(float(k), 4) for k in c.rep.get("root_gave", {})}) and t not in rep0, miss=round(float(r.get("miss") or 0), 2),
                      hand=[round(float(x) * 1e3, 1) for x in R().to_world(r["P"][rv.jidx(WJ)])], root=[round(float(x) * 1e3, 1) for x in R().to_world(r["P"][0])]))
    return r


B.solve_at = spy
rv.enter(); tick(2)
ts = [f - 3 + k * 0.25 for k in range(25)]
before = {t: pose_at(t)[rv.jidx(WJ)].copy() for t in ts}
LOG.clear()
rv.leave(); rv.at(f); tick(2); rv.rot_ctrl(CTRL, (1, 0, 0), DEG); rv.key_bone(CTRL, f); R().vl.update(); tick(2)
LOG.clear(); LIVE.CACHE.clear()
after = {}
for t in ts: rv.at(t); after[t] = rv.Pw()[rv.jidx(WJ)].copy()
rows = []
for i, t in enumerate(ts):
    st = float(np.linalg.norm(after[t] - after[ts[i - 1]]) * 1e3) if i else 0.0
    rows.append(dict(t=t, step_mm=round(st, 1), before_step=round(float(np.linalg.norm(before[t] - before[ts[i - 1]]) * 1e3), 1) if i else 0.0, solves=LOG.get(round(t, 4), [])))
json.dump(rows, open(os.path.join(OUT, "spike.json"), "w"), indent=1)
for r_ in rows: rv.log("T", r_["t"], "step", r_["step_mm"], "before", r_["before_step"], json.dumps(r_["solves"]))
