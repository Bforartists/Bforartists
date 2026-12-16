import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from bfa_rigging import limb
for key in ("light","heavy","female","male"):
    S=SUBJECTS[key]; bpy.ops.wm.open_mainfile(filepath=os.path.join(W,"blend",S["blend"])); o=bpy.data.objects[S["obj"]]
    c=limb.LimbCache(bpy.context.evaluated_depsgraph_get(),o); R=refs(key,o)
    lo=c.co[:,0].min(); hi=c.co[:,0].max()
    mid_ref=((R["L"]["hip"]+R["R"]["hip"])/2); print("XMID",key,"median %.3f bbox_mid %.3f ref hip mid(local) %.3f"%(c.xmid,(lo+hi)/2,(o.matrix_world.inverted()@mid_ref).x))
