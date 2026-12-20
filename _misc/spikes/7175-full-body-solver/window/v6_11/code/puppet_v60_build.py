"""V60: the write-down. Called only by puppet_v60.after_action (the animator's own puppet action). Orchestrates the three methods, takes back what no contact explains any more, reports.
Method code for M1 (rig IK) and M2 (IK holders, long chains) is in puppet_v60_ik.py; M3 (reduced in-between keys) is here."""
import re, json, math, time
import numpy as np
import bpy
import puppet_v57 as V57
import puppet_v60 as V60
from puppet_v60 import SLOTS, RE_CH, TOL_V, ik, rec_key

DENSE_ONLY = [False]          # tests: M3 writes a key on every whole and half frame (the dense reference)
import os as _os_  # RV61 (finding 3)
EXACT = [_os_.environ.get("PUPPET_RV61_EXACT", "1") != "0"]  # RV61 (finding 3): held frames are solved without the kit's time budget (deterministic); PUPPET_RV61_EXACT=0 gives the v6.1 behaviour
MAX_ITER = 40
RULE = [_os_.environ.get("PUPPET_RV62_RULE", "b")]  # RV62 (finding 1): b (default) = the animator's key wins on its frame and NOTHING else moves (the contact is reported as broken by N mm); a = v6.2 as delivered (the body was re-solved around the key, up to 429 mm of other joints 0.2 s after the key)


# ======================================================================================================================================================
# context shared by the methods
# ======================================================================================================================================================
class Ctx:
    pass


def make_ctx(core, frame, cons, scope, locks):
    E = core.contacts; R = core.R; sc = bpy.context.scene; c = Ctx()
    import puppet_v61_live as LIVE_  # V61w (item 3): the channels without an f-curve go back to what the animator holds before the pose is read (a bake made from the live-written values would differ from the live solve by up to 15 mm)
    try: R.rebind(); LIVE_.clean(core) if (LIVE_.S["loaded"] or not LIVE_.S["dirty"]) else None
    except Exception as e_: print("puppet live clean:", repr(e_))
    c.core, c.E, c.R, c.sc = core, E, R, sc; c.frame = frame; c.cons = cons; c.scope = scope; c.locks = locks
    R.rebind(); c.items = R.plan(core.mode); c.controls = [it[0] for it in c.items]; c.static = R.snapshot(c.controls); c.static_all = R.snapshot(LIVE_.all_controls(R, core.mode))   # V61w (item 4d): every control of every limb mode, to give back at the end
    c.f0 = sc.frame_current; c.sub0 = sc.frame_subframe; c.touched_curves = set(); c.written = {}; c.rep = dict(); c.adj = {}; c.msgs = []; c.created = []
    return c


def set_time(c, t):
    c.sc.frame_set(int(math.floor(t + 1e-9)), subframe=max(t - math.floor(t + 1e-9), 0.0)); c.R.rebind()


def restore_view(c):
    R = c.R
    try: R.restore(getattr(c, "static_all", c.static))   # V61w (item 4d): the controls of the other IK/FK state too (an un-keyed IK pole was left where the last solved frame put it)
    except Exception: pass
    c.sc.frame_set(c.f0, subframe=c.sub0); R.rebind(); R.vl.update()


# ======================================================================================================================================================
# pins at a time (every contact of every method that holds t, the locks, the root)
# ======================================================================================================================================================
def pins_at(c, t, P, D):
    S = c.R.S; pins = {}
    for k in c.cons:
        if not (k["a"] <= t <= k["e"] + 1e-9) or k["kind"] not in ("loc", "rot"): continue
        pl = c.E.plants.get(k.key())
        if pl is None: continue
        j = S.idx[k["jn"]]; st = pins.setdefault(k["jn"], dict(loc=None, rot=None, stop=False, lrot=False))
        if k["kind"] == "loc": st["loc"] = np.asarray(pl["loc"], float).copy()
        else: st["rot"] = np.asarray(pl["rot"], float).copy()
    for k in c.locks:
        if k["a"] <= t <= k["e"] + 1e-9:
            st = pins.setdefault(k["jn"], dict(loc=None, rot=None, stop=False, lrot=False)); st[k["kind"]] = True
    if pins and V60.PIN_ROOT:
        r0 = S.names[0]; st0 = pins.setdefault(r0, dict(loc=None, rot=None, stop=False, lrot=False))
        if st0["loc"] is None: st0["loc"] = np.asarray(P[0], float).copy()
    return pins


