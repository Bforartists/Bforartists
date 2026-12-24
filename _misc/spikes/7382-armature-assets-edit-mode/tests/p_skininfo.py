import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from bfa_rigging import attach
for name, blend, obj in (("light", "mesh__biped_light.blend", "BIPED Light"), ("heavy", "mesh__biped_heavy.blend", "BIPED Heavy"), ("female", "mesh__body_female_stylized.blend", "GEO-body_female_stylized"),
                         ("male", "mesh__body_male_stylized.blend", "GEO-body_male_stylized"), ("sculpt198k", "Arm-Sculpt-CC0.blend", "Mirrored skin modifier mesh.001__0.001"), ("sculpt3k", "Arm-Sculpt-CC0.blend", "Mirrored skin modifier mesh__0.001"), ("simple2k", "arms_test.blend", "Mirrored skin modifier mesh__0.008"), ("skeleton", "arms_test.blend", "Object_4"),
                         ("rigify", "rigify_biped_light.blend", "RGF BIPED Light")):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", blend))
    ob = bpy.data.objects[obj]
    info = attach.skin_info(ob, bpy.context.evaluated_depsgraph_get(), True)
    print("SKIN", name, info["default"], info["open_edges"], info["reasons"])
