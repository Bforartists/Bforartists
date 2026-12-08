"""Independent check of the timing pass. Reads only raw/*.json (not results.json) and TIMING_SECTION.md.
python recompute.py  (run from any folder; writes check/recompute_out.json and prints a report)"""
import json, glob, os, re, statistics, itertools
import numpy as np
from scipy import stats

T = "<work>/timing"
OUT = T + "/check"

# facts as the timing pass used them (copied from its analyze.py; checked against the findings in CHECK.md)
F = {
    "rigify_leg": (49, 50, 19, 9, 20, "leg", "rigify"),
    "rigify_light_leg": (42, 40, 15, 8, 17, "leg", "rigify"),
    "rigify_biped": (222, 209, 113, 13, 30, "biped", "rigify"),
    "rigify_light_biped": (176, 154, 66, 9, 17, "biped", "rigify"),
    "arp_leg": (85, 59, 53, 7, 17, "leg", "arp"),
    "arp_light_leg": (57, 59, 53, 7, None, "leg", "arp"),
    "arp_biped": (338, 256, 194, 7, 17, "biped", "arp"),
    "arp_light_biped": (210, 208, 184, 7, None, "biped", "arp"),
    "cloudrig_leg": (53, 48, 53, 7, 18, "leg", "cloudrig"),
    "cloudrig_light_leg": (35, 30, 16, 5, 10, "leg", "cloudrig"),
    "cloudrig_biped": (242, 208, 264, 10, 20, "biped", "cloudrig"),
    "cloudrig_light_biped": (160, 138, 58, 8, 12, "biped", "cloudrig"),
    "rigcreator_leg": (12, 6, 0, 3, 6, "leg", "rigcreator"),
    "rigcreator_biped_addon_off": (962, 848, 250, 12, 23, "biped", "rigcreator"),
    "rigcreator_biped_addon_on": (962, 848, 250, 12, 23, "biped", "rigcreator"),
    "mixamo_leg_cut": (29, 26, 32, 5, 13, "leg", "mixamo"),
    "mixamo_leg_engine_made": (31, 28, 32, 5, 13, "leg", "mixamo"),
    "mixamo_lt123_leg": (31, 25, 5, 3, 9, "leg", "mixamo"),
    "mixamo_biped": (98, 84, 100, 5, 13, "biped", "mixamo"),
    "mixamo_lt123_biped": (98, 74, 16, 3, 9, "biped", "mixamo"),
    "own_leg_zero": (22, 15, 0, 4, 8, "leg", "own"),
    "own_leg_drv": (22, 15, 4, 4, 8, "leg", "own"),
    "own_biped_zero": (74, 50, 0, 4, 8, "biped", "own"),
    "own_biped_drv": (74, 50, 14, 4, 8, "biped", "own"),
    "own_prod_curl": (123, 90, 22, 5, 12, "biped", "own"),
}
KEYS = ("bones", "cns", "drv", "hops", "dg", "kind", "engine")
F = {k: dict(zip(KEYS, v)) for k, v in F.items()}
LABEL = {
    "rigify_leg": "Rigify leg", "rigify_light_leg": "Rigify lightest IK leg", "arp_leg": "Auto-Rig Pro leg",
    "arp_light_leg": "Auto-Rig Pro lightest leg", "cloudrig_leg": "CloudRig leg", "cloudrig_light_leg": "CloudRig lightest leg",
    "rigcreator_leg": "Rig Creator generator leg", "mixamo_leg_cut": "Mixamo control rig, leg cut from biped",
    "mixamo_leg_engine_made": "Mixamo control rig, leg built by the engine", "mixamo_lt123_leg": "Mixamo leg, 3 hand edits",
    "own_leg_zero": "Own recipe v2 leg (zero drivers)", "own_leg_drv": "Own recipe v2 leg (slider drivers)",
    "rigify_biped": "Rigify light biped", "rigify_light_biped": "Rigify lightest IK biped", "arp_biped": "Auto-Rig Pro light biped",
    "arp_light_biped": "Auto-Rig Pro lightest biped (no fingers)", "cloudrig_biped": "CloudRig light biped",
    "cloudrig_light_biped": "CloudRig lightest biped", "rigcreator_biped_addon_off": "Rig Creator human template, add-on off",
    "rigcreator_biped_addon_on": "Rig Creator human template, add-on on", "mixamo_biped": "Mixamo control rig biped",
    "mixamo_lt123_biped": "Mixamo biped, 3 hand edits", "own_biped_zero": "Own recipe v2 biped (zero drivers)",
    "own_biped_drv": "Own recipe v2 biped (slider drivers)", "own_prod_curl": "Own recipe production-like biped",
}
ORDER = list(LABEL)

