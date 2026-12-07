"""Live probe 2 (read only): rigify_layers UI names (what the CloudRig Layers panel shows) and the bones on Layer 1, 2, 17, 18."""
import bpy, sys, json
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/rain/code")
import rigload
rigload.open_rig("rain"); rig = rigload.find_armature(None)
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/review/out/"
rl = rig.data["rigify_layers"]; L = []
for i in range(len(rl)):
    e = rl[i]; L.append(dict(i_=i, layer="Layer %d" % (i + 1), **{k: (e[k] if isinstance(e[k], (int, float, str)) else str(e[k])) for k in e.keys()}))
cs = {c.name: c for c in rig.data.collections_all}
members = {n: sorted(b.name for b in cs[n].bones) for n in ("Layer 1", "Layer 2", "Layer 17", "Layer 18", "Layer 3") if n in cs}
json.dump(dict(rigify_layers=L, members=members), open(OUT + "p2_layers.json", "w"), indent=1)
print("done")
