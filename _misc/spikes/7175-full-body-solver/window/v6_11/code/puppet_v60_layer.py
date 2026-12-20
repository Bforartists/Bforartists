"""V60 method L (layer): everything the puppet generates to hold a contact lives in ONE separate action `<rig> Puppet Contacts` on ONE NLA track `Puppet Contacts`, directly under the animator's active action.
The animator's own action stays the active action with blend type Combine; the tool never writes into it except the animator's own pose keys and the contact on/off keys.
Maths (Combine, lower = our layer, upper = the animator's action, influence 1): location / Euler: final = layer + anim; quaternion: final = layer * anim (quaternion product); scale: final = layer * anim.
So the stored offset for a target pose T over the animator's own interpolated pose U is: loc/euler T - U, quaternion T * U^-1, scale T / U. Nothing is added to the rig (no constraint, no Empty)."""
import math, hashlib, json
import numpy as np
import bpy
from mathutils import Quaternion
import puppet_v57 as V57
import puppet_v60 as V60
from puppet_v60 import SLOTS, TOL_V, rec_key, ik

TRACK = "Puppet Contacts"
PROTECT2_MM = 0.2; PROTECT_MM = 0.1   # V611 (K2): PROTECT2_MM = the same for the test with the old layer visible: a key frame is left as the animator made it only when it already holds the plants within this many mm (the live solve skips a frame within 0.1 mm too: puppet_v61_live.SKIP_MM)
EASE = [0]                      # frames the offset takes to fade after the last held frame (0: the first free frame is the animator's pose)
INTERP = ["LINEAR"]
TOL_L = [0.25]                  # V60b: the layer keys a half / quarter frame where the held joint would be more than this (mm) from its plant there
STEP = [0.5]                    # V60b (item P1): key spacing of the layer in frames (0.5 = whole and half frames)
HALF = [True]                   # keys on the half frames too (the sub-frame hold)
QORDER = ["LU"]                 # final = U * layer (measured: see FIX_REPORT)
FAST = [True]                   # RV60 (finding 3): reuse the solve of every frame whose inputs (the animator's pose there, pins, locks, protection) did not change; nearest frames first
import os as _os  # RV60 (finding 3)
BUDGET_S = [float(_os.environ.get("PUPPET_RV_BUDGET", "0.5"))]   # RV60 (finding 3): seconds of solving per write-down (0 = all at once); frames left over are finished by a timer in slices (TICK_S each), nearest to the acted frame first
TICK_S = [0.15]                 # RV60 (finding 3)


def _ad(core): return core.R.ob.animation_data


def layer_parts(core):
    ob = core.R.ob; ad = ob.animation_data
    if ad is None: return None, None, None
    tr = next((t for t in ad.nla_tracks if t.name == TRACK), None)
    if tr is None: return None, None, None
    st = tr.strips[0] if len(tr.strips) else None
    return tr, st, (st.action if st else None)


class raw_keying:  # RV60 (finding 1): the animator's keys are written WITHOUT Blender's NLA keyframe remapping (the layer track is muted while keying), so a key holds the pose the animator made, not "pose minus the layer"
    """with LAY.raw_keying(core): R.key_controls(...)"""  # RV60 (finding 1)
    def __init__(self, core): self.core = core; self.tr = None  # RV60 (finding 1)

    def __enter__(self):  # RV60 (finding 1)
        try: tr = layer_parts(self.core)[0]  # RV60 (finding 1)
        except Exception: tr = None  # RV60 (finding 1)
        if tr is not None and not tr.mute: tr.mute = True; self.tr = tr  # RV60 (finding 1): no depsgraph update in between: keyframe_insert reads the pose bone properties as the tool wrote them
        return self  # RV60 (finding 1)

    def __exit__(self, *a):  # RV60 (finding 1)
        if self.tr is not None: self.tr.mute = False  # RV60 (finding 1)
        return False  # RV60 (finding 1)


def blocked(core):  # RV60 (finding 2): the Layer method flips the active action to Combine and puts a Replace strip under it: with other NLA tracks below (or no active action) that changes the animator's animation (measured 398 mm / 204 mm): refuse it there
    ad = core.R.ob.animation_data  # RV60 (finding 2)
    if ad is None: return None  # RV60 (finding 2)
    if ad.action is None and any(t.name == TRACK for t in ad.nla_tracks): return "the rig has no active action (pushed down or switched?)"  # RV60 (finding 2)
    others = [t.name for t in ad.nla_tracks if t.name != TRACK and not t.mute and len(t.strips)]  # RV60 (finding 2)
    if others and not any(t.name == TRACK for t in ad.nla_tracks): return "the rig already has NLA tracks (%s): the Layer method would change how your action blends with them" % ", ".join(others[:3])  # RV60 (finding 2)
    if others: return "NLA tracks were added under your action (%s): the layer is not rebuilt" % ", ".join(others[:3])  # RV60 (finding 2)
    return None  # RV60 (finding 2)


