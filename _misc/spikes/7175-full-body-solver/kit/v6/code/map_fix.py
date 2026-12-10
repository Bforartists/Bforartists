"""Apply the corrections that check_map.json asks for to a rig map and log every one (plain Python, no Bforartists needed).
python map_fix.py <map.json> <check_map.json> <log.txt> [--apply]
Without --apply it only prints what it would change. With --apply it writes the map and appends one line per change to the log.
Corrections it knows: a hinge axis further than the tolerance from the control's own axis (explicit axis vector from the check),
a 'fixed' joint whose control turns it (becomes a ball joint, box limit +-1.2 rad). Anything else in check_map.json 'problems' is yours to fix by hand,
and every hand edit goes into the same log."""
import json, sys, time
mp, ck, log = sys.argv[1:4]; apply_ = "--apply" in sys.argv
m = json.load(open(mp)); c = json.load(open(ck)); lines = []
for r in c.get("hinge_axes", []):
    if "axis_angle_deg" in r and r["axis_angle_deg"] > 2.0:
        h = m["joints"][r["joint"]]["hinge"]; old = h.get("axis")
        lines.append("joint %s hinge axis %s -> %s (the control %s turns it about this axis; the old axis was %.1f deg off)" % (r["joint"], json.dumps(old), json.dumps(r["suggested_axis"]), r["control"], r["axis_angle_deg"]))
        if apply_: h["axis"] = r["suggested_axis"]
for r in c.get("fixed_joints_with_control", []):
    if r["turned_by_control_deg"] > 1.0:
        e = m["joints"][r["joint"]]
        lines.append("joint %s kind fixed -> ball, box_rad +-1.2 (its control %s turns it by %.1f deg for 0.2 rad)" % (r["joint"], r["control"], r["turned_by_control_deg"]))
        if apply_: e["kind"] = "ball"; e["box_rad"] = [[-1.2, -1.2, -1.2], [1.2, 1.2, 1.2]]
for l in lines: print(("APPLY " if apply_ else "WOULD ") + l)
if apply_ and lines:
    json.dump(m, open(mp, "w"), indent=1)
    with open(log, "a") as f:
        for l in lines: f.write("%s  %s: %s\n" % (time.strftime("%Y-%m-%d %H:%M"), mp.replace("\\", "/").split("/")[-1], l))
if not lines: print("nothing to correct")
