"""review v5.7 B6: bake. Builder-like scene and blind scenes (overlapping ranges, loc+rot pin, range in the middle of a full-body action, stepped keys, partial channels + Euler controls),
idempotence, exact removal (also after the animator edited / added keys), operator undo, playback with the tool removed, key type.
bforartists -b <copy> --python b_bake.py -- <code> <plain|rigify> <out> <tag> [only=S1,S2,...]"""
import sys, os, json, math, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(a.split("=", 1) for a in A[4:] if "=" in a)
ONLY = OPT.get("only", "").split(",") if OPT.get("only") else None
B.init(CODE, KIND, OUT); C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
res = dict(kind=KIND, code=CODE, cases={})
def case(n, d): res["cases"][n] = d; B.log(TAG, n, d); B.dump("b_bake_%s%s.json" % (KIND, OPT.get("suffix", "")), res)
def want(n): return ONLY is None or n in ONLY
fL, fR = J["foot_L"], J["foot_R"]; body = CT["body"]
LEGS = [CT[k] for k in ("thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R") if k in CT]
FR = list(range(1, 41))

def anim_builder():
    B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.30 - R.up * 0.15); B.keyctrl(body, 24); B.at(1)

def anim_full(constant=False):
    """full-body action: body and both legs keyed at 1, 20, 40 (the legs change too)"""
    for c in [body] + LEGS: B.keyctrl(c, 1)
    B.at(20); r5.move(body, B.lat() * 0.20 + R.fwd * 0.10); r5.rot(LEGS[0], B.lat(), 15.0); r5.rot(LEGS[3], B.lat(), -10.0)
    for c in [body] + LEGS: B.keyctrl(c, 20)
    B.at(40); r5.move(body, B.lat() * 0.20 + R.fwd * 0.10); r5.rot(LEGS[0], B.lat(), -25.0); r5.rot(LEGS[3], B.lat(), 20.0)
    for c in [body] + LEGS: B.keyctrl(c, 40)
    if constant:
        for fc, _ in V57.rig_fcurves(C):
            for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
            fc.update()
    B.at(1)

def slides(plants, frames, rng):
    out = {}
    for jn, (a, b, loc) in plants.items():
        v = [B.mm(B.series([f])[f][S.idx[jn]], R.to_world(loc)) for f in frames if a <= f <= b]
        out[jn] = round(max(v), 3) if v else None
    return out

def plants_of():
    return {jn: (rs[0]["a"], rs[0]["b"] if rs[0]["b"] is not None else 10 ** 6, np.array(rs[0]["loc"])) for jn, rs in C.tracks.items() if rs[0]["loc"] is not None}

def euler_jumps():
    worst = 0.0; where = None
    for fc, _ in V57.rig_fcurves(C):
        if "rotation_euler" not in fc.data_path: continue
        ks = sorted((k.co.x, k.co.y) for k in fc.keyframe_points)
        for (x0, y0), (x1, y1) in zip(ks, ks[1:]):
            d = abs(math.degrees(y1 - y0))
            if d > worst: worst = d; where = (fc.data_path, fc.array_index, x0, x1)
    return round(worst, 2), where

def gen_types():
    n = {}
    for fc, _ in V57.rig_fcurves(C):
        for k in fc.keyframe_points: n[k.type] = n.get(k.type, 0) + 1
    return n

def max_change(Pa, Pb, frames): return round(max(float(np.linalg.norm(Pa[f] - Pb[f], axis=1).max()) * 1e3 for f in frames), 3) if frames else None

def step_jumps(P, jn, frames):
    j = S.idx[jn]; return {f: round(float(np.linalg.norm(P[f][j] - P[f - 1][j]) * 1e3), 2) for f in frames if f - 1 in P}

