"""Collect raw/r<k>__<row>.json into results.json, per-row tables and rank correlations.
python analyze.py"""
import json, os, glob, statistics, random, math

T = "<work>/timing"
# facts copied from the findings document (not recounted): bones, constraints, drivers, worst hops, depsgraph serial steps
# kind: leg or biped; arms: does the biped's arm motion match Rigify's config?
F = {
    "rigify_leg": dict(label="Rigify leg", bones=49, cns=50, drv=19, hops=9, dg=20, kind="leg"),
    "rigify_light_leg": dict(label="Rigify lightest IK leg", bones=42, cns=40, drv=15, hops=8, dg=17, kind="leg"),
    "rigify_biped": dict(label="Rigify light biped", bones=222, cns=209, drv=113, hops=13, dg=30, kind="biped", arms="same as Rigify"),
    "rigify_light_biped": dict(label="Rigify lightest IK biped", bones=176, cns=154, drv=66, hops=9, dg=17, kind="biped", arms="same as Rigify"),
    "arp_leg": dict(label="Auto-Rig Pro leg", bones=85, cns=59, drv=53, hops=7, dg=17, kind="leg"),
    "arp_light_leg": dict(label="Auto-Rig Pro lightest leg", bones=57, cns=59, drv=53, hops=7, dg=None, kind="leg"),
    "arp_biped": dict(label="Auto-Rig Pro light biped", bones=338, cns=256, drv=194, hops=7, dg=17, kind="biped", arms="differ"),
    "arp_light_biped": dict(label="Auto-Rig Pro lightest biped (no fingers)", bones=210, cns=208, drv=184, hops=7, dg=None, kind="biped", arms="differ"),
    "cloudrig_leg": dict(label="CloudRig leg", bones=53, cns=48, drv=53, hops=7, dg=18, kind="leg"),
    "cloudrig_light_leg": dict(label="CloudRig lightest leg", bones=35, cns=30, drv=16, hops=5, dg=10, kind="leg"),
    "cloudrig_biped": dict(label="CloudRig light biped", bones=242, cns=208, drv=264, hops=10, dg=20, kind="biped", arms="same as Rigify"),
    "cloudrig_light_biped": dict(label="CloudRig lightest biped", bones=160, cns=138, drv=58, hops=8, dg=12, kind="biped", arms="same as Rigify"),
    "rigcreator_leg": dict(label="Rig Creator generator leg (bare IK chain + toe FK)", bones=12, cns=6, drv=0, hops=3, dg=6, kind="leg"),
    "rigcreator_biped_addon_off": dict(label="Rig Creator human template, add-on off", bones=962, cns=848, drv=250, hops=12, dg=23, kind="biped", arms="differ"),
    "rigcreator_biped_addon_on": dict(label="Rig Creator human template, add-on on", bones=962, cns=848, drv=250, hops=12, dg=23, kind="biped", arms="differ"),
    "mixamo_leg_cut": dict(label="Mixamo control rig, leg cut from biped", bones=29, cns=26, drv=32, hops=5, dg=13, kind="leg"),
    "mixamo_leg_engine_made": dict(label="Mixamo control rig, leg built by the engine", bones=31, cns=28, drv=32, hops=5, dg=13, kind="leg"),
    "mixamo_lt123_leg": dict(label="Mixamo leg, 3 hand edits (lightened)", bones=31, cns=25, drv=5, hops=3, dg=9, kind="leg"),
    "mixamo_biped": dict(label="Mixamo control rig biped", bones=98, cns=84, drv=100, hops=5, dg=13, kind="biped", arms="differ (FK elbows bend backwards)"),
    "mixamo_lt123_biped": dict(label="Mixamo biped, 3 hand edits (lightened)", bones=98, cns=74, drv=16, hops=3, dg=9, kind="biped", arms="differ (FK elbows bend backwards)"),
    "own_leg_zero": dict(label="Own recipe v2 leg (zero drivers)", bones=22, cns=15, drv=0, hops=4, dg=8, kind="leg"),
    "own_leg_drv": dict(label="Own recipe v2 leg (slider drivers)", bones=22, cns=15, drv=4, hops=4, dg=8, kind="leg"),
    "own_biped_zero": dict(label="Own recipe v2 biped (zero drivers)", bones=74, cns=50, drv=0, hops=4, dg=8, kind="biped", arms="differ"),
    "own_biped_drv": dict(label="Own recipe v2 biped (slider drivers)", bones=74, cns=50, drv=14, hops=4, dg=8, kind="biped", arms="differ"),
    "own_prod_curl": dict(label="Own recipe production-like biped (fingers, switches, curl)", bones=123, cns=90, drv=22, hops=5, dg=12, kind="biped", arms="differ"),
}
ORDER = list(F.keys())
# rows left out of the correlations: same file as another row (add-on on) so it is not an independent point
EXCL_CORR = {"rigcreator_biped_addon_on"}


