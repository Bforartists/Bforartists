import json,sys
for f in sys.argv[1:]:
    d = json.load(open(f)); print(f.split("/")[-1], "errors:", d.get("errors"))
    for r in d.get("pinoff", []):
        print("  %-12s %-13s %-4s toggle frame %5.2f mm (%s) %4.1f deg | max after %5.2f | pend frames %2d | rj %.2f | after %s" % (r["where"], r["joint"], r["kind"], r["toggle_frame_jump_mm"], r["toggle_frame_joint"][-9:], r["toggle_frame_deg"], r["max_frame_after"], r["frames_to_rest"], r["release_jump_mm"], r["frames_after"][:8]))