def _prepare_edit(c, t, xs, pins, base):  # V62 (item 1)
    """V62 (item 1): the animator's explicit edits that act at time t. Returns (targets {control: snapshot entry}, pins with the locks added, start pose snapshot, no_root_give). On the keyed frame (weight 1) a control stays exactly as keyed;
    on the frames around it the control is set to free-solve + weight * (animator's curve - free-solve). The joint of each such control is locked (an IK target is pinned), the rest of the body solves around it"""  # V62 (item 1)
    import puppet_v62_edit as EDIT  # V62 (item 1)
    R = c.R; tg = {}; free = None; no_root = False  # V62 (item 1)
    r0 = solve_at(c, t, pins=None, here=True, _noedit=True)   # V62 (item 1): the free solve (the hold wins everywhere) from the pose as it is evaluated now, also on the keyed frame itself: every frame around the edit then starts from the same free pose (a joint the hold does not decide, a toe, would otherwise jump 57 mm between the frame of the edit and its neighbours)
    free = r0["snap"] if r0 is not None else None  # V62 (item 1)
    for ctrl, f, w in xs:  # V62 (item 1)
        if ctrl not in base: continue  # V62 (item 1)
        tg[ctrl] = base[ctrl] if (w >= 1.0 - 1e-9 or free is None or ctrl not in free) else EDIT.blend(free[ctrl], base[ctrl], w)  # V62 (item 1)
    start = dict(base)  # V62 (item 1)
    if free is not None: start.update({k: v for k, v in free.items() if k in base})  # V62 (item 1)
    start.update(tg); R.restore(start); R.vl.update(); P, D = R.joint_world(); pins = {jn: dict(st) for jn, st in pins.items()}  # V62 (item 1)
    for ctrl in tg:  # V62 (item 1)
        jn, kind = EDIT.joint_of(c.items, ctrl)  # V62 (item 1)
        if jn is None or jn not in R.S.idx: continue  # V62 (item 1)
        j = R.S.idx[jn]  # V62 (item 1)
        if kind == "rot": pins.setdefault(jn, dict(loc=None, rot=None, stop=False, lrot=False))["lrot"] = True  # V62 (item 1)
        elif kind == "ik_target":  # V62 (item 1)
            st = pins.setdefault(jn, dict(loc=None, rot=None, stop=False, lrot=False)); st["loc"] = np.asarray(P[j], float).copy(); st["rot"] = np.asarray(D[j], float).copy()  # V62 (item 1)
            if j == 0: no_root = True  # V62 (item 1)
        elif kind == "translate": no_root = True  # V62 (item 1)
    return tg, pins, start, no_root  # V62 (item 1)


def _rv62_edit(c, t, xs, base):  # RV62 (finding 1)
    """rule b of an explicit edit: the free solve (the hold) starts from the animator's pose WITHOUT the edit (on the keyed frame: exactly the pose shown before the key), then the animator's change is added to the edited channels, weighted by the fade (on the keyed frame the control is exactly as keyed). Nothing else moves; what the key costs the contact is measured and said"""  # RV62 (finding 1)
    import puppet_v62_edit as EDIT  # RV62 (finding 1)
    R = c.R  # RV62 (finding 1)
    bp = EDIT.without_edit(base, xs); R.restore(bp); R.vl.update()  # RV62 (finding 1)
    import puppet_v61_live as LIVE_  # RV62 (finding 1)
    cons_t = [k for k in c.cons if k["kind"] in ("loc", "rot") and k["a"] <= t <= k["e"] + 1e-9]  # RV62 (finding 1)
    if cons_t and LIVE_.holds_already(c.core, cons_t): r0 = None  # RV62 (finding 1): the pose without the edit already holds (a frame the puppet posed): it was shown as it is, so it is used as it is (solving it again moved a toe 2.8 mm)
    else: r0 = solve_at(c, t, pins=None, here=True, _noedit=True)  # RV62 (finding 1)
    free = r0["snap"] if r0 is not None else R.snapshot(c.controls)  # RV62 (finding 1)
    out = EDIT.with_edit(free, base, xs); R.restore(out); R.rebind(); R.vl.update(); P2, D2 = R.joint_world()  # RV62 (finding 1)
    pins_m = pins_at(c, t, P2, D2); root = R.S.names[0]  # RV62 (finding 1)
    worst = max([float(np.linalg.norm(R.to_world(P2[R.S.idx[jn]]) - R.to_world(st["loc"])) * 1e3) for jn, st in pins_m.items() if st["loc"] is not None and jn != root] or [0.0])  # RV62 (finding 1)
    return dict(snap=R.snapshot(c.controls), P=np.array(P2), D=np.array(D2), base=base, Pbase=np.array(P2), miss=worst, pins=pins_m, explicit=sorted({x[0] for x in xs}))  # RV62 (finding 1)


