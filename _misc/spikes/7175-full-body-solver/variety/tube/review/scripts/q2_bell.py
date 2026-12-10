"""REVIEW q2: bend distribution and wide-angle reach of a plain chain under the puppet preset; which part of the solver makes the bell, and which default would be better.
Tip dragged from the straight rest pose (window call pattern, hand-like path, no jump) to targets r x L at an angle from the chain axis, root pinned (loc). Variants switch ONE thing at a time.
usage: rb.sh <tag> <subject> q2_bell.py -- <subject> [only=v0,v1]"""
import sys, os, json, math, copy
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/scripts"))
os.environ["PUPPET_TUNING"] = "1"           # only so that PUPPET_M_LO can be switched per variant below (read when the solver is built)
import bpy, numpy as np
import tlr as tl
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/")
M0 = json.load(open(RV + "maps/%s.json" % subj))
arm = bpy.data.objects[M0["armature"]]
body = [n for n, e in M0["joints"].items() if e.get("kind") != "tip"]
ROOT = M0["size"]["root"]
TIP = "jaw_up" if subj == "SN" else [n for n, e in M0["joints"].items() if e.get("kind") == "tip"][-1]
chain_names = ["s%02d" % k for k in range(1, 17)] if subj == "SN" else body


def dist_to_tip():   # rest distance of every body joint to the tip (lever arm), for a graded table
    P = {}
    for n, e in M0["joints"].items():
        b = arm.data.bones[e["bone"]]; P[n] = np.array(b.head_local if e["end"] == "head" else b.tail_local)
    return {n: float(np.linalg.norm(P[TIP] - P[n])) for n in body}


dt = dist_to_tip(); dmax = max(dt.values())
graded = {n: max(1.0, 30.0 * dt[n] / dmax) for n in body}          # stiffness proportional to the lever arm (30 at the root ... 1 near the tip)
st_all = dict(trunk=body, g2=[], g3=body, g4=[])                       # every joint in the 30 group, the root included
VARS = {
    "v0_default": dict(),
    "v1_spring0": dict(skw=dict(spring=0.0)),
    "v2_root_in_g3": dict(sv=dict(stages=st_all)),
    "v3_root_in_g3_spring0": dict(sv=dict(stages=st_all), skw=dict(spring=0.0)),
    "v4_mlo_root30": dict(env={"PUPPET_M_LO": "3,30,30,300"}),
    "v5_stiff_table_ignored": dict(sv=dict(stiffness=graded)),          # q3: the map table alone
    "v6_stiff_table_flag": dict(sv=dict(stiffness=graded), skw=dict(stiff=True)),
    "v7_graded_root_g3_flag": dict(sv=dict(stiffness=graded, stages=st_all), skw=dict(stiff=True)),
}
ONLY = OPT["only"].split(",") if "only" in OPT else None
TARGETS = [(0.95, 20), (0.7, 60), (0.5, 90), (1.5, 90), (1.5, 45)]
rows = []; CAPS = {}
for name, v in VARS.items():
    if ONLY and name.split("_")[0] not in ONLY: continue
    for k in ("PUPPET_M_LO",): os.environ.pop(k, None)
    for k, val in v.get("env", {}).items(): os.environ[k] = val
    m = copy.deepcopy(M0); m.setdefault("solver", {}).update(v.get("sv", {}))
    G = tl.init(subj, map_override=m, solver_kw=v.get("skw")); S = G["S"]; MM = G["MM"]
    tip = S.idx[TIP]; root = S.idx[ROOT]; ci = [S.idx[n] for n in chain_names]
    tl.reset(); P0 = tl.pos(); ax = tl.unit(P0[tip] - P0[root]); Z = np.array([0, 0, 1.0]); up = tl.unit(Z - (Z @ ax) * ax) if abs(ax @ Z) < 0.9 else np.array([0, 1.0, 0])
    L = float(sum(G["SEG0"][i] for i in range(S.N) if i != root and (i == tip or S.anc[tip, i])))
    for (r, th) in TARGETS:
        tl.reset(); P0 = tl.pos(); X0 = tl.mesh_world()
        tgt = P0[root] + r * L * (math.cos(math.radians(th)) * ax + math.sin(math.radians(th)) * up)
        rng = np.random.default_rng(int(r * 100) + th)
        ev = tl.hand_events(P0[tip], [tgt], rng, jump_p=0.0)
        rec = tl.run_drag(tip, ev, pins=tl.pins_of([(root, "loc")]), exact=False)
        sm = tl.summarize(rec, [root]); bend, tw, rv = tl.bend_twist(); P1 = rec["P1"]
        bc = bend[ci]; tot = float(bc.sum())
        d1 = P1[tip] - P1[root]; dir_err = math.degrees(math.acos(max(-1.0, min(1.0, float(tl.unit(d1) @ tl.unit(tgt - P1[root]))))))
        row = dict(variant=name, r=r, deg=th, miss_mm=sm["miss_release_mm"], reach_L=round(float(np.linalg.norm(d1)) / L, 3), dir_err_deg=round(dir_err, 1), bend=[round(float(x), 1) for x in bc], total=round(tot, 1),
                   max_share=round(float(bc.max() / max(tot, 1e-9)), 3), root_bend=round(float(bend[root]), 1), last3=round(float(bc[-3:].sum() / max(tot, 1e-9)), 3), pops=sm["pops"], pop_max=sm["pop_max_mm"],
                   slip=sm["slip_max_mm"], step_ms_med=sm["step_ms"]["median"], stage_used=list(G["SOLV"].stage_used[-1:]), participation=G["SOLV"].last.get("participation"))
        rows.append(row); print("BELL", json.dumps(row), flush=True)
        CAPS["%s_%s_%d" % (name.split("_")[0], str(r), th)] = dict(X0=X0, X1=tl.mesh_world(), P0=P0 / MM / 1000.0, P1=P1 / MM / 1000.0, target=tgt / MM / 1000.0, pins=np.array([P0[root]]) / MM / 1000.0)
tag = OPT.get("tag", "a")
tl.jd(RV + "out/q2_%s_%s.json" % (subj, tag), dict(subject=subj, chain=chain_names, graded=graded, rows=rows))
tl.save_caps(RV + "out/caps_q2_%s_%s.npz" % (subj, tag), CAPS)
print("DONE")
