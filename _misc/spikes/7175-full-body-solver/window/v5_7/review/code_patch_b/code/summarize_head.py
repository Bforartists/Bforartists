import json,sys
def g(d,*k):
    for x in k: d=d[x]
    return d
for kind in ("plain","rigify"):
    n=json.load(open("results/headless_%s.json"%kind)); o=json.load(open("../v5_2_window/results/headless_%s.json"%kind))
    print("==",kind)
    print("13",{k:v for k,v in n["13_old_solver_step"].items() if k!="release"})
    c=n["15_carry_modes"]; print("15 rise",c["rise_mm"],"differs",c["differs_mm"],"hips moved",{m:round(v["hips_moved_mm"]) for m,v in c["modes"].items()},"pinL drift",{m:round(v["pinned_hand_L_drift_mm"],2) for m,v in c["modes"].items()})
    r=n["16_release_stopped_early"]; print("16 forced",r["forced_flag_true"],r["forced_all_improved"],"default",r["default_flags"],r["default_solve_ms"])
    for k,v in r["cases"].items(): print("   ",k,v["release"],"miss",round(v["miss_before_mm"],1),"->",round(v["miss_after_mm"],1),"jump",round(v["largest_joint_move_at_release_mm"],1),"pend",v["pending_before_release"])
    f=n["17_pin_off_mid_drag_fades"]; print("17 next-frame toggled/any",round(f["worst_next_frame_toggled_joint_jump_mm"],2),round(f["worst_next_frame_any_joint_jump_mm"],2),"pending ok",f["all_pending_until_faded"],"shown vs rel",round(f["worst_shown_vs_released_mm"],3),f["calls_until_faded"])
    for k,v in f["cases"].items(): print("   ",k,{a:(round(b,2) if isinstance(b,float) else b) for a,b in v.items() if a!="release"})
    q=n["18_rotation_pin_mid_drag"]; print("18",round(q["worst_toggled_joint_jump_mm"],3),{k:(round(v["toggled_joint_jump_mm"],3),round(v["toggled_joint_turn_deg"],2),round(v["rig_moved_by_the_switch_itself_mm"],3)) for k,v in q["cases"].items()})
    t=n["19_rest_equals_release"]; print("19",round(t["worst_polished_vs_released_mm"],3),round(t["worst_loose_vs_released_mm"],3),t["all_tight"],{k:(v["settle_calls"],v["polish_calls"],round(v["polished_vs_released_mm"],3),round(v["loose_vs_released_mm"],2)) for k,v in t["cases"].items()})