def solve_at(c, t, pins=None, here=False, _noedit=False, _norel=False):  # V62 (item 1); V611 (K3): _norel = the release blend is not applied (its own inner solves)
    """the puppet solved at time t with the pins and locks of t, from the animation as it is (with this job's owned keys already taken out). Returns dict(snap, P, miss) or None when nothing is held at t"""
    if not _norel and pins is None:   # V611 (K3): the release window of an ended contact (live solve and bake both come through here): the animator's pose mixed with the held pose, see v611_release.py
        import v611_release as REL_; r_rel = REL_.release_solve(c, t, here, _noedit)
        if r_rel is not REL_.NOT: return r_rel
    import puppet_window as PW
    import puppet_v62_edit as EDIT  # V62 (item 1)
    core, R, sc = c.core, c.R, c.sc
    if not here:   # V60b (live): here=True solves from the rig exactly as it is evaluated now (a frame_change_post handler must not call frame_set)
        try: R.restore(c.static)
        except Exception: pass
        set_time(c, t); R.vl.update()
    P, D = R.joint_world(); base = R.snapshot(c.controls)
    pins = pins_at(c, t, P, D) if pins is None else pins
    if not pins: return None
    tg = {}; start = base; no_root = False  # V62 (item 1)
    xs = [] if _noedit else EDIT.at(core, t)  # V62 (item 1): explicit edits of the animator that act here
    if xs and RULE[0] != "a": return _rv62_edit(c, t, xs, base)  # RV62 (finding 1)
    if xs:  # V62 (item 1)
        tg, pins, start, no_root = _prepare_edit(c, t, xs, pins, base)  # V62 (item 1)
    held = core.pins; mem0 = core.mem; wp0 = core.wp; wpf = core.wp_frame; core.pins = pins; core.mem = None; core.dirty = True; root = R.S.names[0]
    root_held = any(k["jn"] == root and k["kind"] == "loc" and k["a"] <= t <= k["e"] + 1e-9 for k in c.cons)   # V66 (item 3): the animator's own contact on the base joint (not the implicit root pin)
    held_j = [(jn, st["loc"]) for jn, st in pins.items() if st["loc"] is not None and (jn != root or root_held)]   # V66 (item 3): a base contact is measured and refined like any other (it was left out: its hold stopped 1.1 mm off when the animator's keys pulled the base away, the bake got 0.2 mm)
    cap0 = core.release_cap_ms; core.release_cap_ms = 1e9 if EXACT[0] else cap0  # RV61 (finding 3): no time cap on the tight solve of a held frame
    core.save_pins = lambda *a_, **k_: None  # RV61 (finding 5): Drag.finish stores core.pins in the object (undo / file) - here that is the solver's pin set of this frame (every contact's plant + the ROOT): after Ctrl+Z or a reload they came back as timeless pins (the root pinned: the body no longer moved by a drag)

    def attempt(pins_use):
        core.pins = pins_use; prev = 1e9; worst = 0.0
        for n_ in range(1, V60.REFINE + 2):
            core.mem = None; pose, its, ctrls, key, fm = core.get_pose(); jd = V57.pick_bake_joint(core)
            d = PW.Drag(core, jd, pose, its, ctrls, key, fm); core.drag = d; d.sess.w57_vec = np.array([0.0, 0.0, 1.0]); d.sess._dirty = True
            if EXACT[0]: d.sess.budget_ms = None  # RV61 (finding 3): the kit's per-call time budget cut the solve at a point that depends on the machine's speed: the same frame showed poses up to 1.24 mm apart from visit to visit and run to run. Unbudgeted, a held frame is a function of its inputs only
            d.move(R.to_world(d.pose0.P[jd])); V57.settle_all(d); d.finish(False, c.frame); core.end_drag(); R.pending_key_filter = None
            R.rebind(); R.vl.update(); P2_, _ = R.joint_world()
            worst = max([float(np.linalg.norm(R.to_world(P2_[R.S.idx[jn]]) - R.to_world(loc)) * 1e3) for jn, loc in [(j, pins_use[j]["loc"]) for j, _ in held_j]] or [0.0])
            if worst <= V60.REFINE_MM or (n_ > 1 and worst > 0.9 * prev): break
            prev = worst
        return worst
    try:
        worst = attempt(pins)
        if V60.PIN_ROOT and worst > V60.ROOT_GIVE_MM and root in pins and held_j and not no_root and not root_held:   # V66 (item 3): a root the animator anchored does not give  # V62 (item 1): the body control is an explicit edit: the root does not give
            snap1 = R.snapshot(c.controls); R.restore(start); R.vl.update(); pins2 = {k: v for k, v in pins.items() if k != root}  # V62 (item 1)
            worst2 = attempt(pins2); R.rebind(); R.vl.update(); P3, _ = R.joint_world(); rootd = float(np.linalg.norm(R.to_world(P3[0]) - R.to_world(P[0])) * 1e3)
            if worst2 < 0.5 * worst and rootd <= V60.ROOT_GIVE_FRAC * R.height_world * 1e3: c.rep.setdefault("root_gave", {})[t] = rootd; worst = worst2
            else: R.restore(snap1); R.vl.update()
    finally:  # RV61 (finding 3, 5)
        core.pins = held; core.mem = mem0; core.drag = None; core.wp = wp0; core.wp_frame = wpf; core.release_cap_ms = cap0  # RV61 (finding 3)
        core.__dict__.pop("save_pins", None)  # RV61 (finding 5): the class method again
    R.rebind(); R.vl.update()  # V62 (item 1)
    if tg:  # V62 (item 1): an explicit control is exactly as keyed (the lock keeps it within the solver's round trip); what that costs the hold is measured again
        R.restore(tg); R.vl.update(); P2_, _ = R.joint_world()  # V62 (item 1)
        worst = max([float(np.linalg.norm(R.to_world(P2_[R.S.idx[jn]]) - R.to_world(loc)) * 1e3) for jn, loc in held_j] or [0.0])  # V62 (item 1)
    P2, D2 = R.joint_world(); snap = R.snapshot(c.controls)  # V62 (item 1)
    return dict(snap=snap, P=np.array(P2), D=np.array(D2), base=base, Pbase=np.array(P), miss=worst, pins=pins, explicit=sorted(tg))  # V62 (item 1)