# ------------------------------------------------------------------ load raw
raw, ref = {}, {}
for f in sorted(glob.glob(T + "/raw/r*__*.json")):
    b = os.path.basename(f)
    if b.endswith(".meta.json") or "first_attempt" in b:
        continue
    rnd, rid = int(b.split("__")[0][1:]), b.split("__", 1)[1][:-5]
    meta = json.load(open(f[:-5] + ".meta.json"))
    assert meta["returncode"] == 0, f
    d = json.load(open(f))
    (ref if rid == "ref_chains" else raw.setdefault(rid, {}))[rnd] = d
assert sorted(ref) == [1, 2, 3, 4, 5]
for rid in ORDER:
    assert sorted(raw[rid]) == [1, 2, 3, 4, 5], rid
    for d in raw[rid].values():
        assert d["C_cost"]["threads"]["scene_render_threads"] == 1


def var(rid, rnd, vn):
    return next(x for x in raw[rid][rnd]["C_cost"]["variants"] if x["name"] == vn)


def chain(rnd, n, key):
    return ref[rnd]["chains"][str(n)][key]["median_ms"]


M = {}  # rid -> vn -> metric -> list over rounds
for rid in ORDER:
    for vn in ("ik", "fk"):
        m = {k: [] for k in ("frame", "full", "rf", "rr", "cfg", "drag", "fullrest", "mesh_frame", "mesh_frame_full", "mesh_drag")}
        for rnd in range(1, 6):
            v = var(rid, rnd, vn)
            a = v["armature_only"]
            fr, fu = a["frame_step_all_bones_keyed"]["median_ms"], a["full_reevaluation_step"]["median_ms"]
            m["frame"].append(fr); m["full"].append(fu)
            m["rf"].append(fr / chain(rnd, F[rid]["bones"], "frame_step_all_bones_keyed"))
            m["rr"].append(fu / chain(rnd, F[rid]["bones"], "full_reevaluation_step"))
            m["cfg"].append(a["frame_step_config_keyed"]["median_ms"])
            m["drag"].append(a["drag_step"]["median_ms"])
            m["fullrest"].append(a["full_reevaluation_step_file_pose"]["median_ms"])
            w = v["with_meshes_armature_modifier_only"]
            m["mesh_frame"].append(w["frame_step_all_bones_keyed"]["median_ms"])
            m["mesh_drag"].append(w["drag_step"]["median_ms"])
            w2 = v["with_meshes"]
            m["mesh_frame_full"].append(w2["frame_step_all_bones_keyed"]["median_ms"])
        M.setdefault(rid, {})[vn] = m


def md(x):
    return statistics.median(x)


# ------------------------------------------------------------------ 1. compare with the published table
txt = open(T + "/TIMING_SECTION.md", encoding="utf-8").read()
rows = [l for l in txt.splitlines() if l.startswith("| ") and not l.startswith("| Row") and not l.startswith("| Predictor")
        and not l.startswith("|---") and "[" in l and " / " in l]
