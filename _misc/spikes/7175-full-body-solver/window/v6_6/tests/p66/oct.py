"""V66 (item 1): the animator's octopus tentacle as a deterministic scene + the measurements. Uses the real operators puppet.toggle / puppet.pie_action (P and the context menu entries) and the window's own drag class (Core.begin_drag ... Drag.finish, what the modal puppet.drag calls), Auto key on.
Frames: 1 rest (base anchor on), 12 middle (t07) to the wall + contact on, 30 curl while attached, 36 contact off, 42 curl back, 46 base anchor off, 54 base moved back + anchor on again, 66 curl.
Import: import oct as O; G = O.setup(out)"""
import sys, os, json, math, random
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6")
for p in (W + "/tests/p60", W + "/tests/p66"):
    if p not in sys.path: sys.path.insert(0, p)
import numpy as np, bpy
import h60

G = h60.G
MID = "t07"; TIP = "t12.tip"; BASE = "t01"
WALL_Y = 0.5; PLANT = np.array([1.0, WALL_Y, 1.1])


def setup(out):
    h60.init("tube", out)
    import puppet_v61_live as LIVE
    G["LIVE"] = LIVE; C = G["C"]; R = G["R"]; sc = h60.sc(); sc.frame_start = 1; sc.frame_end = 70
    ob = R.ob; bpy.context.view_layer.objects.active = ob
    if ob.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
    if "Wall" not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=2.5, location=(1.0, WALL_Y, 1.1), rotation=(np.pi / 2, 0, 0)); w = bpy.context.active_object; w.name = "Wall"; w.display_type = 'WIRE'
        bpy.context.view_layer.objects.active = ob
    h60.autokey(True); C.pins = {}
    return G


def sync():
    """what the 0.2 s timer does after an edit"""
    C = G["C"]; G["LIVE"].sync(C)


def op_toggle(jn, f, what="PIN_LOC"):
    """P / O on the joint at frame f, through the real operator (Auto key stays as set); returns the status text"""
    h60.at(f); C = G["C"]; bpy.ops.ed.undo_push(message="oct")
    r = bpy.ops.puppet.toggle(what=what, joint=jn); sync(); return getattr(C, "msg", r)   # the status line the operator set


def op_pie(jn, f, what):
    h60.at(f); bpy.ops.ed.undo_push(message="oct"); bpy.ops.puppet.pie_action(what=what, joint=jn); sync(); return getattr(G["C"], "msg", "")


def drag(jn, delta_or_target, f, target=False, n=10):
    """a puppet drag with Auto key at frame f (the drag operator's body)"""
    h60.at(f); sync()
    if target: return h60.drag_to(jn, delta_or_target, n=n);
    return h60.drag(jn, delta_or_target, n=n)


def drag_cancel(jn, delta, f, n=6):
    """a drag that Esc cancels half way (Drag.cancel, as the modal operator does)"""
    h60.at(f); sync(); C = G["C"]; Rg = G["R"]; j = h60.jidx(jn); d = C.begin_drag(j); p0 = Rg.to_world(d.pose0.P[j]); delta = np.asarray(delta, float)
    for k in range(1, n + 1): d.move(p0 + delta * (k / n))
    d.cancel(); C.end_drag(); sync()


def build():
    """the animator's animation; returns the list of (frame, what)"""
    log = []; C = G["C"]
    h60.at(1); h60.key_all(1); log.append((1, "key_all"))
    op_toggle(BASE, 1); log.append((1, "base anchor on"))
    drag(MID, PLANT, 12, target=True); op_toggle(MID, 12); log.append((12, "mid to wall + on"))
    drag(TIP, np.array([-0.25, 0.30, 0.20]), 30); log.append((30, "curl while attached"))
    op_toggle(MID, 36); log.append((36, "mid off"))
    drag(TIP, np.array([-0.05, -0.15, -0.05]), 42); log.append((42, "curl back"))
    op_toggle(BASE, 46); log.append((46, "base off"))
    drag(BASE, np.array([-0.15, 0.0, 0.0]), 54); log.append((54, "base back"))
    op_toggle(BASE, 54); log.append((54, "base on"))
    drag(TIP, np.array([-0.15, 0.35, 0.15]), 66); log.append((66, "curl"))
    h60.at(1); sync(); return log


