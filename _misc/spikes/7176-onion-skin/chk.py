import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
rig,ch=load_size("S")
sc=bpy.context.scene
res={}
for f in (1,6,11,16,21,31):
    sc.frame_set(f)
    co,_=read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    res[f]=co.copy()
for f in res: print(f, float(np.abs(res[f]-res[1]).max()), float(np.linalg.norm(res[f]-res[1],axis=1).mean()), res[f].min(0), res[f].max(0))
print("action",rig.animation_data.action.name, len(rig.animation_data.action.fcurves) if hasattr(rig.animation_data.action,'fcurves') else '')
