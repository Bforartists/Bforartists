import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from bfa_rigging import limb, placement, drop
S=SUBJECTS["female"]; bpy.ops.wm.open_mainfile(filepath=os.path.join(W,"blend",S["blend"])); o=bpy.data.objects[S["obj"]]
RR=json.load(open(os.path.join(W,"results","ref_rigify_body_female_stylized.json"))); OFF=Vector(RR["DEF-upper_arm.L"]["head"])-refs("female",o)["L"]["shoulder"]
g=lambda n,k="head": Vector(RR[n+".L"][k])-OFF
dg=bpy.context.evaluated_depsgraph_get(); c=limb.LimbCache(dg,o)
view=HV.MatView("front",o.matrix_world@Vector((0,0,0.9)),True)
pt=(g("DEF-shin")+g("DEF-foot"))/2; oo,dd=view.ray_at(view.project(pt)); h=[h for h in placement.all_hits(dg,oo,dd,1e3) if h["obj"]==o][0]
xl=drop.leg_side_limit(c,None,c.M.inverted()@h["location"]); r=limb.find_limb(c,h["face"],h["location"],part="leg",xlim=xl)
print("LEG2",r["ok"],r["reason"],round(r["length"],2),r.get("extended"),[(n,[round(v,2) for v in p]) for n,p,_s in r["joints"]], "ref hip",[round(v,2) for v in g("DEF-thigh")],"knee",[round(v,2) for v in g("DEF-shin")])
