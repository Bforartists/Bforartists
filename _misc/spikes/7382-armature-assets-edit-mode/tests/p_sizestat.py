import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from bfa_rigging import limb
for key, blend, name in (("light","mesh__biped_light.blend","BIPED Light"),("heavy","mesh__biped_heavy.blend","BIPED Heavy"),("female","mesh__body_female_stylized.blend","GEO-body_female_stylized"),("male","mesh__body_male_stylized.blend","GEO-body_male_stylized"),("sculpt3k","Arm-Sculpt-CC0.blend","Mirrored skin modifier mesh__0.001"),("sculpt198k","Arm-Sculpt-CC0.blend","Mirrored skin modifier mesh.001__0.001")):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W,"blend",blend)); o=bpy.data.objects[name]
    for sc in ((1.0,1.3,0.5) if key=="light" else (1.0,)):
        if sc!=1.0: o.scale=(o.scale[0]*sc,o.scale[1]*sc,o.scale[2]*sc); bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get(); c=limb.LimbCache(dg,o)
        idx=np.arange(0,c.nv,max(1,c.nv//1500)); T=np.array([c.thickness(int(i)) for i in idx]); T=T[T>0]*c.scale
        bb=[o.matrix_world@Vector(v) for v in o.bound_box]; H=max(p.z for p in bb)-min(p.z for p in bb)
        print("STAT",key,sc,"median T %.3f p75 %.3f height %.2f scale %.2f"%(np.median(T),np.percentile(T,75),H,c.scale))