mism = []
pub = {}
lab2rid = {v: k for k, v in LABEL.items()}
for l in rows:
    c = [x.strip() for x in l.strip("|").split("|")]
    rid = lab2rid[c[0]]
    pub[rid] = c
    b, cn, dv = [int(x) for x in c[1].split("/")]
    if (b, cn, dv) != (F[rid]["bones"], F[rid]["cns"], F[rid]["drv"]):
        mism.append((rid, "size", c[1]))
    if int(c[2]) != F[rid]["hops"]:
        mism.append((rid, "hops", c[2]))
    dg = None if c[3] == "n/a" else int(c[3])
    if dg != F[rid]["dg"]:
        mism.append((rid, "dg", c[3]))

    def chk(cell, vals, name, with_range):
        mm = re.match(r"([\d.]+)(?: \[([\d.]+)-([\d.]+)\])?", cell)
        nd = len(mm.group(1).split(".")[1])
        exp = "%.*f" % (nd, md(vals))
        if with_range:
            exp += " [%.*f-%.*f]" % (nd, min(vals), nd, max(vals))
        if exp != cell:
            mism.append((rid, name, "published %s, recomputed %s" % (cell, exp)))
    m = M[rid]
    chk(c[4], m["ik"]["frame"], "IK frame", True)
    chk(c[5], m["ik"]["rf"], "IK frame x plain", False)
    chk(c[6], m["ik"]["full"], "IK update", True)
    chk(c[7], m["ik"]["rr"], "IK update x plain", False)
    chk(c[8], m["fk"]["frame"], "FK frame", False)
    chk(c[9], m["fk"]["rf"], "FK frame x plain", False)
    chk(c[10], m["fk"]["full"], "FK update", False)
    chk(c[11], m["fk"]["rr"], "FK update x plain", False)
missing = [r for r in ORDER if r not in pub]

# ratio of medians against median of ratios (method sensitivity)
rom = {}
for rid in ORDER:
    for vn in ("ik", "fk"):
        cf = md([chain(r, F[rid]["bones"], "frame_step_all_bones_keyed") for r in range(1, 6)])
        cr = md([chain(r, F[rid]["bones"], "full_reevaluation_step") for r in range(1, 6)])
        rom[rid + " " + vn] = (round(md(M[rid][vn]["frame"]) / cf, 2), round(md(M[rid][vn]["rf"]), 2),
                               round(md(M[rid][vn]["full"]) / cr, 2), round(md(M[rid][vn]["rr"]), 2))
rom_diff = {k: v for k, v in rom.items() if abs(v[0] - v[1]) > 0.02 or abs(v[2] - v[3]) > 0.02}

# plain chain figures quoted in the text
chains_med = {n: (md([chain(r, n, "frame_step_all_bones_keyed") for r in range(1, 6)]),
                  md([chain(r, n, "full_reevaluation_step") for r in range(1, 6)])) for n in (12, 22, 29, 31, 35, 42, 49, 53, 57, 74, 85, 98, 123, 160, 176, 200, 210, 222, 242, 338, 962)}
empty = md([ref[r]["empty_scene_frame_step"]["median_ms"] for r in range(1, 6)])
# linearity of the plain chain: ms per bone
chain_fit_f = np.polyfit([n for n in chains_med], [chains_med[n][0] for n in chains_med], 1)
chain_fit_u = np.polyfit([n for n in chains_med], [chains_med[n][1] for n in chains_med], 1)

# spreads per row (max-min over median), all four numbers
spreads = {}
for rid in ORDER:
    for vn in ("ik", "fk"):
        for k in ("frame", "full"):
            v = M[rid][vn][k]
            spreads[(rid, vn, k)] = (max(v) - min(v)) / md(v) * 100

# ------------------------------------------------------------------ correlations


def sp(a, b):
    ra, rb = stats.rankdata(a), stats.rankdata(b)
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def partial_sp(x, y, z):
    """Spearman partial correlation of x and y with z held fixed (z may be a list of controls)"""
    if isinstance(z[0], (list, tuple, np.ndarray)) and np.ndim(z) == 2:
        Z = np.column_stack([stats.rankdata(zz) for zz in z])
    else:
        Z = stats.rankdata(z)[:, None]
    Z = np.column_stack([np.ones(len(x)), Z])
    rx, ry = stats.rankdata(x), stats.rankdata(y)
    ex = rx - Z @ np.linalg.lstsq(Z, rx, rcond=None)[0]
    ey = ry - Z @ np.linalg.lstsq(Z, ry, rcond=None)[0]
    if np.std(ex) < 1e-12 or np.std(ey) < 1e-12:
        return float("nan")
    return float(np.corrcoef(ex, ey)[0, 1])