def foreign(core):  # RV60 (finding 2): the write-down must not run (it would delete the layer and the hold: the contacts are read from the active action only)
    ad = core.R.ob.animation_data  # RV60 (finding 2)
    if ad is None: return None  # RV60 (finding 2)
    if ad.use_tweak_mode: return "NLA tweak mode is on: leave it first"  # RV60 (finding 2): was: the tool read the tweaked strip, found no contacts and removed its own layer
    if not any(t.name == TRACK for t in ad.nla_tracks): return None  # RV60 (finding 2)
    fa = core.contacts.load().get("layer", {}).get("for_action")  # RV60 (finding 2)
    if ad.action is None: return "your action is not the active action (pushed down?): switch it back"  # RV60 (finding 2): was: the next pose made a new action, the layer was deleted, the contacts were lost from view
    if fa and ad.action.name != fa: return "the active action is not %s, the one the contacts were made in" % fa  # RV60 (finding 2)
    return None  # RV60 (finding 2)


def cb_of(core, create=False):
    tr, st, act = layer_parts(core)
    if act is None: return None
    sl = st.action_slot
    if sl is None: return None
    try: return act.layers[0].strips[0].channelbag(sl, ensure=create)
    except Exception: return None


def ensure(ctx, st, lo, hi):
    """create the layer (action, slot, track under the active action, strip) when missing; widen the strip when the keys need more"""
    core = ctx.core; ob = core.R.ob; ad = ob.animation_data or ob.animation_data_create()
    if ad.use_tweak_mode: raise RuntimeError("the rig is in NLA tweak mode: leave it first (the puppet does not write now)")
    ls = st.setdefault("layer", dict(prev_blend=None, sig={}))
    sc = bpy.context.scene; fs = int(min(sc.frame_start, lo - 2)); fe = int(max(sc.frame_end, hi + 2))
    tr, strip, act = layer_parts(core)
    if tr is not None and strip is not None and (strip.frame_start > fs or strip.frame_end < fe):
        fs = int(min(strip.frame_start, fs)); fe = int(max(strip.frame_end, fe))
        old = act; tr.strips.remove(strip); strip = None
        act = old; act.frame_start = fs; act.frame_end = fe
    if tr is None:
        tr = ad.nla_tracks.new(); tr.name = TRACK
    if act is None:
        act = bpy.data.actions.new("%s Puppet Contacts" % ob.name); act.use_fake_user = True
        slot = act.slots.new(id_type='OBJECT', name=ob.name); lay = act.layers.new("Layer"); lay.strips.new(type='KEYFRAME').channelbag(slot, ensure=True)
    else: slot = act.slots[0]
    if strip is None:
        act.use_frame_range = True; act.frame_start = fs; act.frame_end = fe
        strip = tr.strips.new("Puppet Contacts", fs, act); strip.action_slot = slot
        strip.blend_type = 'REPLACE'; strip.extrapolation = 'NOTHING'
    if ad.action is not None: ls["for_action"] = ad.action.name  # RV60 (finding 2)
    if ls["prev_blend"] is None and ad.action is not None:
        ls["prev_blend"] = ad.action_blend_type; ad.action_blend_type = 'COMBINE'
    try: tr.lock = True
    except Exception: pass
    return tr, strip, act


def clear_range(ctx, lo, hi):
    cb = cb_of(ctx.core)
    if cb is None: return 0
    n = 0
    for fc in list(cb.fcurves):
        n += V60.remove_points(fc, lambda k: lo - 1e-3 <= k.co.x <= hi + 1e-3); fc.update()
    return n


def n_keys(core):
    cb = cb_of(core)
    return 0 if cb is None else sum(len(fc.keyframe_points) for fc in cb.fcurves)


def cleanup_if_empty(ctx, st):
    core = ctx.core; tr, strip, act = layer_parts(core)
    if tr is None or n_keys(core) > 0: return False
    ad = core.R.ob.animation_data; ls = st.get("layer", {})
    ad.nla_tracks.remove(tr)
    if act is not None:
        try: act.use_fake_user = False
        except Exception: pass
        bpy.data.actions.remove(act)
    if ls.get("prev_blend") is not None and ad.action is not None: ad.action_blend_type = ls["prev_blend"]
    st.pop("layer", None); return True


def set_hold(core, on):
    """sidebar: Contacts hold on / off = mute of the track (compare raw keys against the held result)"""
    tr, strip, act = layer_parts(core)
    if tr is None: return False
    tr.mute = not on; core.R.ob.update_tag(); core.R.vl.update(); return True


def hold_is_on(core):
    tr, _, _ = layer_parts(core); return tr is not None and not tr.mute


def _neutral(slot, n):
    return np.array([1.0, 0, 0, 0]) if slot == 1 else (np.ones(n) if slot == 4 else np.zeros(n))


