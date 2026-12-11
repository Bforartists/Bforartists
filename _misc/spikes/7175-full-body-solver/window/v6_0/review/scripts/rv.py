"""REVIEW v6.0 window: own harness (not the builder's h60). Emulates the window's calls headless.
init(kind) with kind in plain | rigify | tentacle | steps | <path to a map json>. Env PUPPET_CODE = code dir under test (default: the delivered code)."""
import sys, os, json, math, time, re
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/code")).replace("\\", "/")
if CODE not in sys.path: sys.path.insert(0, CODE)
import numpy as np, bpy
from mathutils import Matrix, Vector, Quaternion
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/puppet-round")
MAPS = dict(tentacle=W + "/variety/tube/review/maps/T12__tilt30.json", rigify=CODE + "/maps/rigify__biped_light__readorg.json")
G = {}


def log(*a):
    print("RV", *a, flush=True)


def init(kind, out, tool=True):
    import puppet as pp, puppet_window as PW, puppet_v57 as V57, puppet_v60 as V60, puppet_v60_layer as LAY, puppet_v60_build as B, puppet_v60_ik as IKM
    os.makedirs(out, exist_ok=True); tmp = os.environ.get("TEMP", out)
    if kind in ("plain", "steps"):
        import automap
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
        meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' and md.object == arm for md in o.modifiers)] or [o.name for o in bpy.data.objects if o.type == 'MESH']
        m = automap.auto_map(arm, meshes); mp = os.path.join(tmp, "auto_map_%d.json" % os.getpid()); json.dump(m, open(mp, "w"), indent=1)
    elif kind in MAPS: mp = MAPS[kind]
    else: mp = kind
    arm = bpy.data.objects[json.load(open(mp))["armature"]]
    for o in bpy.context.view_layer.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True)
    if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
    bpy.context.scene.tool_settings.use_keyframe_insert_auto = False
    PW.register(mp, tmp, mode="keep", solver="PUPPET")
    C = PW.CORE; R = C.R
    if kind == "rigify": R.reset_pose("fk"); R.vl.update()
    C.init_snap = C.snap_all(); C.save_pins()
    G.update(pp=pp, PW=PW, V57=V57, V60=V60, LAY=LAY, B=B, IKM=IKM, C=C, R=R, S=R.S, E=C.contacts, OUT=out, MAP=mp, arm=arm, arm_name=arm.name)
    TOOL[0] = tool; PW.puppet_tool_now = lambda: TOOL[0]
    PW.tool_sync()
    return G


TOOL = [True]


def enter(): TOOL[0] = True; G["PW"].tool_sync()          # the 0.2 s timer sees the tool chosen again


def leave(): TOOL[0] = False; G["PW"].tool_sync()


def sc(): return bpy.context.scene


def at(f, sub=0.0):
    sc().frame_set(int(math.floor(f)), subframe=float(sub if sub else f - math.floor(f))); G["R"].rebind(); G["R"].vl.update()


def autokey(on): sc().tool_settings.use_keyframe_insert_auto = bool(on)


def Pw():
    R = G["R"]; R.rebind(); return R.to_world(R.joint_world()[0]).copy()


def jidx(jn): return G["S"].idx[jn]


def mm(a, b): return float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3)


def rest(d):
    n = 0
    while d.pending and n < 400: d.settle(); n += 1
    m = 0
    while not d.is_tight and not d.pending and m < 300: d.polish(); m += 1


def drag(jn, delta, n=10, ak=True, ctrl_surface=None):
    """window pattern: begin_drag, one move per mouse step, settle / polish, finish(autokey, frame), end_drag. Returns (result, seconds of finish incl. write-down)"""
    C = G["C"]; R = G["R"]; j = jidx(jn); d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); delta = np.asarray(delta, float)
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); d.move(p0 + delta * t)
    rest(d); t0 = time.perf_counter(); res = d.finish(ak, sc().frame_current); dt = time.perf_counter() - t0; C.end_drag(); return res, dt


def toggle(jn, what="PIN_LOC"):
    """PUPPET_OT_toggle.execute: C.toggle + say. Returns (text, seconds)"""
    t0 = time.perf_counter(); txt = G["C"].toggle(jn, what); return txt, time.perf_counter() - t0


def key_all(f, controls=None):
    R = G["R"]; R.rebind(); controls = controls or [it[0] for it in R.plan(G["C"].mode)]
    R.pending_key_filter = None; R.key_controls(controls, f, switch_props=False)


