"""Reviewer regression script (own code). Runs INSIDE bforartists -b on a COPY of a launch file's blend.
args after --: <resolved launch json (blend replaced by the copy, map absolute or 'auto')> <out dir> <tag>"""
import sys, os, json, time, math, traceback  # REVIEW copy of reg/scripts/rig_run.py, code dir from PUPPET_CODE
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/code"))
sys.path.insert(0, CODE)
import numpy as np, bpy
from mathutils import Vector, Matrix

A = sys.argv[sys.argv.index("--") + 1:]; LJ = json.load(open(A[0], encoding="utf-8")); OUT = A[1]; TAG = A[2]
TMP = os.environ["TEMP"]; os.makedirs(OUT, exist_ok=True)
RES = dict(tag=TAG, errors=[])


def err(where):
    tb = traceback.format_exc(); print("ERR", where, tb); RES["errors"].append(dict(where=where, tb=tb))


def mm(a, b): return float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3)


# ---------------------------------------------------------------- prepare (as window_setup.prepare, without view / GPU parts)
t0 = time.perf_counter()
import puppet_window as PW, puppet_v57 as V57, puppet_v60 as V60, puppet_v60_layer as LAY
mp_in = LJ.get("map") or "auto"; armature = LJ.get("armature") or None
if mp_in == "auto":
    import automap
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']; arm = bpy.data.objects[armature] if armature else arms[0]
    meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' and md.object == arm for md in o.modifiers)] or [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = automap.auto_map(arm, meshes); mp = os.path.join(TMP, "auto_map.json"); json.dump(m, open(mp, "w"), indent=1)
else:
    m = json.load(open(mp_in)); mp = mp_in
    if armature and m.get("armature") != armature:
        m["armature"] = armature; mp = os.path.join(TMP, "custom_map.json"); json.dump(m, open(mp, "w"), indent=1)
    arm = bpy.data.objects[m["armature"]]
for ob in bpy.context.view_layer.objects: ob.select_set(False)
bpy.context.view_layer.objects.active = arm; arm.select_set(True)
if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
sc = bpy.context.scene; ts = sc.tool_settings; ts.use_keyframe_insert_auto = False
info = PW.register(mp, TMP, mode="keep", solver="PUPPET")
C = PW.CORE; R = C.R; S = R.S; E = C.contacts
if LJ.get("fk_start"): R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all(); C.dirty = True
if LJ.get("default_pins"): info["default_pins"] = C.apply_default_pins()
PW.puppet_tool_now = lambda: True
try: PW.tool_sync()
except Exception: err("tool_sync")
RES["prepare_s"] = round(time.perf_counter() - t0, 3); RES["joints"] = int(S.N); RES["armature"] = arm.name; RES["register_info"] = info
RES["default_pins"] = sorted(C.pins) if LJ.get("default_pins") else []
PRE_ANIM = bool(arm.animation_data and arm.animation_data.action)
RES["pre_animated_scene"] = PRE_ANIM
pre_existing_tracks = [t.name for t in (arm.animation_data.nla_tracks if arm.animation_data else [])]
pre_existing_actions = sorted(a.name for a in bpy.data.actions)
RES["pre_nla_tracks"] = pre_existing_tracks; RES["pre_actions"] = pre_existing_actions
if not PRE_ANIM: sc.frame_start = 1; sc.frame_end = 30
RES["frame_range"] = [sc.frame_start, sc.frame_end]
H = float(R.height_world); up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); lat /= np.linalg.norm(lat)
RES["height_world"] = H


def at(f, sub=0.0):
    sc.frame_set(int(f), subframe=float(sub)); R.rebind(); R.vl.update()


def Pw(): R.rebind(); return R.to_world(R.joint_world()[0]).copy()


def rest(d):
    n = 0
    while d.pending and n < 400: d.settle(); n += 1
    k = 0
    while not d.is_tight and not d.pending and k < 300: d.polish(); k += 1
    return n, k


def key_all(f):
    R.rebind(); controls = [it[0] for it in R.plan(C.mode)]; R.pending_key_filter = None; R.key_controls(controls, f, switch_props=False)


def dump():
    out = {}
    for fc, _ in V57.all_fcurves(arm):
        out[(fc.data_path, fc.array_index)] = {round(k.co.x, 4): (k.co.y, k.type) for k in fc.keyframe_points}
    return out