def _offset(slot, T, U):
    T = np.asarray(T, float); U = np.asarray(U, float)
    if slot in (0, 2):
        if slot == 2: T = U + ((T - U + math.pi) % (2 * math.pi) - math.pi)
        return T - U
    if slot == 1:
        q = (Quaternion(T.tolist()) @ Quaternion(U.tolist()).inverted()) if QORDER[0] == "LU" else (Quaternion(U.tolist()).inverted() @ Quaternion(T.tolist())); q.normalize(); return np.array([q.w, q.x, q.y, q.z])
    if slot == 4:
        if np.any(np.abs(U) < 1e-9): return None
        return T / U
    return None


def _signfix(prev, v):
    return -v if float(np.dot(prev, v)) < 0 else v


def build(ctx, st, cons):
    """(re)build the layer for the contacts of the scope: remove their old keys, solve every whole and half frame from the animator's own (raw) pose, key the offsets"""
    import puppet_v60_build as B
    E, R, sc, core = ctx.E, ctx.R, ctx.sc, ctx.core; rep = dict(contacts=len(cons), skipped=[])
    import v611_release as REL_; EASE[0] = REL_.frames(); REL_.mirror(EASE[0])   # V611 (K3): the layer is keyed over the release window too (the bake of the release blend): its length is the property Release Blend   # V611 (B1c): the length of this bake is kept in the file next to the contacts
    groups = []   # merged time groups of the scope
    def reach(g): return max(k_["e"] + (EASE[0] if k_.get("b") is not None else 0) for k_ in g[2])   # V611 (B1a): the last frame a group writes keys on (its release window included)
    for k in sorted(cons, key=lambda k: k["a"]):
        if groups and k["a"] <= (groups[-1][1] if "B1a" in REL_.OFF else reach(groups[-1])) + 1: groups[-1][1] = max(groups[-1][1], k["e"]); groups[-1][2].append(k)   # V611 (B1a): a contact that starts inside the release window of the one before joins its group (two groups would clear and neutral-key over each other's release keys); was: a <= e + 1
        else: groups.append([k["a"], k["e"], [k]])
    lo_all = min(g[0] for g in groups) - 1; hi_all = max(g[1] for g in groups) + EASE[0] + 1
    tr, strip, act = ensure(ctx, st, lo_all, hi_all)
    ls = st["layer"]
    # protected frames: the acted frame and the animator's key frames whose VISIBLE pose (raw + old layer) already holds the plants within the tolerance: that pose stays as it is
    keyframes = set()
    for fc, _ in V57.all_fcurves(R.ob):
        if RE_CH(fc.data_path):
            for q in fc.keyframe_points: keyframes.add(round(q.co.x, 3))
    prot = {}; loose = {}   # V611 (S4): loose = the key frames the 1 mm Hold tolerance would have protected but the tight tests do not: {frame: the pose joints as the animator sees them}; after the solve the change on them is measured and reported
    def _holds(P, tol=None):  # RV60 (finding 1); V611 (K2): tol = the tolerance of this test (default the Hold tolerance)
        for k in ctx.cons:  # RV60 (finding 1)
            if k["kind"] == "loc" and k["a"] <= f <= k["e"]:  # RV60 (finding 1)
                pl = E.plants.get(k.key())  # RV60 (finding 1)
                if pl is not None and float(np.linalg.norm(R.to_world(P[R.S.idx[k["jn"]]]) - R.to_world(pl["loc"])) * 1e3) > (E.hold_tol if tol is None else tol): return False  # RV60 (finding 1); V611 (K2): see the raw-pose test below
        return True  # RV60 (finding 1)
    for (a, e, ks) in groups:
        for f in sorted({ctx.frame} | {int(x) for x in keyframes if abs(x - round(x)) < 1e-6}):
            if not (a - 1 <= f <= e + 1): continue
            if EASE[0] > 0 and any(k_.get("b") is not None and k_["e"] < f <= k_["e"] + EASE[0] for k_ in ks): continue   # V611 (K3): a frame in the release window is not "protected as seen": the live solve blends it (animator pose -> held pose), so the bake must write the same blend there (the protected pose is the raw key and made a hard cut in plain Blender)
            # RV60 (finding 1): a key frame keeps the pose the animator made: first their OWN keys (the layer off: raw, then the layer is neutral there; the acted frame always, it was keyed raw), else the pose as seen (a key Blender keyed through the layer in normal mode), else it is solved (the contact wins)
            ss = getattr(ctx.core, "seen_snap", None)  # RV60 (finding 1): the acted frame keeps exactly the pose the animator saw at the release / switch (the window stores it right after keying)
            if f == ctx.frame and ss is not None and ss[0] == f and all(c_ in ss[1] for c_ in ctx.controls):  # RV60 (finding 1)
                tr.mute = True; R.ob.update_tag(); B.set_time(ctx, float(f)); R.restore(ss[1]); R.vl.update(); P, D = R.joint_world()  # RV60 (finding 1)
                prot[f] = dict(snap=R.snapshot(ctx.controls), P=np.array(P).copy(), D=np.array(D).copy()); continue  # RV60 (finding 1)
            tr.mute = True; R.ob.update_tag(); B.set_time(ctx, float(f)); R.vl.update(); P, D = R.joint_world()  # RV60 (finding 1)
            if _holds(P, min(E.hold_tol, PROTECT_MM)): prot[f] = dict(snap=R.snapshot(ctx.controls), P=np.array(P).copy(), D=np.array(D).copy()); continue  # RV60 (finding 1): the current frame of "Rebuild all" / entry is not an acted frame (no seen pose): it follows the same rule   # V611 (K2): the RAW pose of a key frame is kept only when it holds within PROTECT_MM (0.1 mm), not the 1 mm Hold tolerance: with the narrower P keys of K2 the raw legs drift 0.3 to 0.8 mm at unrelated key frames and the bake left them so (0.76 mm in plain Blender). The second test (visible pose with the old layer) keeps the tolerance: it depends on the layer written so far and a tight value made it flip between slices (the bake stalled at 64 %)
            if _holds(P, E.hold_tol): loose[f] = np.array(P).copy()   # V611 (S4): the old (1 mm) rule would have kept this raw key pose
            tr.mute = False; R.ob.update_tag(); B.set_time(ctx, float(f)); R.vl.update(); P, D = R.joint_world()  # RV60 (finding 1)
            if _holds(P, min(E.hold_tol, PROTECT2_MM)): prot[f] = dict(snap=R.snapshot(ctx.controls), P=np.array(P).copy(), D=np.array(D).copy())  # RV60 (finding 1)
            elif f not in loose and _holds(P, E.hold_tol): loose[f] = np.array(P).copy()   # V611 (S4): ... or the visible one   # V611 (K2): the visible-pose test uses PROTECT2_MM (0.2 mm) so that a key frame keeps its pose only when it is within what plain Blender must reproduce
    tr.mute = False; R.ob.update_tag(); R.vl.update()   # RV60 (finding 1)
    was_muted = False
    def in_tail(t):   # V611 (B2): a frame of a release window: it always gets a key (neutral where every control is the animator's own key), or the layer's linear interpolation would carry a neighbour's offset over it
        return EASE[0] > 0 and any(k_["kind"] in ("loc", "rot") and k_.get("b") is not None and k_["e"] < t <= k_["e"] + EASE[0] for k_ in ctx.cons)
    def dense_fn(c_, t):
        isp = abs(t - round(t)) < 1e-9 and int(round(t)) in prot
        r = B.solve_at(c_, t)
        if r is None:
            tail = (not isp) and abs(t - round(t)) < 1e-9 and in_tail(t)   # V611 (B2)
            if not isp and not tail: return None
            R.restore(c_.static); B.set_time(c_, t); R.vl.update(); P0, D0 = R.joint_world(); r = dict(snap=None, base=R.snapshot(c_.controls), P=None, D=None, Pbase=np.array(P0), miss=0.0, pins={})
            if tail: r["snap"] = r["base"]; r["P"] = np.array(P0); r["D"] = np.array(D0)   # V611 (B2): offset 0 here
        if isp:   # the protected frame: target = the pose as seen
            p = prot[int(round(t))]; r["snap"] = p["snap"]; r["P"] = p["P"]; r["D"] = p["D"]; r["miss"] = 0.0
        return r
    import time as _t  # RV60 (finding 3)
    T0 = _t.perf_counter(); CACHE = E.__dict__.setdefault("_rv_cache", {})  # RV60 (finding 3): {t: (input hash, solve result)}, in memory only (cleared on undo / file load)
    if CACHE.get("_controls") != tuple(ctx.controls): CACHE.clear(); CACHE["_controls"] = tuple(ctx.controls)  # RV60 (finding 3)
    budget = BUDGET_S[0] if getattr(ctx, "what", "") != "continue" else TICK_S[0]; E._rv_pending = False; cst = dict(hit=0, solved=0, deferred=0)  # RV60 (finding 3)
    allk = {}   # (ctrl, slot, i) -> {frame: value}
    stats = dict(groups=len(groups), keys=0, protected=sorted(prot), maxoff=0.0)
    cb = cb_of(core, create=True); fcs = {(fc.data_path, fc.array_index): fc for fc in cb.fcurves}
    anim_curves = {(fc.data_path, fc.array_index) for fc, _ in V57.all_fcurves(R.ob)}
    dense_all = {}
    for (a, e, ks) in groups:
        lo = a - 1; hi = e + EASE[0] + 1
        whole = list(range(a, e + 1)); samples = list(whole) + ([f_ for f_ in range(e + 1, e + 1 + EASE[0]) if any(k_.get("b") is not None and k_["e"] < f_ <= k_["e"] + EASE[0] for k_ in ks)])   # V611 (K3): the release frames are solved and keyed too
        for f_ in sorted(prot):   # the acted frame and the animator's key poses next to the contact (the first free frame): the pose as seen stays as seen
            if lo <= f_ <= hi and f_ not in whole: samples.append(f_)
        samples.sort()
        # V60b (item P1 ii, iv): the inputs of every whole frame (the animator's own pose there, the pins and locks, the protected pose) are hashed; when nothing changed since the last build of this group, nothing is solved and nothing is written
        hs = {}; tr.mute = True; R.ob.update_tag(); R.vl.update()   # the hash is of the animator's own pose: the layer is off while it is read
        for t in samples:
            B.set_time(ctx, float(t)); R.vl.update(); snap_u = R.snapshot(ctx.controls); P_, D_ = R.joint_world(); pins_ = B.pins_at(ctx, float(t), P_, D_)
            row = [np.round(np.asarray(snap_u[c_][sl_], float), 7).tolist() for c_ in ctx.controls for sl_ in (0, 1, 2, 4)]
            row.append([[jn_, None if p_["loc"] is None else np.round(np.asarray(p_["loc"], float), 6).tolist(), p_["stop"], p_["lrot"]] for jn_, p_ in sorted(pins_.items())])
            row.append(["rel", EASE[0]])   # V611 (K3): the release blend length is an input of every sample
            if t in prot: row.append("protected")   # the protected pose itself is our own output: only the fact that the frame is protected is an input
            hs[str(ik(t))] = hashlib.md5(json.dumps(row).encode()).hexdigest()[:12]
        gk = "%d|%d" % (a, e); old_h = ls.setdefault("fh", {}).get(gk); r_old_any = any(getattr(ctx, "old_rec", {}).get(rec_key(k), {}).get("method") == "LAYER" and getattr(ctx, "old_rec", {}).get(rec_key(k), {}).get("e") == k["e"] and getattr(ctx, "old_rec", {}).get(rec_key(k), {}).get("a") == k["a"] and getattr(ctx, "old_rec", {}).get(rec_key(k), {}).get("old_a") is None for k in ks)
        if old_h == hs and r_old_any and n_keys(core) > 0 and not getattr(E, "_all_dirty", False):  # RV60 (finding 10): after an undo nothing is skipped
            stats["skipped_groups"] = stats.get("skipped_groups", 0) + 1
            for k in ks: st["rec"][rec_key(k)] = dict(jn=k["jn"], kind=k["kind"], a=k["a"], b=k["b"], e=k["e"], method="LAYER", rel=EASE[0]); ls["sig"][rec_key(k)] = signature(core, k)
            continue
        same_range = bool(r_old_any) and bool(old_h) and n_keys(core) > 0
        changed = [t for t in samples if not same_range or old_h.get(str(ik(t))) != hs[str(ik(t))]]
        partial = False   # V60b: the frame-wise partial rebuild is written but gave wrong holds on frames it did not touch (tentacle 12.9 mm, frames 16-21): off until found; a whole group is rebuilt when any frame changed, skipped when none changed
        ls["fh"][gk] = hs
        tr.mute = True; R.ob.update_tag(); R.vl.update()
        if not partial: clear_range(ctx, lo, hi)
        for k in ks:   # the old build of this contact may have reached further (an open contact that just got its off key; a retimed one): its keys go too
            r_old = getattr(ctx, "old_rec", {}).get(rec_key(k))
            if r_old and r_old.get("method") == "LAYER": clear_range(ctx, min(r_old["a"], r_old.get("old_a", r_old["a"])) - 1, max(r_old.get("e", e), r_old.get("old_e", 0)) + (EASE[0] if "B1b" in REL_.OFF else max(EASE[0], r_old.get("rel", 0))) + 1)   # V611 (B1b): by what was written (rec["rel"] = the length of that bake), not by the new length: a lowered Release Blend left the old tail keys in the layer
        dense = {}
        def kh(t):  # RV60 (finding 3): the input hash of a sample (a half / quarter frame: of the two whole frames around it)
            f0_, f1_ = int(math.floor(t)), int(math.ceil(t))  # RV60 (finding 3)
            return (hs.get(str(ik(f0_))), hs.get(str(ik(f1_))))  # RV60 (finding 3)
        def solve_set(ts):
            nonlocal T0   # V611 (AN-1): the solve budget (TICK_S 0.15 s per slice) is counted from the START OF THE SOLVING. It was counted from the start of build(), and the set-up of every slice (the hashes of every frame of the group, the protected frames) alone takes about 0.9 s on a 48 frame shot: no frame was ever solved, the bake of shot A crawled (6 % after 2 minutes, 70 % after 10 minutes, never finished)
            T0 = _t.perf_counter()   # V611 (AN-1)
            todo = []  # RV60 (finding 3)
            for t in ts:
                if t in dense: continue
                ce = CACHE.get(t) if FAST[0] else None  # RV60 (finding 3)
                if ce is not None and ce[0] == kh(t) and None not in ce[0]: dense[t] = ce[1]; cst["hit"] += 1; continue  # RV60 (finding 3): same inputs, same answer (the solve is history-free)
                todo.append(t)  # RV60 (finding 3)
            todo.sort(key=lambda t: (abs(t - ctx.frame) if ctx.frame > -10 ** 5 else 0, t))  # RV60 (finding 3): nearest to the acted frame first
            for t in todo:  # RV60 (finding 3)
                if budget > 0 and _t.perf_counter() - T0 > budget:  # RV60 (finding 3): over budget: the previous solve of this frame stands in until a later slice
                    ce = CACHE.get(t); E._rv_pending = True; cst["deferred"] += 1  # RV60 (finding 3)
                    if ce is not None: dense[t] = ce[1]  # RV60 (finding 3)
                    continue  # RV60 (finding 3)
                r = dense_fn(ctx, float(t)); cst["solved"] += 1  # RV60 (finding 3)
                if r is not None: dense[t] = r
                CACHE[t] = (kh(t), r)  # RV60 (finding 3)
        def write_group():
            if partial:
                for t in changed: clear_range(ctx, t - 0.5, t + 0.5)
            else: clear_range(ctx, lo, hi)
            K = {}
            if partial:   # channels the layer already keys stay keyed on the frames that were solved again, also where the new offset is neutral
                for (dp_, i_) in fcs:
                    m_ = V60.RE_CH.match(dp_)
                    if m_ and m_.group(1) in ctx.controls: K.setdefault((m_.group(1), SLOTS.index(m_.group(2))), {})
            for t, r in dense.items():
                for ctrl in ctx.controls:
                    for slot in (0, {"QUATERNION": 1, "AXIS_ANGLE": 3}.get(R.pb[ctrl].rotation_mode, 2), 4):
                        if slot == 3: continue
                        dp = 'pose.bones["%s"].%s' % (ctrl, SLOTS[slot]); U = np.asarray(r["base"][ctrl][slot], float); T = np.asarray(r["snap"][ctrl][slot], float)
                        if not any((dp, i) in anim_curves for i in range(len(U))): U = _neutral(slot, len(U))   # not animated by the animator: the NLA stack's base is the property default
                        off = _offset(slot, T, U)
                        if off is None: continue
                        if np.abs(off - _neutral(slot, len(U))).max() > 1e-7: K.setdefault((ctrl, slot), {})[t] = off
            for (ctrl, slot), d in K.items():
                n = len(next(iter(d.values()))); dp = 'pose.bones["%s"].%s' % (ctrl, SLOTS[slot]); rows = {}
                neutral = _neutral(slot, n); prev = neutral.copy()
                for t in sorted(dense):
                    v = d.get(t)
                    if v is None:
                        r = dense[t]; U = np.asarray(r["base"][ctrl][slot], float)
                        if not any((dp, i) in anim_curves for i in range(n)): U = _neutral(slot, n)
                        v = _offset(slot, r["snap"][ctrl][slot], U)
                    if slot == 1 and v[0] < 0: v = -v   # V60b: one hemisphere (w >= 0): an offset is small, so no sign flips between neighbouring keys, whatever was keyed before
                    rows[t] = v
                if not partial: rows[lo] = neutral.copy(); rows[hi] = neutral.copy()   # RV60 (finding 1): the layer is neutral one frame before and on the first free frame, always (was setdefault: a protected off frame kept its offset and the constant extrapolation carried it to the end of the strip: up to 330 mm on every later frame)
                for i in range(n):
                    if i >= 0 and (dp, i) not in fcs and partial:
                        for t0_ in (lo, hi): pass
                    fc = fcs.get((dp, i))
                    if fc is None:
                        fc = cb.fcurves.new(dp, index=i); fcs[(dp, i)] = fc
                        if partial:
                            for t0_ in (lo, hi): fc.keyframe_points.insert(float(t0_), float(neutral[i]), options={'FAST'}, keyframe_type='GENERATED').interpolation = INTERP[0]
                    for t, v in rows.items():
                        kp = fc.keyframe_points.insert(float(t), float(v[i]), options={'FAST'}, keyframe_type='GENERATED'); kp.interpolation = INTERP[0]
                    fc.update()
                stats["maxoff"] = max(stats["maxoff"], max(float(np.abs(v - neutral).max()) for v in rows.values()))
        if FAST[0]:  # RV60 (finding 3): half / quarter frames solved before with the same inputs are used again (the probe below only adds new ones)
            for t_ in [x for x in CACHE if isinstance(x, float) and a <= x < e and abs(x - round(x)) > 1e-9]:  # RV60 (finding 3)
                ce = CACHE[t_]  # RV60 (finding 3)
                if ce[0] == kh(t_) and None not in ce[0] and ce[1] is not None: dense[t_] = ce[1]; cst["hit"] += 1  # RV60 (finding 3)
        solve_set(changed if partial else samples); dense_all.update(dense)
        if not dense: continue
        write_group(); tr.mute = False; R.ob.update_tag(); R.vl.update()
        # V60b (item P1 i): half and quarter frames only where the hold would drift: probe the middle of each frame, solve and key it only where the held joint is more than TOL_L (mm) from its plant
        def probe(ts):
            bad = []
            for t in ts:
                B.set_time(ctx, float(t)); R.vl.update(); P_, D_ = R.joint_world(); pins_ = B.pins_at(ctx, float(t), P_, D_); w = 0.0
                for jn_, p_ in pins_.items():
                    if p_["loc"] is not None and jn_ != R.S.names[0]: w = max(w, float(np.linalg.norm(R.to_world(P_[R.S.idx[jn_]]) - R.to_world(p_["loc"])) * 1e3))
                if w > TOL_L[0]: bad.append(t)
            return bad
        if HALF[0]:
            for level, off_ in ((0.5, [0.5]), (0.25, [0.25, 0.75])):
                near = (lambda f: True) if not partial else (lambda f: any(abs(f + 0.5 - c_) <= 1.0 for c_ in changed))
                if level == 0.5: cand = [f + 0.5 for f in range(a, e) if near(f)]
                else: cand = [f + o for f in range(a, e) for o in off_ if (f + 0.5) in dense and near(f)]
                bad = probe([t for t in cand if t not in dense])
                if not bad: continue
                tr.mute = True; R.vl.update(); solve_set(bad); dense_all.update(dense); write_group(); tr.mute = False; R.ob.update_tag(); R.vl.update()
        for k in ks:
            st["rec"][rec_key(k)] = dict(jn=k["jn"], kind=k["kind"], a=k["a"], b=k["b"], e=k["e"], method="LAYER", rel=EASE[0]); ls["sig"][rec_key(k)] = signature(core, k)
        if cst["deferred"] > cst.get("_d0", 0): ls["fh"].pop(gk, None)  # RV60 (finding 3): a group with frames left over is not "up to date": the next slice must not skip it
        cst["_d0"] = cst["deferred"]  # RV60 (finding 3)
        stats["solved_samples"] = stats.get("solved_samples", 0) + len(dense)
    # the layer is on again (unless the animator had it off: we keep what they chose)
    tr.mute = False; R.ob.update_tag(); R.vl.update()
    # proof: the visible pose against the puppet's solve, every sample
    worst_mm = 0.0; worst_hold = 0.0; worst_deg = 0.0; errs = []
    for t, r in sorted(dense_all.items()):
        B.set_time(ctx, float(t)); R.vl.update(); P, D = R.joint_world()
        e_ = float(np.linalg.norm(P - r["P"], axis=1).max() / R.K * 1e3); errs.append((round(e_, 3), t))
        worst_mm = max(worst_mm, e_)
        for jn, p in r["pins"].items():
            if p["loc"] is not None and jn != R.S.names[0]: worst_hold = max(worst_hold, float(np.linalg.norm(R.to_world(P[R.S.idx[jn]]) - R.to_world(p["loc"])) * 1e3))
    stats["loose_unprot"] = sorted((round(float(np.linalg.norm(loose[f_] - dense_all[float(f_)]["P"], axis=1).max() / R.K * 1e3), 3), f_) for f_ in loose if f_ not in prot and float(f_) in dense_all and dense_all[float(f_)].get("P") is not None)   # V611 (S4): the largest pose change (mm, any joint) on key frames that the tight tolerance turned from "kept" into "solved"
    for mm_, f_ in stats["loose_unprot"]: E.__dict__.setdefault("_loose_all", {})[f_] = mm_   # V611 (S4): kept over the slices of one bake (the measurement of the tolerance change reads it; the bake itself does not)
    stats.update(worst_samples=sorted(errs, reverse=True)[:6], visible_vs_solve_max_mm=worst_mm, hold_max_mm=worst_hold, samples=len(dense_all), layer_keys=n_keys(core), cache=cst, pending=bool(getattr(E, "_rv_pending", False)))  # RV60 (finding 3)
    rep.update(stats); return rep