# ======================================================================================================================================================
# f-curve helpers
# ======================================================================================================================================================
def curves_by_path(c):
    out = {}
    for fc, ow in V57.all_fcurves(c.R.ob): out[(fc.data_path, fc.array_index)] = (fc, ow)
    return out


def get_curve(c, dp, idx, bone):
    cb = curves_by_path(c)
    if (dp, idx) in cb: return cb[(dp, idx)][0], False
    act = c.R.ob.animation_data.action if c.R.ob.animation_data else None
    if act is None: raise RuntimeError("the rig has no action")
    fc = act.fcurve_ensure_for_datablock(c.R.ob, dp, index=idx, group_name=bone); c.created.append((dp, idx)); return fc, True


def ch_value(snap, ctrl, slot, i): return float(np.asarray(snap[ctrl][slot], float)[i])


def cont_value(v, pv, slot):
    """a value written as the animation's own continuation: quaternion sign / euler wrap relative to the animation's value there"""
    v = np.asarray(v, float); pv = np.asarray(pv, float)
    if slot == 1 and float(v @ pv) < 0: v = -v
    if slot == 2: v = pv + ((v - pv + math.pi) % (2 * math.pi) - math.pi)
    return v


def backup_keys(fc, pred):
    return [(k.co.x, k.co.y, k.handle_left[:], k.handle_right[:], k.handle_left_type, k.handle_right_type, k.interpolation, k.type) for k in fc.keyframe_points if pred(k)]


