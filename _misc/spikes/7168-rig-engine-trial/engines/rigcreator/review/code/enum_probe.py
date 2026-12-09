# add-on registered: how do arm_followed_L (int) and arm_followed_enum_L (enum) keep each other in step?
import bpy
rig = bpy.data.objects["RC RIG BIPED Light"]; vl = bpy.context.view_layer
for o in vl.objects: o.select_set(False)
rig.select_set(True); vl.objects.active = rig
g = rig.RGC_Armature_GrupsProps[0]
for k in ("arm_followed_enum_L", "leg_followed_enum_L"):
    p = g.bl_rna.properties[k]; print(k, [(i.identifier, i.value) for i in p.enum_items], "now", getattr(g, k))
print("stored ints", g.arm_followed_L, g.leg_followed_L)
seq = []
for v in (4, 1, 0, 1):
    g.arm_followed_L = v; seq.append(("set arm_followed_L", v, "->", g.arm_followed_L, g.arm_followed_enum_L))
for v in (2, 0, 1, 0):
    g.leg_followed_L = v; seq.append(("set leg_followed_L", v, "->", g.leg_followed_L, g.leg_followed_enum_L))
for s in seq: print(*s)
ids = [i.identifier for i in g.bl_rna.properties["leg_followed_enum_L"].enum_items]
for e in ids:
    g.leg_followed_enum_L = e; print("set leg_followed_enum_L", e, "-> int", g.leg_followed_L)
