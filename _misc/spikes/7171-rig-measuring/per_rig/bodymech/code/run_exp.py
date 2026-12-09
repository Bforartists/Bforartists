"""like run_measure.py (frozen measurer, unchanged) but applies in-memory edits first.  -- <rigkey> <out tag> [set:<bone>:<prop>=<value> ...] [swapgeo]
edits are never saved."""
import bpy, sys, os, json, time, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload, numpy as np
a = rigload.args(); key, tag = a[0], a[1]
M = importlib.import_module("measure_frozen")
rigload.open_rig(key)
rig = rigload.find_armature(rigload.RIGS[key].get("arm")); bpy.context.view_layer.objects.active = rig
for x in a[2:]:
    if x.startswith("set:"):
        _, b, pv = x.split(":"); p, v = pv.split("="); rig.pose.bones[b][p] = type(rig.pose.bones[b][p])(float(v)); print("set", b, p, v)
rig.update_tag(); bpy.context.view_layer.update()
kw={}
for x in a[2:]:
    if x.startswith("loc="): kw["loc_frac"]=float(x[4:])
    if x.startswith("rot="): kw["rot_step"]=float(x[4:])
meta, arrays = M.collect(rig, **kw)
meta["key"] = key; meta["edits"] = a[2:]
ana = M.analyse(meta, arrays)
R = "D:/bfa_spikes_work/7171-measure/per_rig/bodymech/results"
np.savez_compressed("%s/%s_%s_resp.npz" % (R, tag, key), **arrays)
json.dump(dict(meta=meta, analysis=ana), open("%s/%s_%s.json" % (R, tag, key), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
print("DONE", key, tag)
