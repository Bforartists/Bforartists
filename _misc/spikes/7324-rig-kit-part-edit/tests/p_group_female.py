import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from bfa_rigging import guess as G
for blend, name in (("mesh__body_female_stylized.blend", "GEO-body_female_stylized"), ("mesh__body_male_stylized.blend", "GEO-body_male_stylized"), ("mesh__biped_light.blend", "BIPED Light"), ("mesh__biped_heavy.blend", "BIPED Heavy"), ("two_meshes.blend", "BIPED Light")):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", blend))
    ob = bpy.data.objects[name]
    grp = G.group_of(ob)
    print("GROUP", blend, [(o.name, len(o.data.vertices), o.parent.name if o.parent else None, [c.name for c in o.users_collection]) for o in grp], "all meshes", [(o.name, len(o.data.vertices)) for o in bpy.data.objects if o.type == 'MESH'])
