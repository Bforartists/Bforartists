"""usage (inside Blender): -- <rigkey> <measure module name> <out tag> [options]
options: --rot=0.05 --loc=0.01 --two-sided --no-hide --no-switch --only=<comma list of control names>
Writes results/<tag>_<key>.json and results/<tag>_<key>_resp.npz."""
import bpy, sys, os, json, time, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload, numpy as np
a = rigload.args(); key, modname, tag = a[0], a[1], a[2]
opts = {k.split("=")[0]: (k.split("=")[1] if "=" in k else True) for k in a[3:] if k.startswith("--")}
M = importlib.import_module(modname)
t0 = time.perf_counter()
info = rigload.open_rig(key); t_open = time.perf_counter() - t0
rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
import mathutils
for _sw, _v in [x.split(":") for x in opts.get("--setx", "").split(",") if x]:
    rig.pose.bones[_sw].location = (float(_v), 0, 0)
rig.update_tag(); bpy.context.view_layer.update(); print("SET", opts.get("--setx"))
bpy.context.view_layer.objects.active = rig
print("rig", rig.name, len(rig.pose.bones), "opened", info)
meta, arrays = M.collect(rig, rot_step=float(opts.get("--rot", 0.05)), loc_frac=float(opts.get("--loc", 0.01)), hide_meshes="--no-hide" not in opts,
                         two_sided="--two-sided" in opts, extra_bones=json.load(open(opts["--extra"])) if "--extra" in opts else None, do_switch_states="--no-switch" not in opts,
                         only_controls=set(opts["--only"].split(",")) if "--only" in opts else None)
meta["open_info"] = info; meta["open_seconds"] = t_open; meta["key"] = key; meta["module"] = modname
ana = M.analyse(meta, arrays)
R = "D:/bfa_spikes_work/7171-measure/per_rig/doll/results"
np.savez_compressed("%s/%s_%s_resp.npz" % (R, tag, key), **arrays)
json.dump(dict(meta=meta, analysis=ana), open("%s/%s_%s.json" % (R, tag, key), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
c = meta["cost"]
print("DONE", key, "deform", meta["n_deform_weighted"], "cands", meta["candidate_stats"].get("candidates"), "evals", c["evaluations"], "sec %.1f" % c["total_seconds"], "unchanged", meta["unchanged"], meta["hash_parts_changed"])
