"""bend distribution along the chain and the stiffness settings of the kit that could make a 'tail' (stiff at the base) or a 'tentacle' (even).
Tip dragged (root pinned: loc) from the straight pose to 4 targets (distance r x L from the root at an angle from the chain axis), window call pattern. Variants of map + solver arguments.
usage: -- <subject> [tag=..] [only=v0,v1]"""
import sys, json, math, zlib, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
tag = OPT.get("tag", "a"); ONLY = OPT["only"].split(",") if "only" in OPT else None

G = tl.init(subj); S = G["S"]
body = [S.names[i] for i in range(S.N) if not S.is_end[i]]
if subj == "SN":
    chain = [S.names[i] for i in range(S.N) if S.names[i].startswith("s")] if False else ["s%02d" % k for k in range(1, 17)]
    TIP = "jaw_up"; tail_extra = ["head", "jaw_up", "jaw_low"]
else:
    TIP = [S.names[i] for i in G["tips"]][-1] if subj != "C4" else "A3.tip"
    chain = [n for n in body]; tail_extra = []
ROOT = S.names[0]
n = len(chain); third = max(1, n // 3)
g4 = chain[:third]; g3 = chain[third:2 * third]; g2 = chain[2 * third:] + tail_extra
allj = body
stages_tail = dict(trunk=allj, g2=g2, g3=g3, g4=g4)
# even: everything in one group (the default is one group g3 plus the root in g4)
share_all = [chain[1:]] if subj == 'SN' else [[j for j in body if j != ROOT]]   # SN: the spine only (a group that also holds the jaws made the root bend 158 deg)
ramp_tail = {j: float(8.0 - 7.0 * i / max(1, len(body) - 1)) for i, j in enumerate(body)}       # 8 at the base ... 1 at the tip
ramp_rev = {j: float(1.0 + 7.0 * i / max(1, len(body) - 1)) for i, j in enumerate(body)}        # 1 at the base ... 8 at the tip
VARS = {
    "v0_default": dict(),
    "v1_stages_tail": dict(map_extra=dict(solver=dict(stages=stages_tail))),
    "v2_share_all": dict(map_extra=dict(solver=dict(share_groups=share_all, share_w=300.0))),
    "v3_share_all_w3000": dict(map_extra=dict(solver=dict(share_groups=share_all, share_w=3000.0))),
    "v4_stiff_table_tail": dict(map_extra=dict(solver=dict(stiffness=ramp_tail)), solver_kw=dict(stiff=True)),
    "v5_stiff_table_tail_notflag": dict(map_extra=dict(solver=dict(stiffness=ramp_tail))),            # the map table alone: does the puppet preset use it?
    "v6_stiff_table_rev": dict(map_extra=dict(solver=dict(stiffness=ramp_rev)), solver_kw=dict(stiff=True)),
    "v7_spring_0.1": dict(solver_kw=dict(spring=0.1)),
    "v8_spring_5": dict(solver_kw=dict(spring=5.0)),
    "v9_old_solver_press_e+": dict(preset="press_e+"),
    "v11_stiff_lin60": dict(map_extra=dict(solver=dict(stiffness={j: float(60.0 - 59.0 * i / max(1, len(body) - 1)) for i, j in enumerate(body)})), solver_kw=dict(stiff=True)),
    "v12_stiff_exp": dict(map_extra=dict(solver=dict(stiffness={j: float(max(1.0, 80.0 * 0.6 ** i)) for i, j in enumerate(body)})), solver_kw=dict(stiff=True)),
    "v13_stiff_lin60_scale5": dict(map_extra=dict(solver=dict(stiffness={j: float(60.0 - 59.0 * i / max(1, len(body) - 1)) for i, j in enumerate(body)})), solver_kw=dict(stiff=True, stiff_scale=5.0)),
    "v14_share_tail_half": dict(map_extra=dict(solver=dict(share_groups=[[j for j in body if j != ROOT][:len(body) // 2]], share_w=300.0))),
    "v15_share_w1": dict(map_extra=dict(solver=dict(share_groups=share_all, share_w=1.0))),
    "v16_share_w3": dict(map_extra=dict(solver=dict(share_groups=share_all, share_w=3.0))),
    "v17_share_w10": dict(map_extra=dict(solver=dict(share_groups=share_all, share_w=10.0))),
    "v18_share_w30": dict(map_extra=dict(solver=dict(share_groups=share_all, share_w=30.0))),
    "v10_hold_root_orient": dict(map_extra=dict(solver=dict(hold_orientation=[ROOT], hold_w=300.0))),
}
TARGETS = [(0.95, 20), (0.85, 45), (0.70, 60), (0.50, 90)]
rows = []
for name, v in VARS.items():
    if ONLY and name not in ONLY and name.split("_")[0] not in ONLY: continue
    try:
        tl.init(subj, map_extra=v.get("map_extra"), solver_kw=v.get("solver_kw"), preset=v.get("preset", "puppet"))
    except Exception as e:
        print("VARFAIL", name, repr(e)); rows.append(dict(variant=name, error=repr(e))); continue
    G = tl.G; S = G["S"]; MM = G["MM"]
    tipj = S.idx[TIP]; rootj = 0
    chain_idx = [S.idx[j] for j in chain]
    tl.reset(); P = tl.pos(); ax0 = tl.unit(P[tipj] - P[rootj]); Z = np.array([0, 0, 1.0])
    up_dir = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0])
    L = float(np.linalg.norm(P[tipj] - P[rootj]))
    for (r, th) in TARGETS:
        for pins_lab, pins in (("root loc", [(rootj, "loc")]), ("none", [])):
            tl.reset(); P0 = tl.pos(); a = P0[tipj]
            tgt = P0[rootj] + r * L * (math.cos(math.radians(th)) * ax0 + math.sin(math.radians(th)) * up_dir)
            rng = np.random.default_rng(zlib.crc32(repr((name, r, th)).encode()) % 100000)
            ev = tl.hand_events(a, [tgt], rng, jump_p=0.0)
            rec = tl.run_drag(tipj, ev, pins=tl.pins_of(pins), exact=False)
            sm = tl.summarize(rec, [p[0] for p in pins])
            bend, tw, rv = tl.bend_twist(); b = bend[[S.idx[j] for j in body]]
            bc = bend[chain_idx]
            # slope of the bend along the chain (deg per joint, least squares) and the ratio of the last third to the first third
            xs = np.arange(len(bc)); slope = float(np.polyfit(xs, bc, 1)[0]) if len(bc) > 2 else 0.0
            tot = float(bc.sum())
            row = dict(variant=name, target=dict(r=r, deg=th), pins=pins_lab, miss_mm=sm["miss_release_mm"], slip_mm=sm["slip_max_mm"], bend_chain=[round(float(x), 1) for x in bc], total=round(tot, 1),
                       max_share=round(float(bc.max() / max(tot, 1e-9)), 3), cv=round(float(bc.std() / max(bc.mean(), 1e-9)), 3), slope_deg_per_joint=round(slope, 2),
                       base_third_share=round(float(bc[:len(bc) // 3].sum() / max(tot, 1e-9)), 3), tip_third_share=round(float(bc[-(len(bc) // 3):].sum() / max(tot, 1e-9)), 3),
                       pops=sm["pops"], pop_max_mm=sm["pop_max_mm"], root_moved_mm=sm["root_moved_mm"], step_ms_med=sm["step_ms"]["median"], step_ms_max=sm["step_ms"]["max"])
            rows.append(row)
            print("BEND", json.dumps({k: row[k] for k in ("variant", "target", "pins", "miss_mm", "slip_mm", "total", "max_share", "cv", "slope_deg_per_joint", "base_third_share", "tip_third_share", "pops", "root_moved_mm")}), flush=True)
            print("   ", row["bend_chain"], flush=True)
tl.jd(tl.V + "results/bend_%s_%s.json" % (subj, tag), dict(subject=subj, chain=chain, tip=TIP, rows=rows))
print("DONE")
