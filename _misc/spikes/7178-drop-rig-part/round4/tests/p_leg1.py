import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from bfa_rigging import limb, placement, drop
S=SUBJECTS["heavy"]; bpy.ops.wm.open_mainfile(filepath=os.path.join(W,"blend",S["blend"])); o=bpy.data.objects[S["obj"]]
dg=bpy.context.evaluated_depsgraph_get(); c=limb.LimbCache(dg,o); R=refs("heavy",o)
view=HV.MatView("front",o.matrix_world@Vector((0,0,0.9)),True)
J=R["L"]; pt=(J["knee"]+Vector((J["knee"].x,J["knee"].y,0.1)))/2
oo,dd=view.ray_at(view.project(pt)); h=[h for h in placement.all_hits(dg,oo,dd,1e3) if h["obj"]==o][0]
lp=c.M.inverted()@h["location"]
for xl in (None,(c.xmid,1.0)):
    c.reset(); r=limb.find_limb(c,h["face"],h["location"],part="leg",xlim=xl)
    print("LEG1",xl,r["ok"],r["reason"][:80],r.get("patch_verts"),round(r.get("length",0),2),r.get("extended"),[ (n,[round(v,2) for v in p]) for n,p,_s in r["joints"]][:2])
fs=limb.finder_spec("leg"); limit=2*fs["radius_max"]/c.scale
sv=c.face_verts(h["face"])
for xl in (None,(c.xmid,1.0)):
    c.reset(); g=limb.grow(c,sv,limit,jump=fs["jump"],step_limit=fs["step_limit"],xlim=xl)
    acc,ring=g["acc"],g["rej"]
    seeds=[v for v in ring if 0<c.T[v]<=limit]
    g2=limb.grow(c,seeds,limit,pre=acc,jump=fs["jump"],step_limit=fs["step_limit"],xlim=xl) if len(seeds)>=3 else None
    print("EXT",xl,"patch",g["n"],"ring",len(ring),"seeds",len(seeds),"ext n",None if g2 is None or g2["acc"] is None else g2["n"], None if g2 is None else g2.get("reason"), None if g2 is None else g2.get("capped"))
for xl in (None,(c.xmid,1.0)):
    c.reset(); g=limb.grow(c,sv,limit,jump=fs["jump"],step_limit=fs["step_limit"],xlim=xl)
    a2,r2,ext=limb.extend_patch(c,g["acc"],g["rej"],limit,jump=fs["jump"],step_limit=fs["step_limit"],low=0.0,jump_down=0.0,zmax=None,xlim=xl)
    cl=limb.centre_line(c,g["acc"],g["rej"]); cl2=limb.centre_line(c,a2,r2) if ext else None
    print("EXT2",xl,ext,None if cl is None else round(cl["length"],2),None if cl2 is None else round(cl2["length"],2), int(a2.sum()))
