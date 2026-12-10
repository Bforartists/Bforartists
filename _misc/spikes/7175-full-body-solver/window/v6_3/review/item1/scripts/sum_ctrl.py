import json, sys, numpy as np
def load(f): return json.load(open(f))
def analyse(d, verbose=False):
    rows = d["rows"]; out = {}
    ct = [r for r in rows if r.get("mod") == "ctrl" and "cw_orient_deg" in r]
    def val(r): return r["cw_bone_deg"] if r.get("cw_bone_deg") is not None else r["cw_orient_deg"]
    errs = [val(r) - 30.0 for r in ct]; flips = [r for r in ct if val(r) < -5.0]; weak = [r for r in ct if abs(val(r) - 30.0) > 6.0]
    out["ctrl"] = dict(n=len(ct), flips=len(flips), within6=len(ct) - len(weak), median_err=float(np.median(np.abs(errs))) if errs else None, worst=float(max(np.abs(errs))) if errs else None,
                       used_orient=sum(1 for r in ct if r.get("cw_bone_deg") is None))
    for how in ("dot", "skin"):
        s = [r for r in ct if r["how"] == how]; e = [abs(val(r) - 30.0) for r in s]
        out["ctrl_" + how] = dict(n=len(s), flips=sum(1 for r in s if val(r) < -5.0), within6=sum(1 for x in e if x <= 6.0), median=float(np.median(e)) if e else None)
    al = [r for r in rows if r.get("mod") == "alt" and "twist_deg" in r]
    bad = [r for r in al if r.get("near_side_follows_mouse") is False or r.get("clockwise_ok") is False]
    out["alt"] = dict(n=len(al), wrong_direction=len(bad), no_turn=sum(1 for r in al if abs(r["twist_deg"]) < 2.0))
    out["extra"] = d["extra"]
    if verbose:
        print("---- ctrl rows with |err| > 6 or sign flip")
        for r in weak: print(r["cam"], r["bone"], r["how"], "cw", r["cw_bone_deg"], "orient", r["cw_orient_deg"], "bone_px", r["bone_px"], "cosv", r["cos_view"], "surf", r["surface"], r["kind"])
        print("---- alt wrong")
        for r in bad: print(r["cam"], r["bone"], r["how"], r["sgn"], r["twist_deg"], r.get("near_side_follows_mouse"), r.get("clockwise_ok"), "cosv", r["cos_view"])
    return out
if __name__ == "__main__":
    for f in sys.argv[1:]:
        d = load(f); o = analyse(d, verbose=True); print(f); print(json.dumps({k: v for k, v in o.items() if k != "extra"}, indent=1)); print([e for e in o["extra"] if e.get("test") != "undo"][:40])
