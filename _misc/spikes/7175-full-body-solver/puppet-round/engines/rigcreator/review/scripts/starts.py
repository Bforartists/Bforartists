"""Starts the kit's generator never builds on this rig, add-on off (the stored FK state):
 loc      every written FK control with free location, moved 30 mm (world up and forward)
 bodyturn the body control Root_hip turned 30 deg about X, Y, Z (and with a move)
 scale    written controls with free scale, scaled 1.15 (uniform) ; Root_hip scaled 1.1
 unwr     every animator-visible control the map does not write that moves a puppet joint (from audit_off.json), turned 20 deg / moved 0.05 H
For each: the start's own effect on the mesh (vs rest), touch (zero-length drag on every joint), a hand drag and a hips drag (pins, miss).
usage: run.sh <tag> starts.py <group,...> [max per group]"""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *

groups = (ARGS[0] if ARGS else "loc,bodyturn,scale,unwr").split(",")
cap = int(ARGS[1]) if len(ARGS) > 1 else 999
tag = os.environ.get("RV_TAG", "starts")
written = rt.written_controls(R)
aud = json.load(open(RV + "/out/audit_off.json"))
TR = R.map["translate"]["control"]
starts = []
if "loc" in groups:
    for c in written:
        if c == TR or not rt.free_loc_axes(R, c): continue
        for dn, v in (("up", UP), ("fwd", FWD)):
            starts.append(("loc", "%s moved 30 mm %s" % (c, dn), [("mov", c, v * 0.03)]))
if "bodyturn" in groups:
    for a in "XYZ": starts.append(("bodyturn", "%s turned 30 deg %s" % (TR, a), [("rot", TR, a, 30.0)]))
    starts.append(("bodyturn", "%s turned Z 45 and moved 50 mm fwd" % TR, [("rot", TR, "Z", 45.0), ("mov", TR, FWD * 0.05)]))
if "scale" in groups:
    for c in written:
        if all(PB[c].lock_scale): continue
        starts.append(("scale", "%s scaled %.2f" % (c, 1.1 if c == TR else 1.15), [("scale", c, 1.1 if c == TR else 1.15)]))
if "unwr" in groups:
    for c, v in aud["visible"].items():
        if v["written"] or not v["effect"]: continue
        rk = [k for k in v["effect"] if k.startswith("rot")]; lk = [k for k in v["effect"] if k.startswith("loc")]
        if rk: starts.append(("unwr", "%s turned 20 deg %s" % (c, rk[0][-1]), [("rot", c, rk[0][-1], 20.0)]))
        if lk: starts.append(("unwr", "%s moved 0.05 H up" % c, [("mov", c, UP * 0.05 * H / R.K)]))
cnt = {}
starts = [s for s in starts if cnt.setdefault(s[0], 0) < cap and not cnt.__setitem__(s[0], cnt[s[0]] + 1)]
log("starts", len(starts), {g: sum(1 for s in starts if s[0] == g) for g in groups})

zero(); M_rest = rt.mesh_points(R)
rows = []
for g, name, ops in starts:
    zero()
    for op in ops:
        if op[0] == "rot": rot(op[1], op[2], op[3])
        elif op[0] == "mov": mov(op[1], op[2])
        elif op[0] == "scale": PB[op[1]].scale = (op[2],) * 3; R.vl.update()
    eff = rt.maxd(M_rest, rt.mesh_points(R)); cl = clamp_loss()
    t = touch()
    hd = strip(drag("hand")); hp = strip(drag("hips"))
    row = dict(group=g, start=name, start_effect_mesh_mm=eff, clamp_deg=cl[0], clamp_joint=cl[1], touch=t, hand=hd, hips=hp)
    rows.append(row)
    log("START %-9s %-48s effect %7.1f | touch mesh %7.3f rig %7.3f ctl loc %7.2f mm rot %6.2f deg scale %.4f (%s) | hand miss %6.2f pins %6.3f | hips miss %6.2f pins %6.3f | clamp %.1f %s" % (
        g, name[:48], eff, t["worst"]["mesh"], t["worst"]["rig"], t["worst"]["ctl_loc"], t["worst"]["ctl_rot"], t["worst"]["ctl_scale"], ",".join(x[0] for x in t["controls_changed"][:3]),
        hd["miss_mm"], hd["pin_max_mm"], hp["miss_mm"], hp["pin_max_mm"], cl[0], cl[1]))
zero()
summ = {}
for r in rows:
    s = summ.setdefault(r["group"], dict(n=0, touch_mesh_max=0.0, touch_mesh_over_1mm=0, hand_miss_max=0.0, hips_miss_max=0.0, pins_max=0.0))
    s["n"] += 1; s["touch_mesh_max"] = max(s["touch_mesh_max"], r["touch"]["worst"]["mesh"]); s["touch_mesh_over_1mm"] += r["touch"]["worst"]["mesh"] > 1.0
    s["hand_miss_max"] = max(s["hand_miss_max"], r["hand"]["miss_mm"]); s["hips_miss_max"] = max(s["hips_miss_max"], r["hips"]["miss_mm"]); s["pins_max"] = max(s["pins_max"], r["hand"]["pin_max_mm"], r["hips"]["pin_max_mm"])
for g, s in summ.items(): log("SUMMARY", g, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}))
dump("%s.json" % tag, dict(map=MAP, rows=rows, summary=summ))
