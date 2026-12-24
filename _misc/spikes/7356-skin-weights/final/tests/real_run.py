# What it is: does the method run at all on generated rigs from real rig builders (issue #7356)? No quality judgement.
# Must never: save anything or run scripts stored in the files.
import os, sys, re, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "methods"))
import bpy
import numpy as np
import controls, volume_weights

for engine in ("rigify", "arp", "cloudrig", "rigcreator", "mixamo"):
    for radii in ("auto", "measure"):
        if radii == "auto" and engine != "cloudrig":
            continue
        path = os.path.join(os.environ.get("SKIN_RIGS", "testdata/rigs"), "%s__biped_light.blend") % engine
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
        rig = next(o for o in bpy.data.objects if o.type == "ARMATURE" and re.match(r"(RIG|ARP RIG|CLOUD RIG|RC RIG|MX RIG) ", o.name))
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
        names = [b.name for b in rig.data.bones if b.use_deform]
        for ob in meshes:
            for g in [g for g in ob.vertex_groups if g.name in names]:
                ob.vertex_groups.remove(g)
        r = volume_weights.compute_weights(meshes, rig, dict(radii=radii))
        w = controls.read_groups(meshes, names)
        edges = np.concatenate([np.array([e.vertices[:] for e in ob.data.edges]) for ob in meshes[:1]])
        n = w[:len(meshes[0].data.vertices)]
        jump = 0.5 * np.abs(n[edges[:, 0]] - n[edges[:, 1]]).sum(1)
        print("R", json.dumps(dict(engine=engine, radii=radii, ok=r["ok"], seconds=round(r["seconds"], 1), bones=len(names),
                                   points=len(w), no_weight=int((w.sum(1) < 1e-4).sum()), rings_kept=r["rings_kept"],
                                   edges_over_half=int((jump > 0.5).sum()), edges=len(edges), path=r["path"],
                                   crossing=(r["crossing"] or {}).get("places"), bones_outside=len(r.get("bones_clamped", [])),
                                   warnings=[x[:90] for x in r["warnings"]])), flush=True)
