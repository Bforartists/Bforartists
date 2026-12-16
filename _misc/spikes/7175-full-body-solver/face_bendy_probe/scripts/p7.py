import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, json, numpy as np
rig = bpy.data.objects["CLOUD RIG BIPED Light"]; B = rig.data.bones
d = [b for b in B if b.use_deform]; bb = [b for b in d if b.bbone_segments > 1]
print("bones", len(B), "deform", len(d), "bbone deform", len(bb), "segments set", sorted(set(b.bbone_segments for b in bb)))
print("deform names", [b.name for b in d][:80])
print("face-like", [b.name for b in B if any(k in b.name.lower() for k in ("face", "jaw", "lip", "eye", "brow", "tongue", "teeth", "ear"))][:20])
print("bbone handle types", {b.name: (b.bbone_handle_type_start, b.bbone_handle_type_end, b.bbone_custom_handle_start.name if b.bbone_custom_handle_start else None) for b in bb[:12]})
pb = rig.pose.bones; print("deform with constraints", sum(1 for b in d if len(pb[b.name].constraints)), "drivers", len(rig.animation_data.drivers) if rig.animation_data else 0)
print("pose bbone nonzero", [(b.name, round(pb[b.name].bbone_curveoutz,3), pb[b.name].bbone_easein) for b in bb if abs(pb[b.name].bbone_curveoutz)>1e-6][:8])
print("scripts", [t.name for t in bpy.data.texts])
for o in bpy.data.objects: print("OBJ", o.name, o.type, [m.type for m in o.modifiers])
