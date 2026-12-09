import bpy, sys, os, numpy as np, json
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload
rigload.open_rig("cartoon"); rig = rigload.find_armature(None); pb=rig.pose.bones
deform=[p.name for p in pb if p.bone.use_deform]
def evalM():
    bpy.context.view_layer.update(); ev=rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); return {n:np.array(ev.pose.bones[n].matrix) for n in deform}
def setsw(name,v): pb[name]["ikfk_switch"]=v; rig.update_tag()
out=[]
for ik,hand in (("hand_ik.L","DEF-hand.L"),("hand_ik.R","DEF-hand.R"),("foot_ik.L","DEF-foot.L"),("foot_ik.R","DEF-foot.R")):
    for v in (1.0,0.0):
        setsw(ik,v); M0=evalM(); p=pb[ik]; l0=Vector(p.location); p.location=l0+Vector((0.0,0.0,0.05)); M1=evalM(); p.location=l0
        mv=[n for n in deform if np.abs(M1[n]-M0[n]).max()>1e-5]
        out.append(dict(ctrl=ik,switch=v,moved=len(mv),end_shift=float(np.linalg.norm(M1[hand][:3,3]-M0[hand][:3,3]))))
        print(ik,"ikfk_switch=",v,"translate Z 0.05 -> deform bones moved",len(mv),"end bone shift %.3f"%out[-1]["end_shift"])
    setsw(ik,1.0)
json.dump(out,open("D:/bfa_spikes_work/7171-measure/per_rig/cartoon/results/audit_ik_live.json","w"),indent=1)
