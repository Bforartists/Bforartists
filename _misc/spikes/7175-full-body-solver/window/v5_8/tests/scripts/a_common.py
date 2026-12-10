"""v5.7 review, Feature A (reviewer's own): shared helpers.
- init(kind, code, out): the window edition's Core on the open blend (plain / rigify through r_r5.init, a variety rig through its launch file the way window_setup.prepare does headless).
- Cam: a pinhole camera like the default 3D view (50 mm lens, 1400 x 900 region, the character fills 75 % of the height, yaw / pitch around it): pixel -> ray, point -> pixel.
- wdrag(): a SURFACE drag (or a joint drag) driven with the window clock (mouse events every 16.7 ms on a real clock, step at once if > 4 ms since the last call ended, else the 8 ms timer,
  settle while pending after 30 ms quiet, polish while not tight) with hand-like mouse paths (copied from rvw.py: min-jerk, noise, overshoot, correction). The target of every step is what
  PUPPET_OT_drag._process computes: the mouse ray met with the plane through the touched point, perpendicular to the view; the mode can change at given events (Ctrl / R pressed:
  the window sets pending and solves the SAME mouse point again at the next tick).
Every shown frame: the evaluated rig (all joints), pins, the mouse."""
import sys, os, json, math, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
import numpy as np
import bpy
from mathutils import Vector

EV_MS, TICK_MS, QUIET_MS, COAL_MS = 16.7, 8.0, 30.0, 4.0
G = {}
LAUNCH = dict(quad=(__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/quadruped/review/launch_auto2.json"), tube=(__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/launch_T12_review.json"),
              mixamo=(__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/mixamo/launch.json"), cloudrig=(__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/cloudrig/launch.json"),
              arp=(__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/arp/launch.json"), rigcreator=(__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/rigcreator/launch.json"))


def log(*a): print(*a, flush=True)


def init(kind, code, out, map_edit=None, before=None):
    """map_edit(map dict) -> map dict: change the map (e.g. its meshes) before the Core is built. before(): scene changes before the Core is built"""
    code = code.replace("\\", "/")
    if code not in sys.path: sys.path.insert(0, code)
    os.makedirs(out, exist_ok=True); tmp = os.environ.get("TEMP", out)
    if before: before()
    import puppet_window as PW, puppet_v57 as V57
    if kind in ("plain", "rigify"):
        import r_r5 as r5
        if map_edit is not None:
            if kind == "plain":
                import automap as plain5
                arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
                m = map_edit(plain5.auto_map(arm, meshes))
            else:
                m = map_edit(json.load(open(os.path.join(code, "maps", "rigify__biped_light__readorg.json"))))
            mp = os.path.join(tmp, "map_edit_%d.json" % os.getpid()); json.dump(m, open(mp, "w"), indent=1)
            if kind == "plain":   # r5 builds the plain map itself: give it ours
                import automap as plain5; _am = plain5.auto_map; plain5.auto_map = lambda *a, **k: m
            else: os.environ["MAPFILE"] = mp
        g = r5.init(code, kind, out, register=True)
        G.update(g); G["r5"] = r5
    else:
        L = json.load(open(LAUNCH[kind], encoding="utf-8")); m = json.load(open(L["map"]))
        if L.get("armature") and m.get("armature") != L["armature"]: m["armature"] = L["armature"]
        if map_edit is not None: m = map_edit(m)
        mp = os.path.join(tmp, "map_%s_%d.json" % (kind, os.getpid())); json.dump(m, open(mp, "w"))
        arm = bpy.data.objects[m["armature"]]; bpy.context.view_layer.objects.active = arm
        if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
        PW.register(mp, tmp, mode="keep", solver="PUPPET"); C = PW.CORE
        if L.get("fk_start"): C.R.reset_pose("fk"); C.R.vl.update()
        C.init_snap = C.snap_all(); C.save_pins()
        G.update(C=C, R=C.R, S=C.R.S, PW=PW, KIND=kind, OUT=out, MAP=mp, CODE=code, J={}, CT={}, Mo=np.array(C.R.ob.matrix_world)[:3, :3])
        import r_r5 as r5; r5.G.update(G); G["r5"] = r5
    G["V57"] = V57; G["PW"].puppet_tool_now = lambda: True; G["PW"]._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
    return G


