import json, sys
for f in sys.argv[1:]:
    d = json.load(open(f)); print("=====", f.split("/")[-1], "locpatch", d.get("locpatch"))
    for k, v in d.items():
        if not isinstance(v, dict) or "@" not in k: continue
        if "error" in v: print("%-34s ERROR %s" % (k, v["error"])); continue
        if "skipped" in v: continue
        print("%-34s miss %6.2f scr %6.2f solv %6.2f moved %6.2f/%5.1f relhead %6.2f headEnd %6.2f pins %s ms %s" % (k, v["miss_mm"], v.get("screen_miss_mm", -1), v["solver_miss_mm"], v["joint_moved_mm"], v["asked_mm"], v["rel_to_head_mm"], v["head_end_moved_mm"], v["pins"], v["step_ms_med"]))
