import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
for case, limb, a, b in (("lanky","leg.L","Shin_L","Foot_L"),("tiny_far","leg.L","Shin_L","Foot_L"),("stick","arm.L","LoArm_L","Hand_L"),("gown","arm.L","UpArm_L","Lock_L"),("run_left","arm.R","UpArm_R","Scarf"),("fingers","arm.L","Hand_L","Finger1_L"),("ape","leg.L","Thigh_L","Shin_L")):
    T=open_case(case); j=list(T["joints"][limb].values())
    st=state(limb[:3], *ray(Vector(j[1]).lerp(Vector(j[2]),.5),T)); F=st["flat"]["F"]
    p,q=F.by_id[T["names"][a]],F.by_id[T["names"][b]]
    n,pts=F.overlap(p,q)
    for x in (p,q):
        S=F.shape(x); t=(pts-S["centre"])@S["axis"]-S["t0"] if n else None
        say(case,x.id,"L %.3f half %.3f r %.3f %.3f"%(S["length"],S["half"],S["ends"][0]["r"],S["ends"][1]["r"]),"body",FC.is_body(F,x),"n",n, None if t is None else ("tmin %.3f tmax %.3f mean %.3f"%(t.min(),t.max(),t.mean()),"at",[FC._at_end(F,S,pts,e) for e in (0,1)]))
