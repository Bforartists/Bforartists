"""Starts made with the rig's own controls (the failures of the version 3 review), from the same kinds of starts, then: touch (zero-length drag on every joint),
and real drags of the roles hand, hips, chest, foot (pinned parts and target miss) and the time per step.
usage: run_one.sh <tag> <v3|v4_1> cases.py <group[,group...]> [cap per group]
groups: rest, loc (written FK control moved 30 mm up and forward), bodyturn (body control turned 30/45/90 deg), scale (written control scaled 1.15; body control 1.1),
        knee (both knee controls turned -10..+10 deg), feet (foot tweak controls moved up 0.05 H: foot pitched), pitch (foot FK control pitched 33 deg)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv4 import *

groups = (ARGS[0] if ARGS else "rest,loc,bodyturn,scale,knee,feet").split(",")
cap = int(ARGS[1]) if len(ARGS) > 1 else 999
written = rt.written_controls(R)
starts = []
if "rest" in groups: starts.append(("rest", "rest", []))
if "loc" in groups:
    for c in written:
        if c == TR or not rt.free_loc_axes(R, c): continue
        for dn, v in (("up", UP), ("fwd", FWD)): starts.append(("loc", "%s moved 30 mm %s" % (c, dn), [("mov", c, v * 0.03)]))
if "bodyturn" in groups:
    for deg in (30.0, 90.0):
        for a in "XYZ": starts.append(("bodyturn", "%s turned %d deg %s" % (TR, deg, a), [("rot", TR, a, deg)]))
    starts.append(("bodyturn", "%s turned Z 45 and moved 50 mm fwd" % TR, [("rot", TR, "Z", 45.0), ("mov", TR, FWD * 0.05)]))
    starts.append(("bodyturn", "%s turned Z 45" % TR, [("rot", TR, "Z", 45.0)]))
if "scale" in groups:
    for c in written:
        if all(PB[c].lock_scale): continue
        starts.append(("scale", "%s scaled %.2f" % (c, 1.1 if c == TR else 1.15), [("scale", c, 1.1 if c == TR else 1.15)]))
if "knee" in groups:
    for a in (-10.0, -5.0, -2.0, 0.0, 5.0, 10.0):
        starts.append(("knee", "both knee controls X %+.0f deg" % a, [("rot", "fk_leg_L.002", "X", a), ("rot", "fk_leg_R.002", "X", a)]))
if "feet" in groups:
    for c in ("rot_feet_L", "cont_feet_L.002", "rot_feet_R", "cont_feet_R.002"):
        starts.append(("feet", "%s moved 0.05 H up" % c, [("mov", c, UP * 0.05 * H / R.K)]))
if "pitch" in groups:
    for s in "LR":
        c = R.map["fk"]["foot_" + s]["control"]
        for deg in (33.0, -33.0): starts.append(("pitch", "%s (foot_%s) turned X %+.0f deg" % (c, s, deg), [("rot", c, "X", deg)]))
cnt = {}
starts = [s for s in starts if cnt.setdefault(s[0], 0) < cap and not cnt.__setitem__(s[0], cnt[s[0]] + 1)]
log("starts", len(starts), cnt)

zero(); M_rest = rt.mesh_points(R); rows = []
for g, name, ops in starts:
    zero()
    for op in ops:
        if op[0] == "rot": rot(op[1], op[2], op[3])
        elif op[0] == "mov": mov(op[1], op[2])
        elif op[0] == "scale": PB[op[1]].scale = (op[2],) * 3; R.vl.update()
    eff = rt.maxd(M_rest, rt.mesh_points(R)); cl = clamp_loss()
    P0, D0 = R.joint_world(); pitch = {}
    for s in "LR":
        j = S.idx["foot_" + s]; pitch[s] = float(pp.rot_angle_deg(D0[j], np.eye(3)))
    t = touch()
    dr = {r: strip(drag(r)) for r in ("hand", "hips", "chest", "foot")}
    row = dict(group=g, start=name, start_effect_mesh_mm=eff, clamp_deg=cl[0], clamp_joint=cl[1], foot_rot_vs_rest_deg=pitch, touch=t, drags=dr)
    rows.append(row)
    log("START %-8s %-46s eff %7.1f | touch mesh %8.3f rig %8.3f ctl loc %8.3f mm rot %7.3f deg (%s) | miss/pins mm: hand %.2f/%.2f hips %.2f/%.2f chest %.2f/%.2f foot %.2f/%.2f | step ms %.1f | clamp %.1f %s" % (
        g, name[:46], eff, t["worst"]["mesh"], t["worst"]["rig"], t["worst"]["ctl_loc"], t["worst"]["ctl_rot"], ",".join(x[0] for x in t["controls_changed"][:2]),
        dr["hand"]["miss_mm"], dr["hand"]["pin_max_mm"], dr["hips"]["miss_mm"], dr["hips"]["pin_max_mm"], dr["chest"]["miss_mm"], dr["chest"]["pin_max_mm"], dr["foot"]["miss_mm"], dr["foot"]["pin_max_mm"], dr["hand"]["step_ms_median"], cl[0], cl[1]))
zero()
summ = {}
for r in rows:
    s = summ.setdefault(r["group"], dict(n=0, touch_mesh_max=0.0, touch_rig_max=0.0, touch_ctl_loc_max=0.0, touch_ctl_rot_max=0.0, touch_over_1mm=0))
    s["n"] += 1; s["touch_mesh_max"] = max(s["touch_mesh_max"], r["touch"]["worst"]["mesh"]); s["touch_rig_max"] = max(s["touch_rig_max"], r["touch"]["worst"]["rig"])
    s["touch_ctl_loc_max"] = max(s["touch_ctl_loc_max"], r["touch"]["worst"]["ctl_loc"]); s["touch_ctl_rot_max"] = max(s["touch_ctl_rot_max"], r["touch"]["worst"]["ctl_rot"]); s["touch_over_1mm"] += r["touch"]["worst"]["mesh"] > 1.0
    for ro in ("hand", "hips", "chest", "foot"):
        s[ro + "_miss_max"] = max(s.get(ro + "_miss_max", 0.0), r["drags"][ro]["miss_mm"]); s[ro + "_pins_max"] = max(s.get(ro + "_pins_max", 0.0), r["drags"][ro]["pin_max_mm"])
        s[ro + "_step_ms"] = float(np.median([x["drags"][ro]["step_ms_median"] for x in rows if x["group"] == r["group"]]))
for g, s in summ.items(): log("SUMMARY", g, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}))
dump("cases_%s.json" % "_".join(groups), dict(rows=rows, summary=summ))