# ---- S1 builder-like: both feet pinned 1-24, hips keyed; bake, idempotence, remove exact, undo, playback, key type ----------------------------------
if want("S1"):
    try:
        B.reset(); anim_builder(); B.pin_range(fL, 1, 24); B.pin_range(fR, 1, 24); B.autokey(False); plants = plants_of()
        pre = B.curves(full=True); P0 = B.series(FR[:30]); s0 = slides(plants, FR, None)
        t0 = time.perf_counter(); r1 = V57.bake_pins(C, None, None, 1); t1 = (time.perf_counter() - t0) * 1e3
        c1 = B.curves(full=True); P1 = B.series(FR[:30]); s1 = slides(plants, FR, None); ty = gen_types()
        r2 = V57.bake_pins(C, None, None, 1); c2 = B.curves(full=True); P2 = B.series(FR[:30])
        idem = dict(curves_differing=len(B.curves_diff({k: [x[:2] for x in v] for k, v in c1.items()}, {k: [x[:2] for x in v] for k, v in c2.items()})), key_count_1=sum(len(v) for v in c1.values()), key_count_2=sum(len(v) for v in c2.values()),
                    max_value_diff=max((abs(a[1] - b[1]) for k in c1 for a, b in zip(c1[k], c2.get(k, []))), default=0.0), joints_max_diff_mm=max_change(P1, P2, FR[:30]),
                    worst_curve=max(((k, max(abs(a[1] - b[1]) for a, b in zip(c1[k], c2.get(k, [])))) for k in c1 if c2.get(k)), key=lambda x: x[1]))
        rm = V57.remove_baked(C); c3 = B.curves(full=True)
        # operator + undo
        bpy.ops.ed.undo_push(message="before bake op"); cb = B.curves(full=True)
        try: op = list(bpy.ops.puppet.bake(step=1)); V57.remove_baked(C)
        except Exception as e: op = repr(e)[:120]
        V57.bake_pins(C, None, None, 1); bpy.ops.ed.undo_push(message="Bake pins to rig"); ca = B.curves(full=True); bpy.ops.ed.undo(); G["C"] = PW.CORE; cu = B.curves(full=True)
        bpy.ops.ed.redo(); cr = B.curves(full=True)
        undo = dict(op_call=op, changed_by_bake=len(B.curves_diff(cb, ca)), differing_after_undo=len(B.curves_diff(cb, cu)), differing_after_redo_vs_bake=len(B.curves_diff(ca, cr)), bake_record_after_undo=bool(R.ob.get("_puppet_bake_v57")))
        # playback with the tool removed (redo state = baked)
        ref = B.bone_heads(FR[:30]); refP = B.series(FR[:30]); nh = B.unregister_and_strip(); R.rebind(); nb = B.bone_heads(FR[:30])
        play = dict(handlers_left=nh, worst_bone_mm=round(max(float(np.abs(nb[f] - ref[f]).max()) for f in ref) * 1e3, 5))
        case("S1 builder-like (feet 1-24, hips keyed)", dict(slide_before=s0, slide_after=s1, frames=len(r1["frames"]), ms_per_frame=round(r1["ms_per_frame"], 1), ms_total=round(t1), keys=r1["fcurve_keys"], controls=len(r1["controls"]),
            key_types=ty, end_jump_mm=step_jumps(P1, fL, [24, 25]), anim_alone_jump=step_jumps(P0, fL, [24, 25]), idempotent=idem, remove=rm, curves_differing_after_remove=len(B.curves_diff(pre, c3)), undo=undo, playback=play))
        B.reregister(); C = G["C"]; R = G["R"]
    except Exception: case("S1", dict(error=traceback.format_exc()))

# ---- S2 overlapping ranges of the two feet ---------------------------------------------------------------------------------------
if want("S2"):
    try:
        B.reset(); anim_builder(); B.pin_range(fL, 1, 16); B.pin_range(fR, 8, 24); B.autokey(False); plants = plants_of(); pre = B.curves(full=True); P0 = B.series(FR[:30])
        r = V57.bake_pins(C, None, None, 1); P1 = B.series(FR[:30]); s1 = slides(plants, FR, None)
        case("S2 overlapping ranges (L 1-16, R 8-24)", dict(frames=[r["frames"][0], r["frames"][-1]], slide_after=s1, slide_before=slides(plants, FR, None) if False else None,
            footL_jump_16_17=step_jumps(P1, fL, [16, 17, 18]), footL_anim_alone=step_jumps(P0, fL, [16, 17, 18]), footR_jump_at_start_7_8=step_jumps(P1, fR, [8, 9]), footR_anim=step_jumps(P0, fR, [8, 9]),
            footR_before_range_changed_mm=round(max(B.mm(P1[f][S.idx[fR]], P0[f][S.idx[fR]]) for f in range(1, 8)), 2), footL_after_range_changed_mm=round(max(B.mm(P1[f][S.idx[fL]], P0[f][S.idx[fL]]) for f in range(17, 25)), 2),
            remove_exact=len(B.curves_diff(pre, (V57.remove_baked(C), B.curves(full=True))[1])) == 0))
    except Exception: case("S2", dict(error=traceback.format_exc()))

