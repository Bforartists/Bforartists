import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from bfa_rigging import limb, placement, drop
for key in ("male","female","light","heavy"):
    S=SUBJECTS[key]; bpy.ops.wm.open_mainfile(filepath=os.path.join(W,"blend",S["blend"])); o=bpy.data.objects[S["obj"]]
    RF={"light":"biped_light","heavy":"biped_heavy","female":"body_female_stylized","male":"body_male_stylized"}[key]
    RR=json.load(open(os.path.join(W,"results","ref_rigify_%s.json"%RF))); OFF=Vector(RR["DEF-upper_arm.L"]["head"])-refs(key,o)["L"]["shoulder"]
    g=lambda n,k="head": Vector(RR[n+".L"][k])-OFF
    hip,knee,ank,toe=g("DEF-thigh"),g("DEF-shin"),g("DEF-foot"),g("DEF-toe","tail")
    dg=bpy.context.evaluated_depsgraph_get(); c=limb.LimbCache(dg,o)
    view=HV.MatView("front",o.matrix_world@Vector((0,0,0.9)),True)
    pt=(hip+knee)/2; oo,dd=view.ray_at(view.project(pt)); h=[h for h in placement.all_hits(dg,oo,dd,1e3) if h["obj"]==o][0]
    cc=(g("DEF-thigh")+Vector((0,0,0.35))); o2=Vector((cc.x,cc.y-3,cc.z)); h2=[q for q in placement.all_hits(dg,o2,Vector((0,1,0)),10.0) if q["obj"]==o][0]
    tr=limb.find_trunk(c,h2["face"],h2["location"]); c.reset()
    xl=drop.leg_side_limit(c,None,c.M.inverted()@h["location"]); xl=(tr["xc"],xl[1]); zm=tr["zc"]+0.03
    r=limb.find_limb(c,h["face"],h["location"],part="leg",xlim=xl,zmax=zm)
    if not r["ok"]: print("KNEE",key,r["reason"]); continue
    J={n:p for n,p,_s in r["joints"]}
    print("KNEE",key,"ref knee z %.3f ours %.3f | ref ankle z %.3f ours %.3f | ref hip z %.3f ours %.3f | thickness-knee %s bends %s"%(knee.z,J["knee"].z,ank.z,J["ankle"].z,hip.z,J["hip"].z,r.get("knee_from_thickness"),len(r["bends"])))
    rad=r["radii"]; arc=r["arc"]; L=arc[-1]
    for i in range(0,len(rad),max(1,len(rad)//30)):
        left=[rad[j] for j in range(len(rad)) if arc[i]-0.08*L<=arc[j]<=arc[i]]; right=[rad[j] for j in range(len(rad)) if arc[i]<=arc[j]<=arc[i]+0.08*L]
        if len(left)>1 and len(right)>1: print("   RATIO s=%.2f (%.2f L) z=%.3f ratio %.2f"%(arc[i],arc[i]/L,r["points"][i].z,rad[i]/min(max(left),max(right))))
    print("   radii by 10 pts", [ (round(arc[i],2),round(rad[i],3)) for i in range(0,len(rad),max(1,len(rad)//14))])