def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


def rigP():
    R = G["R"]; R.rebind(); return R.to_world(R.joint_world()[0].copy())


def rigPD():
    R = G["R"]; R.rebind(); P, D = R.joint_world(); return R.to_world(P.copy()), D.copy()


class Cam:
    """pinhole camera of a 3D view: yaw around the character's up axis from its front, pitch up/down, the character's height fills `fill` of the region height"""
    def __init__(self, yaw=28.0, pitch=6.0, fill=0.75, W=1400, H=900, lens=50.0, center=None, height=None):
        R = G["R"]; up = unit(R.up); fwd = unit(R.fwd); lat = np.cross(up, fwd)
        y, p = math.radians(yaw), math.radians(pitch)
        back = fwd * math.cos(y) + lat * math.sin(y); back = unit(back * math.cos(p) + up * math.sin(p))     # from the character towards the camera
        P = rigP(); c = P.mean(0) if center is None else np.asarray(center, float); h = float(R.height_world) if height is None else height
        self.W, self.H = W, H; self.f = (W / 2) / math.tan(math.atan(36.0 / (2 * lens)))
        self.dist = self.f * h / (fill * H); self.pos = c + back * self.dist; self.fw = -back; self.rt = unit(np.cross(self.fw, up)); self.up = np.cross(self.rt, self.fw)
        self.view = self.fw.copy()

    def ray(self, x, y):
        d = self.fw * self.f + self.rt * (x - self.W / 2) + self.up * (y - self.H / 2); return self.pos.copy(), unit(d)

    def px(self, X):
        X = np.atleast_2d(np.asarray(X, float)) - self.pos; z = X @ self.fw
        return np.stack([self.W / 2 + self.f * (X @ self.rt) / z, self.H / 2 + self.f * (X @ self.up) / z], 1)

    def plane_hit(self, x, y, co, no):
        o, d = self.ray(x, y); den = float(d @ no)
        if abs(den) < 1e-9: return None
        t = float((np.asarray(co) - o) @ no) / den; return o + d * t


def minjerk(n): t = np.linspace(0, 1, n + 1)[1:]; return 10 * t ** 3 - 15 * t ** 4 + 6 * t ** 5


def px_path(a, b, rng, vpk_px=(8.0, 15.0), noise_px=(0.8, 2.0), overshoot=True, hold_ms=250):
    """hand-like mouse path in pixels (rvw.py segment(): min-jerk speed, a peak speed of 8-15 px per event, wobble, overshoot 5-12 % and a slow correction).
    returns [("mv", (x, y)), ("pause", ms), ...]"""
    a = np.asarray(a, float); b = np.asarray(b, float); ev = []
    def seg(p, q, vpk, noise):
        D = float(np.linalg.norm(q - p))
        if D < 1e-6: return []
        n = max(2, int(math.ceil(1.875 * D / vpk))); s = minjerk(n); dv = (q - p) / D; nv = np.array([-dv[1], dv[0]])
        w = np.cumsum(rng.normal(size=n)); w -= np.linspace(0, 1, n) * w[-1]; w /= max(np.abs(w).max(), 1e-9)
        pts = p[None] + s[:, None] * (q - p)[None] + (np.sin(np.pi * s) * noise * w)[:, None] * nv[None] + rng.normal(size=(n, 2)) * 0.25 * np.sin(np.pi * s)[:, None]
        pts[-1] = q; return [("mv", x.copy()) for x in pts]
    D = float(np.linalg.norm(b - a))
    if D < 1e-9: return [("pause", hold_ms)]
    vpk = rng.uniform(*vpk_px)
    if overshoot and D > 20:
        dv = (b - a) / D; o = float(np.clip(rng.uniform(0.05, 0.12) * D, 2.0, 30.0)); bo = b + dv * o + np.array([-dv[1], dv[0]]) * rng.uniform(-0.3, 0.3) * o
        ev += seg(a, bo, vpk, rng.uniform(*noise_px)) + [("pause", 120)] + seg(bo, b, rng.uniform(2.0, 4.0), 0.3) + [("pause", hold_ms)]
    else: ev += seg(a, b, vpk, rng.uniform(*noise_px)) + [("pause", hold_ms)]
    return ev


