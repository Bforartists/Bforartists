import bpy, sys, os, numpy as np
from mathutils import Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload
rigload.open_rig("cartoon"); rig = rigload.find_armature(None); pb=rig.pose.bones
deform=[p.name for p in pb if p.bone.use_deform]
def evalM():
    bpy.context.view_layer.update(); ev=rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); return {n:np.array(ev.pose.bones[n].matrix) for n in deform}
print("ikfk values", [pb[n]["ikfk_switch"] for n in ("hand_ik.L","hand_ik.R","foot_ik.L","foot_ik.R")])
for name in ("shoulder.L","shoulder.R","shoulder.R","shoulder.L"):
    M0=evalM(); p=pb[name]; e0=p.rotation_euler.copy(); R=e0.to_matrix()@Matrix.Rotation(0.3,3,'X'); p.rotation_euler=R.to_euler(e0.order,e0)
    M1=evalM(); p.rotation_euler=e0
    mv=[n for n in deform if np.abs(M1[n]-M0[n]).max()>1e-5]
    mv6=[n for n in deform if np.abs(M1[n]-M0[n]).max()>1e-3]
    print(name,"moved >1e-5:",len(mv),"moved >1e-3:",len(mv6),"(rot mode",p.rotation_mode,")",[n for n in mv6][:8])
