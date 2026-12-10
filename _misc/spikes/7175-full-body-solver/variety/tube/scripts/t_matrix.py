"""pin matrix: drag tip / middle / root of a plain chain with 0, 1 and 2 pins, from the straight rest pose and from a curled ('arc') pose, two drag directions (up, sideways).
Window call pattern (tl.run_drag). usage: -- <subject> [kind=loc|both]  (kind of the root pin; others are loc)"""
import sys, json, math, zlib
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
G = tl.init(subj, solver_kw=eval(OPT.get("skw", "{}")), map_extra=eval(OPT.get("mx", "None")))
S = G["S"]; MM = G["MM"]; R = G["R"]; SEG0 = G["SEG0"]
tag = OPT.get("tag", "base")
# roles
body = [i for i in range(S.N) if not S.is_end[i]]
if subj == "SN":
    ROOT = S.idx["s01"]; MID = S.idx["s08"]; TIP = S.idx["jaw_up"]
    chain = [S.idx["s%02d" % k] for k in range(1, 17)] + [S.idx["jaw_up"]]
else:
    ROOT = 0; TIP = G["tips"][-1] if subj != "C4" else S.idx["A3.tip"]
    chain = G["path"](TIP)[::-1] if False else sorted(G["path"](TIP), key=lambda i: S.anc[:, i].sum() * -1)
    chain = [i for i in range(S.N) if (i == TIP or S.anc[TIP, i])]
    chain.sort(key=lambda i: int(S.anc[:, i].sum()), reverse=True)    # root first (most descendants)
    MID = chain[len(chain) // 2]
ROLES = dict(root=ROOT, mid=MID, tip=TIP)
L = float(sum(SEG0[i] for i in chain if i != ROOT and True))
arclen = lambda a, b: float(abs(sum(SEG0[k] for k in chain[min(chain.index(a), chain.index(b)) + 1:max(chain.index(a), chain.index(b)) + 1])))
ax0 = tl.unit(tl.pos()[TIP] - tl.pos()[ROOT]); Z = np.array([0, 0, 1.0])
side = tl.unit(np.cross(Z, ax0)) if abs(ax0 @ Z) < 0.95 else np.array([1.0, 0, 0])
if abs(ax0 @ Z) > 0.9: up_dir = np.array([1.0, 0, 0]); side = np.array([0, 1.0, 0])
else: up_dir = tl.unit(Z - (Z @ ax0) * ax0)
DIRS = dict(up=up_dir, side=side)
print("ROLES", {k: tl.jn(v) for k, v in ROLES.items()}, "L", L, "axis", np.round(ax0, 3), "dirs", {k: np.round(v, 2).tolist() for k, v in DIRS.items()})
rng0 = np.random.default_rng(5)


def make_arc():
    """a curled start pose written to the rig: tip dragged (root pinned in place) to 0.62 L from the root, 70 deg off the axis"""
    tl.reset(); P = tl.pos(); a = P[TIP]
    tgt = P[ROOT] + 0.62 * L * (math.cos(math.radians(70)) * ax0 + math.sin(math.radians(70)) * up_dir)
    ev = tl.evs(tl.smooth(a, tgt, 60), 300)
    rec = tl.run_drag(TIP, ev, pins=tl.pins_of([(ROOT, "both")]), exact=False)
    return rec["miss_release_mm"]


def feasible_delta(a, pins_pts, jd_, direction, dmax):
    """largest delta (<= dmax) so that the target a + delta*direction is within 0.96 of the arc length from every pin"""
    lo, hi = 0.0, dmax
    ok = lambda d: all(np.linalg.norm(a + d * direction - p) <= 0.96 * arclen(jd_, pj) for pj, p in pins_pts)
    if ok(hi): return hi
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        if ok(mid): lo = mid
        else: hi = mid
    return lo


def cases():
    out = []
    names = ["root", "mid", "tip"]
    for d in names:
        others = [n for n in names if n != d]
        subsets = [[]] + [[o] for o in others] + [others]
        for ss in subsets: out.append((d, ss))
    return out


rows = []
for start in ("straight", "arc"):
    for dname, ss in cases():
        for dirn in (("in", "side") if start == "straight" else ("up", "side")):
            for rkind in (["loc", "both"] if "root" in ss else ["loc"]):
                if start == "arc":
                    miss_arc = make_arc()
                else: tl.reset(); miss_arc = None
                P0 = tl.pos(); dj = ROLES[dname]; a = P0[dj]
                pin_spec = [(ROLES[n], rkind if n == "root" else "loc") for n in ss]
                pins_pts = [(ROLES[n], P0[ROLES[n]]) for n in ss]
                dmax = 0.30 * L * MM * 1000 / (MM * 1000) if False else 0.30 * L
                if dirn == "in": DIRS["in"] = tl.unit((ax0 if dname == "root" else -ax0) + 0.5 * up_dir)
                dlt = feasible_delta(a, pins_pts, dj, DIRS[dirn], 0.30 * L)
                reachable = dlt >= 0.049 * L
                if not reachable: dlt = 0.10 * L          # a taut chain: attempted anyway, flagged
                tgt = a + dlt * DIRS[dirn]
                rng = np.random.default_rng(zlib.crc32(repr((start, dname, tuple(ss), dirn)).encode()) % 100000)
                ev = tl.hand_events(a, [tgt], rng, jump_p=0.0)
                X0 = tl.mesh_world()
                rec = tl.run_drag(dj, ev, pins=tl.pins_of(pin_spec), exact=False)
                sm = tl.summarize(rec, [ROLES[n] for n in ss])
                d = np.linalg.norm(rec["P1"] - rec["P0"], axis=1) / MM
                dP = rec["P1"] - rec["P0"]; rig_dev = float(np.linalg.norm(dP - dP[0], axis=1).max() / MM)
                prof = tl.end_profile(rec)
                row = dict(start=start, dragged=dname, pins=ss, root_pin_kind=(rkind if "root" in ss else None), dir=dirn, delta_mm=round(dlt / MM / 1000 * 1000, 1) if False else round(dlt / MM, 1), reachable=reachable,
                           miss_mm=sm["miss_release_mm"], pin_slip_max_mm=sm["slip_max_mm"], pin_slip_release_mm=sm["slip_release_mm"], pin_slip_deg=sm["slip_max_deg"],
                           moved=dict(root=round(float(d[ROOT]), 1), mid=round(float(d[MID]), 1), tip=round(float(d[TIP]), 1)), rigid_dev_mm=round(rig_dev, 1),
                           bend_total=prof["bend"]["total"], bend_max=prof["bend"]["max"], bend_max_share=prof["bend"]["max_share"], bend_cv=prof["bend"]["cv"], bend=[round(x, 1) for x in prof["bend"]["per_joint"]],
                           twist_per_bone_max=prof["roll"]["per_bone_max"], tip_roll=prof["roll"]["tip_roll"], twist_local_max=round(float(np.abs(prof["twist_local"]).max()), 1),
                           pops=sm["pops"], pop_max_mm=sm["pop_max_mm"], pops_in_reach=sm["pops_in_reach"], stretch_mm=sm["stretch_max_mm"], step_ms_med=sm["step_ms"]["median"], step_ms_p95=sm["step_ms"]["p95"], step_ms_max=sm["step_ms"]["max"], miss_arc_start=miss_arc,
                           untouched_moved=sm["untouched_moved_mm"])
                rows.append(row)
                print("ROW", json.dumps({k: row[k] for k in ("start", "dragged", "pins", "root_pin_kind", "dir", "reachable", "delta_mm", "miss_mm", "pin_slip_max_mm", "moved", "rigid_dev_mm", "bend_max_share", "pops", "step_ms_med")}), flush=True)
tl.jd(tl.V + "results/matrix_%s_%s.json" % (subj, tag), dict(subject=subj, roles={k: tl.jn(v) for k, v in ROLES.items()}, L=L, rows=rows, solver_kw=G["solver_kw"]))
print("DONE")
