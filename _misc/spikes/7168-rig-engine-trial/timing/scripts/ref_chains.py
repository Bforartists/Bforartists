"""Plain bone chains of given sizes, timed with the frozen harness's own reference code (harness_v2.measure_reference,
imported unchanged): no constraints, no drivers, every bone keyed, block timing, 1 warm block dropped, 5 blocks.
bforartists -b -t 1 --factory-startup --python ref_chains.py -- <out.json> <n1,n2,...>"""
import bpy, sys, json, importlib.util, hashlib
H = "<work>/method/harness_v2.py"
sha = hashlib.sha256(open(H, "rb").read()).hexdigest()
spec = importlib.util.spec_from_file_location("hv2", H)
hv2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hv2)
a = sys.argv[sys.argv.index("--") + 1:]
out, sizes = a[0], [int(x) for x in a[1].split(",")]
res = {"harness_sha256": sha, "chains": {}, "empty_scene_frame_step": hv2.empty_scene_frame_step()}
for n in sizes:
    r = hv2.measure_reference("chain%d" % n, n)
    res["chains"][str(n)] = r
    print("CHAIN", n, r["frame_step_all_bones_keyed"]["median_ms"], r["full_reevaluation_step"]["median_ms"], flush=True)
json.dump(res, open(out, "w"), indent=1)
