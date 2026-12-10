"""Review test 4: keys across 180 degrees.
 (a) drag:  C1/C2, the chain is swung round its base by dragging: key at 150 deg (frame 1), drag on to 210 deg, key (frame 21).
            Error = keyed in-betweens against the same keys made continuous (quaternion sign matched, Euler made compatible).
 (b) user:  the user turns a bone with R (Blender keeps the value continuous, a quaternion may have w < 0), keys 1 and 21,
            then the tool touches one joint at frame 21 and the controls are keyed again. Error = in-betweens against the user's own keys.
usage: -- <A|C1|C2> <base|eul> <drag|user>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
S_, V_, K_ = args()[:3]
f = prep(V_)
R, m = build("%s_%s_cross" % (S_, V_)); S = R.S; ix = S.idx; sc = bpy.context.scene; pbs = R.ob.pose.bones
controls = [it[0] for it in R.plan("fk")]
if S_ == "A":
    for k, v in FEET.items(): R.map["pins"]["parts"][k] = list(v)
    R.map["pins"]["orient"] = list(FEET_ORIENT); pinned = []
    base, end = AJ("Hips"), AJ("LeftHand") + ".tip"
else:
    base, end = {"C1": ("upper", "hand.tip"), "C2": ("tail1", "tail6.tip")}[S_]
    R.map["pins"]["parts"]["base"] = [base]; pinned = ["base"]
solver = R.make_solver()
sc.frame_start, sc.frame_end = 1, 21

def frames():
    out = []
    for fr in range(1, 22): sc.frame_set(fr); out.append((MESH(), J(R)))
    return out

def make_continuous():
    """rewrite the keys of every rotation curve so neighbouring keys are continuous (what a careful writer would do)"""
    ad = R.ob.animation_data; act = ad.action
    fcs = R._fcurves()
    for p in pbs:
        if p.rotation_mode == 'QUATERNION':
            cs = [fc for fc in fcs if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % p.name]
            cs.sort(key=lambda fc: fc.array_index)
            if len(cs) != 4: continue
            n = len(cs[0].keyframe_points); prev = None
            for k in range(n):
                q = np.array([cs[i].keyframe_points[k].co[1] for i in range(4)])
                if prev is not None and q @ prev < 0:
                    q = -q
                    for i in range(4): cs[i].keyframe_points[k].co[1] = q[i]; cs[i].keyframe_points[k].handle_left[1] = q[i]; cs[i].keyframe_points[k].handle_right[1] = q[i]
                prev = q
        elif p.rotation_mode not in ('AXIS_ANGLE',):
            cs = [fc for fc in fcs if fc.data_path == 'pose.bones["%s"].rotation_euler' % p.name]
            cs.sort(key=lambda fc: fc.array_index)
            if len(cs) != 3: continue
            n = len(cs[0].keyframe_points); prev = None
            for k in range(n):
                e = Euler([cs[i].keyframe_points[k].co[1] for i in range(3)], p.rotation_mode)
                if prev is not None:
                    e = e.to_matrix().to_euler(p.rotation_mode, prev)
                    for i in range(3): cs[i].keyframe_points[k].co[1] = e[i]; cs[i].keyframe_points[k].handle_left[1] = e[i]; cs[i].keyframe_points[k].handle_right[1] = e[i]
                prev = e
    for fc in fcs: fc.update()

def angle_z(P):
    v = P[ix[end]] - P[ix[base]]; return math.degrees(math.atan2(v[1], v[0]))

res = dict(subject=S_, variant=V_, kind=K_)
zero_pose(R); sc.frame_set(1)
if K_ == "drag":
    Lr = float(np.linalg.norm(S.P0[ix[end]] - S.P0[ix[base]])) * 0.9; c = S.P0[ix[base]]
    def on_circle(deg): a = math.radians(deg); return c + Lr * np.array([math.cos(a), math.sin(a), 0.0])
    a0 = angle_z(S.P0)
    r1 = drag(R, solver, ix[end], on_circle(a0 + 150), pinned, via=[on_circle(a0 + d) for d in (30, 60, 90, 120)])
    R.key_controls(controls, 1, switch_props=False)
    sc.frame_set(21)
    r2 = drag(R, solver, ix[end], on_circle(a0 + 210), pinned, via=[on_circle(a0 + d) for d in (165, 180, 195)])
    R.key_controls(controls, 21, switch_props=False)
    res["miss_mm"] = [r1["miss"], r2["miss"]]
    got = frames()
    vals = {p.name: [] for p in pbs}
    for fr in (1, 21):
        sc.frame_set(fr)
        for p in pbs: vals[p.name].append(tuple(round(x, 4) for x in (p.rotation_quaternion if p.rotation_mode == 'QUATERNION' else p.rotation_euler)))
    res["channel_values_at_keys"] = vals
    make_continuous(); want = frames()
else:
    # user turns the base bone with R: 150 deg at frame 1, 60 deg more at frame 21 (Blender keeps the channel continuous)
    ax = 1 if S_ == "A" else 2
    r_key(pbs[base], ax, 150); upd(); R.key_controls(controls, 1, switch_props=False)
    sc.frame_set(21); r_key(pbs[base], ax, 60); upd(); R.key_controls(controls, 21, switch_props=False)
    before = tuple(round(x, 4) for x in (pbs[base].rotation_quaternion if pbs[base].rotation_mode == 'QUATERNION' else pbs[base].rotation_euler))
    want = frames()
    sc.frame_set(21); touch(R, solver, ix[end], pinned)
    after = tuple(round(x, 4) for x in (pbs[base].rotation_quaternion if pbs[base].rotation_mode == 'QUATERNION' else pbs[base].rotation_euler))
    res["touch_change_at_frame21_mm"] = mm(MESH(), want[20][0])
    R.key_controls(controls, 21, switch_props=False)
    got = frames()
    res["base_channel_user"] = before; res["base_channel_after_touch"] = after
d = [mm(g[0], w[0]) for g, w in zip(got, want)]
res["inbetween_mesh_error_max_mm"] = max(d[1:20]); res["by_frame_mm"] = d
res["end_angle_by_frame_got"] = [round(angle_z(g[1]), 1) for g in got]; res["end_angle_by_frame_want"] = [round(angle_z(w[1]), 1) for w in want]
dump(RV + "out/s4_cross_%s_%s_%s.json" % (S_, V_, K_), res)
print("CROSS", S_, V_, K_, "in-between mesh error max %.1f mm" % res["inbetween_mesh_error_max_mm"], "| angle got", res["end_angle_by_frame_got"][::4], "want", res["end_angle_by_frame_want"][::4],
      "| user->after", res.get("base_channel_user"), res.get("base_channel_after_touch"), "| keys", res.get("channel_values_at_keys", {}).get(base))
