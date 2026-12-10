"""Q2: the spine share rule. Solver only (DragSession.move: exact, unbudgeted, nothing written). Variants of the SAME kit solver, switched at run time:
  stock      : as frozen
  noshare    : share_groups = []
  nohold     : the dragged joint's orientation hold (preset press_e, hold_dragged) is not applied when the dragged joint belongs to a share group   <- proposed fix
  fdcheck    : finite-difference check of the share rows (_share_rows) against the residual (is the Jacobian right?)
bforartists -b <blend> --python exp_share.py -- <map> <out.json> [kind=cloudrig|plain]
"""
import sys, os, json, math
A = sys.argv[sys.argv.index("--") + 1:]
MAP, OUT = A[0], A[1]; OPT = dict(a.split("=", 1) for a in A[2:] if "=" in a)
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
for p_ in (CODE + "/solver", CODE, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2/scripts")):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy
import numpy as np
import puppet as pp
import solve_puppet as SP
KIND = OPT.get("kind", "cloudrig")
if KIND == "plain":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    MAP = os.environ["TEMP"] + "/plain_map.json"; json.dump(plain5.auto_map(arm, meshes), open(MAP, "w"), indent=1)
R = pp.Rig(MAP, os.environ.get("TEMP", ".")); S = R.S; K = R.K
R.reset_pose(None); R.vl.update()
sv = R.map.get("solver", {})
SHARE = set(S.idx[n] for g in sv.get("share_groups", []) for n in g)
print("share groups", sv.get("share_groups"), "hold", sv.get("hold_orientation"), "stages", SP.derive_stages(S, R.up, sv.get("stages")))
FWD, UP = R.fwd, R.up; LAT = np.cross(UP, FWD)
orig_inner = SP.PuppetStaged.inner


def make(variant):
    if variant == "noshare": sol = R.make_solver("puppet", share_groups=[])
    else: sol = R.make_solver("puppet")
    if variant == "nohold":
        def inner(self, dj, _o=orig_inner):
            new = dj not in self.cache; inn = _o(self, dj)
            if new and dj in SHARE: inn.hold_dragged = False          # the fix under test: no orientation hold on a dragged joint of a share group
            return inn
        sol.inner = inner.__get__(sol, SP.PuppetStaged)
    return sol


def rot_deg(Ra, Rb):
    c = (np.trace(Ra.T @ Rb) - 1) / 2; return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def run(variant, dj_name, off, pins):
    sol = make(variant); pose0 = R.read_pose()[0]; dj = S.idx[dj_name]
    sess = pp.DragSession(R, sol, "keep").press(pose0.copy(), dj, pin_specs=[dict(joint=j, kind=k) for j, k in pins], authored=False)
    tgt = pose0.P[dj] + off
    for t in np.linspace(0, 1, 21)[1:]: sess.move(pose0.P[dj] + t * off)
    p = sess.pose; R.clear_base()
    out = dict(variant=variant, drag=dj_name, off_mm=[round(float(x) * 1e3 / K, 1) for x in off], pins=pins,
               moved_mm=round(float(np.linalg.norm(p.P[dj] - pose0.P[dj])) / K * 1e3, 1), miss_mm=round(float(np.linalg.norm(p.P[dj] - tgt)) / K * 1e3, 1),
               bends_deg={S.names[j]: round(rot_deg(p.L[j], pose0.L[j]), 2) for j in sorted(SHARE)},
               world_tilt_deg={S.names[j]: round(rot_deg(p.W[j], pose0.W[j]), 2) for j in sorted(SHARE)},
               hips_moved_mm=round(float(np.linalg.norm(p.P[0] - pose0.P[0])) / K * 1e3, 2),
               head_moved_mm=round(float(np.linalg.norm(p.P[S.idx[R.map["roles"].get("head", "head_end")]] - pose0.P[S.idx[R.map["roles"].get("head", "head_end")]])) / K * 1e3, 1) if "head_end" in S.idx or "head" in R.map["roles"] else None,
               P=p.P.tolist())
    return out


def fdcheck(sc=0.25, hs=0.3):
    """the share rows against finite differences of the share residual, at a bent pose"""
    sol = R.make_solver("puppet"); inn = sol.inner(-1)
    rng = np.random.default_rng(3); pose0 = R.read_pose()[0]
    rv = pose0.rv.copy()
    for j in SHARE: rv[j] = rng.normal(size=3) * sc
    rv[0] = rng.normal(size=3) * hs
    P, W, L = SP.fk_fast(S, pose0.root, rv); ref = SP.Reference(pose0.rv.copy(), pose0.W.copy(), pose0.P.copy())
    Jsh, e0 = inn._share_rows(W, rv, ref)
    worst = 0.0; rows = []
    for j in sorted(SHARE):
        c0 = inn.jcol[j][0]
        for a in range(3):
            d = np.zeros(inn.ndof); d[c0 + a] = 1e-6
            _, rv2 = inn._apply(pose0.root, rv, W, d, clamp=False)
            P2, W2, L2 = SP.fk_fast(S, pose0.root, rv2); _, e2 = inn._share_rows(W2, rv2, ref)
            num = (e2 - e0) / 1e-6            # change of (mean - s)
            ana = Jsh[:, c0 + a]               # the rows: J d = e asks for d that ... e decreases toward 0 when J d = e
            rows.append(dict(joint=S.names[j], axis=a, num=np.round(num, 4).tolist(), ana=np.round(ana, 4).tolist()))
            worst = max(worst, float(np.abs(num + ana).max()))   # sign convention: e(d) = e0 - J d  ->  de/dd = -J
    return dict(max_abs_err=round(worst, 5), rows=rows[:6])


res = dict(map=MAP, fd=fdcheck(), fd_scan={"%g_%g" % (a, b): fdcheck(a, b)["max_abs_err"] for a in (0.0, 0.01, 0.05, 0.1, 0.25) for b in (0.0, 0.3)})
print("FDSCAN", json.dumps(res["fd_scan"]))
if OPT.get("fdonly"): json.dump(res, open(OUT, "w")); sys.exit(0)
print("FD", json.dumps(res["fd"]["max_abs_err"]))
m = 1.0 * K
J = lambda n: n if n in S.idx else None
chest = R.map["roles"].get("chest"); head = "head_end" if "head_end" in S.idx else [n for n in S.names if "HeadTop" in n][0]
hips = R.map["roles"].get("hips")
feet = []  # default part pins (feet) are on by default in DragSession
cases = [("chest fwd100 | hips both", chest, 0.10 * FWD * m, [(hips, "both")]),
         ("chest down100 | hips both", chest, -0.10 * UP * m, [(hips, "both")]),
         ("chest side100 | hips both", chest, 0.10 * LAT * m, [(hips, "both")]),
         ("chest fwd100 | hips loc", chest, 0.10 * FWD * m, [(hips, "loc")]),
         ("chest back150 | feet", chest, -0.15 * FWD * m, []),
         ("head down | hips both", head, (0.10 * FWD - 0.12 * UP) * m, [(hips, "both")]),
         ("head down+side | hips both", head, (0.10 * FWD - 0.12 * UP + 0.08 * LAT) * m, [(hips, "both")]),
         ("head back | hips both", head, (-0.12 * FWD - 0.05 * UP) * m, [(hips, "both")])]
rows = []
for lab, dn, off, pins in cases:
    for v in ("stock", "noshare", "nohold"):
        r = run(v, dn, off, pins); r["case"] = lab; rows.append(r)
        print("SHARE", lab, v, json.dumps({k: r[k] for k in ("moved_mm", "miss_mm", "bends_deg", "world_tilt_deg", "hips_moved_mm", "head_moved_mm")}))
res["rows"] = rows
json.dump(res, open(OUT, "w"), indent=1)
