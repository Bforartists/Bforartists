"""Does the generated rig leave the skeleton at its rest pose (IK and FK mode), and what do the bound meshes carry?
usage: restcheck.py <out.json>"""
import bpy, json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *

out = args()[0]
rig = rig_obj(); pb = rig.pose.bones; DEF = deform(rig); R = {}
for v, name in ((0.0, "IK"), (1.0, "FK")):
    zero(rig)
    for n in SW:
        if n in pb:
            pb[n]["ik_fk_switch"] = v
    rig.update_tag(); upd()
    rest = {n: (rig.matrix_world @ rig.data.bones[n].matrix_local) for n in DEF}
    R["rest_vs_zero_pose_" + name] = mdiff(rest, snap(rig, DEF))
R["rotation_modes"] = {}
for p in pb:
    k = ("DEF" if p.bone.use_deform else "other") + ":" + p.rotation_mode
    R["rotation_modes"][k] = R["rotation_modes"].get(k, 0) + 1
R["meshes"] = []
for m in [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig]:
    R["meshes"].append({"name": m.name, "verts": len(m.data.vertices), "parent_type": m.parent_type,
                        "mods": [(md.type, md.show_viewport, getattr(md, "use_deform_preserve_volume", None)) for md in m.modifiers]})
R["text_blocks"] = [t.name for t in bpy.data.texts]
R["custom_props_on_armature_data"] = list(rig.data.keys())
dump(R, out); print("REST", json.dumps(R))
