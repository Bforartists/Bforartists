import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bfa_rigging import contract as C
bpy.ops.wm.open_mainfile(filepath="" + os.environ.get("RIG_WORK", ".") + "/7382_asset_entry/blend/test_part_leg_rigify.blend")
for o in bpy.data.objects: print("OBJ", o.name, o.type, C.has(o))
o=bpy.data.objects["Leg Rigify L"]
c=C.read(o); print([ (j['id'],j['bone'],j['end']) for j in c['variants'][0]['joints']], c['kind'])
