"""review v5.7 B7 / B9: added holders against the animation, the puppet's own solve (bake), ramps, and a reviewer prototype (FK keyed from the held pose at the range ends + holders).
Range-end jump, slide, in-range difference, knee plausibility (bend direction flips, per-frame steps), rotation pins (Copy Rotation), lock-only joints, two pins on one chain, Remove leaves nothing,
file saved with holders for the no-tool playback test (b_play.py), Auto's per-joint messages as the sidebar shows them (60 chars).
bforartists -b <copy> --python b_hold.py -- <code> <plain|rigify|tube> <out> <tag> [rot90=1] [only=H1,...] [allow_gen=1]"""
import sys, os, json, math, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(a.split("=", 1) for a in A[4:] if "=" in a)
ONLY = OPT.get("only", "").split(",") if OPT.get("only") else None; ROT90 = OPT.get("rot90") == "1"; ALLOW = OPT.get("allow_gen") == "1"; TURN = OPT.get("turn") == "1"
if ROT90:                                   # the armature object turned 90 deg about Z and moved, on this copy, before the tool starts
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE' and "META" not in o.name][0]; arm.rotation_mode = 'XYZ'; arm.rotation_euler[2] += math.pi / 2; arm.location = (arm.location[0] + 1.0, arm.location[1] + 0.5, arm.location[2]); bpy.context.view_layer.update()
import b_common as B
from b_common import G
import r5
B.init(CODE, KIND, OUT); C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
SUF = OPT.get("suffix", "") + ("_rot90" if ROT90 else "") + ("_allowgen" if ALLOW else "") + ("_turn" if TURN else "")
res = dict(kind=KIND, code=CODE, rot90=ROT90, cases={}); TR = {}
def case(n, d): res["cases"][n] = d; B.log(TAG, n, d); B.dump("b_hold_%s%s.json" % (KIND, SUF), res)
def want(n): return ONLY is None or n in ONLY
TUBE = KIND == "tube"
if TUBE: PINJ = [J["tip"]]; MID = [S.idx["t06"], S.idx["t09"]]
else: PINJ = [J["foot_L"], J["foot_R"]]; MID = [S.idx[J["knee_L"]], S.idx[J["knee_R"]]]
body = CT["body"]; FR = list(range(1, 31)); A0, B0 = 3, 20

def scene(pins=None, whats=("PIN_LOC",), a=A0, b=B0, motion=None):
    B.reset("fk"); B.keyctrl(body, 1); B.at(24)
    r5.move(body, motion if motion is not None else ((B.lat() * 0.25) if TUBE else (B.lat() * 0.30 - R.up * 0.15)))
    if TURN: r5.rot(body, R.up, 35.0)
    B.keyctrl(body, 24); B.at(1)
    for jn in (pins or PINJ): B.pin_range(jn, a, b, whats=list(whats))
    B.autokey(False); B.at(1)
    return {jn: (np.array(C.tracks[jn][0]["loc"]) if C.tracks[jn][0]["loc"] is not None else None, None if C.tracks[jn][0]["rot"] is None else np.array(C.tracks[jn][0]["rot"])) for jn in C.tracks}

def leftover():
    ob = R.ob
    cons = [(pb.name, c.name) for pb in ob.pose.bones for c in pb.constraints if c.name.startswith("Puppet Hold")]
    fcs = [fc.data_path for fc, _ in V57.all_fcurves(ob) if "Puppet Hold" in fc.data_path]
    drv = [d.data_path for d in (ob.animation_data.drivers if ob.animation_data else []) if "Puppet" in d.data_path or any("PuppetHold" in (v.targets[0].id.name if v.targets[0].id else "") for v in d.driver.variables)]
    objs = [o.name for o in bpy.data.objects if o.name.startswith("PuppetHold")]
    coll = [c.name for c in bpy.data.collections if c.name.startswith("Puppet Holders")]
    orph = [a.name for a in bpy.data.actions if a.users == 0]
    return dict(constraints=cons, fcurves=fcs, drivers=drv, objects=objs, collections=coll, orphan_actions=orph, record=bool(ob.get("_puppet_hold_v57")))