def boot(a, b, n=2000, seed=7):
    """percentile bootstrap over rows, vectorised (average ranks per resample)"""
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a, float), np.asarray(b, float)
    II = rng.integers(0, len(a), (n, len(a)))
    ra = stats.rankdata(a[II], axis=1)
    rb = stats.rankdata(b[II], axis=1)
    ra -= ra.mean(1, keepdims=True)
    rb -= rb.mean(1, keepdims=True)
    den = np.sqrt((ra ** 2).sum(1) * (rb ** 2).sum(1))
    ok = den > 0
    r = (ra * rb).sum(1)[ok] / den[ok]
    return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


def table(ids, vn="ik", rc_row=None):
    res = {}
    for k in ("frame", "full"):
        t = [md(M[r][vn][k]) for r in ids]
        b = [F[r]["bones"] for r in ids]
        tpb = [x / y for x, y in zip(t, b)]
        for p in ("hops", "dg", "bones", "cns", "drv", "cd"):
            if p == "cd":
                pv = [F[r]["cns"] + F[r]["drv"] for r in ids]
                ii = list(range(len(ids)))
            elif p == "dg":
                ii = [i for i, r in enumerate(ids) if F[r]["dg"] is not None]
                pv = [F[ids[i]]["dg"] for i in ii]
            else:
                pv = [F[r][p] for r in ids]
                ii = list(range(len(ids)))
            tt, tp = [t[i] for i in ii], [tpb[i] for i in ii]
            res[(k, p)] = {"n": len(ii), "time": sp(pv, tt), "tpb": sp(pv, tp),
                           "ci_time": boot(pv, tt), "ci_tpb": boot(pv, tp)}
        hops = [F[r]["hops"] for r in ids]
        drv = [F[r]["drv"] for r in ids]
        cns = [F[r]["cns"] for r in ids]
        res[(k, "partial")] = {
            "hops|bones": partial_sp(hops, t, b), "drv|bones": partial_sp(drv, t, b),
            "cd|bones": partial_sp([c + d for c, d in zip(cns, drv)], t, b),
            "hops|bones,drv": partial_sp(hops, t, [b, drv]), "drv|bones,hops": partial_sp(drv, t, [b, hops]),
            "hops|bones,cns,drv": partial_sp(hops, t, [b, cns, drv]),
            "hops~drv": sp(hops, drv),
        }
    return res


ALL = [r for r in ORDER if r != "rigcreator_biped_addon_on"]
corr_all_ik = table(ALL, "ik")
corr_all_fk = table(ALL, "fk")

# per-round hops vs time per bone (IK frame and IK update)
per_round = {}
for rnd in range(1, 6):
    for k, key in (("frame", "frame_step_all_bones_keyed"), ("full", "full_reevaluation_step")):
        t = [var(r, rnd, "ik")["armature_only"][key]["median_ms"] for r in ALL]
        tpb = [x / F[r]["bones"] for x, r in zip(t, ALL)]
        per_round[(rnd, k)] = (sp([F[r]["hops"] for r in ALL], tpb), sp([F[r]["drv"] for r in ALL], tpb))

# ------------------------------------------------------------------ stress tests
INDEP = ["rigify_leg", "rigify_biped", "arp_leg", "arp_biped", "cloudrig_leg", "cloudrig_biped", "rigcreator_leg",
         "rigcreator_biped_addon_off", "mixamo_leg_cut", "mixamo_biped", "own_leg_zero", "own_biped_zero", "own_prod_curl"]
SUBSETS = {
    "all 24": ALL,
    "all 24, RC add-on on instead of off": [r if r != "rigcreator_biped_addon_off" else "rigcreator_biped_addon_on" for r in ALL],
    "13 independent (as used)": INDEP,
    "13 independent, RC add-on on": [r if r != "rigcreator_biped_addon_off" else "rigcreator_biped_addon_on" for r in INDEP],
    "legs only (12)": [r for r in ALL if F[r]["kind"] == "leg"],
    "bipeds only (12)": [r for r in ALL if F[r]["kind"] == "biped"],
    "without 962-bone template (23)": [r for r in ALL if r != "rigcreator_biped_addon_off"],
    "without driver variants and RC (20)": [r for r in ALL if r not in ("own_leg_drv", "own_biped_drv", "rigcreator_biped_addon_off", "rigcreator_leg")],
}
for e in ("rigify", "arp", "cloudrig", "rigcreator", "mixamo", "own"):
    SUBSETS["without " + e] = [r for r in ALL if F[r]["engine"] != e]