ends = [n for i, n in enumerate(S.names) if S.is_end[i]]
nonend = [i for i in range(S.N) if not S.is_end[i] and i > 0]
mid = nonend[len(nonend) // 2]
RES["mid_joint"] = S.names[mid]

# ---------------------------------------------------------------- keys at 1 and 30 (not on a scene that already carries animation)
ts.use_keyframe_insert_auto = True
if not PRE_ANIM:
    try:
        for f in (1, 30): at(f); key_all(f)
        RES["keys_1_30"] = "ok"
    except Exception: err("key 1/30")
else: RES["keys_1_30"] = "skipped: scene already carries animation"
DF = 20 if not PRE_ANIM else int(sc.frame_end) - 5
RES["drag_frame"] = DF

# ---------------------------------------------------------------- (a) joint drag, as the window does
try:
    at(DF); j = mid; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); delta = (fwd + up) * 0.05 * H / math.sqrt(2)
    Pb = Pw(); t = time.perf_counter()
    for k in range(1, 9):
        s = k / 8; s = s * s * (3 - 2 * s); d.move(p0 + delta * s)
    n1, n2 = rest(d); res = d.finish(True, sc.frame_current); C.end_drag()
    Pa = Pw(); RES["joint_drag"] = dict(ok=True, joint=S.names[j], seconds=round(time.perf_counter() - t, 2), settle_calls=n1, polish_calls=n2, moved_mm=round(mm(Pa[j], Pb[j]), 2), asked_mm=round(float(np.linalg.norm(delta)) * 1e3, 2), miss_mm=round(mm(Pa[j], p0 + delta), 2))
except Exception:
    err("joint drag"); RES["joint_drag"] = dict(ok=False)
    try: C.end_drag()
    except Exception: pass

# ---------------------------------------------------------------- (b) skin drag: ray at the mesh, as PUPPET_OT_drag.invoke / _process do
sk = dict(hit=False, ok=False, tries=[])
try:
    at(DF); P = C.joint_positions()
    cands = [mid] + [j for j in nonend if j != mid]
    hit = None; used = None
    for J in cands[:12]:
        c = V57.main_child(S, J)
        if c is None: continue
        pt = 0.5 * (np.asarray(P[J]) + np.asarray(P[c]))
        for nm, dv in (("-fwd", -fwd), ("+fwd", fwd), ("-lat", -lat), ("+lat", lat), ("down", -up), ("up", up)):
            o = pt - dv * 2.0 * H
            h = C.skin_ray(o, dv)
            sk["tries"].append(dict(joint=S.names[J], dir=nm, hit=h is not None))
            if h is not None and h.get("joint") is not None: hit = h; used = (J, nm, o, dv); break
        if hit is not None: break
    if hit is None: sk["note"] = "no ray hit the mesh"
    else:
        sk["hit"] = True; sk["aimed_joint"] = S.names[used[0]]; sk["dir"] = used[1]; sk["hit_joint"] = S.names[hit["joint"]]
        Jh = hit["joint"]; plan = V57.plan_surface(S, P, Jh, hit["hit"], "auto", grab_ok=True); sk["plan"] = plan["kind"]
        view = np.asarray(hit["view"], float); surf = dict(J=Jh, hit=hit["hit"], view=view, plan=plan, mode="auto")
        j = plan["dj"]; Pb = Pw(); d = C.begin_drag(j, surf=surf); pj = np.array(surf["hit"], float); off_solver = R.to_world(d.offP[Jh])
        dl = up - view * float(up @ view); dl = dl / max(np.linalg.norm(dl), 1e-9) * 0.05 * H
        for k in range(1, 9):
            s = k / 8; s = s * s * (3 - 2 * s); d.surface_move(pj + dl * s + off_solver, "auto")
        rest(d); res = d.finish(True, sc.frame_current); C.end_drag()
        Pa = Pw(); sk["ok"] = True; sk["dragged_joint"] = S.names[j]; sk["section_joint_moved_mm"] = round(mm(Pa[Jh], Pb[Jh]), 2); sk["dragged_joint_moved_mm"] = round(mm(Pa[j], Pb[j]), 2); sk["asked_mm"] = round(float(np.linalg.norm(dl)) * 1e3, 1)
except Exception:
    err("skin drag"); sk["ok"] = False
    try: C.end_drag()
    except Exception: pass
RES["skin_drag"] = sk

