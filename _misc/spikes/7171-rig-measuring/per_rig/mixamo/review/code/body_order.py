"""plain python: under non-uniform object scale no control passes the rigid-translation test (frac_union 0 for all). Is 'body = Hips' then only the first pose bone?
Re-run analyse() with the Hips responses moved to the end of the response list (same data, other order)."""
import sys, os, json, types, numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_frozen as V1
R = "D:/bfa_spikes_work/7171-measure/per_rig/mixamo/review/results/"
out = {}
for t in sys.argv[1:]:
    d = json.load(open(R + "%s_mixamo.json" % t)); arr = dict(np.load(R + "%s_mixamo_resp.npz" % t)); meta = d["meta"]
    recs = meta["responses"]; idx = [i for i, r in enumerate(recs) if not r["ctrl"].endswith("Hips")] + [i for i, r in enumerate(recs) if r["ctrl"].endswith("Hips")]
    meta2 = dict(meta); meta2["responses"] = [recs[i] for i in idx]; arr2 = dict(arr); arr2["rot"] = arr["rot"][idx]; arr2["dpos"] = arr["dpos"][idx]
    a1 = V1.analyse(meta, arr); a2 = V1.analyse(meta2, arr2)
    f = lambda a: [(b["ctrl"].split(":")[-1], round(b["frac_union"], 3)) for b in a["body_ranking"][:3]]
    out[t] = dict(original_order=f(a1), hips_last=f(a2), fk_same=all((a1["fk"][k]["best"] or {}).get("ctrl") == (a2["fk"][k]["best"] or {}).get("ctrl") for k in a1["fk"]))
    print(t, "body original order:", f(a1), "| Hips responses last:", f(a2), "| FK best unchanged by order:", out[t]["fk_same"])
json.dump(out, open(R + "body_order.json", "w"), indent=1)
