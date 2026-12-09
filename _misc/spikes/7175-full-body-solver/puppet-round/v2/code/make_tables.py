"""Report helper: prints markdown tables from the result JSON files. python make_tables.py <results dir> <table name>
names: touch quality drift tour smooth rigdrift fit roundtrip hold window heavy writer undo"""
import json, glob, sys, os
import numpy as np
R = sys.argv[1]; what = sys.argv[2]
J = lambda p: json.load(open(os.path.join(R, p)))
FORMS = ["legacy", "press", "press_a", "press_b", "press_c", "press_bc", "press_abc", "press_d", "press_e", "press_de"]
def fmt(v, d=1):
    return "-" if v is None else (("%." + str(d) + "f") % v)

if what == "touch":
    for fn, label in (("solver/touch_fk.json", "FK"),):
        d = J(fn)
        for key in ("rig_readback", "puppet_only"):
            print("\nTouch, %s, pose %s (worst skeleton move in mm over a zero-length drag on every joint; feet pinned at press)\n" % (label, key))
            forms = list(d[key][0]["forms"].keys())
            print("| pose | " + " | ".join(forms) + " |"); print("|---|" + "---|" * len(forms))
            for r in d[key]: print("| %s | " % r["pose"] + " | ".join(fmt(r["forms"][f]["worst_move_mm"], 2) for f in forms) + " |")
            print("| iterations median | " + " | ".join(fmt(np.median([r["forms"][f]["iters_median"] for r in d[key]]), 0) for f in forms) + " |")
            print("| solve ms median | " + " | ".join(fmt(np.median([r["forms"][f]["ms_median"] for r in d[key]]), 1) for f in forms) + " |")
    d = J("solver/touch_ik.json")
    for sm in d:
        if sm == "info": continue
        rows = d[sm]["rig_readback"]; forms = list(rows[0]["forms"].keys())
        print("\nTouch, IK, stretch %s (rig read back)\n" % sm)
        print("| pose | " + " | ".join(forms) + " |"); print("|---|" + "---|" * len(forms))
        for r in rows: print("| %s | " % r["pose"] + " | ".join(fmt(r["forms"][f]["worst_move_mm"], 2) for f in forms) + " |")
elif what == "quality":
    d = J("solver/quality_all.json")["rows"]
    forms = []
    for r in d:
        if r["form"] not in forms: forms.append(r["form"])
    print("| formulation | drag miss max mm | pin error max mm | pinned orientation change max deg | free joints moved: mean / max deg | pelvis tilt max deg | spine unevenness max deg | out and back in one drag max mm | iterations median (max) | ms median (p95) |"); print("|---|---|---|---|---|---|---|---|---|---|")
    for f in forms:
        s = [r for r in d if r["form"] == f]
        print("| %s | %.1f | %.4f | %.3f | %.2f / %.1f | %.1f | %.1f | %.2f | %.0f (%d) | %.1f (%.1f) |" % (f, max(r["drag_miss_mm"] for r in s), max(r["pin_err_mm_max"] for r in s), max(r["pinned_orient_change_deg_max"] for r in s), np.mean([r["n_free_mean_deg"] for r in s]), max(r["n_free_max_deg"] for r in s), max(r["root_tilt_deg"] for r in s), max(r["share_group_uneven_deg"] for r in s), max(r["out_and_back_mm"] for r in s), np.median([r["iters_median"] for r in s]), max(r["iters_max"] for r in s), np.median([r["ms_median"] for r in s]), max(r["ms_p95"] for r in s)))
    print("\nDrag miss without the knee drags (target beyond reach of the leg):\n")
    print("| formulation | drag miss max mm (other 4 drags + posed starts, knee excluded) |"); print("|---|---|")
    for f in forms:
        s = [r for r in d if r["form"] == f and r["pose"] != "knee"]; print("| %s | %.1f |" % (f, max(r["drag_miss_mm"] for r in s)))
elif what == "drift":
    cyc = [1, 10, 50, 100, 200]; res = {}
    for f in glob.glob(os.path.join(R, "solver/drift_*_*.json")):
        if "rig_fk" in f: continue
        d = json.load(open(f))
        for k, v in d.items():
            if k != "info": res.setdefault(v["form"], {})[(v["role"], v["start"])] = v
    for st in ("rest", "crouch:0.4", "reach:0.4+crouch:0.3"):
        print("\nDrift after N cycles (mm, max joint distance from the start pose; 1 cycle = a drag out and a drag back, each its own drag; puppet only), start pose `%s`\n" % st)
        print("| formulation | role | " + " | ".join("c%d" % c for c in cyc) + " | local rotation max deg at 200 | pelvis tilt deg at 200 |"); print("|---|---|" + "---|" * len(cyc) + "---|---|")
        for f in FORMS:
            for role in ("hand", "hips", "foot", "chest"):
                v = res.get(f, {}).get((role, st))
                if not v: continue
                by = {r["cycle"]: r for r in v["rows"]}
                print("| %s | %s | " % (f, role) + " | ".join(fmt(by[c]["mm"]) for c in cyc) + " | %.1f | %.1f |" % (by[200]["max_local_deg"], by[200]["root_tilt_deg"]))
