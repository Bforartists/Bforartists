"""Thin wrapper: run the FROZEN measurer (code/frozen/measure_frozen.py, unchanged) on one master split file.

Run (the file is opened by the command line, this script does NOT reopen it):
  bforartists.exe -b --factory-startup <split file> --python code/run_master.py --python-exit-code 1 -- <id> <tag> [--rot=0.05 --loc=0.01 --no-switch ...]
<id> is the split file name without .blend, e.g. rigify__biped_light.

What it does differently from frozen/run_measure.py (only these things):
 1. It does not call rigload.open_rig (that one has the old rig paths and reopens a file). The split file is already loaded.
 2. It picks the armature that the bound mesh points to (armature modifier or armature parent), i.e. the generated RIG, not the
    METARIG that sits in the same file. Fallback: rigload.find_armature (most deform bones). Reason: frozen find_armature picks by
    deform-bone count only, a metarig could win on other files.
 3. Results go to ../results/ of this folder (frozen run_measure.py has a fixed output path of the first test).
 4. It records file name, build hash and wall time in the JSON.
No extra tracked bones (the earlier Rigify run passed an 'extras' file with the ORG bones; here the truth names deform (DEF-) bones, so none is needed).
Options are the same as frozen run_measure.py (--rot --loc --two-sided --no-hide --no-switch --only).
"""
import bpy, sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "frozen"))
import numpy as np
import measure_frozen as M
a = sys.argv[sys.argv.index("--") + 1:]
key, tag = a[0], a[1]
opts = {k.split("=")[0]: (k.split("=")[1] if "=" in k else True) for k in a[2:] if k.startswith("--")}
RES = os.path.join(os.path.dirname(HERE), "results")
t0 = time.perf_counter()
bpy.context.view_layer.update()
rig = None
for ob in bpy.data.objects:
    if ob.type != 'MESH': continue
    for m in ob.modifiers:
        if m.type == 'ARMATURE' and m.object is not None: rig = m.object; break
    if rig is None and ob.parent is not None and ob.parent.type == 'ARMATURE': rig = ob.parent
    if rig is not None: break
how = "armature of the bound mesh"
if rig is None:
    sys.path.insert(0, os.path.join(HERE, "frozen")); import rigload
    rig = rigload.find_armature(None); how = "fallback: most deform bones"
t_open = time.perf_counter() - t0
bpy.context.view_layer.objects.active = rig
print("rig", rig.name, len(rig.pose.bones), how)
meta, arrays = M.collect(rig, rot_step=float(opts.get("--rot", 0.05)), loc_frac=float(opts.get("--loc", 0.01)), hide_meshes="--no-hide" not in opts,
                         two_sided="--two-sided" in opts, extra_bones=None, do_switch_states="--no-switch" not in opts,
                         only_controls=set(opts["--only"].split(",")) if "--only" in opts else None)
meta["open_info"] = dict(file=os.path.basename(bpy.data.filepath), armature_chosen_by=how, build=bpy.app.version_string + " " + bpy.app.build_hash.decode())
meta["open_seconds"] = t_open; meta["key"] = key; meta["module"] = "measure_frozen"
ana = M.analyse(meta, arrays)
os.makedirs(RES, exist_ok=True)
np.savez_compressed(os.path.join(RES, "%s_%s_resp.npz" % (tag, key)), **arrays)
json.dump(dict(meta=meta, analysis=ana), open(os.path.join(RES, "%s_%s.json" % (tag, key)), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
c = meta["cost"]
print("DONE", key, "deform", meta["n_deform_weighted"], "cands", meta["candidate_stats"].get("candidates"), "evals", c["evaluations"], "sec %.1f" % c["total_seconds"], "unchanged", meta["unchanged"], meta["hash_parts_changed"])