def knee_side(P, f, side):
    """signed bend: knee offset from the hip-ankle line along the character's forward (plain / Rigify); tentacle: offset of t06 from the base-tip line along lat"""
    if TUBE: h, k, a = S.idx["t01"], S.idx["t06"], S.idx["t12.tip"]; ax = B.lat()
    else:
        h = S.idx[J["thigh_" + side]]; k = S.idx[J["knee_" + side]]; a = S.idx[J["foot_" + side]]; ax = R.fwd
    u = P[f][a] - P[f][h]; u = u / np.linalg.norm(u); v = P[f][k] - P[f][h]; v = v - (v @ u) * u
    return float(v @ ax) * 1e3

def measure(label, plants, ref=None, anim=None, extra=None):
    Ps = B.series(FR); jn0 = PINJ[0]; j0 = S.idx[jn0]
    slide = max(B.mm(Ps[f][S.idx[jn]], R.to_world(pl[0])) for jn, pl in plants.items() if pl[0] is not None for f in range(A0, B0 + 1)) if any(pl[0] is not None for pl in plants.values()) else None
    steps = {f: round(B.mm(Ps[f][j0], Ps[f - 1][j0]), 1) for f in range(2, 31)}
    d = dict(slide_in_range_max_mm=None if slide is None else round(slide, 3), jump_start_mm=steps[A0], jump_end_mm=steps[B0 + 1], steps_after_end_mm=[steps[f] for f in range(B0 + 1, B0 + 10)],
             anim_alone_steps_at_end_mm=None if anim is None else [round(B.mm(anim[f][j0], anim[f - 1][j0]), 1) for f in range(B0 + 1, B0 + 4)])
    if ref is not None:
        d["in_range_diff_to_puppet_solve_all_mm"] = round(max(float(np.linalg.norm(Ps[f] - ref[f], axis=1).max()) * 1e3 for f in range(A0, B0 + 1)), 1)
        d["in_range_diff_mid_joints_mm"] = round(max(float(np.linalg.norm(Ps[f][MID] - ref[f][MID], axis=1).max()) * 1e3 for f in range(A0, B0 + 1)), 1)
    sides = ["L"] if TUBE else ["L", "R"]
    ks = {s: [knee_side(Ps, f, s) for f in FR] for s in sides}
    d["knee_bend_sign_flips"] = {s: int(sum(1 for x, y in zip(v, v[1:]) if x * y < 0 and min(abs(x), abs(y)) > 2.0)) for s, v in ks.items()}
    d["knee_bend_min_max_mm"] = {s: (round(min(v), 1), round(max(v), 1)) for s, v in ks.items()}
    d["mid_joint_max_step_in_range_mm"] = round(max(float(np.linalg.norm(Ps[f][MID] - Ps[f - 1][MID], axis=1).max()) * 1e3 for f in range(A0 + 1, B0 + 1)), 1)
    if extra: d.update(extra)
    TR[label] = {f: Ps[f][j0].tolist() for f in FR}; TR[label + "_plant"] = R.to_world(plants[jn0][0]).tolist() if plants[jn0][0] is not None else None
    case(label, d); return Ps

def nkeys():
    n = sum(len(v) for v in B.curves().values()) + sum(len(fc.keyframe_points) for fc, _ in V57.all_fcurves(R.ob) if "Puppet Hold" in fc.data_path)
    return n + sum(len(fc.keyframe_points) for o in bpy.data.objects if o.name.startswith("PuppetHold") for fc, _ in V57.all_fcurves(o))