def contacts_text():
    G["C"].contacts._cl_key = None
    return sorted((c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in G["E"].read() if c["kind"] in ("loc", "rot"))


def pose_at(f, sub=0.0):
    sc = h60.sc(); sc.frame_set(int(f), subframe=sub); G["R"].rebind(); G["R"].vl.update(); return h60.Pw().copy()


def series(frames):
    return {f: pose_at(f) for f in frames}


def steps(P, frames, j):
    fs = sorted(frames); return {b: float(np.linalg.norm(P[b][j] - P[a][j]) * 1e3) for a, b in zip(fs[:-1], fs[1:])}


def jump_report(P, frames):
    """per joint (tip, mid, base): the largest frame to frame step (mm) and the largest spike (a step bigger than both its neighbours by this much)"""
    out = {}
    for nm, jn in (("tip", TIP), ("mid", MID), ("base", BASE)):
        st = steps(P, frames, h60.jidx(jn)); fs = sorted(st); mx = max(fs, key=lambda f: st[f])
        spike = 0.0; spf = None
        for i in range(1, len(fs) - 1):
            s = st[fs[i]] - max(st[fs[i - 1]], st[fs[i + 1]])
            if s > spike: spike, spf = s, fs[i]
        out[nm] = dict(max_step_mm=round(st[mx], 2), at=mx, spike_mm=round(spike, 2), spike_at=spf)
    return out


def slips(P):
    """contact slip (mm): the held joint's distance from its plant over the frames the contact holds"""
    E = G["E"]; out = []
    for c in E.holding():
        pl = E.plants.get(c.key())
        if pl is None: continue
        j = h60.jidx(c["jn"]); wp = G["R"].to_world(pl["loc"]) if c["kind"] == "loc" else None
        if wp is None: continue
        fr = [f for f in range(c["a"], c["e"] + 1) if f in P]
        out.append(dict(jn=c["jn"], a=c["a"], e=c["e"], b=c["b"], slip_max_mm=round(max(float(np.linalg.norm(P[f][j] - wp) * 1e3) for f in fr), 3) if fr else None,
                        by_frame={f: round(float(np.linalg.norm(P[f][j] - wp) * 1e3), 2) for f in fr}))
    return out


def bake_series(frames):
    """the same frames with the bake layer on (as File > Save writes it)"""
    LIVE = G["LIVE"]; C = G["C"]
    ok, b = LIVE.bake_blocking(C)
    if not ok: return None, b
    LIVE.save_pre()
    try:
        P = {}
        for f in frames: P[f] = pose_at(f)
    finally: LIVE.save_post()
    return P, b


def order_diff(P_ref, frames, seed=3):
    """pose difference (mm, max over joints) between visiting orders: forward (reference), backward, random, repeated random"""
    out = {}
    back = {f: pose_at(f) for f in reversed(frames)}; out["backward"] = max(float(np.linalg.norm(back[f] - P_ref[f], axis=1).max() * 1e3) for f in frames)
    for k in range(3):
        o = list(frames); random.Random(seed + k).shuffle(o); rr = {f: pose_at(f) for f in o}; out["random%d" % k] = max(float(np.linalg.norm(rr[f] - P_ref[f], axis=1).max() * 1e3) for f in frames)
    pb = {}
    for rep in range(2):
        for f in frames: pb[f] = pose_at(f)
    out["playback_2x"] = max(float(np.linalg.norm(pb[f] - P_ref[f], axis=1).max() * 1e3) for f in frames)
    return {k: round(v, 6) for k, v in out.items()}