def med(v):
    return statistics.median(v)


def load_rounds():
    rows = {}
    for f in sorted(glob.glob(T + "/raw/r*__*.json")):
        b = os.path.basename(f)
        if b.endswith(".meta.json") or "first_attempt" in b:
            continue
        rnd = int(b.split("__")[0][1:])
        rid = b.split("__", 1)[1][:-5]
        meta = json.load(open(f.replace(".json", ".meta.json")))
        if meta["returncode"] != 0:
            continue
        rows.setdefault(rid, {})[rnd] = (json.load(open(f)), meta)
    return rows


def spread(vals):
    m = med(vals)
    return {"median": m, "min": min(vals), "max": max(vals), "spread_percent": (max(vals) - min(vals)) / m * 100 if m else None,
            "values": vals}


def ranks(x):
    idx = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and x[idx[j + 1]] == x[idx[i]]:
            j += 1
        for k in range(i, j + 1):
            r[idx[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    if sa == 0 or sb == 0:
        return float("nan")
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)


def spearman(a, b):
    return pearson(ranks(a), ranks(b))


def boot_ci(a, b, n=2000, seed=1):
    rnd = random.Random(seed)
    N = len(a)
    vals = []
    for _ in range(n):
        ii = [rnd.randrange(N) for _ in range(N)]
        xa = [a[i] for i in ii]
        xb = [b[i] for i in ii]
        r = spearman(xa, xb)
        if r == r:
            vals.append(r)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def main():
    rows = load_rounds()
    refs = rows.get("ref_chains", {})
    out = {"rows": {}, "rounds_found": {k: sorted(v) for k, v in rows.items()}}
    for rid in ORDER:
        if rid not in rows:
            continue
        rr = rows[rid]
        rec = {"facts": F[rid], "rounds": sorted(rr), "variants": {}}
        for rnd, (d, meta) in rr.items():
            pass
        vnames = [v["name"] for v in next(iter(rr.values()))[0]["C_cost"]["variants"]]
        for vn in vnames:
            fs, fr, rat_f, rat_r, mfs, mfr = [], [], [], [], [], []
            dm_, drag_, cfg_, fp_ = [], [], [], []
            for rnd in sorted(rr):
                d, meta = rr[rnd]
                v = next(x for x in d["C_cost"]["variants"] if x["name"] == vn)
                a = v["armature_only"]
                f = a["frame_step_all_bones_keyed"]["median_ms"]
                r = a["full_reevaluation_step"]["median_ms"]
                fs.append(f)
                fr.append(r)
                dm_.append(a["drag_step"]["median_ms"])
                cfg_.append(a["frame_step_config_keyed"]["median_ms"])
                fp_.append(a["full_reevaluation_step_file_pose"]["median_ms"])
                mfs.append(v["with_meshes_armature_modifier_only"]["frame_step_all_bones_keyed"]["median_ms"])
                mfr.append(v["armature_only"]["full_reevaluation_step"]["median_ms"])
                n = F[rid]["bones"]
                if rnd in refs and str(n) in refs[rnd][0]["chains"]:
                    ch = refs[rnd][0]["chains"][str(n)]
                    rat_f.append(f / ch["frame_step_all_bones_keyed"]["median_ms"])
                    rat_r.append(r / ch["full_reevaluation_step"]["median_ms"])
            rec["variants"][vn] = {
                "frame_step_all_bones_keyed_ms": spread(fs),
                "full_reevaluation_ms": spread(fr),
                "drag_step_ms": spread(dm_),
                "frame_step_config_keyed_ms": spread(cfg_),
                "full_reevaluation_file_pose_ms": spread(fp_),
                "frame_step_with_meshes_armature_modifier_only_ms": spread(mfs),
                "ratio_to_plain_chain_same_bones_frame_step": spread(rat_f) if rat_f else None,
                "ratio_to_plain_chain_same_bones_full_reevaluation": spread(rat_r) if rat_r else None,
                "controls_keyed": v["controls_keyed"], "controls_without_effect": v["controls_without_effect"],
                "controls_locked_in_ui": v["controls_locked_in_ui"],
                "mesh_check": v["with_meshes_armature_modifier_only"].get("mesh_check"),
            }
        ref_drift = [m["ref_drift_percent"] for (_, m) in rr.values() if m.get("ref_drift_percent") is not None]
        rec["reference_200_drift_percent_per_run"] = ref_drift
        rec["repeated_runs"] = [m.get("round") for (_, m) in rr.values() if "repeat_after_drift_over_10" in m]
        out["rows"][rid] = rec
    # reference chains
    chains = {}
    for rnd, (d, _) in sorted(refs.items()):
        for n, c in d["chains"].items():
            chains.setdefault(n, {"frame": [], "full": []})
            chains[n]["frame"].append(c["frame_step_all_bones_keyed"]["median_ms"])
            chains[n]["full"].append(c["full_reevaluation_step"]["median_ms"])
        chains.setdefault("empty_scene", {"frame": []})["frame"].append(d["empty_scene_frame_step"]["median_ms"])
    out["plain_chains"] = {n: {k: spread(v) for k, v in c.items()} for n, c in chains.items()}
    json.dump(out, open(T + "/results.json", "w"), indent=1)

    # ---------- correlations
    corr = {}
    for vn in ("ik", "fk"):
        for tkey, tname in (("frame_step_all_bones_keyed_ms", "frame step, every bone keyed"), ("full_reevaluation_ms", "full re-evaluation, posed")):
            for subset in ("all", "leg", "biped"):
                ids = [r for r in out["rows"] if r not in EXCL_CORR and vn in out["rows"][r]["variants"]
                       and (subset == "all" or F[r]["kind"] == subset)]
                if len(ids) < 5:
                    continue
                t = [out["rows"][r]["variants"][vn][tkey]["median"] for r in ids]
                tpb = [x / F[r]["bones"] for x, r in zip(t, ids)]
                ratio_key = "ratio_to_plain_chain_same_bones_frame_step" if tkey.startswith("frame") else "ratio_to_plain_chain_same_bones_full_reevaluation"
                rat = [out["rows"][r]["variants"][vn][ratio_key]["median"] if out["rows"][r]["variants"][vn][ratio_key] else None for r in ids]
                preds = {"worst hops": [F[r]["hops"] for r in ids], "bones": [F[r]["bones"] for r in ids],
                         "constraints": [F[r]["cns"] for r in ids], "drivers": [F[r]["drv"] for r in ids],
                         "constraints + drivers": [F[r]["cns"] + F[r]["drv"] for r in ids]}
                dgids = [i for i, r in enumerate(ids) if F[r]["dg"] is not None]
                preds_dg = {"depsgraph steps": ([F[ids[i]]["dg"] for i in dgids], dgids)}
                res = {}
                for pn, pv in preds.items():
                    res[pn] = {"vs_time": spearman(pv, t), "vs_time_per_bone": spearman(pv, tpb)}
                    if all(x is not None for x in rat):
                        res[pn]["vs_ratio_to_plain_chain"] = spearman(pv, rat)
                    res[pn]["ci_vs_time"] = boot_ci(pv, t)
                    res[pn]["ci_vs_time_per_bone"] = boot_ci(pv, tpb)
                for pn, (pv, ix) in preds_dg.items():
                    tt = [t[i] for i in ix]
                    tp = [tpb[i] for i in ix]
                    res[pn] = {"vs_time": spearman(pv, tt), "vs_time_per_bone": spearman(pv, tp), "n": len(ix)}
                    rr_ = [rat[i] for i in ix]
                    if all(x is not None for x in rr_):
                        res[pn]["vs_ratio_to_plain_chain"] = spearman(pv, rr_)
                    res[pn]["ci_vs_time"] = boot_ci(pv, tt)
                    res[pn]["ci_vs_time_per_bone"] = boot_ci(pv, tp)
                corr["%s | %s | %s (n=%d)" % (vn, tname, subset, len(ids))] = res
    out["correlations"] = corr
    # per-round correlation for stability: all rows, ik, frame step
    per_round = {}
    for rnd in range(1, 6):
        ids = [r for r in out["rows"] if r not in EXCL_CORR and rnd in rows[r] and "ik" in out["rows"][r]["variants"]]
        t, tpb, h, dg, bn, cn, dr = [], [], [], [], [], [], []
        for r in ids:
            d, _ = rows[r][rnd]
            v = next(x for x in d["C_cost"]["variants"] if x["name"] == "ik")["armature_only"]["frame_step_all_bones_keyed"]["median_ms"]
            t.append(v)
            tpb.append(v / F[r]["bones"])
            h.append(F[r]["hops"])
            bn.append(F[r]["bones"])
            cn.append(F[r]["cns"])
            dr.append(F[r]["drv"])
        if len(ids) > 4:
            per_round[rnd] = {"n": len(ids), "hops_vs_time_per_bone": spearman(h, tpb), "hops_vs_time": spearman(h, t),
                              "bones_vs_time": spearman(bn, t), "constraints_vs_time": spearman(cn, t), "drivers_vs_time": spearman(dr, t)}
    out["per_round_correlations_ik_frame_step"] = per_round
    json.dump(out, open(T + "/results.json", "w"), indent=1)

    # ---------- markdown tables
    L = []
    for vn in ("ik", "fk"):
        L.append("\n### %s motion, every bone keyed (armature only, ms per frame step, median over rounds [min, max]; spread = (max-min)/median)\n" % vn.upper())
        L.append("| row | rounds | bones | cns | drv | hops | D1 | frame step ms | spread % | ratio to plain chain | full re-eval ms | spread % | ratio to plain chain | arms |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for rid in ORDER:
            if rid not in out["rows"] or vn not in out["rows"][rid]["variants"]:
                continue
            r = out["rows"][rid]
            v = r["variants"][vn]
            f = F[rid]
            fs, fr = v["frame_step_all_bones_keyed_ms"], v["full_reevaluation_ms"]
            rf, rr_ = v["ratio_to_plain_chain_same_bones_frame_step"], v["ratio_to_plain_chain_same_bones_full_reevaluation"]
            L.append("| %s | %d | %d | %d | %d | %d | %s | %.3f [%.3f, %.3f] | %.0f | %s | %.3f [%.3f, %.3f] | %.0f | %s | %s |" % (
                f["label"], len(r["rounds"]), f["bones"], f["cns"], f["drv"], f["hops"], f["dg"] if f["dg"] is not None else "-",
                fs["median"], fs["min"], fs["max"], fs["spread_percent"],
                ("%.2f [%.2f, %.2f]" % (rf["median"], rf["min"], rf["max"])) if rf else "-",
                fr["median"], fr["min"], fr["max"], fr["spread_percent"],
                ("%.2f [%.2f, %.2f]" % (rr_["median"], rr_["min"], rr_["max"])) if rr_ else "-",
                f.get("arms", "-")))
    L.append("\n### plain chains (every bone keyed, no constraints), ms\n")
    L.append("| bones | frame step median [min, max] | spread % | full re-eval median [min, max] |")
    L.append("|---|---|---|---|")
    for n in sorted((k for k in out["plain_chains"] if k.isdigit()), key=int):
        c = out["plain_chains"][n]
        L.append("| %s | %.4f [%.4f, %.4f] | %.0f | %.4f [%.4f, %.4f] |" % (n, c["frame"]["median"], c["frame"]["min"], c["frame"]["max"], c["frame"]["spread_percent"],
                                                                   c["full"]["median"], c["full"]["min"], c["full"]["max"]))
    if "empty_scene" in out["plain_chains"]:
        e = out["plain_chains"]["empty_scene"]["frame"]
        L.append("\nempty scene frame step: %.4f ms [%.4f, %.4f]" % (e["median"], e["min"], e["max"]))
    L.append("\n### Spearman rank correlations\n")
    for k, res in corr.items():
        L.append("**%s**\n" % k)
        L.append("| predictor | vs time | 95%% CI | vs time per bone | 95%% CI | vs ratio to plain chain |")
        L.append("|---|---|---|---|---|---|")
        for pn, c in res.items():
            L.append("| %s | %.2f | [%.2f, %.2f] | %.2f | [%.2f, %.2f] | %s |" % (
                pn, c["vs_time"], c["ci_vs_time"][0], c["ci_vs_time"][1], c["vs_time_per_bone"], c["ci_vs_time_per_bone"][0],
                c["ci_vs_time_per_bone"][1], ("%.2f" % c["vs_ratio_to_plain_chain"]) if "vs_ratio_to_plain_chain" in c else "-"))
        L.append("")
    L.append("\n### per round (IK, frame step, all rows): " + json.dumps(per_round, indent=0))
    open(T + "/results_tables.md", "w").write("\n".join(L))
    print("\n".join(L))


main()