elif what == "tour":
    res = {}
    for f in glob.glob(os.path.join(R, "solver/tour_*.json")):
        d = json.load(open(f))
        for k, v in d.items():
            if k != "info": res.setdefault((v["form"], v["magnet"]), {})[v["role"]] = v
    print("\nTour: 200 drags, every second one to a random place near the base, the others back to the base place. Deviation from the start pose after the 1st / 10th / 50th / 100th return (mm), start pose crouch 0.4\n")
    print("| formulation | magnet | role | r1 | r10 | r50 | r100 |"); print("|---|---|---|---|---|---|---|")
    for (f, mg), rr in sorted(res.items(), key=lambda kv: (kv[0][1], FORMS.index(kv[0][0]) if kv[0][0] in FORMS else 99)):
        for role in ("hand", "hips", "foot", "chest"):
            v = rr.get(role)
            if not v: continue
            by = {r["returns"]: r for r in v["rows"]}; print("| %s | %s | %s | " % (f, "on" if mg else "off", role) + " | ".join(fmt(by[c]["mm"]) for c in (1, 10, 50, 100)) + " |")
elif what == "smooth":
    for fn in ("solver/smooth_nomagnet.json", "solver/smooth_magnet.json"):
        d = J(fn)["rows"]; print("\n" + fn + " (200 moves out and 200 back, 3 drags)\n")
        print("| formulation | pose | step median mm | step p95 mm | step max mm | max / median | iterations median (max) | ms median (p95) |"); print("|---|---|---|---|---|---|---|---|")
        for r in d: print("| %s | %s | %.2f | %.2f | %.2f | %.1f | %.0f (%d) | %.1f (%.1f) |" % (r["form"], r["pose"], r["step_mm_median"], r["step_mm_p95"], r["step_mm_max"], r["max_over_median"], r["iters_median"], r["iters_max"], r["ms_median"], r["ms_p95"]))
elif what == "rigdrift":
    print("\nDrift through the rig (FK limbs, start pose crouch 0.4, 200 cycles; deform joints of the rig against the start, mm)\n")
    print("| variant | formulation | role | c1 | c10 | c50 | c100 | c200 | local rot max deg (c200) |"); print("|---|---|---|---|---|---|---|---|---|")
    for fn, lab in (("solver/drift_rig_fk_reread.json", "re-read at every press"), ("solver/drift_rig_fk_memory.json", "remembered pose, validated"), ("solver/drift_rig_fk_magnet.json", "remembered pose + return magnet")):
        d = J(fn)
        for k, v in d.items():
            if k == "info": continue
            by = {r["cycle"]: r for r in v["rows"]}; print("| %s | %s | %s | " % (lab, v["form"], v["role"]) + " | ".join(fmt(by[c]["mm"]) for c in (1, 10, 50, 100, 200)) + " | %.1f |" % by[200]["max_local_deg"])

elif what == "driftc":
    res = {}
    for f in glob.glob(os.path.join(R, "solver/drift_*_*.json")):
        if "rig_" in f: continue
        d = json.load(open(f))
        for k, v in d.items():
            if k != "info": res.setdefault(v["form"], {})[(v["role"], v["start"])] = v
    for st in ("rest", "crouch:0.4", "reach:0.4+crouch:0.3"):
        print("\nStart pose `%s`: drift in mm (hand / hips / foot / chest) after 1, 50 and 200 cycles\n" % st)
        print("| formulation | cycle 1 | cycle 50 | cycle 200 | worst at 200 | solver ms median | iterations median |"); print("|---|---|---|---|---|---|---|")
        for f in FORMS:
            cells = []; worst = 0.0; ms = []; its = []
            for c in (1, 50, 200):
                vals = []
                for role in ("hand", "hips", "foot", "chest"):
                    v = res.get(f, {}).get((role, st))
                    by = {r["cycle"]: r for r in v["rows"]}; vals.append(by[c]["mm"])
                    if c == 200: worst = max(worst, by[c]["mm"])
                cells.append(" / ".join("%.1f" % x for x in vals))
            for role in ("hand", "hips", "foot", "chest"):
                v = res[f][(role, st)]; ms.append(v["solve_ms_median"]); its.append(v["iters_median"])
            print("| %s | %s | %.1f | %.1f | %.0f |" % (f, " | ".join(cells), worst, np.median(ms), np.median(its)))