def key_bone(ctrl, f, kt='KEYFRAME'):
    pb = G["R"].pb[ctrl]
    for dp in ("location", {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb.rotation_mode, "rotation_euler"), "scale"):
        pb.keyframe_insert(data_path=dp, frame=f, group=ctrl, keytype=kt)


def move_ctrl(ctrl, world_vec):
    R = G["R"]; Mo = np.array(R.ob.matrix_world)[:3, :3]; pb = R.pb[ctrl]
    PM = np.array(pb.matrix)[:3, :3]; Bm = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(Bm / np.linalg.norm(Bm, axis=0))
    loc_dir = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_vec, float)
    pb.location = tuple(np.array(pb.location) + loc_dir * (1.0 / np.cbrt(abs(np.linalg.det(Mo))))); R.vl.update()


def rot_ctrl(ctrl, axis_local, deg):
    pb = G["R"].pb[ctrl]; pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, Vector(axis_local)); G["R"].vl.update()


# ---------------------------------------------------------------- state dumps
def arm():
    G["arm"] = bpy.data.objects[G["arm_name"]]; return G["arm"]     # fresh after an undo (the old reference is invalid)


def action():
    ad = arm().animation_data; return ad.action if ad else None


def fcurves_of(act, slot=None):
    out = []
    if act is None: return out
    for lay in act.layers:
        for st in lay.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out


def adump(act=None):
    """{(dp, i): {frame: (value, type, hl_y, hr_y, interp)}} of the animator's active action"""
    act = act or action(); out = {}
    for fc in fcurves_of(act):
        out[(fc.data_path, fc.array_index)] = {round(k.co.x, 4): (k.co.y, k.type, k.handle_left[1], k.handle_right[1], k.interpolation, k.handle_left[0], k.handle_right[0]) for k in fc.keyframe_points}
    return out


def adiff(a, b, tol=1e-6):
    """rows of what differs between two dumps"""
    rows = []
    for k in sorted(set(a) | set(b)):
        A = a.get(k, {}); Bb = b.get(k, {})
        for fr in sorted(set(A) | set(Bb)):
            if fr not in Bb: rows.append(("REMOVED", k[0], k[1], fr, A[fr][0], None, A[fr][1], None))
            elif fr not in A: rows.append(("ADDED", k[0], k[1], fr, None, Bb[fr][0], None, Bb[fr][1]))
            else:
                p, q = A[fr], Bb[fr]
                if abs(p[0] - q[0]) > tol or p[1] != q[1]: rows.append(("VALUE", k[0], k[1], fr, p[0], q[0], p[1], q[1]))
                elif abs(p[2] - q[2]) > 1e-5 or abs(p[3] - q[3]) > 1e-5 or p[4] != q[4]: rows.append(("HANDLE", k[0], k[1], fr, p[2], q[2], p[1], q[1]))
    return rows


def count_types(d=None):
    d = adump() if d is None else d; out = {}
    for (dp, i), ks in d.items():
        isc = '["contact' in dp or '["lock_' in dp
        for fr, v in ks.items():
            k = ("contact-prop " if isc else "") + v[1]; out[k] = out.get(k, 0) + 1
    return out


def layer_state():
    LAY = G["LAY"]; C = G["C"]; tr, st, act = LAY.layer_parts(C); ad = G["arm"].animation_data
    return dict(track=tr is not None, mute=(tr.mute if tr else None), strip=(st.name if st else None), action=(act.name if act else None), keys=LAY.n_keys(C),
                blend=(ad.action_blend_type if ad else None), tracks=[t.name for t in ad.nla_tracks] if ad else [],
                puppet_actions=[(a.name, a.users, a.use_fake_user) for a in bpy.data.actions if "Puppet Contacts" in a.name])


def ldump():
    LAY = G["LAY"]; cb = LAY.cb_of(G["C"])
    if cb is None: return {}
    return {(fc.data_path, fc.array_index): {round(k.co.x, 4): k.co.y for k in fc.keyframe_points} for fc in cb.fcurves}


def ldiff(a, b, tol=1e-7):
    n = 0
    for k in set(a) | set(b):
        A = a.get(k, {}); Bb = b.get(k, {})
        for fr in set(A) | set(Bb):
            if fr not in A or fr not in Bb or abs(A[fr] - Bb[fr]) > tol: n += 1
    return n


def series(frames):
    out = {}
    for f in frames: at(f); out[f] = Pw()
    return out