def take_out_generated(c, lo, hi):
    """V60 (item 4): the keys the tool generated on earlier write-downs inside [lo, hi] go (type GENERATED, on pose bone curves that are not contact / lock properties). Returns (n, backup, curves emptied)"""
    n = 0; bk = []
    for fc, ow in V57.all_fcurves(c.R.ob):
        dp = fc.data_path
        if not dp.startswith("pose.bones[") or V60.RE_BONE.match(dp): continue
        b = backup_keys(fc, lambda k: k.type == 'GENERATED' and lo - 1e-3 <= k.co.x <= hi + 1e-3)
        if b:
            n += V60.remove_points(fc, lambda k: k.type == 'GENERATED' and lo - 1e-3 <= k.co.x <= hi + 1e-3); fc.update(); bk.append((dp, fc.array_index, b))
    return n, bk


def prune_empty(c, st):
    """curves the tool made that hold no key any more go"""
    for fc, ow in V57.all_fcurves(c.R.ob):
        if len(fc.keyframe_points) == 0 and (fc.data_path, fc.array_index) in {tuple(x) for x in st.get("created", [])}:
            try: ow.remove(fc)
            except Exception: pass


# ======================================================================================================================================================
# M3: reduced in-between keys
# ======================================================================================================================================================
def build_m3(c, cons, dense_fn=None):
    """Solve the frames (whole and half), then keep only the keys needed. Returns dict(report)"""
    core, E, R, sc = c.core, c.E, c.R, c.sc
    whole = sorted({f for k in cons for f in range(k["a"], k["e"] + 1)})
    half = sorted({f + 0.5 for k in cons for f in range(k["a"], k["e"])})
    samples = sorted(set(whole) | set(half)); dense = {}
    for t in samples:
        r = (dense_fn or solve_at)(c, float(t))
        if r is not None: dense[t] = r
    if not dense: return dict(keys=0, dense_keys=0)
    ends = sorted({float(k["a"] - 1) for k in cons} | {float(k["e"] + 1) for k in cons}); base_end = {}
    for fr in ends:
        try: R.restore(c.static)
        except Exception: pass
        set_time(c, fr); R.vl.update(); base_end[fr] = R.snapshot(c.controls)
    # the channels that must change
    K = {}
    for t, r in dense.items():
        for ctrl in c.controls:
            for slot in (0, {"QUATERNION": 1, "AXIS_ANGLE": 3}.get(R.pb[ctrl].rotation_mode, 2), 4):
                a = np.asarray(r["snap"][ctrl][slot], float); b = np.asarray(r["base"][ctrl][slot], float)
                if slot == 1 and float(a @ b) < 0: a = -a
                if slot == 2: a = b + ((a - b + math.pi) % (2 * math.pi) - math.pi)
                if np.abs(a - b).max() > TOL_V: K.setdefault((ctrl, slot), set()).add(t)
    chans = sorted(K)
    rep = dict(channels=len(chans), samples=len(samples), whole=len(whole), half=len(half))
    st_whole = [t for t in whole if t in dense]
    # user keys inside the span: the animator's; a key the contact makes impossible is corrected in place (reported) except on the acted frame
    cb = curves_by_path(c); userkey = {}; adjusted = {}
    for (ctrl, slot) in chans:
        dp = 'pose.bones["%s"].%s' % (ctrl, SLOTS[slot]); n = len(dense[st_whole[0]]["snap"][ctrl][slot]) if st_whole else 0
        for i in range(n):
            fcn = cb.get((dp, i))
            if fcn is None: continue
            fc = fcn[0]
            for q in fc.keyframe_points:
                if q.type != 'GENERATED' and min(samples) - 1e-3 <= q.co.x <= max(samples) + 1e-3: userkey.setdefault((ctrl, slot, i), {})[round(q.co.x, 3)] = q
    st = E.load()
    for (ctrl, slot, i), d in userkey.items():
        for fr, q in d.items():
            if fr not in dense or abs(fr - c.frame) < 1e-3: continue
            v = float(cont_value(dense[fr]["snap"][ctrl][slot], dense[fr]["base"][ctrl][slot], slot)[i])
            if abs(v - q.co.y) > 1e-6:
                dp = 'pose.bones["%s"].%s' % (ctrl, SLOTS[slot]); k_ = "%s|%d" % (dp, i); st["adj"].setdefault(k_, {}).setdefault(str(ik(fr)), q.co.y)
                dy = v - q.co.y; q.co.y = v
                if q.handle_left_type not in ('AUTO', 'AUTO_CLAMPED'): q.handle_left.y += dy
                if q.handle_right_type not in ('AUTO', 'AUTO_CLAMPED'): q.handle_right.y += dy
                adjusted.setdefault(fr, 0.0)
    for fr in adjusted: adjusted[fr] = float(np.linalg.norm(dense[fr]["P"] - dense[fr]["Pbase"], axis=1).max() / R.K * 1e3)
    rep["adjusted"] = adjusted
    E.save(st)
    # the generated keys: frames G, written on every channel of K that has no user key there
    Gw = set(); chan_fc = {}
    def write_at(fr):
        for (ctrl, slot) in chans:
            dp = 'pose.bones["%s"].%s' % (ctrl, SLOTS[slot]); r = dense.get(fr)
            if r is None: continue
            v = cont_value(r["snap"][ctrl][slot], r["base"][ctrl][slot], slot)
            for i in range(len(v)):
                key_ = (ctrl, slot, i)
                if round(fr, 3) in userkey.get(key_, {}): continue
                fc = chan_fc.get(key_)
                if fc is None:
                    fc, fresh = get_curve(c, dp, i, ctrl); chan_fc[key_] = fc
                    if fresh and len(fc.keyframe_points) == 0:   # a channel that had no curve: anchors one frame before / after keep everything outside on the static value
                        for af in (min(samples) - 1, max(samples) + 1): fc.keyframe_points.insert(af, float(c.static[ctrl][slot][i]), options={'FAST'}, keyframe_type='GENERATED')
                if any(abs(q.co.x - fr) < 1e-3 for q in fc.keyframe_points): continue
                fc.keyframe_points.insert(fr, float(v[i]), options={'FAST'}, keyframe_type='GENERATED')
        Gw.add(fr)
    def finish_write():
        for fc in chan_fc.values(): fc.update()
    start = set()
    for k in cons:
        start.add(float(k["a"])); start.add(float(k["e"]))
    start = {f for f in start if f in dense}
    if DENSE_ONLY[0]: start = set(dense)
    for fr in sorted(start): write_at(fr)
    finish_write(); it = 0; hist = []
    while True:
        # measure: the rig as the keys make it, at every sample
        worst = 0.0; worst_t = None
        for t in samples:
            r = dense.get(t)
            if r is None: continue
            set_time(c, t); R.vl.update(); P, _ = R.joint_world(); sc_h = 0.0; sc_o = 0.0
            held = {jn for jn, s_ in r["pins"].items() if s_["loc"] is not None and jn != R.S.names[0]}
            for jn in held:
                j = R.S.idx[jn]; d_ = float(np.linalg.norm(R.to_world(P[j]) - R.to_world(r["pins"][jn]["loc"])) * 1e3); d0 = float(np.linalg.norm(R.to_world(r["P"][j]) - R.to_world(r["pins"][jn]["loc"])) * 1e3)
                sc_h = max(sc_h, max(d_ - d0, 0.0) / E.hold_tol)
            dd = np.linalg.norm(P - r["P"], axis=1) / R.K * 1e3
            for jn in held: dd[R.S.idx[jn]] = 0.0
            sc_o = float(dd.max()) / V60.OTHER_TOL_MM
            s_ = max(sc_h, sc_o)
            if s_ > worst: worst, worst_t = s_, t
        hist.append((len(Gw), worst))
        if worst <= 1.0 or it >= MAX_ITER or len(Gw) >= len(dense) or DENSE_ONLY[0]: break
        # add the worst sample and its worst neighbour (at least 2 frames away) this round
        bad = sorted(((t_, 0) for t_ in samples if t_ not in Gw and t_ in dense), key=lambda x: abs(x[0] - worst_t))
        if worst_t in Gw:
            # the sample is a key already: error comes from the neighbours' handles; add the nearest non-key sample
            if not bad: break
            worst_t = bad[0][0]
        write_at(worst_t); finish_write(); it += 1
    if worst > 1.0 and not DENSE_ONLY[0]:   # V60b: the reduction did not converge inside the iteration cap: every solved frame is keyed (dense), so the tolerance is kept
        for t_ in sorted(dense): write_at(t_)
        finish_write(); rep['fell_back_to_dense'] = True
    # anchors: the animator's own value on the frame before the contact and on its first free frame, on every channel the contact keys: the curves return to the animation there (a channel the animator did not key on that frame would otherwise slide)
    for fr, snap_ in base_end.items():
        for (ctrl, slot) in chans:
            dp = 'pose.bones["%s"].%s' % (ctrl, SLOTS[slot]); v = np.asarray(snap_[ctrl][slot], float)
            for i in range(len(v)):
                fc, fresh = get_curve(c, dp, i, ctrl)
                if any(abs(q.co.x - fr) < 1e-3 for q in fc.keyframe_points): continue
                fc.keyframe_points.insert(fr, float(v[i]), options={'FAST'}, keyframe_type='GENERATED'); chan_fc[(ctrl, slot, i)] = fc
        for fc in chan_fc.values(): fc.update()
    rep.update(keys_frames=sorted(Gw), n_frames=len(Gw), iterations=it, final_score=worst, hist=hist, tol_hold=E.hold_tol)
    # key counts: written generated keys (all channels) against the dense reference (every whole and half sample on the same channels)
    nk = 0
    for (ctrl, slot, i), fc in chan_fc.items(): nk += sum(1 for q in fc.keyframe_points if q.type == 'GENERATED')
    nscal = sum(len(np.asarray(dense[st_whole[0]]["snap"][ctrl][slot])) for (ctrl, slot) in chans) if st_whole else 0
    rep["keys"] = nk; rep["dense_keys_whole"] = len(st_whole) * nscal; rep["dense_keys_whole_and_half"] = len(dense) * nscal
    rep["miss_dense_max_mm"] = max((r["miss"] for r in dense.values()), default=0.0)
    rep["channels_bones"] = sorted({ctrl for ctrl, _ in chans})
    return rep