# ---------------------------------------------------------------- (c) contact on an end joint with Auto key
c_ = dict()
RES["contact"] = c_
try:
    busy = [c for c in E.read()]
    # the end joint: lowest along up (a foot, a paw, the tip), skipping joints whose contacts overlap frames 3..12
    def anc(n):
        out = {n}; j_ = S.idx[n]
        for _ in range(3):
            j_ = S.parent[j_]
            if j_ < 0: break
            out.add(S.names[j_])
        return out
    free = [n for n in ends if not any(cc["jn"] in anc(n) and cc["a"] <= int(os.environ.get("FB", 12)) and (cc["b"] is None or cc["b"] >= int(os.environ.get("FA", 3))) for cc in busy)] or ends
    Pn = Pw(); tipn = min(free, key=lambda n: float(Pn[S.idx[n]] @ up)); jt = S.idx[tipn]; c_["joint"] = tipn
    rt = (R.map.get("translate") or {}).get("control") or None
    if rt is None or rt not in R.pb: rt = [it[0] for it in R.plan(C.mode)][0]
    c_["root_control"] = rt
    FA, FB = int(os.environ.get('FA', 3)), int(os.environ.get('FB', 12))
    ad = arm.animation_data
    blend0 = ad.action_blend_type if ad else None; c_["blend_before"] = blend0
    tr0, _, la0 = LAY.layer_parts(C); c_["layer_before"] = tr0 is not None
    acts0 = {a.name for a in bpy.data.actions}
    def hold_of(cc, span=12):
        j2 = S.idx[cc["jn"]]; a = int(cc["a"]); b = int(cc["b"]) if cc["b"] is not None else a + span; b = min(b, a + span); at(a); pl = Pw()[j2].copy(); out = 0.0
        for f in range(a, b):
            for sub in (0.0, 0.25, 0.5, 0.75): at(f, sub); out = max(out, mm(Pw()[j2], pl))
        return round(out, 3)
    existing = [(cc["jn"], cc["a"], cc["b"]) for cc in busy]; c_["existing_contacts"] = existing
    c_["existing_hold_before_mm"] = [hold_of(cc) for cc in busy]
    def snap_pos():
        o = {}
        for cc in busy:
            j2 = S.idx[cc["jn"]]; a = int(cc["a"]); b = min(int(cc["b"]) if cc["b"] is not None else a + 12, a + 12)
            for f in range(a, b + 1): at(f); o["%s@%d" % (cc["jn"], f)] = Pw()[j2].copy()
        return o
    pos_before = snap_pos()
    at(FA); pre = dump(); prekeys = sum(len(v) for v in pre.values())
    t = time.perf_counter(); r1 = C.toggle(tipn, "PIN_LOC"); c_["toggle_on_s"] = round(time.perf_counter() - t, 3); c_["toggle_on_text"] = str(r1)
    ts_on = [cc for cc in E.read() if cc["jn"] == tipn]
    at(FB)
    # root move + key at 12 (animator's own key)
    NOROOT = os.environ.get("NOROOT") == "1"; REBUILD = os.environ.get("REBUILD") == "1"; c_["variant"] = dict(noroot=NOROOT, rebuild=REBUILD)
    pb = R.pb[rt]; Mo = np.array(R.ob.matrix_world)[:3, :3]; PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0))
    move = (lat * 0.05 * H + fwd * 0.03 * H) * (0.0 if NOROOT else 1.0)
    loc_dir = np.linalg.inv(base) @ np.linalg.inv(Mo) @ move
    pb.location = tuple(np.array(pb.location) + loc_dir * (1.0 / np.cbrt(abs(np.linalg.det(Mo))))); R.vl.update()
    for dp in (() if NOROOT else ("location", {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb.rotation_mode, "rotation_euler"), "scale")):
        pb.keyframe_insert(data_path=dp, frame=FB, group=rt)
    cprops = lambda: {str(k[0]): {fr: v[0] for fr, v in vv.items()} for k, vv in dump().items() if '["contact' in k[0]}
    c_["contact_curves_after_on"] = cprops()
    c_["root_moved_mm"] = round(float(np.linalg.norm(move)) * 1e3, 1)
    rk = {k: v[float(FB)] for k, v in dump().items() if ('pose.bones["%s"]' % rt) in k[0] and float(FB) in v}
    t = time.perf_counter(); r2 = C.toggle(tipn, "PIN_LOC"); c_["toggle_off_s"] = round(time.perf_counter() - t, 3); c_["toggle_off_text"] = str(r2)
    c_["contact_curves_after_off"] = cprops()
    if REBUILD:
        t = time.perf_counter(); V60.rebuild_all(C); c_["rebuild_all_s"] = round(time.perf_counter() - t, 3)
    cl = [cc for cc in E.read() if cc["jn"] == tipn]; c_["loose_after_off"] = {str(k): v for k, v in getattr(E, "loose", {}).items()}; c_["contacts"] = [(cc["a"], cc["b"], cc["e"], str(E.methods.get(cc.key()))) for cc in cl]
    mid_dump = dump()
    tr, st, la = LAY.layer_parts(C); c_["track_present"] = tr is not None; c_["layer_action"] = la.name if la else None
    c_["layer_keys"] = LAY.n_keys(C); c_["blend_during"] = arm.animation_data.action_blend_type
    c_["generated_keys_in_animator_action"] = sum(1 for v in mid_dump.values() for (_, ty) in v.values() if ty == 'GENERATED')
    # hold
    at(FA); place = Pw()[jt].copy(); whole = []; quarter = []; quarter_log = []
    for f in range(FA, FB):
        at(f); whole.append(mm(Pw()[jt], place))
        for s in (0.25, 0.5, 0.75):
            if f + s < FB: at(f, s); q_ = mm(Pw()[jt], place); quarter.append(q_); quarter_log.append((f, s, q_))
    c_["quarter_over_1mm"] = [(f + sb, round(x, 1)) for (f, sb, x) in quarter_log if x > 1.0]
    c_["hold_whole_max_mm"] = round(max(whole), 3); c_["hold_quarter_max_mm"] = round(max(quarter), 3); c_["hold_whole_per_frame_mm"] = [round(x, 3) for x in whole]
    c_["existing_hold_after_switch_mm"] = [hold_of(cc) for cc in busy]
    # removal
    at(FA)
    n_del = 0; t = time.perf_counter()
    for cc in [cc for cc in E.read() if cc["jn"] == tipn and abs(cc["a"] - FA) < 1e-6]:
        V60.delete_contact(C, cc); n_del += 1
    c_["contact_curves_after_removal"] = cprops()
    c_["delete_s"] = round(time.perf_counter() - t, 3); c_["deleted"] = n_del
    c_["existing_hold_after_removal_mm"] = [hold_of(cc) for cc in busy]
    pos_after = snap_pos(); c_["existing_joint_shift_mm_by_frame"] = {k: round(mm(pos_after[k], pos_before[k]), 1) for k in pos_before if mm(pos_after[k], pos_before[k]) > 0.5}
    c_["loose_after_removal"] = {str(k): v for k, v in getattr(E, "loose", {}).items()}
    if os.environ.get("AFTER_REBUILD") == "1":
        t = time.perf_counter(); V60.rebuild_all(C); c_["rebuild_after_removal_s"] = round(time.perf_counter() - t, 3); c_["existing_hold_after_removal_then_rebuild_mm"] = [hold_of(cc) for cc in busy]
    c_["contacts_left_for_joint"] = len([cc for cc in E.read() if cc["jn"] == tipn])
    tr, st, la = LAY.layer_parts(C); c_["track_gone"] = tr is None
    names_left = [a.name for a in bpy.data.actions if "Puppet Contacts" in a.name]
    c_["puppet_actions_in_data_after"] = [(a.name, a.users, a.use_fake_user) for a in bpy.data.actions if "Puppet Contacts" in a.name]
    c_["layer_action_gone"] = len(names_left) == 0 if not c_["layer_before"] else None
    c_["blend_after"] = arm.animation_data.action_blend_type; c_["blend_restored"] = (c_["blend_after"] == blend0)
    c_["actions_new_after"] = sorted({a.name for a in bpy.data.actions} - acts0); c_["nla_tracks_after"] = [t_.name for t_ in arm.animation_data.nla_tracks]
    post = dump()
    # ---- curve diff
    rows = []; keys_ = set(pre) | set(post)
    import re
    def bone_of(dp):
        mm_ = re.match(r'^pose\.bones\["(.+?)"\]\.(.*)$', dp[0]); return (mm_.group(1), mm_.group(2)) if mm_ else ("<object>", dp[0])
    for k in sorted(keys_, key=lambda k: (k[0], k[1])):
        a = pre.get(k, {}); b = post.get(k, {}); bn, ch = bone_of(k)
        for fr in sorted(set(a) | set(b)):
            if fr in a and fr not in b: rows.append(dict(kind="REMOVED", bone=bn, channel="%s[%d]" % (ch, k[1]), frame=fr, old=a[fr][0], new=None, old_type=a[fr][1], new_type=None))
            elif fr in b and fr not in a: rows.append(dict(kind="ADDED", bone=bn, channel="%s[%d]" % (ch, k[1]), frame=fr, old=None, new=b[fr][0], old_type=None, new_type=b[fr][1]))
            elif abs(a[fr][0] - b[fr][0]) > 1e-6 or a[fr][1] != b[fr][1]: rows.append(dict(kind="CHANGED", bone=bn, channel="%s[%d]" % (ch, k[1]), frame=fr, old=a[fr][0], new=b[fr][0], old_type=a[fr][1], new_type=b[fr][1]))
    for r in rows:
        if r["kind"] == "ADDED" and r["frame"] in (FA, FB) and r["new_type"] == "EXTREME" and r["bone"] != rt: r["cause"] = "switch: seen-pose EXTREME key"
        elif r["bone"] == rt and r["frame"] == FB and r["kind"] == "ADDED": r["cause"] = "my own root key (animator move at 12)"
        elif r["kind"] == "ADDED" and r["frame"] in (FA, FB) and r["bone"] == rt and r["new_type"] == "EXTREME": r["cause"] = "switch: seen-pose EXTREME key (on the root control, in the joint's chain)"
        else: r["cause"] = "OTHER"
    rk2 = {k: v[float(FB)] for k, v in post.items() if k in rk and float(FB) in v}
    c_["root_key_at_12"] = dict(types_inserted=sorted({v[1] for v in rk.values()}), types_after=sorted({v[1] for v in rk2.values()}), channels=len(rk),
        value_changed=[("%s[%d]" % (k[0], k[1]), rk[k][0], rk2[k][0]) for k in rk if k in rk2 and abs(rk[k][0] - rk2[k][0]) > 1e-6])
    c_["curve_diff_total"] = len(rows); c_["pre_key_count"] = prekeys; c_["post_key_count"] = sum(len(v) for v in post.values())
    cause = {}
    for r in rows: cause[r["cause"]] = cause.get(r["cause"], 0) + 1
    c_["curve_diff_by_cause"] = cause
    c_["curve_diff_other"] = [r for r in rows if r["cause"] == "OTHER"]
    c_["curve_diff_by_bone_frame_type"] = {}
    for r in rows:
        kk = "%s|%s|%s|%s" % (r["cause"], r["frame"], r["kind"], r["new_type"] or r["old_type"]); c_["curve_diff_by_bone_frame_type"][kk] = c_["curve_diff_by_bone_frame_type"].get(kk, 0) + 1
    c_["curve_diff_bones_switch"] = sorted({r["bone"] for r in rows if r["cause"].startswith("switch")})
    # contact property curves left?
    c_["contact_prop_curves_left"] = [k[0] for k in post if '["contact' in k[0] or '["lock_' in k[0]]
    json.dump(rows, open(os.path.join(OUT, "curve_diff_%s.json" % TAG), "w"), indent=1)
    # playback sanity: the joint after removal at frames 3..11 vs. before the contact ("pre" place)
    # ---- save the file after removal, list actions saved
    sp = os.path.join(TMP, "after_removal.blend"); bpy.ops.wm.save_as_mainfile(filepath=sp, copy=True)
    with bpy.data.libraries.load(sp) as (df, dt): saved_actions = list(df.actions)
    c_["saved_actions"] = saved_actions; c_["orphan_puppet_actions_after_reload"] = [a for a in saved_actions if "Puppet Contacts" in a]
except Exception:
    err("contact")

json.dump(RES, open(os.path.join(OUT, "rig_%s.json" % TAG), "w"), indent=1, default=str)
print("RIGRUN DONE", json.dumps({k: v for k, v in RES.items() if k != "contact"}, default=str)[:3000])
print("RIGRUN CONTACT", json.dumps({k: v for k, v in c_.items() if k not in ("curve_diff_other", "hold_whole_per_frame_mm")}, default=str)[:4000])
