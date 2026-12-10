import json,sys
o=json.load(open(sys.argv[1])); T=o.get("scenarios",{}); print({k:o[k] for k in o if k in("error","watchdog","timeouts")}, "step_ms",o.get("step_ms"),"settle",o.get("settle_ms"))
def r(x): return round(x,2) if isinstance(x,float) else x
for k,v in T.items():
    if k=="s1": print("s1 toggle_moved",v["toggle_moved"]["joint_mm"],"drift",r(v["hips_pin_drift_mm"]),"miss",r(v["drag"]["miss_mm"]))
    if k=="s2": print("s2 drifts",r(v["hips_drift_mm"]),r(v["head_drift_mm"]))
    if k=="s3": print("s3",{a:r(b) for a,b in v["drift_mm"].items()})
    if k=="s4": print("s4 toe",r(v["toe_drift_mm"]),"ankle",r(v["ankle_moved_mm"]))
    if k=="s5": print("s5",{a:(r(b["head_turn_in_room_deg"]),r(b["neck_vs_chest_turn_deg"])) for a,b in v.items()})
    if k=="s6": print("s6",[r(x) for x in v["shoulder_drift_mm_after_sweeps"]],r(v["elbow_drift_mm"]))
    if k=="s7": print("s7",{a:[(m["key"],m["joint"],r(m["toggled_joint_jump_mm"]),r(m["all_joints_jump_mm"]),r(m["toggled_joint_turn_deg"]),r(m["slip_after_release_mm"])) for m in b] for a,b in v.items()})
    if k=="s8": print("s8",{a:(r(b["out_and_back_error_mm"]),r(b["far_point_moved_mm"])) for a,b in v.items()})
    if k=="s9": print("s9",{a:(r(b["joint_mm"]),r(b["channel_abs"])) for a,b in v.items() if isinstance(b,dict)},"pins",v["pins_after_undo"],r(v["hips_pin_drift_after_undo_and_drag_mm"]))
    if k=="burst": print("burst",v)
    if k=="s11": print("s11",{a:(r(b) if not isinstance(b,dict) else b) for a,b in v.items()})
    if k=="s12": print("s12",{a:(b if not isinstance(b,dict) else {x:r(y) for x,y in b.items()}) for a,b in v.items() if a!="drag"})
    if k=="s14":
        for a,b in v.items(): print("s14",a,"ticks",b["n_ticks"],"polish",b["polish_calls"],"pending_false_ms",b["pending_false_ms"],"arrived_ms",b["arrived_ms"],"final miss",r(b["final_miss_mm"]),"worst jump",r(b["worst_jump_any_sample_mm"]),"worst dist incr",r(b["worst_distance_increase_mm"]),"call",r(b["step_worst_ms"]),"release",b["release_info"])
    if k=="s15":
        for a,b in v.items(): print("s15",a,"step",r(b["step_median_ms"]),r(b["step_p95_ms"]),r(b["step_worst_ms"]),"settle n",b["settle_calls"],"polish",b.get("polish_calls"),"pops",b["pops"],"worst jump",r(b["worst_jump_mm"]))
    if k=="s16":
        for a,b in v.items(): print("s16",a,"pending at esc",b["pending_when_esc_or_release"],"restores",b["esc_restores"])
    if k=="s17": print("s17 pending",v["flick"]["pending_when_esc_or_release"],"ctrlz",v["ctrl_z_returns_to_start"],"release",v["flick"]["release_info"],"wall",r(v["flick"]["release_wall_ms"]))
    if k=="s18": print("s18",{a:{x:r(y) for x,y in b.items()} for a,b in v.items()})
    if k=="s19": print("s19",v)
