"""summary table of the biped battery: python sum6.py <results dir> <label[,label]> [rigs] : per rig and kit label the T01-T17 numbers (tasks of h6.py) and the do-no-harm set"""
import sys, os, json, glob
import numpy as np
D = sys.argv[1]; LABS = sys.argv[2].split(","); RIGS = sys.argv[3].split(",") if len(sys.argv) > 3 else ["plain", "rigify", "arp", "mixamo", "cloudrig", "rigcreator"]
def load(lab, rig):
    fs = glob.glob(os.path.join(D, lab, "r_%s_*_%s.json" % (rig if rig != "plain" else "plain", rig)))
    return json.load(open(fs[0])) if fs else None
def raw(lab, rig):
    fs = glob.glob(os.path.join(D, lab, "raw_*_%s.npz" % rig)); return np.load(fs[0]) if fs else None
def tot(d, rawd):
    drs = [x for t in d.get("tasks", []) for x in t["drags"]]
    g = lambda k: [x[k] for x in drs]
    ms = []
    if rawd is not None:
        for k in rawd.files:
            if k.endswith("##ms"):
                base = k[:-4]; kind = rawd[base + "##kind"]; m = rawd[k]; ms += list(m[kind == 1])   # 1 = step call
    ms = np.array(ms) if ms else np.array([0.0])
    miss = [x["miss_release_mm"] for x in drs]
    unf = sum(len(x.get("unfollowed") or []) for x in drs)
    return dict(n=len(drs), pops=sum(g("pops")), pin=sum(g("pops_in_reach")), pout=sum(g("pops_out")), plag=sum(g("pops_lag")), worst_in=max(g("pop_max_in_reach")), worst=max(g("pop_max_mm")), slip=max(g("slip_max_mm")), miss_med=float(np.median(miss)), miss_max=max(miss),
                unf=unf, step_med=float(np.median(ms)), step_p95=float(np.percentile(ms, 95)), lim=max(g("lim_max_deg")), free=max(g("free_moved_mm")))
def harm(d):
    h = d.get("harm")
    if not h: return None
    touch = max(r["mesh_after_mm"] for r in h["touch"]); keys = sum(r["keys_added"] for r in h["touch"]); cancel = max(r["cancel_mesh_mm"] for r in h["cancel"]); rep = max(max(r["repeat2_vs_1_mm"], r["repeat3_vs_1_mm"]) for r in h["repeat"])
    keyed = max([max(r["keyed_frames_mm"].values(), default=0) for r in h["keyed"]] + [r["after_last_key_max"] for r in h["keyed"]])
    return dict(touch=touch, keys=keys, cancel=cancel, repeat=rep, keyed=keyed)
print("| rig | kit | drags | pops (in reach / out / lag) | worst pop mm (in reach) | pin slip mm | miss median / max mm | unfollowed | step ms med / p95 | touch / cancel / repeat / keyed mm, keys |")
print("|---|---|---|---|---|---|---|---|---|---|")
for rig in RIGS:
    for lab in LABS:
        d = load(lab, rig)
        if d is None: print("| %s | %s | (missing) |" % (rig, lab)); continue
        t = tot(d, raw(lab, rig)); h = harm(d)
        hs = "%.3f / %.3f / %.3f / %.3f, %d" % (h["touch"], h["cancel"], h["repeat"], h["keyed"], h["keys"]) if h else "-"
        print("| %s | %s | %d | %d (%d / %d / %d) | %.0f (%.0f) | %.2f | %.1f / %.0f | %d | %.1f / %.1f | %s |" % (rig, lab, t["n"], t["pops"], t["pin"], t["pout"], t["plag"], t["worst"], t["worst_in"], t["slip"], t["miss_med"], t["miss_max"], t["unf"], t["step_med"], t["step_p95"], hs))