if want("H1"):
    try:
        plants = scene(); anim = B.series(FR); measure("H1 animation alone", plants, anim=anim)
        V57.bake_pins(C, None, None, 1); ref = B.series(FR); measure("H1 bake (puppet solve)", plants, anim=anim, extra=dict(keys=nkeys())); V57.remove_baked(C)
        for ramp in (0, 4, 8):
            plants = scene(); pre = B.curves(full=True); n0 = nkeys(); rep = V57.hold_pins(C, "HOLDERS", ramp=ramp, allow_generated=ALLOW)
            msgs = [m for _, m in rep["per_joint"].values()]
            measure("H1 holders ramp %d" % ramp, plants, ref=ref, anim=anim, extra=dict(keys=nkeys() - n0, used={k: v[0] for k, v in rep["per_joint"].items()}, messages=msgs, sidebar_60=[m[:60] for m in msgs]))
            if ramp == 4:          # file with holders for the no-tool playback (b_play.py)
                fdir = os.path.join(OUT, "b_files"); os.makedirs(fdir, exist_ok=True); fp = os.path.join(fdir, "holders_%s%s.blend" % (KIND, SUF))
                ref_play = B.bone_heads(FR); json.dump({str(f): v.tolist() for f, v in ref_play.items()}, open(fp + ".json", "w")); bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
            rm = V57.remove_holders(C); rb = V57.remove_baked(C); lo = leftover(); post = B.curves(full=True)
            case("H1 remove after ramp %d" % ramp, dict(removed=rm, leftover=lo, curves_differing=len(B.curves_diff(pre, post))))
        # reviewer's prototype: key the FK controls from the puppet's solve at the range start and end only (2 keys per control), then holders on top
        plants = scene(); n0 = nkeys(); rb = V57.bake_pins(C, A0, B0, B0 - A0); rep = V57.add_holders(C, list(C.tracks), ramp=0, allow_generated=ALLOW)
        measure("H1 prototype: FK keyed at range ends from the solve + holders (ramp 0)", plants, ref=ref, anim=anim, extra=dict(keys=nkeys() - n0, bake_frames=rb["frames"]))
        V57.remove_holders(C); V57.remove_baked(C)
        plants = scene(); n0 = nkeys(); rb = V57.bake_pins(C, A0, B0, B0 - A0); rep = V57.add_holders(C, list(C.tracks), ramp=4, allow_generated=ALLOW)
        measure("H1 prototype + ramp 4", plants, ref=ref, anim=anim, extra=dict(keys=nkeys() - n0)); V57.remove_holders(C); V57.remove_baked(C)
        # Auto on this rig
        plants = scene(); rep = V57.hold_pins(C, "AUTO", ramp=0, allow_generated=ALLOW); msgs = [m for _, m in rep["per_joint"].values()]
        hl = "holders added: Empties named PuppetHold_* in the collection '%s' and IK constraints named '%s' on the pinned bones: press Remove holders to take them away" % (V57.HOLD_COLL, V57.HOLD_CON) if rep["holders"] and rep["holders"]["added"] else None
        case("H1 Auto", dict(used={k: v[0] for k, v in rep["per_joint"].items()}, messages=msgs, sidebar_60=[m[:60] for m in msgs] + ([hl[:60]] if hl else []), lost_chars=[len(m) - 60 for m in msgs + ([hl] if hl else []) if len(m) > 60]))
        V57.remove_holders(C); V57.remove_baked(C)
        json.dump(TR, open(os.path.join(OUT, "b_hold_traj_%s%s.json" % (KIND, SUF)), "w"))
    except Exception: case("H1", dict(error=traceback.format_exc()))