# ======================================================================================================================================================
# the orchestrator
# ======================================================================================================================================================
def write_down(core, frame, what, touched, controls, all_):
    import puppet_v60_ik as IKM
    E = core.contacts; R = core.R; sc = bpy.context.scene; E.in_build = True; t0 = time.perf_counter(); rep = dict(what=what, frame=frame, methods={}, msgs=[])
    ctx = None; scope = []
    try:
        R.rebind(); st = E.load(); allc = E.read(); cons = [k for k in allc if k["kind"] in ("loc", "rot")]; locks = [k for k in allc if k["kind"] in ("stop", "lrot")]
        match_records(st, cons)
        # contacts the keys no longer say: what the tool built for them goes
        live = {rec_key(k) for k in cons}; stale = [rk for rk in st["rec"] if rk not in live]
        ctx = make_ctx(core, frame, cons, [], locks); ctx.what = what  # RV60 (finding 3)
        for rk in stale: IKM.remove_record(ctx, st, rk); rep.setdefault("removed_records", []).append(rk)
        E.compute_plants(cons, force=False)
        for k in cons: E.methods[k.key()] = E.methods.get(k.key()) or E.choose_method(k)
        def borders(k): return k["a"] - 1 <= frame <= ((k["b"] if k["b"] is not None else 10 ** 9))
        scope = [k for k in cons if all_ or k.key() in touched or borders(k)]
        # contacts that overlap one in the scope in time are rebuilt together (they share the solve and the channels)
        changed = True
        while changed:
            changed = False
            for k in cons:
                if k in scope: continue
                if any(not (k["e"] < s["a"] - 1 or k["a"] > s["e"] + 1) for s in scope): scope.append(k); changed = True
        try:   # method L: the layer's offsets are relative to the animator's interpolated pose; a contact whose raw keys (or neighbours) changed is rebuilt too (safe: the animator's keys are never written)
            import puppet_v60_layer as LAY
            for k in LAY.dirty_contacts(core):
                if E.choose_method(k) == "LAYER" and k not in scope: scope.append(k)
        except Exception as ex: print("puppet dirty:", repr(ex))
        ctx.scope = scope
        # (the plant of a contact that is rebuilt is re-read when its first frame is the acted one: it is what the animator just posed)
        for k in scope:
            if k["a"] == frame or k.key() in touched: E.compute_plants([k], force=True)
        if scope:
            for k in scope: E.methods[k.key()] = E.choose_method(k)
            lo = min(k["a"] for k in scope) - 1; hi = max(k["e"] for k in scope) + 1
            ctx.mute = IKM.mute_all(ctx, True)
            # the generated keys of the earlier builds of these contacts go (inside the span of the scope)
            try:
                n_out, bk = take_out_generated(ctx, lo, hi); rep["generated_taken_out"] = n_out
                ctx.old_rec = {rec_key(k): dict(st['rec'][rec_key(k)]) for k in scope if rec_key(k) in st['rec']}
                for k in scope:
                    if ctx.old_rec.get(rec_key(k), {}).get('method') != 'LAYER': IKM.take_back_record(ctx, st, rec_key(k))
                R.vl.update()
                by_m = {}
                for k in scope: by_m.setdefault(E.methods[k.key()], []).append(k)
                for m in ("RIG_IK", "HOLDER", "HOLDER_LONG"):
                    if m in by_m: rep["methods"][m] = IKM.build(ctx, st, m, by_m[m])
                if "LAYER" in by_m:
                    import puppet_v60_layer as LAY
                    rep["methods"]["LAYER"] = LAY.build(ctx, st, by_m["LAYER"])
                if "KEYS" in by_m: rep["methods"]["KEYS"] = build_m3(ctx, by_m["KEYS"])
            except Exception:
                import traceback; traceback.print_exc(); raise
            finally: IKM.mute_all(ctx, False)
        import puppet_v60_layer as LAY
        LAY.cleanup_if_empty(ctx, st)
        prune_empty(ctx, dict(created=ctx.created + [tuple(x) for x in st.get("created", [])]))
        st["created"] = [list(x) for x in {tuple(x) for x in (list(map(tuple, st.get("created", []))) + ctx.created)}]
        E.save(st)
    finally:
        core.seen_snap = None  # RV60 (finding 1): used once, by the write-down of the action that made it
        E._all_dirty = False  # RV60 (finding 10): every write-down includes every dirty contact (all of them after an undo): clean again
        if ctx is not None: restore_view(ctx)
        E.in_build = False
    # after the write: plants of the rebuilt contacts (their place on the first frame, unchanged by construction), no loose notes for them, selection
    try:
        for k in scope: E.loose.pop(k.key(), None)
        for k in scope:   # RV60 (finding 6): a contact the write-down could not hold says so at once ("loose by N mm"; was: only on re-entry, and never for the contacts just built: 57 mm unreported on the tentacle)
            if k["kind"] == "loc" and E.plants.get(k.key()) is not None:  # RV60 (finding 6)
                w_, f_ = E.distance_to_plant(k, list(range(k["a"], k["e"] + 1)))  # RV60 (finding 6)
                if w_ > 0.5 + E.hold_tol: E.loose[k.key()] = (w_, f_)  # RV60 (finding 6)
    except Exception: pass
    bones = {k["bone"] for k in scope if k["bone"] in R.pb}
    V60.select_after_write(core, frame, list(controls), extra_bones=bones)
    rep["ms"] = (time.perf_counter() - t0) * 1e3; rep["scope"] = [(k["jn"], k["kind"], k["a"], k["b"]) for k in scope]
    if getattr(E, "_rv_pending", False):  # RV60 (finding 3): frames left over by the budget are finished by a timer, slice by slice (never during a drag, playback or a modal operator)
        try:  # RV60 (finding 3)
            if not bpy.app.timers.is_registered(V60._rv_continue): bpy.app.timers.register(V60._rv_continue, first_interval=0.05)  # RV60 (finding 3)
        except Exception as ex: print("puppet continue:", repr(ex))  # RV60 (finding 3)
    E.last_report = rep; E.msgs = list(rep["msgs"]) + list(getattr(ctx, "msgs", [])); core.contact_msgs = list(E.msgs)
    if E.msgs: core.say(E.msgs[0])
    core.dirty = True
    return rep


def match_records(st, cons):
    """a record of a built holder follows its contact when the animator retimed the keys in normal mode: matched by joint + kind, nearest first frame (state only, no animation is written)"""
    recs = st["rec"]; live = {rec_key(k): k for k in cons}; free = [rk for rk in recs if rk not in live]; unmatched = [k for k in cons if rec_key(k) not in recs]
    for rk in list(free):
        r = recs[rk]; cand = [k for k in unmatched if k["jn"] == r["jn"] and k["kind"] == r["kind"]]
        if not cand: continue
        k = min(cand, key=lambda k: abs(k["a"] - r["a"])); unmatched.remove(k); nr = dict(r); nr["old_a"] = r["a"]; nr["old_e"] = r.get("e", r["a"]); nr["a"] = k["a"]; nr["b"] = k["b"]; nr["e"] = k["e"]; recs[rec_key(k)] = nr; recs.pop(rk)
