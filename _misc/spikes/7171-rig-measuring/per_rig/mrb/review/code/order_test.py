"""Order / stale-state test of the FROZEN measurer on one rig (headless).
usage: -- <rigkey> <mode>   mode: fwd (as frozen), rev (candidates in reverse order), settle (after every nudge: update_tag + evaluate twice)
Compares every response (ctrl, kind, axis, state) with the saved frozen run (results/devF_|heldF_<rig>) and writes review/results/order_<mode>_<rig>.json/.npz."""
import bpy, sys, os, json, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import rigload, measure_frozen as MF
key, mode = rigload.args()[:2]
SH = "D:/bfa_spikes_work/7171-measure/"
tag = "devF" if key in ("sky", "rigify", "mixamo") else "heldF"
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/mrb/review/results/order_%s_%s" % (mode, key)
if mode == "rev":
    _c = MF.Measurer.candidates
    def cands_rev(self):
        c, s = _c(self); return c[::-1], s
    MF.Measurer.candidates = cands_rev
elif mode == "settle":
    _n = MF.Measurer.nudge
    def nudge_settle(self, *a, **k):
        out = _n(self, *a, **k); lf = self.last_full.copy()
        self.rig.update_tag(); self.evaluate(); self.rig.update_tag(); self.evaluate()
        self.last_full = lf
        return out
    MF.Measurer.nudge = nudge_settle
info = rigload.open_rig(key); rig = rigload.find_armature(rigload.RIGS[key].get("arm")); bpy.context.view_layer.objects.active = rig
extra = json.load(open(SH + "tmp/extra_%s.json" % key))
t0 = time.time()
meta, arrays = MF.collect(rig, extra_bones=extra)
print("collected", key, mode, "evals", meta["cost"]["evaluations"], "sec %.1f" % (time.time() - t0), "unchanged", meta["unchanged"])
np.savez_compressed(OUT + ".npz", **arrays)
json.dump(dict(meta=meta), open(OUT + "_meta.json", "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
saved = json.load(open(SH + "results/%s_%s.json" % (tag, key)))["meta"]; sa = np.load(SH + "results/%s_%s_resp.npz" % (tag, key))
names = [d["name"] for d in meta["deform"]]
assert names == [d["name"] for d in saved["deform"]]
def keyof(r): return (r["ctrl"], r["kind"], r["axis"], r["state"])
S = {keyof(r): i for i, r in enumerate(saved["responses"])}
N = {keyof(r): i for i, r in enumerate(meta["responses"])}
diffs = []
for k, i in N.items():
    if k not in S: diffs.append(dict(key=k, missing_in_saved=True)); continue
    j = S[k]; rn = meta["responses"][i]; rs = saved["responses"][j]
    dr = float(np.abs(arrays["rot"][i] - sa["rot"][j]).max()); dd = float(np.abs(arrays["dpos"][i] - sa["dpos"][j]).max())
    flag = dict(sign=rn["sign"] != rs["sign"], moved=rn["moved"] != rs["moved"], n_all=rn["n_all_moved"] != rs["n_all_moved"])
    if dr > 1e-6 or dd > 1e-7 or any(flag.values()):
        a_n = np.linalg.norm(arrays["rot"][i], axis=1); a_s = np.linalg.norm(sa["rot"][j], axis=1)
        diff_b = np.linalg.norm(arrays["rot"][i] - sa["rot"][j], axis=1)
        diffs.append(dict(key=k, max_rot_diff=dr, max_pos_diff=dd, flags={a: b for a, b in flag.items() if b}, sign_new=rn["sign"], sign_saved=rs["sign"], n_all_new=rn["n_all_moved"], n_all_saved=rs["n_all_moved"],
                          bones=[(names[b], float(a_s[b]), float(a_n[b])) for b in np.argsort(-diff_b)[:6] if diff_b[b] > 1e-6]))
missing = [k for k in S if k not in N]
summ = dict(rig=key, mode=mode, n_new=len(N), n_saved=len(S), n_missing_in_new=len(missing), n_diff=len(diffs), max_rot_diff=max([d.get("max_rot_diff", 0) for d in diffs], default=0.0),
            evals=meta["cost"]["evaluations"], unchanged=meta["unchanged"], diffs=sorted(diffs, key=lambda d: -d.get("max_rot_diff", 0))[:60], missing=missing[:20])
json.dump(summ, open(OUT + ".json", "w"), indent=1, default=str)
print("SUMMARY", key, mode, "responses", len(N), "differ", len(diffs), "max rot diff %.3g" % summ["max_rot_diff"], "missing", len(missing))
for d in summ["diffs"][:15]: print("   DIFF", d)