if want("H3") and not TUBE:          # rotation pin -> Copy Rotation
    try:
        plants = scene(whats=("PIN_LOC", "PIN_ROT")); Da = B.series_D(FR); err_anim = {jn: round(max(B.rotdeg(pl[1], Da[f][S.idx[jn]]) for f in range(A0, B0 + 1)), 2) for jn, pl in plants.items()}
        rep = V57.hold_pins(C, "HOLDERS", ramp=0, allow_generated=ALLOW); Ds = B.series_D(FR)
        err = {jn: round(max(B.rotdeg(pl[1], Ds[f][S.idx[jn]]) for f in range(A0, B0 + 1)), 3) for jn, pl in plants.items()}
        Mw = np.array(R.ob.matrix_world); defx = {}
        for jn, bn, n_, en in (rep["holders"]["added"] if rep["holders"] else []):
            vals = []
            for f in range(A0, B0 + 1):
                B.at(f); pbn = R.ob.pose.bones[bn]; vals.append(B.mm((Mw @ np.append(np.array(pbn.tail), 1))[:3], R.to_world(plants[jn][0])))
            defx[jn + " (" + bn + " tail)"] = round(max(vals), 2)
        D0 = {}
        measure("H3 loc+rot pins -> holders", plants, extra=dict(constrained_bone_tail_vs_plant_mm=defx, rot_error_animation_alone_deg=err_anim, rot_error_in_range_deg=err, added=rep["holders"]["added"] if rep["holders"] else None, skipped=rep["holders"]["skipped"] if rep["holders"] else None))
        V57.remove_holders(C)
        plants = scene(whats=("PIN_ROT",)); rep = V57.hold_pins(C, "HOLDERS", ramp=0, allow_generated=ALLOW); Ds = B.series_D(FR); Ps = B.series(FR)
        err = {jn: round(max(B.rotdeg(pl[1], Ds[f][S.idx[jn]]) for f in range(A0, B0 + 1)), 3) for jn, pl in plants.items()}
        case("H3b rotation-only pins -> holders", dict(rot_error_in_range_deg=err, added=rep["holders"]["added"] if rep["holders"] else None, skipped=rep["holders"]["skipped"] if rep["holders"] else None, messages=[m for _, m in rep["per_joint"].values()]))
        V57.remove_holders(C)
    except Exception: case("H3", dict(error=traceback.format_exc()))

if want("H4"):                       # lock-only joint
    try:
        kj = J["knee_L"] if not TUBE else "t06"
        scene(pins=[kj], whats=("LOCK_ROT",)); rep = V57.hold_pins(C, "HOLDERS", ramp=0, allow_generated=ALLOW); r1 = dict(used={k: v for k, v in rep["per_joint"].items()}, leftover=leftover()); V57.remove_holders(C)
        scene(pins=[kj], whats=("LOCK_ROT",)); rep = V57.hold_pins(C, "AUTO", ramp=0, allow_generated=ALLOW); r2 = dict(used={k: v for k, v in rep["per_joint"].items()}, bake_frames=len((rep["bake"] or {}).get("frames", [])))
        V57.remove_holders(C); V57.remove_baked(C)
        case("H4 lock-only joint", dict(holders=r1, auto=r2))
    except Exception: case("H4", dict(error=traceback.format_exc()))

if want("H5"):                       # two pins on one chain / a chain that passes a pinned joint
    try:
        pins = [J["hand_L"], J["elbow_L"]] if not TUBE else ["t12.tip", "t06"]
        mot = (B.lat() * 0.25) if TUBE else (B.lat() * 0.20 + R.fwd * 0.10)
        plants = scene(pins=pins, motion=mot); anim = B.series(FR)
        sl0 = {jn: round(max(B.mm(anim[f][S.idx[jn]], R.to_world(pl[0])) for f in range(A0, B0 + 1)), 1) for jn, pl in plants.items()}
        rep = V57.hold_pins(C, "HOLDERS", ramp=0, allow_generated=ALLOW); Ps = B.series(FR)
        sl = {jn: round(max(B.mm(Ps[f][S.idx[jn]], R.to_world(pl[0])) for f in range(A0, B0 + 1)), 2) for jn, pl in plants.items()}
        case("H5 two pins on one chain", dict(messages=[m for _, m in rep["per_joint"].values()], pins=pins, slide_before=sl0, slide_after=sl, added=rep["holders"]["added"] if rep["holders"] else None, skipped=rep["holders"]["skipped"] if rep["holders"] else None))
        V57.remove_holders(C)
    except Exception: case("H5", dict(error=traceback.format_exc()))