# ---- S3 foot pinned with location and rotation ------------------------------------------------------------------------------------
if want("S3"):
    try:
        B.reset(); anim_builder(); B.pin_range(fL, 1, 24, whats=["PIN_LOC", "PIN_ROT"]); B.autokey(False); plants = plants_of(); rot = np.array(C.tracks[fL][0]["rot"])
        D0 = B.series_D(FR[:24]); err0 = max(B.rotdeg(rot, D0[f][S.idx[fL]]) for f in D0)
        r = V57.bake_pins(C, None, None, 1); D1 = B.series_D(FR[:24]); err1 = max(B.rotdeg(rot, D1[f][S.idx[fL]]) for f in D1)
        case("S3 foot loc+rot 1-24", dict(slide_after=slides(plants, FR, None), rot_err_before_deg=round(err0, 2), rot_err_after_deg=round(err1, 3)))
        V57.remove_baked(C)
    except Exception: case("S3", dict(error=traceback.format_exc()))

# ---- S4 range in the middle of a full-body action (legs keyed too) --------------------------------------------------------------------
for lab, const in (("S4", False), ("S5", True)):
    if not want(lab): continue
    try:
        B.reset(); anim_full(constant=const); B.pin_range(fL, 15, 25); B.autokey(False); plants = plants_of(); pre = B.curves(full=True); P0 = B.series(FR)
        r = V57.bake_pins(C, None, None, 1); P1 = B.series(FR); s1 = slides(plants, FR, None)
        interp = sorted(set(k.interpolation for fc, _ in V57.rig_fcurves(C) for k in fc.keyframe_points if k.type == 'GENERATED'))
        out = dict(frames=[r["frames"][0], r["frames"][-1]], slide_before=round(max(B.mm(P0[f][S.idx[fL]], R.to_world(plants[fL][2])) for f in range(15, 26)), 1), slide_after=s1,
                   jump_14_15=step_jumps(P1, fL, [15]), jump_25_26=step_jumps(P1, fL, [26]), anim_alone=step_jumps(P0, fL, [15, 26]),
                   outside_range_changed_mm_frames_2_14=max_change(P0, P1, range(2, 15)), outside_range_changed_mm_frames_26_39=max_change(P0, P1, range(26, 40)),
                   per_frame_outside=[(f, round(float(np.linalg.norm(P1[f] - P0[f], axis=1).max()) * 1e3, 1)) for f in (5, 10, 13, 14, 26, 27, 30, 35, 39)], baked_key_interpolation=interp)
        rm = V57.remove_baked(C); out["remove_exact"] = len(B.curves_diff(pre, B.curves(full=True))) == 0
        case(lab + (" stepped (CONSTANT) full-body action, pin 15-25" if const else " full-body action keyed 1/20/40, pin 15-25"), out)
    except Exception: case(lab, dict(error=traceback.format_exc()))

# ---- S6 partial channels + Euler controls (plain: leg bones switched to XYZ Euler before keying) ------------------------------------------
for lab6, amp, eul in (("S6", 1.0, True), ("S6g", 0.5, True), ("S6q", 1.0, False)):
  if want(lab6):
    try:
        B.reset()
        for c in LEGS: R.pb[c].rotation_mode = 'XYZ' if eul else R.pb[c].rotation_mode
        R.vl.update()
        B.keyctrl(body, 1, paths=("location",)); R.pb[LEGS[0]].keyframe_insert("rotation_euler" if eul else "rotation_quaternion", index=0 if eul else 1, frame=1)          # only some channels keyed
        B.at(24); r5.move(body, (B.lat() * 0.30 - R.up * 0.25 + R.fwd * 0.2) * amp); B.keyctrl(body, 24, paths=("location",)); r5.rot(LEGS[0], B.lat(), 30 * amp); R.pb[LEGS[0]].keyframe_insert("rotation_euler" if eul else "rotation_quaternion", index=0 if eul else 1, frame=24); B.at(1)
        B.pin_range(fL, 1, 24); B.pin_range(fR, 1, 24); B.autokey(False); plants = plants_of(); pre = B.curves(full=True)
        r = V57.bake_pins(C, None, None, 1); ej = euler_jumps(); s1 = slides(plants, FR, None); Pd = B.series(range(1, 25)); perf = [(f, round(B.mm(Pd[f][S.idx[fL]], R.to_world(plants[fL][2])), 1)) for f in range(1, 25)]
        # evaluate the curves between keys: half-frame samples vs neighbours
        P = {}
        for f in np.arange(1, 24.01, 0.5): sc = bpy.context.scene; sc.frame_set(int(f), subframe=float(f - int(f))); R.rebind(); P[float(f)] = B.P_()
        worst_sub = max(float(np.linalg.norm(P[f][S.idx[fL]] - R.to_world(plants[fL][2])) * 1e3) for f in P)
        rm = V57.remove_baked(C); diff = B.curves_diff(pre, B.curves(full=True))
        case(lab6 + " partial channels + Euler legs, motion x%.1f" % amp, dict(slip_footL_per_frame=perf, pin_slip_reported_by_bake=r.get("pin_slip_mm"), rotation_modes=[R.pb[c].rotation_mode for c in LEGS], slide_after=s1, slide_half_frames_max_mm=round(worst_sub, 2), euler_worst_step_between_keys_deg=ej, curves_created=len(r["controls"]), remove=rm, curves_differing_after_remove=len(diff), diff=diff[:5]))
    except Exception: case(lab6, dict(error=traceback.format_exc()))

