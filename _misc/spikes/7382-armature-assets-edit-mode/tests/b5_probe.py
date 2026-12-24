import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
from bfa_rigging import placement
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "mesh__biped_light.blend"))
dg = bpy.context.evaluated_depsgraph_get()
obj = bpy.data.objects["BIPED Light"]
R = refs("light", obj)
for z in (1.0, 1.2, 1.3):
    p = Vector((0.031, R["L"]["hip"].y, z))
    v = HV.MatView("front", p, True, dist=5.0)
    o, d = v.ray_at(v.project(p))
    print("P", z, o, d, [(h["obj"].name, round(h["location"].y,3)) for h in placement.all_hits(dg, o, d, 1e4)][:4], drop.pick_target(dg, o, d, None)[2])
ev = obj.evaluated_get(dg)
import numpy as np
P = np.array([obj.matrix_world @ v.co for v in ev.data.vertices])
print("P box", P.min(0), P.max(0), list(obj.matrix_world.translation))
for z in (1.0,1.2,1.3):
    s = P[(np.abs(P[:,2]-z)<0.04)&(np.abs(P[:,0])<0.15)]
    print("P slice", z, len(s), s.min(0) if len(s) else None, s.max(0) if len(s) else None)
