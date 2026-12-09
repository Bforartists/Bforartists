"""compare reviewer base run with shared heldF and investigator rep; score A, B (saved guess), body."""
import sys, os, json, numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score as S
SH = "D:/bfa_spikes_work/7171-measure/results/"; INV = "D:/bfa_spikes_work/7171-measure/per_rig/bodymech/results/"; ME = S.R
out = {}
for k in ("bm_jack", "bm_jill"):
    mine = dict(np.load(ME + "rep_base_%s_resp.npz" % k)); held = dict(np.load(SH + "heldF_%s_resp.npz" % k)); inv = dict(np.load(INV + "rep_%s_resp.npz" % k))
    eq = {n: (bool(np.array_equal(mine[n], held[n])) if n in held else "missing") for n in mine}
    eq_inv = {n: (bool(np.array_equal(inv[n], held[n])) if n in held else "missing") for n in inv}
    dm = json.load(open(ME + "rep_base_%s.json" % k)); dh = json.load(open(SH + "heldF_%s.json" % k))
    same_ana = json.dumps(dm["analysis"], sort_keys=True) == json.dumps(dh["analysis"], sort_keys=True)
    os.makedirs(ME, exist_ok=True)
    json.dump(dm, open(ME + "repme_%s.json" % k, "w"))
    g = json.load(open(SH + "guess_%s.json" % k))
    sc = S.score_rig("repme", k, g)
    # truth independence check: is the truth control ever taken from the measured result? compare truth file mtime with measurement
    out[k] = dict(arrays_equal_heldF=eq, inv_arrays_equal_heldF=eq_inv, analysis_identical=same_ana, A=sc["A"], B=sc["B"], G=sc["G"], body=sc["body_measured"], body_ok=sc["body_ok"],
                  misses=[(r["joint"], r["truth_ctrl"], r["measured_ctrl"]) for r in sc["rows"] if not r["A"]], hash_unchanged=dm["meta"]["unchanged"],
                  switches=[(s.get("owner", [None, None])[1] if s.get("owner") else None, s.get("name"), s.get("changes_influence")) for s in dm["meta"]["switches"]], n_flips=dm["meta"].get("switch_flips"))
    print(k, {kk: v for kk, v in out[k].items() if kk not in ("switches",)})
    print("   switches:", out[k]["switches"])
json.dump(out, open(ME + "repro_check.json", "w"), indent=1)