stress = {}
for name, ids in SUBSETS.items():
    tb = table(ids, "ik")
    stress[name] = {
        "n": len(ids),
        "bones~time frame": tb[("frame", "bones")]["time"], "bones~time upd": tb[("full", "bones")]["time"],
        "hops~tpb frame": tb[("frame", "hops")]["tpb"], "drv~tpb frame": tb[("frame", "drv")]["tpb"],
        "hops~tpb upd": tb[("full", "hops")]["tpb"], "drv~tpb upd": tb[("full", "drv")]["tpb"],
        "cns~tpb upd": tb[("full", "cns")]["tpb"], "dg~tpb upd": tb[("full", "dg")]["tpb"],
        "ci hops~tpb upd": tb[("full", "hops")]["ci_tpb"], "ci drv~tpb upd": tb[("full", "drv")]["ci_tpb"],
        "hops|bones upd": tb[("full", "partial")]["hops|bones"], "drv|bones upd": tb[("full", "partial")]["drv|bones"],
        "hops|bones frame": tb[("frame", "partial")]["hops|bones"], "drv|bones frame": tb[("frame", "partial")]["drv|bones"],
        "hops|bones,drv upd": tb[("full", "partial")]["hops|bones,drv"], "drv|bones,hops upd": tb[("full", "partial")]["drv|bones,hops"],
        "hops~drv": tb[("full", "partial")]["hops~drv"],
    }

# ------------------------------------------------------------------ within-rig pairs
PAIRS = [
    ("rigify_leg", "rigify_light_leg"), ("rigify_biped", "rigify_light_biped"),
    ("arp_leg", "arp_light_leg"), ("arp_biped", "arp_light_biped"),
    ("cloudrig_leg", "cloudrig_light_leg"), ("cloudrig_biped", "cloudrig_light_biped"),
    ("mixamo_leg_engine_made", "mixamo_lt123_leg"), ("mixamo_biped", "mixamo_lt123_biped"),
    ("own_leg_zero", "own_leg_drv"), ("own_biped_zero", "own_biped_drv"),
    ("own_biped_drv", "own_prod_curl"),
    ("rigcreator_biped_addon_off", "rigcreator_biped_addon_on"),
]
pairs = []
for a, b in PAIRS:
    d = {k: (F[b][k] - F[a][k]) if F[a][k] is not None and F[b][k] is not None else None for k in ("bones", "cns", "drv", "hops", "dg")}
    for vn in ("ik", "fk"):
        for k in ("frame", "full", "cfg", "drag"):
            # paired per round (same round, both rows), median of the per-round differences
            diffs = [M[b][vn][k][i] - M[a][vn][k][i] for i in range(5)]
            d[vn + "_" + k] = (md(diffs), min(diffs), max(diffs), md(M[a][vn][k]))
    pairs.append((a, b, d))