def bonemats(frames, props=True):
    """per frame: {bone: 4x4 pose matrix} and {bone|prop: value} of every pose bone, evaluated"""
    R = G["R"]; out = {}
    for f in frames:
        at(f); M = {}; P = {}
        for pb in arm().pose.bones:
            M[pb.name] = np.array(pb.matrix)
            if props:
                for k in pb.keys():
                    v = pb[k]
                    if isinstance(v, (int, float, bool)): P[pb.name + "|" + k] = float(v)
        out[f] = (M, P)
    return out


def matdiff_split(A, Bm, skip_bones=()):
    """matdiff for the deform bones (what the mesh shows) and for every bone"""
    dfm = {b.name for b in arm().data.bones if b.use_deform}
    sub = lambda X: {f: ({b: m for b, m in X[f][0].items() if b in dfm}, X[f][1]) for f in X}
    return dict(deform=matdiff(sub(A), sub(Bm), skip_bones), all=matdiff(A, Bm, skip_bones))


def static_channels():
    """pose values of the pose bones that have no f-curve in the active action (they persist in the file as they are)"""
    have = {re.match(r'pose\.bones\["(.+?)"\]', fc.data_path).group(1) for fc in fcurves_of(action()) if fc.data_path.startswith("pose.bones")}
    out = {}
    for pb in arm().pose.bones:
        if pb.name in have: continue
        out[pb.name] = np.concatenate([np.array(pb.location), np.array(pb.rotation_quaternion), np.array(pb.rotation_euler), np.array(pb.scale)])
    return out


def matdiff(A, Bm, skip_bones=()):
    """(largest bone matrix translation diff mm, largest rotation diff deg, largest prop diff, worst bone, worst prop)"""
    wt = 0.0; wr = 0.0; wp = 0.0; wb = None; wpp = None
    for f in A:
        M1, P1 = A[f]; M2, P2 = Bm[f]
        for b in M1:
            if b in skip_bones: continue
            d = float(np.linalg.norm(M1[b][:3, 3] - M2[b][:3, 3]) * 1e3)
            r1 = M1[b][:3, :3]; r2 = M2[b][:3, :3]
            n1 = r1 / np.linalg.norm(r1, axis=0); n2 = r2 / np.linalg.norm(r2, axis=0)
            ang = math.degrees(2 * math.asin(min(1.0, float(np.linalg.norm(n1 - n2)) / (2 * math.sqrt(2)))))
            sd = float(np.abs(np.linalg.norm(r1, axis=0) - np.linalg.norm(r2, axis=0)).max())
            if d > wt: wt = d; wb = (b, f, "loc")
            if ang > wr: wr = ang; wb = wb if d >= ang else (b, f, "rot")
            if sd * 1000 > wt and sd > 1e-6: wb = (b, f, "scale %.4f" % sd)
        for k in set(P1) | set(P2):
            v = abs(P1.get(k, 0.0) - P2.get(k, 0.0)) if (k in P1 and k in P2) else 1e9
            if k.split("|")[1].startswith(("_puppet", "contact", "lock_")): continue
            if v > wp: wp = v; wpp = (k, f)
    return dict(loc_mm=round(wt, 4), rot_deg=round(wr, 4), prop=round(wp, 6), worst=wb, worst_prop=wpp)


def strip_addon():
    """playback without the add-on: every handler / timer / class unregistered and the tool's ID properties removed"""
    PW = G["PW"]; ob = arm()
    try: PW.unregister()
    except Exception as e: log("unregister", repr(e))
    for k in [k for k in ob.keys() if k.startswith("_puppet") or k.startswith("puppet")]: del ob[k]
    try: del bpy.types.WindowManager.puppet_w5
    except Exception: pass


def joint_hold(c, frames, plant=None):
    """max distance (mm) of the contact joint from its plant (the joint at frame a, evaluated now) over frames (floats)"""
    j = jidx(c["jn"])
    if plant is None: at(c["a"]); plant = Pw()[j].copy()
    w = 0.0; wf = None
    for f in frames:
        at(f); d = mm(Pw()[j], plant)
        if d > w: w, wf = d, f
    return round(w, 3), wf


def held_frames(c, quarter=True):
    e = c["e"]; fr = list(range(c["a"], e + 1))
    if quarter: fr += [f + s for f in range(c["a"], e) for s in (0.25, 0.5, 0.75)]
    return sorted(fr)


def dumpj(name, obj):
    def conv(o):
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.bool_,)): return bool(o)
        return str(o)
    json.dump(obj, open(os.path.join(G["OUT"], name), "w"), indent=1, default=conv)
