import json,glob
for t in sorted(glob.glob("tc_*/tc_*.json")):
    d=json.load(open(t)); m=d["metrics"]; b=d["before"]
    print("==",d["tag"],[x[1] for x in d["methods_now"]] if isinstance(d["methods_now"][0],list) else d["methods_now"])
    for k,v in m.items():
        if isinstance(v,dict) and "hold_max_mm" in v: print("  ",k,"hold",v["hold_max_mm"],"sub max/mean",v["subframe_max_mm"],v["subframe_mean_mm"],"end steps",v["step_around_end"][:6])
    print("   jitter max/mean",m["jitter_max_second_diff_deg"],m["jitter_mean_second_diff_deg"],"counts",m["counts"],"jump",m["largest_jump_all_joints_mm"], "| before jitter",b["jitter_max_second_diff_deg"],"jump",b["largest_jump_all_joints_mm"])
    print("   rebuild_ms",d["rebuild_ms"],"frames",d["rebuild_frames"],"solve_ms/frame",d["solve_ms_per_frame"],"dirA",d["dirA"]["hold_max_mm"],d["dirA"]["refresh_ms"],d["dirA"]["max_slice_ms"],"dirB",d["dirB"]["hold_max_mm"],"play",d["playback_identical_mm"],d["dirA"]["playback_identical_mm"],d["dirB"]["playback_identical_mm"],"scan_ms",d.get("scan_ms"),d.get("n_fcurves"))
