"""Reviewer (cartoon). Offline, plain python. Reads the SHARED saved collections read-only and writes, into review/results:
  feat_<rig>.pkl : every qualifying (control, state) summary per deform bone (from an unmodified-ranking copy of measure_v2.analyse that only also returns the list),
                   the IK sets, the body list, and the meta fields needed for scoring.
Also re-runs the shared frozen and v2 analyse() unchanged (imported from the shared code folder) to reproduce the reported picks."""
import sys, os, json, pickle, types, time, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
SH = "D:/bfa_spikes_work/7171-measure/"
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/cartoon/review/results/"
def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
SF = load_mod("shared_frozen", SH + "code/measure_frozen.py")      # shared, unchanged
SV2 = load_mod("shared_v2", SH + "code/measure_v2.py")             # shared, unchanged
import mv2_dump as MD
RIGS = [("sky", "devF"), ("rigify", "devF"), ("mixamo", "devF"), ("cartoon", "heldF"), ("bm_jack", "heldF"), ("bm_jill", "heldF"), ("mrb", "heldF"), ("doll", "heldF"), ("rain", "heldF")]
if __name__ == "__main__":
    for k, t in RIGS:
        t0 = time.time()
        d = json.load(open(SH + "results/%s_%s.json" % (t, k))); arr = dict(np.load(SH + "results/%s_%s_resp.npz" % (t, k)))
        meta = d["meta"]
        aF = SF.analyse(meta, arr)
        aV2 = SV2.analyse(meta, arr)
        aD = MD.analyse(meta, arr, list_cap=100000)
        # sanity: the dump copy with the v2 default order must give the same best as shared v2
        diff = [b for b in aV2["fk"] if (aV2["fk"][b]["best"] or {}).get("ctrl") != (aD["fk"][b]["best"] or {}).get("ctrl")]
        stored = d.get("analysis", {}).get("fk", {})
        diff_stored = [b for b in aF["fk"] if stored and (aF["fk"][b]["best"] or {}).get("ctrl") != (stored.get(b, {}).get("best") or {}).get("ctrl")]
        keep_meta = {x: meta[x] for x in ("deform", "height", "controls", "all_bones", "extra_tracked", "switches", "rig") if x in meta}
        keep_meta["states"] = sorted({r["state"] for r in meta["responses"]})
        feat = dict(meta=keep_meta,
                    allq={b: f["allq"] for b, f in aD["fk"].items()},
                    coupled={b: f["coupled"] for b, f in aD["fk"].items()},
                    ik_ctrl=aD["_ik_ctrl"], ik_driven=aD["_ik_driven"], ik_candidates=aD["ik_candidates"], body_all=aD["_body_all"],
                    best_frozen={b: (f["best"] or {}).get("ctrl") for b, f in aF["fk"].items()},
                    best_v2={b: (f["best"] or {}).get("ctrl") for b, f in aV2["fk"].items()},
                    body_frozen=[e["ctrl"] for e in aF["body_ranking"]], body_v2=[e["ctrl"] for e in aV2["body_ranking"]])
        pickle.dump(feat, open(OUT + "feat_%s.pkl" % k, "wb"))
        print("%-8s nd %4d  dump-vs-sharedV2 best differs on %d bones; frozen-rerun vs stored analysis differs on %d bones; %.1fs" % (k, len(meta["deform"]), len(diff), len(diff_stored), time.time() - t0), flush=True)
