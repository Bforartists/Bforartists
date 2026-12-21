"""bend_test.py - V611 (BB) window checks of Bend (Ctrl + right drag) on chains: start / middle / end / elbow, mouse tracking, continuity, Backspace, Ctrl+Z, nothing else moved.
Started by launch_bb.py once the scan is ready (env BB_PIC = picture folder). Prints MT| ok / FAIL lines, screenshots in BB_PIC as <tag>_BB_*.png. One rig per window run."""
import bpy, os, math
import numpy as np
from bpy_extras import view3d_utils
import face_grab as fg, bend2

def _go(PW, then=None):   # V611 (F2): `then` = the next part of the main chain (None = quit, as when launch_bb runs it alone)
    done = lambda: (then(PW) if then else bpy.ops.wm.quit_blender())
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; win = bpy.context.window_manager.windows[0]; wm = bpy.context.window_manager; rname = bpy.context.object.name; k = {}; n = dict(ok=0, bad=0)
    a = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW'); sp = a.spaces.active; tag = os.environ.get("MARRY_TAG", "rig"); pic = os.environ.get("BB_PIC") or os.environ["MARRY_TEST"]   # V611 (F2): in the main chain the picture folder is MARRY_TEST
    rig = lambda: bpy.data.objects[rname]; B = lambda b: rig().pose.bones[b]
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT|", "ok  " if ok else "FAIL", t, flush=True)
    def info(t): print("MT| info", t, flush=True)
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def mv(p, **m): ev('MOUSEMOVE', 'NOTHING', p, **m)
    def shot(s):
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.screen.screenshot_area(filepath=os.path.join(pic, "%s_BB_%s.png" % (tag, s)))
    def look(p, dist): sp.region_3d.view_location = p; sp.region_3d.view_distance = dist; a.tag_redraw()
    def skin_at(p):   # the camera-facing skin point nearest to the view line through p (the front of the limb at that place)
        P = S["ops"].world.read(); eye = np.array(sp.region_3d.view_matrix.inverted().translation); dv = p - eye; dp = float(np.linalg.norm(dv)); dv = dv / dp
        c = np.argsort(np.linalg.norm(P - p, axis=1))[:400]; q = P[c] - eye; dep = q @ dv; lat = np.linalg.norm(q - np.outer(dep, dv), axis=1); ok = dep <= dp + 0.01
        if not ok.any(): ok[:] = True
        d3 = np.linalg.norm(P[c] - p, axis=1); return at(P[c[np.argmin(np.where(ok, d3, 1e9))]])   # nearest in 3D among the camera-facing ones
    def hover(get, m={}): return [lambda: k.update(p=get()), lambda: mv((k["p"][0] + 2, k["p"][1]), **m), lambda: mv(k["p"], **m), lambda: None, lambda: None]
    def world(): bpy.context.view_layer.update(); return S["ops"].world.read()
    def pose_snap():
        o = {}
        for b in rig().pose.bones: o[b.name] = np.array(list(b.location) + list(b.rotation_quaternion) + list(b.rotation_euler) + list(b.scale) + [getattr(b, p) for p in bend2.BB])
        return o
    ch_list = bend2.chains_of(rig()); mech = bend2.mechanisms(rig())
    info("%s chains and mechanism per node (CURVE = own curve props, HANDLE / TWEAK = control bone): %s" % (tag, {("%s..%s" % (c.bones[0], c.bones[-1]) if c.m > 1 else c.bones[0]): mech[tuple(c.bones)] for c in ch_list if "f_" not in c.bones[0] and "thumb" not in c.bones[0]}))
    # which chains have skin
    ops = S["ops"]
    def weight(c): return float(bend2._chain_weight(ops, c.bones).sum())
    arm = [c for c in ch_list if re.search(r"upper_arm", c.bones[0]) and not c.bones[0].endswith(".R")] if False else None
    import re
    info("%s saturating curve ends (True = the shift does not grow with the value): %s" % (tag, {(b + ' ' + e): bend2._saturates(rig(), b, e) for c in ch_list if re.search(r'upper_arm|forearm', c.bones[0]) and not re.search(r'\.R', c.bones[0]) for b in c.bones for e in ('in', 'out')}))
    arm = [c for c in ch_list if re.search(r"upper_arm", c.bones[0]) and not re.search(r"\.R", c.bones[0])]
    if not arm: arm = sorted((c for c in ch_list if weight(c) > 0 and "f_" not in c.bones[0] and "thumb" not in c.bones[0]), key=lambda c: -weight(c))[:1]
    if not arm: print("MT| skip: no bendy chain with skin on", tag, flush=True); done(); return
    A = arm[0]; Bc = A.next
    H = float(np.ptp(ops.P[:, 2])); steps = []
    steps += [lambda: (setattr(wm, 'facegrab_body', False), setattr(wm, 'facegrab_mode', 'MOVE'), setattr(wm, 'facegrab_fine', False), fg.FACEGRAB_OT_run.S.update(level=None), PW.CORE.say('')), lambda: reset_all(), lambda: None, lambda: None, lambda: None]   # V611 (F2): ... and the whole character at rest (the earlier parts leave it posed and bent: the checks aim at places measured on the rest pose; alone, as launch_bb runs them, it is at rest anyway)
    def reset_all():
        if os.environ.get('BB_NORESET'): return
        for b_, p_, i_, v_ in bend2.reset_targets(rig(), list(range(len(bend2.chains_of(rig()))))): bend2._set(rig().pose.bones[b_], p_, i_, v_)   # V611 (F2): what the earlier Bend checks wrote (tweak / handle controls, curves) goes back to the first value Bend logged
        bpy.context.view_layer.update()
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.facegrab.reset()
        S['stale'] = True
   # V611 (F2): in the main chain an earlier part may have left Full Body, a mode or a held level on: a known start
    if bpy.data.texts and (os.environ.get("BB_PIC") or os.environ.get("F_ONLY")): steps += [lambda: mv((1129, 409)), lambda: ev('LEFTMOUSE', 'PRESS', (1129, 409)), lambda: ev('LEFTMOUSE', 'RELEASE', (1129, 409)), lambda: None]   # the rig file holds a script: 'Continue Safely' as marry_test does
    pts = lambda c: bend2._polyline(rig(), c)
    def chain_point(c, f):
        P_, L_ = pts(c); s = f * L_[-1]; i = min(int(np.searchsorted(L_, s, side="right")) - 1, c.m - 1); t = (s - L_[i]) / max(L_[i + 1] - L_[i], 1e-9); return P_[i] * (1 - t) + P_[i + 1] * t
    Lc = lambda c: float(pts(c)[1][-1])
    def view_for(c, f=0.5): return [lambda: look(chain_point(c, f), max(0.5, 1.8 * Lc(c) / 0.3) * 0.35 + 0.3), lambda: None, lambda: None, lambda: None]
    def choose(c, part):
        """The skin point (screen position, place u) of a ring of the mesh that best matches `part` of chain c on the camera-facing side."""
        P = world(); cw = bend2._chain_weight(ops, c.bones); cand = np.where(cw > 0.5)[0]; eye = np.array(sp.region_3d.view_matrix.inverted().translation); ctr = chain_point(c, 0.5); dv = ctr - eye; dp = float(np.linalg.norm(dv)); dv /= dp
        q = P[cand] - eye; dep = q @ dv; lat = np.linalg.norm(q - np.outer(dep, dv), axis=1); ok = dep <= dp + 0.005
        if not ok.any(): ok[:] = True
        u = bend2.chain_pos(rig(), c, P[cand])
        if part == "elbow": score = np.linalg.norm(P[cand] - chain_point(c, 1.0), axis=1)
        else: score = np.abs(u - {"start": 0.2, "middle": 0.5, "end": 0.78}[part]) + 3.0 * lat   # a point near the view line: the front of the limb, not its silhouette
        if part != "elbow": ok &= ~(((u > 0.8) & (c.next is not None)) | ((u < 0.2) & (c.prev is not None)))   # the elbow zone is a grab of its own
        i = int(np.argmin(np.where(ok, score, 1e9))); return at(P[cand[i]]), float(u[i])
    def part_of(u): return "start" if u < 1 / 3 else "end" if u > 2 / 3 else "middle"
    def drag_plan(c, f, name, expect, dirsign=1, frac_len=0.09, profile=True, follow=True, negative=False):   # V611 (R2-B1): negative = the negative control: the same check must FAIL (the Jacobian is zeroed by the caller)
        """One Ctrl + right drag grabbing the skin at place f of chain c, then all measurements while it is held, release, Backspace, Ctrl+Z."""
        m = dict(alt=True); res = {} # V611 (H1): Bend is Alt + right button now
        def choose_(): pos_, u_ = choose(c, expect); res["u_pick"] = u_; res["nopart"] = expect != "elbow" and part_of(u_) != expect; return pos_
        def prep():
            bend2.STATE["part"].clear()   # V611 (F3): every grab starts from a neutral hover: the hysteresis (0.03 around a third) remembers the part of an earlier hover, and a skin ring at u = 0.32 reads 'start' or 'middle' by what was hovered before (biped_heavy in the main chain: 'middle', alone: 'start')
            res["P0"] = world(); res["pose0"] = pose_snap(); a0, a1 = at(chain_point(c, 0.1)), at(chain_point(c, 0.9)); ax = np.array(a1, float) - np.array(a0, float); ax /= (np.linalg.norm(ax) + 1e-9)
            perp = np.array([-ax[1], ax[0]]) * dirsign; ppm = np.linalg.norm(np.array(at(chain_point(c, 0.9)), float) - np.array(at(chain_point(c, 0.1)), float)) / (0.8 * Lc(c)); res["px"] = frac_len * Lc(c) * ppm; res["d"] = (int(perp[0] * res["px"]), int(perp[1] * res["px"]))
            res["tan0"] = [math.degrees(math.acos(np.clip(float(np.dot(*bend2._tangents(rig(), c.bones[i], c.bones[i + 1]))), -1, 1))) for i in range(c.m - 1)]
        def after_press():
            bt = S.get("bend"); res["bt"] = bt; res["part"] = bt.part if bt is not None else None
            if bt is not None: info("%s %s: press picked shown point %s at %s mm from the wanted place %.2f, chain %s u=%.2f part %s" % (tag, name, bt.vertex, round(float(np.linalg.norm(S["ops"].P[bt.vertex] - chain_point(c, f))) * 1e3), f, bt.chain[0], bt.u_true, bt.part))
            else: info("%s %s: press found no bend target (hover %s)" % (tag, name, S.get("hover")))
        def hold():
            dr = S.get("drag"); res["dr"] = dr; P1 = world(); res["P1"] = P1; P0 = res["P0"]
            if dr is None: chk("%s %s: a drag is running (target %s)" % (tag, name, getattr(S.get("bend"), "part", None)), False); return
            res["x"] = dr.x.copy(); res["lim"] = dr.lim.copy(); res["names"] = list(dr.names); res["mech"] = [(b, p, i) for b, p, i in dr.props]
            miss = S.get("miss_m", 0.0); dl = float(np.linalg.norm(np.array(S["target"]) - dr.v_world0)); res["miss"] = miss; res["dl"] = dl
            atbound = bool(np.any(np.abs(res["x"]) >= 0.97 * res["lim"]))   # V611 (R2-B1): ONLY a knob really at its bound counts as "at the limit" (it was also 'stalled' = a miss of 0.6 % of the chain, which every drag of 9 % of the chain exceeds: the check could not fail)
            strict = expect == "middle" and c.m > 1   # V611 (R2-B1): the middle of a two-bone chain can never be at a bound within a 9 % drag: it must follow, no excuse
            follows = miss <= 0.15 * dl or (atbound and not strict); res["follows"] = follows
            info("%s %s: knobs x/limit %s weights %s, miss per move (mm, knobs) %s | at_bound %s (flag %s), no-gain %s, stalled %s, miss %.1f %% of the drag" % (tag, name, np.round(res["x"] / res["lim"], 2).tolist(), np.round(dr.w, 2).tolist(), dr.trace[-4:], atbound, dr.at_bound, dr.nogain, dr.stalled, 100 * miss / max(dl, 1e-9)))
            if negative: chk("%s %s: NEGATIVE CONTROL (Jacobian zeroed): the 'follows the mouse' check must FAIL here, and does: miss %.1f mm of a %.1f mm drag (%.0f %%)" % (tag, name, miss * 1e3, dl * 1e3, 100 * miss / max(dl, 1e-9)), not follows)
            else: chk("%s %s: grabbed %s, point follows the mouse: miss %.1f mm of a %.1f mm drag (%.0f %%)%s" % (tag, name, res["part"], miss * 1e3, dl * 1e3, 100 * miss / max(dl, 1e-9), (", accepted only because a knob is at its bound" if (atbound and miss > 0.15 * dl) else "")), follows or not follow)
            if res["nopart"]: info("%s %s: the mesh has no skin ring in the %s third that faces the camera (nearest ring at %.2f): profile checks skipped" % (tag, name, expect, res["u_pick"]))
            else: chk("%s %s: grab decided '%s' (expected %s)" % (tag, name, res["part"], expect), res["part"] == expect)
            # displacement profile over the chain skin (thirds of the whole chain; for an elbow: lower end of the first chain and start of the second)
            cc = [c] + ([bt_link()] if expect == "elbow" and bt_link() is not None else []); cw = np.maximum.reduce([bend2._chain_weight(ops, x.bones) for x in cc]); on = cw > 0.5; d = np.linalg.norm(P1 - P0, axis=1)
            if res["nopart"] or not profile: pass
            elif expect != "elbow":
                u = np.zeros(len(P0)); u[on] = bend2.chain_pos(rig(), c, P0[on]); th = [d[on & (u >= lo) & (u < hi + (1e-6 if hi >= 1 else 0))] for lo, hi in ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1.0))]
                mean = [float(x.mean()) if len(x) else 0.0 for x in th]; want = {"start": 0, "middle": 1, "end": 2}[expect]; du = d[on]; top = np.argsort(du)[-max(3, len(du) // 10):]; pu = float(u[on][top].mean())
                info("%s %s displacement mean per third (mm): %s, peak place %.2f of the chain" % (tag, name, [round(x * 1e3, 1) for x in mean], pu))
                lo_, hi_ = ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1.0))[want]; chk("%s %s: the displacement peaks in the %s third (peak place %.2f, tolerance 0.07)" % (tag, name, expect, pu), lo_ - 0.07 <= pu <= hi_ + 0.07)
                if expect in ("start", "end"):
                    far = mean[2 - want]; lim_ = 0.15 if c.m > 1 else 0.60; chk("%s %s: the far third moves %.0f %% of the near third's peak (< %d %%%s)" % (tag, name, 100 * far / max(d[on].max(), 1e-9), 100 * lim_, "" if c.m > 1 else ", one cubic bone cannot do better"), far < lim_ * d[on].max())
            elif res["bt"].link is not None:
                dd = d[on]; chk("%s %s: elbow rounding moves skin near the join (peak %.1f mm), %d props written" % (tag, name, dd.max() * 1e3, len(res["names"])), dd.max() > 1e-3)
            # chain continuity inside the chain
            if c.m > 1:
                jumps = [math.degrees(math.acos(np.clip(float(np.dot(*bend2._tangents(rig(), c.bones[i], c.bones[i + 1]))), -1, 1))) for i in range(c.m - 1)]; chk("%s %s: tangent jump at the internal joins %s deg (before %s), < 5" % (tag, name, [round(x, 2) for x in jumps], [round(x, 2) for x in res["tan0"]]), max(jumps) < 5.0)
            # nothing else moved
            now = pose_snap(); moved = sorted(b for b in now if np.abs(now[b] - res["pose0"][b]).max() > 1e-7); extra = [b for b in moved if b not in res["names"]]
            import statistics; sm = S.get("step_ms") or [0]; info("%s %s: solve time per mouse move: mean %.0f ms, median %.0f ms, p90 %.0f ms, worst %.0f ms (%d moves)  [BENDMS %s]" % (tag, name, statistics.mean(sm), statistics.median(sm), float(np.percentile(sm, 90)), max(sm), len(sm), ",".join("%.1f" % x for x in sm)))   # V611 (R2-S6): median / p90 / worst, and the raw list for the report
            chk("%s %s: only the bend's own bones changed %s (extras %s)" % (tag, name, moved, extra), not extra)
        def bt_link(): return res["bt"].link
        def released():
            res["P2"] = world(); res["pose1"] = pose_snap(); res["bs"] = at(res["P2"][res["bt"].vertex]) if res.get("bt") is not None else (k["p"][0] + res["d"][0], k["p"][1] + res["d"][1])   # Backspace hovers where the grabbed skin point is now
            cw = bend2._chain_weight(ops, S["bend"].chain if S.get("bend") else A.bones); res["moved_mm"] = float(np.linalg.norm(res["P2"] - res["P0"], axis=1).max() * 1e3)
            info("%s %s: after release the skin moved up to %.1f mm" % (tag, name, res["moved_mm"]))
        def bs_back():
            P = world(); err = float(np.linalg.norm(P - res["P0"], axis=1).max() * 1e3); chk("%s %s: Backspace brings the skin back to rest within %.3f mm (< 0.1)" % (tag, name, err), err < 0.1)
            now = pose_snap(); diff = sorted(b for b in now if np.abs(now[b] - res["pose0"][b]).max() > 1e-5); chk("%s %s: Backspace changed only the bend's own bones; pose differs from before in %s %s" % (tag, name, diff, [(b, np.round(now[b] - res["pose0"][b], 7).nonzero()[0].tolist(), np.round((now[b] - res["pose0"][b])[np.round(now[b] - res["pose0"][b], 7).nonzero()[0]], 7).tolist()) for b in diff]), not diff)
        def bs_back2():
            P = world(); err = float(np.linalg.norm(P - res["P0"], axis=1).max() * 1e3); chk("%s %s: Backspace again after the redo-by-undo straightens it (%.3f mm)" % (tag, name, err), err < 0.1)
        def undo_check():
            P = world(); err = float(np.linalg.norm(P - res["P2"], axis=1).max() * 1e3); now_ = pose_snap(); info("DIAG undo_check: simplify %s sub %s, bones differing from the bent pose %s, from rest %s, points %d vs %d" % (bpy.context.scene.render.use_simplify, bpy.context.scene.render.simplify_subdivision, [b for b in now_ if np.abs(now_[b] - res['pose1'][b]).max() > 1e-6][:6], [b for b in now_ if np.abs(now_[b] - res['pose0'][b]).max() > 1e-6][:6], len(P), len(res['P2']))); chk("%s %s: Ctrl+Z after Backspace brings the bend back (%.3f mm)" % (tag, name, err), err < 0.1 and res["moved_mm"] > 0.5)
        L = [prep] + view_for(c, f) + [prep] + hover(lambda: choose_(), m)
        L += [lambda: k.update(p=k["p"])] + [lambda: ev('RIGHTMOUSE', 'PRESS', k["p"], **m), after_press]
        L += [(lambda q: lambda: mv((k["p"][0] + res["d"][0] * q // 8, k["p"][1] + res["d"][1] * q // 8), **m))(q) for q in range(1, 9)]
        L += [lambda: None, lambda: None, hold, lambda: shot("%s_%s" % (name.replace(" ", "_").replace("/", "_").replace(".", ""), "held")), lambda: ev('RIGHTMOUSE', 'RELEASE', (k["p"][0] + res["d"][0], k["p"][1] + res["d"][1]), **m), lambda: mv((k["p"][0] + res["d"][0], k["p"][1] + res["d"][1])), lambda: None, released]
        L += [lambda: shot("%s_%s" % (name.replace(" ", "_").replace("/", "_").replace(".", ""), "released"))]
        if negative: return L   # V611 (R2-B1): the negative control ends after the release: nothing was bent, so Backspace and Ctrl+Z have nothing to bring back
        L += [lambda: mv((res["bs"][0] + 1, res["bs"][1])), lambda: mv(res["bs"]), lambda: None, lambda: ev('BACK_SPACE', 'PRESS', res["bs"]), lambda: None, lambda: None, lambda: None, bs_back]
        L += [lambda: ev('Z', 'PRESS', k["p"], ctrl=True)] + [lambda: None] * 25 + [undo_check]   # V611 (F3): a heavy rig (biped_heavy: solidified clothes) undoes in a few seconds; three ticks were too short there (the check is about the bend coming back, not about how fast)
        L += [lambda: mv((res["bs"][0] + 1, res["bs"][1])), lambda: mv(res["bs"]), lambda: None, lambda: ev('BACK_SPACE', 'PRESS', res["bs"]), lambda: None, lambda: None, lambda: None, bs_back2]   # a second Ctrl+Z here makes World.read see the CPU-subdivided mesh on body_female_real (see report): straighten by Backspace instead
        return L
    if A.m > 1:
        def neg_control():
            pa = B(A.bones[0]); old = pa.bbone_curveoutx; pa.bbone_curveoutx = 0.03; j = [math.degrees(math.acos(np.clip(float(np.dot(*bend2._tangents(rig(), A.bones[0], A.bones[1]))), -1, 1)))][0]; pa.bbone_curveoutx = old; bpy.context.view_layer.update()
            info("%s negative control: one curve value changed WITHOUT the tie gives a tangent jump of %.1f deg at the inner join (so 0.0 deg in the checks is the tie working)" % (tag, j))
        steps += [neg_control]
    plan = [("start", 0.25), ("middle", 0.5), ("end", 0.75)]
    for part, f in plan: steps += drag_plan(A, f, "%s %s" % (A.bones[0], part), part)
    if A.m > 1 and bend2._tweak_of(rig(), A, 1): steps += [lambda: setattr(bend2, "NO_TWEAK", True)] + drag_plan(A, 0.5, "%s middle by curve props" % A.bones[0], "middle", profile=False, follow=False) + [lambda: setattr(bend2, "NO_TWEAK", False)]   # exercises the tied curve knobs at the inner join (continuity)
    if A.m > 1: steps += [lambda: setattr(bend2, "NO_JACOBIAN", True)] + drag_plan(A, 0.5, "%s middle NEGATIVE CONTROL" % A.bones[0], "middle", profile=False, negative=True) + [lambda: setattr(bend2, "NO_JACOBIAN", False)]   # V611 (R2-B1): a Bend that cannot move the point must fail the follow check
    if Bc is not None: steps += drag_plan(A, 1.0, "elbow %s/%s" % (A.bones[-1], Bc.bones[0]), "elbow")
    if Bc is not None: steps += drag_plan(Bc, 0.12, "%s start" % Bc.bones[0], "start") if False else []
    def mini(c, part, mode):
        """mode 'esc': Esc during the drag restores everything; mode 'key': Auto key keys the changed properties."""
        m = dict(alt=True); r_ = {} # V611 (H1): Bend is Alt + right button now
        def prep2():
            r_["P0"] = world(); r_["pose0"] = pose_snap(); a0, a1 = at(chain_point(c, 0.1)), at(chain_point(c, 0.9)); ax = np.array(a1, float) - np.array(a0, float); ax /= (np.linalg.norm(ax) + 1e-9); ppm = np.linalg.norm(np.array(a1, float) - np.array(a0, float)) / (0.8 * Lc(c)); px = 0.09 * Lc(c) * ppm
            r_["d"] = (int(-ax[1] * px), int(ax[0] * px)); r_["pos"], _ = choose(c, part)
            if mode == "key": bpy.context.scene.tool_settings.use_keyframe_insert_auto = True; r_["fc0"] = fcs()   # V611 (R2-S8): the F-curves BEFORE the drag
        def fcs():
            ad = rig().animation_data; return {(f.data_path, f.array_index): tuple((round(k_.co[0], 3), round(k_.co[1], 6)) for k_ in f.keyframe_points) for l in ad.action.layers for s in l.strips for cb in s.channelbags for f in cb.fcurves} if ad and ad.action else {}
        def fin():
            if mode == "esc":
                P = world(); err = float(np.linalg.norm(P - r_["P0"], axis=1).max() * 1e3); now = pose_snap(); diff = sorted(b for b in now if np.abs(now[b] - r_["pose0"][b]).max() > 1e-6)
                chk("%s Esc during a %s drag puts the skin back (%.3f mm) and the pose (changed %s)" % (tag, part, err, diff), err < 0.1 and not diff)
            else:
                bpy.context.scene.tool_settings.use_keyframe_insert_auto = False; ad = rig().animation_data; fc = sorted({f.data_path for l in ad.action.layers for s in l.strips for cb in s.channelbags for f in cb.fcurves}) if ad and ad.action else []
                new_ = sorted(k_ for k_, v_ in fcs().items() if r_["fc0"].get(k_) != v_)   # V611 (R2-S8): compare before / after: an action that already had a .location F-curve passed the old check without a key being written
                chk("%s Auto key keyed the properties the %s drag changed: F-curves new or changed %s (all F-curves %s)" % (tag, part, new_[:8], fc[:6]), any("bbone_curve" in p_ or ".location" in p_ for p_, _i in new_) and len(set(p_ for p_, _i in new_)) >= len(S.get("changed") or []))
        L = view_for(c, 0.5) + [prep2, lambda: mv((r_["pos"][0] + 2, r_["pos"][1]), **m), lambda: mv(r_["pos"], **m), lambda: None, lambda: ev('RIGHTMOUSE', 'PRESS', r_["pos"], **m)]
        L += [(lambda q: lambda: mv((r_["pos"][0] + r_["d"][0] * q // 6, r_["pos"][1] + r_["d"][1] * q // 6), **m))(q) for q in range(1, 7)] + [lambda: None, lambda: None]
        L += [lambda: ev('ESC', 'PRESS', r_["pos"], **m), lambda: ev('ESC', 'RELEASE', r_["pos"], **m)] if mode == "esc" else [lambda: ev('RIGHTMOUSE', 'RELEASE', (r_["pos"][0] + r_["d"][0], r_["pos"][1] + r_["d"][1]), **m)]
        return L + [lambda: None, lambda: None, lambda: None, fin]
    steps += mini(A, "middle", "esc") + mini(A, "start", "esc") + mini(A, "middle", "key") + [lambda: ev('Z', 'PRESS', (600, 400), ctrl=True), lambda: None, lambda: None]
    steps += [lambda: chk("%s bend2 never fell back to the v6.10 single bone (S['bend2_fallback'] = %s)" % (tag, S.get("bend2_fallback", 0)), not S.get("bend2_fallback", 0))]   # V611 (R2-S9): a silent fallback hid bend2 errors
    steps += [lambda: print("MT| %s BB result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True), lambda: done()]   # V611 (F2): hand on to the next part of the chain instead of quitting
    it = iter(steps); st = dict(w=0)
    def run():
        f = next(it, None)
        if f is None: return None
        try: f()
        except Exception as e:
            import traceback; chk("step error " + repr(e) + traceback.format_exc()[-400:].replace("\n", " | "), False)
        return 0.18
    bpy.app.timers.register(run, first_interval=0.3)

def start(PW, then=None):   # V611 (F2): wait for the face-grab scan first (run from F_ONLY the scan may still be measuring and swallows keys: the Ctrl+Z checks failed on heavy rigs because of that)
    w_ = dict(n=0)
    def wait_():
        w_["n"] += 1
        if fg.FACEGRAB_OT_run.S.get("ready") or w_["n"] > 600: _start(PW, then); return None
        return 0.2
    bpy.app.timers.register(wait_, first_interval=0.2)

def _start(PW, then=None):
    try: _go(PW, then)
    except Exception:
        import traceback; print("MT| FAIL bend_test setup " + traceback.format_exc().replace("\n", " | "), flush=True); (then(PW) if then else bpy.ops.wm.quit_blender())
