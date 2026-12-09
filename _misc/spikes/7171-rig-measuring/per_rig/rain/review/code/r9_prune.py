"""Claim 9 live test: dependency-pruned measuring run on Rain. Candidates restricted to the static dependency closure of the weighted deform bones
(pose parent, constraint targets incl. pole and Armature targets, drivers not writing bbone_* properties; bbone handles excluded), no sign retry,
state-1 pass restricted as in the investigator's --prune1. Uses an unchanged copy of the investigator's measure_v3.py. Writes only to review/out."""
import bpy, sys, os, json, time, re
sys.dont_write_bytecode = True
HERE = "D:/bfa_spikes_work/7171-measure/per_rig/rain/review/code"; sys.path.insert(0, HERE)
sys.path.insert(1, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload, numpy as np
import measure_v3_copy as M
M.OPT["retry"] = False; M.OPT["prune1"] = True
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/review/out/"
t0 = time.perf_counter(); info = rigload.open_rig("rain"); t_open = time.perf_counter() - t0
rig = rigload.find_armature(None); bpy.context.view_layer.objects.active = rig; pb = rig.pose.bones
# closure (same rule as p3 --nobb), computed from the live rig
t1 = time.perf_counter()
drv = {}
for fc in rig.animation_data.drivers:
    m = re.match(r'pose\.bones\["(.+?)"\]', fc.data_path)
    if not m or re.search(r'\.bbone_', fc.data_path): continue
    s = drv.setdefault(m.group(1), set())
    for v in fc.driver.variables:
        for t in v.targets:
            if t.id == rig or (t.id and t.id.name == rig.data.name):
                if t.bone_target: s.add(t.bone_target)
                for mm in re.finditer(r'bones\["(.+?)"\]', t.data_path or ""): s.add(mm.group(1))
deform = {g.name for o in bpy.data.objects if o.type == 'MESH' for g in o.vertex_groups} & set(pb.keys())
deform = {n for n in deform if pb[n].bone.use_deform}
closure = set(deform); stack = list(deform)
while stack:
    n = stack.pop(); p = pb.get(n)
    if p is None: continue
    up = set()
    if p.parent: up.add(p.parent.name)
    for c in p.constraints:
        for att in ("subtarget", "pole_subtarget"):
            v = getattr(c, att, "")
            if v: up.add(v)
        for t in getattr(c, "targets", []):
            if getattr(t, "subtarget", ""): up.add(t.subtarget)
    up |= drv.get(n, set())
    for u in up:
        if u in pb and u not in closure: closure.add(u); stack.append(u)
t_dep = time.perf_counter() - t1
print("closure", len(closure), "deform seeds", len(deform), "%.2fs" % t_dep)
meta, arrays = M.collect(rig, only_controls=closure)
meta["open_seconds"] = t_open; meta["closure_seconds"] = t_dep; meta["closure_size"] = len(closure); meta["key"] = "rain"
np.savez_compressed(OUT + "prune_rain_resp.npz", **arrays)
json.dump(dict(meta=meta, analysis=M.analyse(meta, arrays)), open(OUT + "prune_rain.json", "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
c = meta["cost"]; print("DONE evals", c["evaluations"], "sec %.1f" % c["total_seconds"], "unchanged", meta["unchanged"], meta["hash_parts_changed"])
