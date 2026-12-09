import json
R="results/behaviour/"
L=lambda n:json.load(open(R+n+".json"))
def row(d):
    t1=d["T1_knee_off_pole_plane"]; k=[v["knee_off_pole_plane_mm"] for v in t1.values()]
    o={}
    o["knee_off_max"]=max(k); o["knee_off_each"]={n:v["knee_off_pole_plane_mm"] for n,v in t1.items()}
    o["end_orient_err_max"]=max([v.get("end_bone_orientation_error_deg",0) for v in t1.values()])
    o["leak"]=d["T3_max_mm_deg"]
    t4=d["T4_switch_pop"]
    o["ik2fk_no"]=t4["IK_to_FK_pop_without_copy_mm_deg"]; o["ik2fk_cp"]=t4["IK_to_FK_pop_with_copy_mm_deg"]
    o["fk2ik_no"]=t4["FK_to_IK_pop_without_copy_mm_deg"]; o["fk2ik_cp"]=t4["FK_to_IK_pop_with_copy_mm_deg"]; o["fk2ik_tw_cp"]=t4["FK_to_IK_twisted_pop_with_copy_mm_deg"]
    t5=d["T5_stretch"]
    o["stretch_off"]={n:(v["upper_scale_y"],v["ankle_short_of_control_position_mm"]) for n,v in t5["stretch_off"].items()}
    o["stretch_on"]={n:(v["upper_scale_y"],v["ankle_short_of_control_position_mm"]) for n,v in t5["stretch_on"].items()}
    o["flip"]={n:(v["max_knee_direction_jump_deg_per_5cm"],v["max_knee_off_pole_plane_mm"]) for n,v in d["T6_pole_flip_sweeps"].items()}
    if "T2_foot_roll_signed_heel_up_positive" in d:
        o["roll"]={a:(b["ankle_z"],b["ball_z"],b["toe_tip_z"]) for a,b in d["T2_foot_roll_signed_heel_up_positive"].items() if a!="rest_mm"}
    return o
for n in ("rigify_leg","own2_leg_drv","own2_leg_zero","own_v1_leg_negative_control","rigify_arm","own2_arm_drv","own2_arm_zero"):
    print("=====",n)
    for k,v in row(L(n)).items(): print(" ",k,v)
