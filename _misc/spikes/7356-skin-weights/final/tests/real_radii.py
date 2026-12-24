# What it is: on generated rigs as they come from their builders, how many joint rings does radii="auto" take as
#   set by hand, although nobody touched them (issue #7356)? Loads without scripts. Must never: save anything.
import os, sys, re, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "methods"))
import bpy
import numpy as np
import controls, volume_weights

for engine in ("rigify", "arp", "cloudrig", "rigcreator", "mixamo"):
    for subject in ("biped_light", "body_male_realistic"):
        path = os.path.join(os.environ.get("SKIN_RIGS", "testdata/rigs"), "%s__%s.blend") % (engine, subject)
        if not os.path.exists(path):
            continue
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
        rig = next(o for o in bpy.data.objects if o.type == "ARMATURE" and re.match(r"(RIG|ARP RIG|CLOUD RIG|RC RIG|MX RIG) ", o.name))
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
        if not meshes:
            print("R", engine, subject, "no skinned mesh")
            continue
        r = controls.Rings(meshes, rig, volume_weights.DEFAULTS)
        f = [x for x, j in zip(r.factors, r.joints) if j["name"] in set(r.kept)]
        print("R", json.dumps(dict(engine=engine, subject=subject, joints=len(r.joints), taken_as_set=len(r.kept),
                                   factor_min=round(min(f), 2) if f else None, factor_median=round(float(np.median(f)), 2) if f else None,
                                   factor_max=round(max(f), 2) if f else None)), flush=True)