def section_pixel(cam, J, t_along=0.45, wmin=0.5, skip=0):
    """a pixel whose ray hits the skin of the section of joint J (the pick says J), about t_along of the way from J along its bone, facing the camera"""
    C = G["C"]; R = G["R"]; S = G["S"]; V57 = G["V57"]; sk = C.skin; sk.refresh(force=True)
    P = rigP(); m_ = V57.main_child(S, J); a = P[J]; b = P[m_] if m_ is not None else P[J] + unit(R.up) * 0.1; L = b - a; ll = float(L @ L); cands = []
    for it in sk.items:
        w = it["Wj"][:, J]; msk = (w > wmin) & (it["Wj"].argmax(1) == J)
        if not msk.any(): continue
        ix = np.nonzero(msk)[0]; X = C.skin.world_pts(it, ix); N = C.skin.world_nrm(it, ix); face = N @ (-cam.view); t = ((X - a) @ L) / ll
        sc = face - 3.0 * np.abs(t - t_along)
        for k in np.argsort(-sc)[:80]: cands.append(X[k])
    n = 0
    for X in cands:
        x, y = cam.px(X)[0]; o, v = cam.ray(x, y); h = C.skin_ray(o, v)
        if h is not None and h["joint"] == J:
            if n >= skip: return (float(x), float(y)), h
            n += 1
    return None, None


def pin_places():
    C = G["C"]; R = G["R"]; S = G["S"]
    return {S.idx[jn]: R.to_world(np.array(st["loc"], float)) for jn, st in C.pins.items() if st["loc"] is not None}


