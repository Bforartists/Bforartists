# What it is: generated rigs as their builders leave them: how many rings are read as set by hand, and what that does
#   to the weights (#7356 review). Must never: save anything or run scripts stored in the files.
# usage: genrigs.py <final|patched> <radii values,comma> <engine__subject,comma>
import os, sys, re, json
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV)
impl, modes, rigs = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, os.path.join(FINAL, "methods") if impl == "final" else os.path.join(FINAL, "methods"))
import bpy, numpy as np
import controls, volume_weights
for name in rigs.split(","):
    for mode in modes.split(","):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(os.environ.get("SKIN_RIGS", "testdata/rigs"), "%s.blend") % name, load_ui=False, use_scripts=False)
        rig = next(o for o in bpy.data.objects if o.type == "ARMATURE" and re.match(r"(RIG|ARP RIG|CLOUD RIG|RC RIG|MX RIG) ", o.name))
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
        names = [b.name for b in rig.data.bones if b.use_deform]
        for ob in meshes:
            for g in [g for g in ob.vertex_groups if g.name in names]: ob.vertex_groups.remove(g)
        before = [b.head_radius for b in rig.data.bones]
        R = controls.Rings(meshes, rig, dict(volume_weights.DEFAULTS, **({} if mode == "default" else {"radii": mode})))
        f = [x for x, j in zip(R.factors, R.joints) if j["name"] in set(R.kept)]
        r = volume_weights.compute_weights(meshes, rig, {} if mode == "default" else {"radii": mode})
        w = controls.read_groups(meshes, names); w /= np.maximum(w.sum(1, keepdims=True), 1e-20)
        jump, base = [], 0
        for ob in meshes:
            e = np.array([x.vertices[:] for x in ob.data.edges]) + base; base += len(ob.data.vertices)
            jump.append(0.5 * np.abs(w[e[:, 0]] - w[e[:, 1]]).sum(1))
        jump = np.concatenate(jump)
        np.savez_compressed(os.path.join(REV, "tmp", "gen_%s_%s_%s.npz" % (impl, mode, name)), w=w)
        print("R", json.dumps(dict(impl=impl, radii=mode, rig=name, joints=len(R.joints), kept=len(R.kept), factor=[round(float(q), 3) for q in (min(f), np.median(f), max(f))] if f else None,
              path=r["path"], no_weight=int((w.sum(1) < .5).sum()), edges=len(jump), over_half=int((jump > .5).sum()), over_0p9=int((jump > .9).sum()), mean_jump=round(float(jump.mean()), 4),
              radii_overwritten=sum(abs(a - b.head_radius) > 1e-6 for a, b in zip(before, rig.data.bones)), seconds=round(r["seconds"], 1))), flush=True)
