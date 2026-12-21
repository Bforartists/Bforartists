"""s7_diag.py - V611 (S7): diagnosis of "Ctrl rotate / Alt twist on the forearm turn only 0.2-0.6 deg on biped_light, biped_heavy, mixamo_light". Run alone with S7_ONLY=1 (s7.sh <rig>); it works on the polish code AND on v6_11_merged_base
(it only reads, it needs no code of the polish pass), so the same drag can be compared. For the Ctrl and the Alt drag it prints: the screen geometry (pivot = the forearm's joint, press point, bone direction), the angle of the forearm's control,
and which pose bones changed rotation at all (every control diffed). Two drags: the old one (60, -40 px) and one across the bone (perpendicular to the line pivot - press, 0.3 of its length). Prints `MT| S7 ...` lines."""
import bpy, os, math
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg


def _gen(PW, then):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; rname = bpy.context.object.name; tag = os.environ.get("MARRY_TAG", "rig")
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active
    rig = lambda: bpy.data.objects[rname]; SS = C.R.S; names = list(SS.names); H = float(C.R.height_world)
    def info(t): print("MT| S7", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=int(p[0]), y=int(p[1]), **m)
    def J(jn): C.dirty = True; return C.joint_positions()[SS.idx[jn]].copy()
    def wait(k=3):
        for _ in range(k): yield
    def look(p, dist):
        sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
        try:
            with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.redraw_timer(type='DRAW_WIN', iterations=1)
        except Exception: pass
    def skin_here(p):
        P = S["ops"].world.read(); d = np.linalg.norm(P - p, axis=1); c = np.argsort(d)[:60]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); return at(P[c[np.argmin(np.linalg.norm(P[c] - eye, axis=1))]])
    def settle(q, k=10):
        ev('MOUSEMOVE', 'NOTHING', (q[0] + 3, q[1] + 1)); yield from wait(2); ev('MOUSEMOVE', 'NOTHING', q); yield from wait(k)
    def reset():
        C.reset_pose(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; bpy.context.view_layer.update(); C.skin.invalidate(); S["stale"] = True
    isR = lambda x: ("Right" in x) or x.endswith("_R") or x.endswith(".R")
    handR = next((x for x in names if isR(x) and (x.endswith("RightHand") or x == "hand_R")), None); farmR = next((x for x in names if isR(x) and (x.endswith("RightForeArm") or x == "farm_R")), None)
    while not S.get("ready"): yield
    yield from wait(3)
    w_ = (r.x + 60, r.y + r.height // 2); ev('MOUSEMOVE', 'NOTHING', w_); yield from wait(2); ev('LEFTMOUSE', 'PRESS', w_); yield from wait(2); ev('LEFTMOUSE', 'RELEASE', w_); yield from wait(4)
    ctl = C.R.map["fk"].get(farmR, {}).get("control"); info("%s: forearm joint %s control %s, hand %s" % (tag, farmR, ctl, handR))
    def rots():
        out = {}
        for pb in rig().pose.bones:
            out[pb.name] = pb.rotation_quaternion.copy() if pb.rotation_mode == 'QUATERNION' else pb.rotation_euler.to_quaternion()
        return out
    def forearm_point(piv, hand):
        """a screen point whose skin hit belongs to the FOREARM section (the 'nearest to the eye' point of the old test can lie on the upper arm next to the elbow)"""
        best = None
        for f in (0.5, 0.4, 0.6, 0.3, 0.7):
            for off in (0, 6, -6, 12, -12):
                v = np.array([hand[0] - piv[0], hand[1] - piv[1]], float); n = np.array([-v[1], v[0]]) / max(float(np.linalg.norm(v)), 1e-6)
                p_ = (int(piv[0] + v[0] * f + n[0] * off), int(piv[1] + v[1] * f + n[1] * off))
                try: h_ = C.skin_hit(r, sp.region_3d, p_[0] - r.x, p_[1] - r.y)
                except Exception: h_ = None
                if h_ is not None and h_.get("joint") == SS.idx[farmR] and best is None: best = p_
        return best
    for lab, mods in (("Ctrl", dict(ctrl=True)), ("Alt", dict(alt=True))):
        for geom in ("old", "across"):
            reset(); yield from wait(3); look(J(farmR), 1.0 * H); yield from wait(3)
            piv = at(J(farmR)); hand = at(J(handR)); mid = skin_here((J(farmR) + J(handR)) / 2)
            try: h0_ = C.skin_hit(r, sp.region_3d, mid[0] - r.x, mid[1] - r.y); hj_ = SS.names[h0_["joint"]] if h0_ and h0_.get("joint") is not None else None
            except Exception: hj_ = "?"
            if geom == "across":
                fp_ = forearm_point(piv, hand)
                if fp_ is not None: mid = fp_; hj_ = farmR
            v = np.array([mid[0] - piv[0], mid[1] - piv[1]], float); r0 = float(np.linalg.norm(v))
            if geom == "old": d = (60, -40)
            else:
                t = np.array([-v[1], v[0]]) / max(r0, 1e-6); d = tuple(int(round(x)) for x in t * 0.3 * r0)
            ang0 = rots(); yield from settle(mid, 10)
            for _h in range(30):
                if C.hover is not None or C.hover_sec is not None: break
                ev('MOUSEMOVE', 'NOTHING', (mid[0] + (_h % 2), mid[1])); yield from wait(2)
            ev('LEFTMOUSE', 'PRESS', mid, **mods); yield from wait(3); started = C.drag is not None
            for k in range(1, 7): ev('MOUSEMOVE', 'NOTHING', (mid[0] + d[0] * k // 6, mid[1] + d[1] * k // 6), **mods); yield from wait(2)
            yield from wait(4); surf = getattr(C.drag, "surf", None) if C.drag is not None else None
            kind = getattr(getattr(surf, "plan", None), "get", lambda k: None)("kind") if surf is not None else None
            ev('LEFTMOUSE', 'RELEASE', (mid[0] + d[0], mid[1] + d[1]), **mods); yield from wait(6)
            ang1 = rots(); ch = sorted(((math.degrees(ang1[k].rotation_difference(ang0[k]).angle), k) for k in ang1), reverse=True)
            mine = math.degrees(ang1[ctl].rotation_difference(ang0[ctl]).angle) if ctl else -1
            info("%s %s drag %s: press on section %s, started %s, pivot px %s press px %s (r0 %.0f px) hand px %s; control %s turned %.2f deg; top changed bones %s" % (lab, geom, d, hj_, started, piv, mid, r0, hand, ctl, mine, [(k, round(x, 2)) for x, k in ch[:4]]))
    print("MT| %s S7 done" % tag, flush=True); then(PW)


def start(PW, then=None):
    then = then or (lambda PW_: bpy.ops.wm.quit_blender())
    w = dict(n=0)
    def wait():
        w["n"] += 1
        if fg.FACEGRAB_OT_run.S.get("ready"):
            g = _gen(PW, then)
            def run():
                try: next(g)
                except StopIteration: return None
                except Exception as e:
                    import traceback; print("MT| FAIL S7 step error", repr(e), traceback.format_exc(), flush=True)
                    try: then(PW)
                    except Exception: bpy.ops.wm.quit_blender()
                    return None
                return 0.12
            bpy.app.timers.register(run, first_interval=0.3); return None
        if w["n"] > 600: print("MT| FAIL scan never finished", flush=True); bpy.ops.wm.quit_blender(); return None
        return 0.2
    bpy.app.timers.register(wait, first_interval=0.3)