def RE_CH(dp): return V60.RE_CH.match(dp) is not None


# ======================================================================================================================================================
# merge: bake the visible result into the animator's action with the reduced-key method, then remove the layer
# ======================================================================================================================================================
def merge(core):
    """V60 L4: 'Merge contacts into my keys'. Dense target = the visible pose (layer on), channels and keys chosen by M3's fit against the animator's raw curves, then the layer goes"""
    import puppet_v60_build as B
    E = core.contacts; R = core.R; st = E.load(); cons = E.holding()
    if layer_parts(core)[0] is None: return dict(merged=0)
    ctx = B.make_ctx(core, bpy.context.scene.frame_current, cons, cons, [E_ for E_ in E.read() if E_["kind"] in ("stop", "lrot")]); E.compute_plants(cons, force=False)
    tr = layer_parts(core)[0]
    def vis(c_, t):
        B.set_time(c_, t); tr.mute = False; R.vl.update(); P, D = R.joint_world(); snap = R.snapshot(c_.controls)
        tr.mute = True; R.vl.update(); base = R.snapshot(c_.controls); Pb, _ = R.joint_world(); tr.mute = False
        pins = B.pins_at(c_, t, P, D); return dict(snap=snap, base=base, P=np.array(P), D=np.array(D), Pbase=np.array(Pb), miss=0.0, pins=pins)
    for k in cons: pass
    tr.mute = True
    try: rep = B.build_m3(ctx, cons, dense_fn=vis)
    finally: B.restore_view(ctx)
    clear_range(ctx, -10 ** 6, 10 ** 6); cleanup_if_empty(ctx, st)
    for rk in [rk for rk, r in st["rec"].items() if r.get("method") == "LAYER"]: st["rec"].pop(rk)
    E.save(st); rep["merged"] = len(cons); return rep