# ------------------------------------------------------------------ linear model
def fit(ids, k, vn="ik", cols=("bones", "cns", "drv", "hops")):
    X = np.column_stack([np.ones(len(ids))] + [[F[r][c] for r in ids] for c in cols])
    y = np.array([md(M[r][vn][k]) for r in ids]) * 1000.0  # microseconds
    beta, res, rk, sv = np.linalg.lstsq(X, y, rcond=None)
    yhat = X @ beta
    dof = len(ids) - X.shape[1]
    s2 = ((y - yhat) ** 2).sum() / dof
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))
    r2 = 1 - ((y - yhat) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return dict(zip(("const",) + tuple(cols), beta)), dict(zip(("const",) + tuple(cols), se)), r2, np.linalg.cond(X[:, 1:] / X[:, 1:].std(0))


def vif(ids, cols=("bones", "cns", "drv", "hops")):
    X = np.column_stack([[F[r][c] for r in ids] for c in cols]).astype(float)
    out = {}
    for j, c in enumerate(cols):
        others = np.column_stack([np.ones(len(ids))] + [X[:, i] for i in range(len(cols)) if i != j])
        b = np.linalg.lstsq(others, X[:, j], rcond=None)[0]
        r2 = 1 - ((X[:, j] - others @ b) ** 2).sum() / ((X[:, j] - X[:, j].mean()) ** 2).sum()
        out[c] = 1 / (1 - r2)
    return out


lm = {}
for name in ("all 24", "all 24, RC add-on on instead of off", "without 962-bone template (23)", "legs only (12)", "bipeds only (12)",
             "13 independent (as used)", "without rigify", "without arp", "without cloudrig", "without mixamo", "without own", "without rigcreator"):
    for k in ("frame", "full"):
        lm[(name, k)] = fit(SUBSETS[name], k)
# leave one row out on the 23 rows without the template, update time
loo = {c: [] for c in ("bones", "cns", "drv", "hops")}
base = SUBSETS["without 962-bone template (23)"]
for r in base:
    ids = [x for x in base if x != r]
    b, _, _, _ = fit(ids, "full")
    for c in loo:
        loo[c].append(b[c])
# bootstrap rows
rng = np.random.default_rng(3)
bt = {c: [] for c in ("bones", "cns", "drv", "hops")}
for _ in range(1000):
    ids = [base[i] for i in rng.integers(0, len(base), len(base))]
    try:
        b, _, _, _ = fit(ids, "full")
    except Exception:
        continue
    if any(np.isnan(v) for v in b.values()):
        continue
    for c in bt:
        bt[c].append(b[c])
vifs = vif(base)
# simpler model: time per bone against drivers per bone and hops (update)
def fit_pb(ids, k):
    X = np.column_stack([np.ones(len(ids)), [F[r]["drv"] / F[r]["bones"] for r in ids], [F[r]["cns"] / F[r]["bones"] for r in ids], [F[r]["hops"] for r in ids]])
    y = np.array([md(M[r]["ik"][k]) / F[r]["bones"] for r in ids]) * 1000
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    yhat = X @ beta
    s2 = ((y - yhat) ** 2).sum() / (len(ids) - 4)
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    return beta, se, 1 - ((y - yhat) ** 2).sum() / ((y - y.mean()) ** 2).sum()
pb_model = {k: fit_pb(base, k) for k in ("frame", "full")}

# ------------------------------------------------------------------ scale: share of a 24 fps frame, meshes
scale = {}
for rid in ORDER:
    scale[rid] = {"ik_frame": md(M[rid]["ik"]["frame"]), "ik_full": md(M[rid]["ik"]["full"]),
                  "ik_cfg": md(M[rid]["ik"]["cfg"]), "ik_drag": md(M[rid]["ik"]["drag"]),
                  "ik_mesh_frame": md(M[rid]["ik"]["mesh_frame"]), "ik_mesh_frame_all_mods": md(M[rid]["ik"]["mesh_frame_full"]),
                  "ik_mesh_drag": md(M[rid]["ik"]["mesh_drag"]), "ik_fullrest": md(M[rid]["ik"]["fullrest"])}
meshes = {rid: raw[rid][1]["C_cost"]["meshes_used"] for rid in ORDER}

# correlations on the config-keyed frame step (only the controls keyed, closer to real use)
cfg_corr = {}
for name in ("all 24", "13 independent, RC add-on on"):
    ids = SUBSETS[name]
    t = [md(M[r]["ik"]["cfg"]) for r in ids]
    tpb = [x / F[r]["bones"] for x, r in zip(t, ids)]
    cfg_corr[name] = {p: (sp([F[r][p] for r in ids], t), sp([F[r][p] for r in ids], tpb)) for p in ("bones", "hops", "drv", "cns")}
    cfg_corr[name]["hops|bones"] = partial_sp([F[r]["hops"] for r in ids], t, [F[r]["bones"] for r in ids])
    cfg_corr[name]["drv|bones"] = partial_sp([F[r]["drv"] for r in ids], t, [F[r]["bones"] for r in ids])

# ------------------------------------------------------------------ print
def f2(x):
    return "nan" if x != x else "%.2f" % x


print("=== 1. table check: %d rows parsed, missing %s" % (len(pub), missing))
for m_ in mism:
    print("MISMATCH", m_)
print("ratio-of-medians vs median-of-ratios differing by > 0.02:", rom_diff)
print("plain chains (frame, update):", {n: (round(a, 4), round(b, 4)) for n, (a, b) in chains_med.items()})
print("empty", empty, "chain fit frame us/bone %.3f + %.4f ms; update us/bone %.3f + %.4f ms" % (chain_fit_f[0] * 1000, chain_fit_f[1], chain_fit_u[0] * 1000, chain_fit_u[1]))
print("spreads > 12%:", {k: round(v, 1) for k, v in spreads.items() if v > 12})
print("max spread excluding RC:", max(v for k, v in spreads.items() if not k[0].startswith("rigcreator_biped")))
print("\n=== correlations, all 24, IK")
for k, v in corr_all_ik.items():
    if k[1] == "partial":
        print(k, {a: f2(b) for a, b in v.items()})
    else:
        print(k, "n", v["n"], "time", f2(v["time"]), [f2(x) for x in v["ci_time"]], "tpb", f2(v["tpb"]), [f2(x) for x in v["ci_tpb"]])
print("FK partials", {k: {a: f2(b) for a, b in v.items()} for k, v in corr_all_fk.items() if k[1] == "partial"})
print("FK tpb", {k: f2(v["tpb"]) for k, v in corr_all_fk.items() if k[1] != "partial"})
print("per round (hops~tpb, drv~tpb):", {k: (f2(a), f2(b)) for k, (a, b) in per_round.items()})
print("\n=== stress")
for name, s in stress.items():
    print(name, {k: (f2(v) if not isinstance(v, tuple) else "[%s, %s]" % (f2(v[0]), f2(v[1]))) for k, v in s.items()})
print("\n=== pairs (b minus a; ms, paired per round: median [min, max]; base median)")
for a, b, d in pairs:
    print(a, "->", b, {k: d[k] for k in ("bones", "cns", "drv", "hops", "dg")})
    for k in ("ik_frame", "ik_full", "fk_frame", "fk_full", "ik_cfg", "ik_drag"):
        x = d[k]
        print("    %s %+.4f [%+.4f, %+.4f] base %.4f (%+.1f%%)" % (k, x[0], x[1], x[2], x[3], x[0] / x[3] * 100))
print("\n=== linear model (microseconds)")
for k, (b, se, r2, cond) in lm.items():
    print(k, "R2 %.4f cond %.0f" % (r2, cond), {c: "%.2f +- %.2f" % (b[c], se[c]) for c in b})
print("VIF (23 rows)", {k: round(v, 1) for k, v in vifs.items()})
print("leave-one-out (update, 23 rows) range:", {c: (round(min(v), 2), round(max(v), 2)) for c, v in loo.items()})
print("bootstrap 95% (update, 23 rows):", {c: (round(float(np.percentile(v, 2.5)), 2), round(float(np.percentile(v, 97.5)), 2)) for c, v in bt.items()})
print("per-bone model (us per bone ~ drv/bone + cns/bone + hops):", {k: ([round(x, 3) for x in v[0]], [round(x, 3) for x in v[1]], round(v[2], 3)) for k, v in pb_model.items()})
print("\n=== scale (ms)")
for rid, s in scale.items():
    print(rid, {k: round(v, 3) for k, v in s.items()}, "verts", [m["vertices"] for m in meshes[rid]])
print("\n=== config-keyed frame step correlations", {n: {k: (tuple(f2(x) for x in v) if isinstance(v, tuple) else f2(v)) for k, v in c.items()} for n, c in cfg_corr.items()})

json.dump({"mismatches": mism, "stress": stress, "pairs": [(a, b, d) for a, b, d in pairs],
           "linear_model": {"%s|%s" % k: {"beta": v[0], "se": v[1], "r2": v[2], "cond": v[3]} for k, v in lm.items()},
           "vif": vifs, "scale": scale, "cfg_corr": cfg_corr,
           "per_round": {"%d|%s" % k: v for k, v in per_round.items()}},
          open(OUT + "/recompute_out.json", "w"), indent=1, default=float)