# ---- S7 the animator works on the baked result, then presses Remove baked keys ---------------------------------------------------------
if want("S7"):
    try:
        rows = {}
        for lab, step in (("step 1", 1), ("step 2", 2)):
            B.reset(); anim_builder(); B.pin_range(fL, 1, 24); B.pin_range(fR, 1, 24); B.autokey(False); pre = B.curves(full=True)
            V57.bake_pins(C, None, None, step); baked = B.curves(full=True)
            # (a) the animator edits a baked key's value (Graph Editor), (b) inserts an own key on a baked frame, (c) on a frame between baked keys, (d) on a control the bake did not touch
            ctl = [fc for fc, _ in V57.rig_fcurves(C) if fc.data_path.startswith('pose.bones["%s"]' % LEGS[0]) and fc.keyframe_points][0]
            k12 = [k for k in ctl.keyframe_points if abs(k.co.x - 13) < 1e-4][0]; k12.co.y += 0.2; k12.handle_left.y += 0.2; k12.handle_right.y += 0.2; ctl.update()
            pb = R.pb[LEGS[3]]; B.at(9); pb.rotation_quaternion = (0.9, 0.3, 0.0, 0.0) if pb.rotation_mode == 'QUATERNION' else pb.rotation_quaternion; pb.keyframe_insert("rotation_quaternion", frame=9)
            ty9 = [k.type for fc, _ in V57.rig_fcurves(C) if fc.data_path.startswith('pose.bones["%s"].rotation_quaternion' % LEGS[3]) for k in fc.keyframe_points if abs(k.co.x - 9) < 1e-4]
            pb.keyframe_insert("rotation_quaternion", frame=10 if step == 2 else 30)
            hb = CT.get("head") or CT.get("neck"); R.pb[hb].keyframe_insert("rotation_quaternion" if R.pb[hb].rotation_mode == 'QUATERNION' else "rotation_euler", frame=12)
            mine = B.curves(full=True)
            dbg = {k: [x[:4] for x in v if x[0] in (9.0, 10.0, 13.0, 30.0)] for k, v in mine.items() if k.startswith('pose.bones["%s"]' % LEGS[3]) or k.startswith('pose.bones["%s"]' % LEGS[0])}
            rm = V57.remove_baked(C); after = B.curves(full=True)
            dbg2 = {k: [x[:4] for x in v if x[0] in (9.0, 10.0, 13.0, 30.0)] for k, v in after.items() if k.startswith('pose.bones["%s"]' % LEGS[3]) or k.startswith('pose.bones["%s"]' % LEGS[0])}
            def has(c, path_start, f): return any(abs(x[0] - f) < 1e-3 for k, v in c.items() if k.startswith(path_start) for x in v)
            rows[lab] = dict(type_of_own_key_on_baked_frame=ty9, remove=rm,
                             edited_baked_key_13_kept=any(abs(x[0] - 13) < 1e-3 and abs(x[1] - y[1]) < 1e-6 for k, v in after.items() if k.startswith('pose.bones["%s"]' % LEGS[0]) for x in v for y in mine.get(k, []) if abs(y[0] - 13) < 1e-3),
                             own_key_frame9_present_after=has(after, 'pose.bones["%s"].rotation_quaternion' % LEGS[3], 9), own_key_frame10_or_30_present_after=has(after, 'pose.bones["%s"].rotation_quaternion' % LEGS[3], 10 if step == 2 else 30),
                             own_key_on_untouched_control_present=has(after, 'pose.bones["%s"]' % hb, 12),
                             curves_vs_before_bake=len(B.curves_diff(pre, after)), keys_before_remove=dbg, keys_after_remove=dbg2)
        case("S7 animator edits after bake, then Remove", rows)
    except Exception: case("S7", dict(error=traceback.format_exc()))