def wdrag(cam, start_px, events, surface=True, mode_at=None, mode0="auto", J_force=None, autokey=False, cancel=False, finish=True, rng=None):
    """one drag with the window's operator logic and clock. start_px: press pixel. events: px_path() list. mode_at: {event index: mode} (Ctrl / R pressed or released at that event: the window
    solves the same mouse point again at the next tick). surface False: the press is a joint drag of the nearest dot (as PICK_PX). Returns measurements."""
    C = G["C"]; R = G["R"]; S = G["S"]; V57 = G["V57"]; PW = G["PW"]
    x0, y0 = start_px; o, v = cam.ray(x0, y0); P0, D0 = rigPD(); pins0 = pin_places(); surf = None; info = {}
    if surface:
        hit = C.skin_ray(o, v)
        if hit is None or hit["joint"] is None: return dict(error="no section under the press", hit=None if hit is None else "joint None")
        J = hit["joint"] if J_force is None else J_force
        plan = V57.plan_surface(S, C.joint_positions(), J, hit["hit"], mode0, **({"grab_ok": True} if os.environ.get("GRAB_OK", "1") == "1" else {})); j = plan["dj"]     # as PUPPET_OT_drag.invoke: P = C.joint_positions() (scene units)
        surf = dict(J=J, hit=hit["hit"], view=cam.view.copy(), plan=plan, mode=mode0); info.update(section=S.names[J], plan_kind=plan["kind"], dj=S.names[j], lever=S.names[plan["lever"]] if plan.get("lever") is not None else None)
    else:
        scr = cam.px(rigP()); dd = np.linalg.norm(scr - np.array([x0, y0]), axis=1); j = int(np.argmin(dd)); info.update(dj=S.names[j], press_px_from_dot=float(dd[j]))
    t_press = time.perf_counter(); d = C.begin_drag(j, surf=surf); press_ms = (time.perf_counter() - t_press) * 1e3
    if surface: pj = np.asarray(surf["hit"], float); off_solver = R.to_world(d.offP[surf["J"]])
    else: pj = R.to_world(d.pose0.P[j])
    plane_co, plane_no = pj.copy(), cam.view.copy(); t0 = cam.plane_hit(x0, y0, plane_co, plane_no); offset = (pj - t0) if (t0 is not None and not surface) else np.zeros(3)
    tl = []; t = 0.0; mode_ev = {}
    for k, e in enumerate(events):
        if e[0] == "mv": tl.append((t, np.asarray(e[1], float))); t += EV_MS
        elif e[0] == "pause": t += float(e[1])
        if mode_at and k in mode_at: mode_ev[len(tl) - 1] = (t, mode_at[k])
    t_release = t
    fr = dict(kind=[], ms=[], step=[], mouse_mm=[], slip=[], angle=[], mode=[], P=[P0])
    st = dict(clock=0.0, last_end=-1e9, last_start=-1e9, last_mouse=-1e9, mpend=False, latest=np.array([x0, y0], float), latest_k=-1, solved_k=-1, mode=mode0, prev_tgt=None, switch_frames=[])
    def target():
        hp = cam.plane_hit(st["latest"][0], st["latest"][1], plane_co, plane_no)
        tgt = hp + offset if not surface else hp; far = float(np.linalg.norm(tgt - pj)); lim = 2.5 * R.height_world
        if far > lim: tgt = pj + (tgt - pj) * (lim / far)
        return tgt
    def call(kind):
        t0c = st["clock"]; tt = time.perf_counter(); res = None
        if kind == "step":
            tgt = target()
            if surface: res, _ = d.surface_move(tgt + off_solver, st["mode"])
            else: d.move(tgt)
        elif kind == "settle": d.settle()
        else: d.polish()
        ms = (time.perf_counter() - tt) * 1e3; st["clock"] += ms; st["last_start"] = t0c; st["last_end"] = st["clock"]
        P = rigP(); fr["kind"].append(kind); fr["ms"].append(ms); fr["step"].append(np.linalg.norm(P - fr["P"][-1], axis=1) * 1e3); fr["P"].append(P)
        if kind == "step":
            tgt = target(); fr["mouse_mm"].append(0.0 if st["prev_tgt"] is None else float(np.linalg.norm(tgt - st["prev_tgt"]) * 1e3)); st["prev_tgt"] = tgt; st["last_mouse"] = t0c; st["solved_k"] = st["latest_k"]; st["mpend"] = False
        else: fr["mouse_mm"].append(0.0)
        pp_ = pin_places(); fr["slip"].append(max([float(np.linalg.norm(P[q] - pp_[q]) * 1e3) for q in pp_ if q != j], default=0.0))
        fr["angle"].append(None if res is None else res["angle_deg"]); fr["mode"].append(st["mode"])
    st["prev_tgt"] = target()
    i = 0; n = len(tl); next_tick = TICK_MS
    while True:
        te = tl[i][0] if i < n else None
        if te is not None and te <= next_tick:
            st["clock"] = max(st["clock"], te); st["latest"] = tl[i][1]; st["latest_k"] = i; st["mpend"] = True
            if (i - 1) in mode_ev: pass
            i += 1
            if st["clock"] - st["last_end"] > COAL_MS: call("step")
            if (i - 1) in mode_ev:                      # the key event comes right after this mouse event: pending, the same mouse point is solved again at the next tick
                st["mode"] = mode_ev[i - 1][1]; st["mpend"] = True; st["switch_frames"].append(len(fr["kind"]))
        else:
            if te is None and next_tick > t_release: break
            st["clock"] = max(st["clock"], next_tick); next_tick = st["clock"] + TICK_MS
            if st["mpend"]: call("step")
            elif st["clock"] - st["last_start"] >= QUIET_MS:
                if d.pending: call("settle")
                elif not d.is_tight and st["clock"] - st["last_mouse"] >= QUIET_MS: call("polish")
    if st["mpend"] or st["solved_k"] != st["latest_k"]: call("step")
    res = None; k0 = R.count_keys()
    if cancel: d.cancel()
    elif finish: res = d.finish(autokey, bpy.context.scene.frame_current)
    C.end_drag(); P1, D1 = rigPD()
    steps = np.array(fr["step"]) if fr["step"] else np.zeros((0, S.N)); mm = np.array(fr["mouse_mm"])
    pops = []
    for k in range(len(fr["kind"])):
        jm = float(steps[k].max()); m = mm[k]
        nb = max([float(steps[q].max()) for q in (k - 1, k + 1) if 0 <= q < len(steps)] + [3.0])
        if fr["kind"][k] == "step" and m <= 50 and jm > max(5 * m, 15.0) and jm > 3 * nb: pops.append(dict(f=k, mm=round(jm, 1), joint=S.names[int(steps[k].argmax())], mouse_mm=round(m, 1)))
        elif fr["kind"][k] != "step" and jm > 15.0 and jm > 3 * nb: pops.append(dict(f=k, kind=fr["kind"][k], mm=round(jm, 1), joint=S.names[int(steps[k].argmax())]))
    sw = []
    for f in st["switch_frames"]:
        if f < len(fr["kind"]):
            sw.append(dict(frame=f, mode=fr["mode"][f], jump_mm=round(float(steps[f].max()), 2), joint=S.names[int(steps[f].argmax())], before_mm=round(float(steps[f - 1].max()), 2) if f > 0 else None,
                           after_mm=round(float(steps[f + 1].max()), 2) if f + 1 < len(steps) else None, angle_before=fr["angle"][f - 1] if f > 0 else None, angle_at=fr["angle"][f]))
    stp = [fr["ms"][k] for k in range(len(fr["kind"])) if fr["kind"][k] == "step"]
    first = steps[0] if len(steps) else np.zeros(S.N)
    out = dict(info, press_ms=round(press_ms, 2), events=len(tl), calls=len(fr["kind"]), steps=len(stp), step_ms_median=round(float(np.median(stp)), 2) if stp else None, step_ms_max=round(max(stp), 2) if stp else None,
               first_frame_max_mm=round(float(first.max()), 2), first_frame_joint=S.names[int(first.argmax())], first_mouse_mm=round(float(mm[0]), 2) if len(mm) else None,
               total_moved_mm={S.names[q]: round(float(np.linalg.norm(P1[q] - P0[q]) * 1e3), 1) for q in range(S.N)}, max_moved_mm=round(float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3), 2),
               slip_worst_mm=round(max(fr["slip"], default=0.0), 2), pin_moved_vs_press_mm={S.names[q]: round(float(np.linalg.norm(P1[q] - pins0[q]) * 1e3), 2) for q in pins0},
               pops=len(pops), pop_list=pops[:5], switches=sw, angle_last=fr["angle"][-1] if fr["angle"] else None, angles=[round(a, 2) for a in fr["angle"] if a is not None][-3:],
               result=None if res is None else {k: v for k, v in res.items() if isinstance(v, (int, float, str, bool))}, keys_added=R.count_keys() - k0 if False else None)
    out["_P0"], out["_D0"], out["_P1"], out["_D1"], out["_frames"] = P0, D0, P1, D1, fr["P"]
    return out


def clean(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}


def dumpj(name, obj):
    def conv(o):
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.bool_,)): return bool(o)
        return str(o)
    json.dump(obj, open(os.path.join(G["OUT"], name), "w"), indent=1, default=conv)


def twist_deg(J, Da, Db): return G["V57"].twist_about_axis_deg(G["S"], Da[J], Db[J], J)


def rot_deg(Da, Db): Rm = Db @ Da.T; return math.degrees(math.acos(max(-1, min(1, (np.trace(Rm) - 1) / 2))))


def channels():
    R = G["R"]; R.rebind(); out = []
    for p in R.pb: out += list(p.location) + list(p.rotation_quaternion) + list(p.rotation_euler) + list(p.rotation_axis_angle) + list(p.scale)
    for b, pr in R.switches: out.append(float(R.pb[b][pr]))
    return np.array(out, float)
