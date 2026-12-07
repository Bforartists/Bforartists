"""-- <rigkey> <tag> <loc_frac> ...  frozen measurer at several translation steps (rot step default). Nothing saved to the rig."""
import bpy, sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import rigload, numpy as np, measure_frozen as M
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/bodymech/review/results"
a = rigload.args(); key, tag = a[0], a[1]
rigload.open_rig(key); rig = rigload.find_armature(rigload.RIGS[key].get("arm")); bpy.context.view_layer.objects.active = rig
for lf in a[2:]:
    meta, arrays = M.collect(rig, loc_frac=float(lf), log=lambda *x: None); meta["key"] = key; ana = M.analyse(meta, arrays)
    np.savez_compressed("%s/%s%s_%s_resp.npz" % (OUT, tag, lf, key), **arrays)
    json.dump(dict(meta=meta, analysis=ana), open("%s/%s%s_%s.json" % (OUT, tag, lf, key), "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
    print("STEP", lf, meta["unchanged"], flush=True)