# ======================================================================================================================================================
# which contacts need a rebuild because the animator's keys changed (L3)
# ======================================================================================================================================================
def signature(core, c):
    """hash of every key of the animator's pose-bone curves between the key before the contact and the key after it, plus the contact's own keys"""
    import v611_release as REL_
    R = core.R; h = hashlib.md5(); n_rel = REL_.frames() if (c.get("b") is not None and "B1c" not in REL_.OFF) else 0; a, e = c["a"] - 1, (c["e"] + 1 + n_rel)   # V611 (B1c): the release window is part of what the bake wrote: the keys of the animator inside it, and the length itself, are in the signature
    for fc, _ in V57.all_fcurves(R.ob):
        dp = fc.data_path
        if not (RE_CH(dp) or V60.RE_BONE.match(dp)): continue
        xs = sorted(k.co.x for k in fc.keyframe_points); lo_l = [x for x in xs if x <= a]; hi_l = [x for x in xs if x >= e]
        lo = lo_l[-2] if len(lo_l) > 1 else (lo_l[-1] if lo_l else a); hi = hi_l[1] if len(hi_l) > 1 else (hi_l[0] if hi_l else e)   # two keys either side: the auto handles of the neighbours move the curve inside the contact
        for k in fc.keyframe_points:
            if lo - 1e-6 <= k.co.x <= hi + 1e-6: h.update(("%s|%d|%.5f|%.6f|%s|%s|%.5f|%.5f|%.5f|%.5f|%s;" % (dp, fc.array_index, k.co.x, k.co.y, k.interpolation, k.handle_left_type, k.handle_left[0], k.handle_left[1], k.handle_right[0], k.handle_right[1], k.easing)).encode())  # V62 (item 3): the key easing is part of the curve
        for m_ in fc.modifiers:  # V62 (item 3): an F-curve modifier (Noise, Cycles, ...) changes the animation without changing a key: it was not seen (the state stayed "Baked: up to date")
            h.update(("mod|%s|%d|%s;" % (dp, fc.array_index, "|".join("%s=%s" % (pr.identifier, str(getattr(m_, pr.identifier, ""))) for pr in m_.bl_rna.properties if pr.type in ("BOOLEAN", "INT", "FLOAT", "ENUM", "STRING") and pr.identifier not in ("show_expanded", "is_valid", "active")))).encode())  # V62 (item 3)
    h.update(("%s|%s|%s|%s%s" % (c["jn"], c["kind"], c["a"], c["b"], ("|rel%d" % n_rel) if c.get("b") is not None else "")).encode()); return h.hexdigest()[:16]   # V611 (B1c): + the length (contacts with an off key only: an open contact has no release): a bake made with another length, or an old file baked with a cut, reads out of date


def dirty_contacts(core):
    """contacts whose signature differs from the one stored at the last build (or that have no layer keys yet)"""
    E = core.contacts; st = E.load(); sig = st.get("layer", {}).get("sig", {}); out = []
    if getattr(E, "_all_dirty", False) and layer_parts(core)[0] is not None: return list(E.holding())  # RV60 (finding 10)
    for c in E.holding():
        if sig.get(rec_key(c)) != signature(core, c): out.append(c)
    return out


def store_signatures(core, cons=None):
    E = core.contacts; st = E.load(); ls = st.setdefault("layer", dict(prev_blend=None, sig={}))
    if layer_parts(core)[0] is None: return
    cons = E.holding() if cons is None else cons
    live = {rec_key(c) for c in E.holding()}
    for rk in list(ls["sig"]):
        if rk not in live: ls["sig"].pop(rk)
    for c in cons: ls["sig"][rec_key(c)] = signature(core, c)
    E.save(st)
