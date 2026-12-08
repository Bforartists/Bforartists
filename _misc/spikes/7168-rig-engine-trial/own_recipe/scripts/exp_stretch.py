import bpy, sys, json
from mathutils import Vector
OUT=sys.argv[sys.argv.index("--")+1]
rig=bpy.data.objects["own2 leg"]; pb=rig.pose.bones; vl=bpy.context.view_layer
def upd(): rig.update_tag(); vl.update()
res={}
for ps in pb:
    if "ik" in ps.keys(): ps["ik"]=1.0
pb["ik_shin"].constraints["IK"].use_stretch=True
rest=(rig.matrix_world@rig.data.bones["DEF-foot"].head_local)
for val in (0.1,0.03,0.01,0.003,0.001,0.0):
    for n in ("ik_thigh","ik_shin"): pb[n].ik_stretch=val
    rows={}
    for nm,loc in (("up_0.15",(0,0,-0.15)),("fwd_0.15",(0,0.15,-0.10)),("down_0.10_beyond",(0,0,0.10)),("down_0.30_beyond",(0,0,0.30))):
        pb["ik_foot"].location=loc; upd()
        ank=rig.matrix_world@pb["DEF-foot"].head
        rows[nm]={"scale_y_upper":round(pb["DEF-thigh"].matrix.to_scale().y,4),"scale_y_lower":round(pb["DEF-shin"].matrix.to_scale().y,4),
          "short_of_target_mm":round((ank-(rest+Vector((loc[0],-loc[1],-loc[2])))).length*1000,2)}
    res["ik_stretch_%g"%val]=rows
json.dump(res,open(OUT,"w"),indent=1)
