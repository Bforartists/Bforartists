"""V61w (item 3): LIVE holds, and the bake that is only done when asked. (replaces the hidden experiment puppet_v60_live.py)

The truth is the animator's own sparse keys plus the contact on/off keys on the bone. In the default mode "Live" nothing else is written, ever: a contact is held by SOLVING AT EVALUATION TIME
(a frame_change_post handler, in puppet mode and in normal mode, while scrubbing and during playback). No generated key, no NLA layer, no blend-type change of the animator's action.

The rules (every one of them is tested in tests/p61):
 * DETERMINISTIC PER FRAME. A frame is solved from the animator's keyed pose of THAT frame plus the plants of the contacts, never from the previously displayed pose. The channels the animator has no f-curve for (they keep
   what was written last) are put back to the value they had before the tool wrote over them (S["static"]) at the start of every evaluation, so the result does not depend on the scrub order. No warm start.
 * ONE WAY. The live solve writes pose-bone values only (the display), never a key, never the action. Keying a bone in normal mode keys the value the bone shows (what you see is what is keyed, the same decision as the
   puppet's own keys); the solve is a PROJECTION onto the holds (not an offset added on top), so evaluating the same frame again gives the same pose: no drift, no doubling.
 * BAKE ON REQUEST. "Bake holds to the rig" writes the NLA layer of v6.0 (puppet_v60_layer) in slices from a timer with a progress meter. While the bake is up to date the layer is on and the live solve is idle; the moment the
   animator changes a key or a contact the state is "out of date": the layer is muted and the live solve takes over. Never both at once.
 * The tool leaves nothing behind: unregistering puts the channels it wrote over back, the saved file never carries the live values of channels without an f-curve."""
import json, math, time
import numpy as np
import bpy
from bpy.app.handlers import persistent
import puppet_v57 as V57
import puppet_v60 as V60
import puppet_v60_layer as LAY

PROP = "_puppet_live"          # the object's ID property: the values the channels without f-curve had before the tool wrote over them (travels with undo and save)
SLOTS = V60.SLOTS
S = dict(on=True, busy=0, dirty=True, state="live", hold=[], locks=[], anim=set(), controls=[], static={}, lw={}, persisted=None, loaded=False, calls=0, solved=0, ms=0.0, last_ms=0.0, bake=None, refreshes=0, last_error="")

TEXT_LIVE = "Live: contacts are solved by the puppet. Not baked: plain Blender and exports will not see the holds"
TEXT_BAKED = "Baked: up to date"
TEXT_STALE = "Baked: out of date (keys changed since the bake)"
TEXT_NONE = "No contacts yet: nothing to hold"
S["layer_on"] = False
SHORT = dict(live="Live: not baked", baked="Baked: up to date", stale="Baked: out of date", none="No contacts")


class suspended:
    """with LIVE.suspended(): frame changes made by the tool itself (building, reading plants) must not run the live solve"""
    def __enter__(self): S["busy"] += 1; return self
    def __exit__(self, *a): S["busy"] -= 1; return False


def core():
    c = V60._CORE[0]
    return c if (c is not None and getattr(c, "ready", False)) else None


def mark_dirty(): S["dirty"] = True


# ======================================================================================================================================================
# the state: none / live / baked / stale
# ======================================================================================================================================================
def compute_state(c):
    """from the keys and the layer only: "none" (no contact), "live" (contacts, no layer), "baked" (a layer made from exactly these keys), "stale" (a layer made from other keys, or not finished)"""
    E = c.contacts; cons = E.holding(); tr = LAY.layer_parts(c)[0]
    if tr is None: return "live" if cons else "none"
    ls = E.load().get("layer", {})
    if not ls.get("baked") or (S["bake"] and S["bake"].get("running")): return "stale"
    live = {V60.rec_key(k) for k in cons}
    if set(ls.get("sig", {})) != live or LAY.dirty_contacts(c): return "stale"
    return "baked"


def enforce_mute(c):
    """never both at once: the layer is on only while it is up to date"""
    tr = LAY.layer_parts(c)[0]
    if tr is None: return
    want_mute = S["state"] != "baked"
    if bool(tr.mute) != want_mute:
        tr.mute = want_mute; c.R.ob.update_tag(); c.R.vl.update()
        if want_mute and S["layer_on"]: S["layer_on"] = False; restore_statics(c)   # the layer went off: what it wrote into the channels without f-curve is taken back (Blender leaves the last NLA value there)


def state_text(c=None):
    c = c or core(); st = S["state"] if c is not None else "none"
    return st, {"live": TEXT_LIVE, "baked": TEXT_BAKED, "stale": TEXT_STALE, "none": TEXT_NONE}[st]


def overlay_line(c):
    """(text, colour) of the one short line in the viewport"""
    st, _ = state_text(c); b = S["bake"]
    if b and b.get("running"): return "Baking holds to the rig: %d %%   (Esc cancels)" % b["pct"], (1.0, 0.85, 0.2, 1)
    m_ = S.get("miss")  # RV61 (finding 8): a hold the solve cannot meet was silent in Live (tentacle, a second contact on the tip: 57 mm off on frames 6.75-8.75, nothing said)
    if st == "live" and m_ and abs(m_[0] - (bpy.context.scene.frame_current + bpy.context.scene.frame_subframe)) < 1e-6 and m_[1] > 1.0:  # RV61 (finding 8)
        return "%s   -   the hold misses by %.0f mm on this frame (out of reach)" % (SHORT[st], m_[1]), (1.0, 0.45, 0.3, 1)  # RV61 (finding 8)
    return SHORT[st], {"live": (1.0, 0.75, 0.3, 1), "baked": (0.6, 1.0, 0.6, 1), "stale": (1.0, 0.55, 0.3, 1), "none": (0.8, 0.8, 0.8, 1)}[st]


def all_controls(R, mode):
    """V61w (item 4d): the controls of EVERY limb mode (FK and IK) and of the mode in use. The tool writes the controls of the plan of the frame it solves; a frame in another IK/FK state writes other controls (the IK pole, the IK target), and those must be given back too (review of v6.0 finding 13: an un-keyed IK pole moved by a contact switch)"""
    out = []
    for m in ("fk", "ik", mode):
        for it in R.plan(m):
            if it[0] not in out: out.append(it[0])
    return out


def refresh(c):
    """read everything the live solve needs from the keys again (after any change of keys: depsgraph handler, undo, the tool's own writes). Never writes an action"""
    E = c.contacts; R = c.R
    with suspended():
        R.rebind(); E.plants = {}; allc = E.read()
        S["hold"] = [k for k in allc if k["kind"] in ("loc", "rot")]; S["locks"] = [k for k in allc if k["kind"] in ("stop", "lrot")]
        S["state"] = compute_state(c)
        S["controls"] = all_controls(R, c.mode)
        an = set()
        for fc, _ in V57.all_fcurves(R.ob):
            m = V60.RE_CH.match(fc.data_path)
            if m: an.add((m.group(1), SLOTS.index(m.group(2))))
        S["anim"] = an
        if not S["loaded"]: load_persisted(c, apply=(S["state"] != "baked"))
        enforce_mute(c); tr = LAY.layer_parts(c)[0]; on = tr is not None and not tr.mute
        if S["layer_on"] and not on: restore_statics(c)   # the baked layer is off now (out of date, removed): see enforce_mute
        S["layer_on"] = on
        if S["state"] != "baked":
            clean(c)   # the plants are read from the animator's own pose: the channels the live solve wrote over (no f-curve) are put back first (a plant read from them was up to 35 mm off)
            if S["hold"]: E.compute_plants(S["hold"], force=True, raw=True)
    S["dirty"] = False; S["refreshes"] += 1; CACHE.clear()  # RV61 (finding 4): keys, contacts or plants may have changed: no stale solve is reused


# ======================================================================================================================================================
# channels without an f-curve: what the tool wrote over is put back before every solve (this is what makes a frame independent of the one shown before it)
# ======================================================================================================================================================
def _channels(c):
    for ctrl in S["controls"]:
        if ctrl not in c.R.pb: continue
        for si, name in enumerate(SLOTS):
            if (ctrl, si) not in S["anim"]: yield ctrl, si, name


def load_persisted(c, apply=True):
    """after an undo or a file load the in-memory record is gone: the object's property says which channels were written over (by the live solve or by the baked layer) and what they held. apply=False (a bake that is up to date is on): only remembered"""
    S["static"] = {}; S["lw"] = {}; S["loaded"] = True
    try: d = json.loads(c.R.ob.get(PROP) or "{}")
    except Exception: d = {}
    for k, v in d.items():
        ctrl, si = k.rsplit("|", 1); si = int(si)
        if ctrl in c.R.pb:
            if apply: setattr(c.R.pb[ctrl], SLOTS[si], tuple(v))
            S["static"][(ctrl, si)] = tuple(v)
    S["persisted"] = set(S["static"])


def restore_statics(c):
    """the channels without an f-curve that the layer (or the live solve) wrote over get what they held (S["static"]); animated channels are evaluated by the animation system"""
    pb = c.R.pb
    for (ctrl, si), v in S["static"].items():
        if ctrl in pb and (ctrl, si) not in S["anim"]: setattr(pb[ctrl], SLOTS[si], tuple(v))
    S["lw"] = {}; c.R.vl.update()


def persist_layer_channels(c):
    """a bake that is up to date animates channels the animator has no f-curve for: what they held is stored on the object, so that a file that is opened later can give it back when the layer goes off"""
    cb = LAY.cb_of(c)
    if cb is None: return
    keys = set(S["persisted"] or ())
    for fc in cb.fcurves:
        m = V60.RE_CH.match(fc.data_path)
        if m and (m.group(1), SLOTS.index(m.group(2))) not in S["anim"] and (m.group(1), SLOTS.index(m.group(2))) in S["static"]: keys.add((m.group(1), SLOTS.index(m.group(2))))
    try: c.R.ob[PROP] = json.dumps({"%s|%d" % k: list(S["static"][k]) for k in keys if k in S["static"]}); S["persisted"] = keys; c.R.ob.update_tag()
    except Exception as e: S["last_error"] = repr(e)


def clean(c):
    """put the channels the tool wrote over (and the animator did not touch since) back to what they held; remember what the animator holds in all other channels. Returns how many were put back"""
    if not S["loaded"]: load_persisted(c)
    pb = c.R.pb; n = 0
    for ctrl, si, name in _channels(c):
        key = (ctrl, si); cur = tuple(getattr(pb[ctrl], name)); lw = S["lw"].get(key)
        if lw is not None and cur == lw: setattr(pb[ctrl], name, S["static"][key]); del S["lw"][key]; n += 1
        else: S["static"][key] = cur; S["lw"].pop(key, None)
    if n: c.R.vl.update()
    return n


def note_written(c):
    pb = c.R.pb
    for ctrl, si, name in _channels(c):
        key = (ctrl, si); cur = tuple(getattr(pb[ctrl], name))
        if cur != S["static"].get(key): S["lw"][key] = cur
    keys = set(S["lw"])
    if S["persisted"] is None or not keys <= S["persisted"]:
        try: c.R.ob[PROP] = json.dumps({"%s|%d" % k: list(S["static"][k]) for k in keys | (S["persisted"] or set())}); S["persisted"] = keys | (S["persisted"] or set()); c.R.ob.update_tag()   # update_tag: a property set from Python is not part of the next undo step otherwise
        except Exception as e: S["last_error"] = repr(e)


def undo_writes(c):
    """give the channels back (unregister, before a save)"""
    if not S["loaded"]: return
    pb = c.R.pb
    for (ctrl, si), lw in list(S["lw"].items()):
        if ctrl in pb and tuple(getattr(pb[ctrl], SLOTS[si])) == lw: setattr(pb[ctrl], SLOTS[si], S["static"][(ctrl, si)])
    S["lw"] = {}


# ======================================================================================================================================================
# the live solve
# ======================================================================================================================================================
def evaluate_frame(c, f):
    """solve frame f (float) from the animator's pose there. Returns the solve result or None (nothing held). Writes pose-bone values only"""
    import puppet_v60_build as B
    E = c.contacts; R = c.R
    if S["dirty"]: refresh(c)
    LAY_tr = LAY.layer_parts(c)[0]
    if LAY_tr is not None and S["state"] != "baked" and not LAY_tr.mute: enforce_mute(c)   # a layer that is not up to date is never on (the bake builds it unmuted inside its own slices)
    if S["state"] == "baked": return None   # the up-to-date bake is on: the live solve is idle and touches nothing (the layer writes the channels it animates)
    clean(c)
    cons = [k for k in S["hold"] if k["a"] <= f <= k["e"] + 1e-9]
    if not cons: return None
    if any(k.key() not in E.plants for k in S["hold"]): E.compute_plants(S["hold"], force=False, raw=True)
    if holds_already(c, cons): return None   # the animator's pose already holds every contact of this frame (a pose keyed as shown, a frame the animator posed on the plant): nothing to correct, so nothing moves and re-evaluating never creeps
    key = _cache_key(c, f, cons)  # RV61 (finding 4): the solve of a frame depends only on (frame, the animator's pose there, the plants and locks): a frame seen again (playback loop, scrubbing back) is not solved again
    hit = CACHE.get(key) if key is not None else None  # RV61 (finding 4)
    if hit is not None: R.restore(hit["snap"]); note_written(c); _own_write(c); S["hits"] = S.get("hits", 0) + 1; S["miss"] = (float(f), float(hit.get("miss") or 0.0)); return hit  # RV61 (finding 4, 8)
    ctx = B.make_ctx(c, int(math.floor(f + 1e-9)), S["hold"], [], S["locks"])
    r = B.solve_at(ctx, float(f), here=True)
    if r is not None: R.restore(r["snap"]); note_written(c); _own_write(c); S["miss"] = (float(f), float(r.get("miss") or 0.0))  # RV61 (finding 5, 8): the solve's own miss of this frame (mm), for the viewport line
    if r is not None and key is not None:  # RV61 (finding 4)
        if len(CACHE) > 20000: CACHE.clear()  # RV61 (finding 4): a bound on memory (a few kB per frame)
        CACHE[key] = dict(snap=r["snap"], miss=r.get("miss"))  # RV61 (finding 4)
    return r


def _own_write(c):  # RV61 (finding 5): what the live solve wrote is the tool's own write: the window's pin check must not report it as "the rig changed outside the tool" and re-plant the timeless pins (it did on every solved frame the timer looked at)
    try: P_, D_ = c.R.joint_world(); c.wp = (P_.copy(), D_.copy()); c.wp_frame = bpy.context.scene.frame_current  # RV61 (finding 5)
    except Exception: pass  # RV61 (finding 5)


CACHE = {}  # RV61 (finding 4): (frame, mode, contacts + plants, locks, the animator's pose of the frame) -> the solved controls; emptied whenever the keys are read again (refresh)


def _cache_key(c, f, cons):  # RV61 (finding 4)
    try:  # RV61 (finding 4)
        def q(v):  # RV61 (finding 4): nested tuples of floats (a snapshot entry is 5 tuples of different lengths) -> one flat tuple
            if isinstance(v, (int, float)): return (round(float(v), 9),)  # RV61 (finding 4)
            if hasattr(v, "__len__") and not isinstance(v, str): return tuple(x for e in v for x in q(e))  # RV61 (finding 4)
            return (round(float(v), 9),)  # RV61 (finding 4)
        raw = c.R.snapshot(S["controls"])  # RV61 (finding 4): the animator's pose at this frame (animated channels as evaluated, the others given back by clean())
        rk = tuple(sorted((str(k), q(v)) for k, v in raw.items()))  # RV61 (finding 4)
        pk = tuple((k.key(), q(c.contacts.plants[k.key()]["loc"]), q(c.contacts.plants[k.key()]["rot"])) for k in cons)  # RV61 (finding 4)
        lk = tuple((k["jn"], k["kind"]) for k in S["locks"] if k["a"] <= f <= k["e"] + 1e-9)  # RV61 (finding 4)
        return (round(float(f), 4), c.mode, pk, lk, rk)  # RV61 (finding 4)
    except Exception: return None  # RV61 (finding 4)


SKIP_MM = 0.1; SKIP_DEG = 0.02


def holds_already(c, cons):
    R = c.R; P, D = R.joint_world()
    for k in cons:
        pl = c.contacts.plants.get(k.key()); j = R.S.idx[k["jn"]]
        if pl is None: return False
        if k["kind"] == "loc":
            if float(np.linalg.norm(R.to_world(P[j]) - R.to_world(pl["loc"])) * 1e3) > SKIP_MM: return False
        else:
            M = np.asarray(D[j], float) @ np.asarray(pl["rot"], float).T; ang = math.degrees(math.acos(max(-1.0, min(1.0, (float(np.trace(M)) - 1.0) / 2.0))))
            if ang > SKIP_DEG: return False
    return True


@persistent
def frame_handler(scene, depsgraph=None):
    c = core()
    if c is None or not S["on"] or S["busy"] or c.drag is not None or c.contacts.in_build: return
    S["busy"] += 1; t0 = time.perf_counter(); S["calls"] += 1
    try:
        r = evaluate_frame(c, scene.frame_current + scene.frame_subframe)
        if r is not None: S["solved"] += 1
    except Exception as e:
        if S["last_error"] != repr(e): S["last_error"] = repr(e); import traceback; print("puppet live solve error (printed once):"); traceback.print_exc()
    finally:
        S["busy"] -= 1; S["last_ms"] = (time.perf_counter() - t0) * 1e3; S["ms"] += S["last_ms"]


@persistent
def depsgraph_handler(scene, depsgraph=None):
    """a key was inserted, moved, deleted: the contacts, the plants and the bake state are read again (at the next solve or the next timer tick)"""
    if S["busy"]: return  # RV61 (finding 4): the live solve's own writes (kit write_step -> view layer update) report the Action as updated on about half of the solved frames: the next frame then re-read every key, re-computed the plants (frame_set to each contact's first frame) and threw the solves away (12 of 60 frames on the tentacle, 10 of 32 on biped steps)
    try:
        if depsgraph is not None and depsgraph.id_type_updated('ACTION'): S["dirty"] = True
    except Exception: pass


@persistent
def save_pre(*a):
    c = core()
    if c is not None and S["loaded"]:
        try: undo_writes(c)   # the file never carries live values in channels without an f-curve
        except Exception as e: print("puppet live save_pre:", repr(e))


@persistent
def save_post(*a):
    c = core()
    if c is not None:
        try: evaluate_now(c)
        except Exception as e: print("puppet live save_post:", repr(e))


@persistent
def load_post(*a):
    S["loaded"] = False; S["static"] = {}; S["lw"] = {}; S["dirty"] = True; S["persisted"] = None; S["bake"] = None


def evaluate_now(c):
    """show the hold of the current frame (after a key changed, after an undo): never while the animator is in the middle of a transform or the animation plays"""
    if not S["on"] or S["busy"] or c.drag is not None or c.contacts.in_build: return False
    try:
        if any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows) or any(len(w.modal_operators) > 0 for w in bpy.context.window_manager.windows): return False
    except Exception: pass
    sc = bpy.context.scene; frame_handler(sc); return True


def sync(c):
    """the slow timer (tool_sync, 5 times a second): keys changed -> read again, show the state, show the hold of this frame"""
    if S["dirty"] and not S["busy"]:
        refresh(c); evaluate_now(c)


def after_undo(c=None):
    S["loaded"] = False; S["static"] = {}; S["lw"] = {}; S["dirty"] = True; S["persisted"] = None
    c = c or core()
    if c is not None and S["bake"] is not None: S["bake"] = None


# ======================================================================================================================================================
# the bake
# ======================================================================================================================================================
def bake_refusal(c):
    cons = c.contacts.holding()
    if not cons: return "Nothing to bake: there is no contact yet"
    try: why = LAY.blocked(c) or LAY.foreign(c)
    except Exception: why = None
    if why: return "Bake refused: " + why + ". The Live holds still work"
    return None


def _wm_progress(pct, begin=False, end=False):
    try:
        wm = bpy.context.window_manager
        if begin: wm.progress_begin(0, 100)
        if end: wm.progress_end(); return
        wm.progress_update(int(pct))
    except Exception: pass


def bake_start(c, trigger="button"):
    """Bake holds to the rig: the Layer write-down for every contact, in slices (timer), with a progress meter. Returns (started, text)"""
    E = c.contacts
    if S["bake"] and S["bake"].get("running"): return False, "A bake is already running"
    why = bake_refusal(c)
    if why: c.say(why); return False, why
    st = E.load(); ls = st.setdefault("layer", dict(prev_blend=None, sig={})); ls["baked"] = False; E.save(st)
    cons = E.holding(); whole = sorted({f for k in cons for f in range(k["a"], k["e"] + 1)})
    S["bake"] = dict(running=True, cancel=False, total=max(1, len(whole)), whole=whole, t0=time.perf_counter(), trigger=trigger, pct=0, slices=0, done=False, cancelled=False)
    S["state"] = "stale"; enforce_mute(c); _wm_progress(0, begin=True)
    E._rv_pending = True; E._rv_started = True
    c.say("Baking holds to the rig: 0 %")
    try:
        if not bpy.app.timers.is_registered(V60._rv_continue): bpy.app.timers.register(V60._rv_continue, first_interval=0.05)
    except Exception as e: print("puppet bake timer:", repr(e))
    return True, "bake started"


def park_layer(c):
    tr = LAY.layer_parts(c)[0]
    if tr is not None:
        if not tr.mute: tr.mute = True; c.R.ob.update_tag()
        S["layer_on"] = False; restore_statics(c)


def bake_progress(c):
    b = S["bake"]
    if not b or not b.get("running"): return
    CACHE = c.contacts.__dict__.get("_rv_cache", {}); done = sum(1 for f in b["whole"] if float(f) in CACHE)
    b["pct"] = min(99, int(100 * done / b["total"])); b["slices"] += 1; _wm_progress(b["pct"]); c.say("Baking holds to the rig: %d %%" % b["pct"])


def bake_cancel(c):
    b = S["bake"]
    if b and b.get("running"): b["cancel"] = True


def bake_slice_done(c):
    """called by the timer after every slice (V60._rv_continue). Returns True while more slices are to come"""
    E = c.contacts; b = S["bake"]
    if not b or not b.get("running"): return bool(getattr(E, "_rv_pending", False))
    if b["cancel"]:
        E._rv_pending = False; E._rv_started = False; b["running"] = False; b["cancelled"] = True; _wm_progress(0, end=True); S["dirty"] = True; refresh(c)
        c.say("Bake cancelled: the layer is off, the Live holds are used"); return False
    if getattr(E, "_rv_pending", False): park_layer(c)   # between two slices the part-built layer is off and what it wrote into the channels without f-curve is taken back (the next slice reads the animator's own values)
    bake_progress(c)
    if not getattr(E, "_rv_pending", False): bake_finish(c); return False
    return True


def bake_finish(c):
    E = c.contacts; b = S["bake"]
    LAY.store_signatures(c)
    st = E.load(); ls = st.setdefault("layer", dict(prev_blend=None, sig={})); ls["baked"] = LAY.layer_parts(c)[0] is not None; E.save(st)
    E._rv_started = False; b["running"] = False; b["done"] = True; b["pct"] = 100; b["seconds"] = time.perf_counter() - b["t0"]; _wm_progress(100, end=True)
    S["dirty"] = True; refresh(c); enforce_mute(c); persist_layer_channels(c)
    c.say("Baked: up to date (%.1f s)" % b["seconds"] if S["state"] == "baked" else "Baked, but the keys changed meanwhile: out of date")


def bake_blocking(c, max_slices=100000):
    """tests and scripts: run the whole bake now by calling the same slice function the timer calls"""
    ok, txt = bake_start(c, "test")
    if not ok: return False, txt
    n = 0
    while True:
        n += 1
        if n > max_slices: break
        c.contacts._rv_pending = True if n == 1 else c.contacts._rv_pending
        V60.after_action(c, -10 ** 6, "continue", all_=True)
        if not bake_slice_done(c): break
    return True, S["bake"]


def remove_bake(c):
    """Remove bake: the layer and its action go, the action's blend type is what it was; the animator's keys are not touched. Live takes over"""
    E = c.contacts; R = c.R; tr, strip, act = LAY.layer_parts(c); ad = R.ob.animation_data
    if tr is None: return "There is no bake"
    st = E.load(); ls = st.get("layer", {})
    ad.nla_tracks.remove(tr)
    if act is not None:
        try: act.use_fake_user = False
        except Exception: pass
        try: bpy.data.actions.remove(act)
        except Exception: pass
    if ls.get("prev_blend") is not None and ad.action is not None: ad.action_blend_type = ls["prev_blend"]
    st.pop("layer", None)
    for rk in [rk for rk, r in st["rec"].items() if r.get("method") == "LAYER"]: st["rec"].pop(rk)
    E.save(st); S["dirty"] = True; refresh(c); R.vl.update(); c.say("Bake removed: the Live holds are used"); return "bake removed"


def on_leave_tool(c, bake_on_leave):
    """the tool was left (another tool, another mode): with "Bake when leaving puppet mode" on and the state not up to date the bake runs now, in slices with the progress meter"""
    if not bake_on_leave: return False
    if S["dirty"]: refresh(c)
    if S["state"] in ("baked", "none"): return False
    ok, _ = bake_start(c, "leave"); return ok


# ======================================================================================================================================================
# register
# ======================================================================================================================================================
_H = [(frame_handler, bpy.app.handlers.frame_change_post), (depsgraph_handler, bpy.app.handlers.depsgraph_update_post), (save_pre, bpy.app.handlers.save_pre),
      (save_post, bpy.app.handlers.save_post), (load_post, bpy.app.handlers.load_post)]


def register(c):
    S.update(on=True, busy=0, dirty=True, loaded=False, static={}, lw={}, persisted=None, bake=None, calls=0, solved=0, ms=0.0, layer_on=False)
    for f, lst in _H:
        if f not in lst: lst.append(f)


def unregister():
    c = V60._CORE[0]
    for f, lst in _H:
        while f in lst: lst.remove(f)
    if c is not None:
        try:
            undo_writes(c); ob = c.R.ob
            if PROP in ob.keys(): del ob[PROP]
            tr = LAY.layer_parts(c)[0]
            if tr is not None and tr.mute and S["state"] == "baked": tr.mute = False   # the bake that was up to date stays on in plain Blender (a stale one stays muted: its keys were made for other animation)
        except Exception as e: print("puppet live unregister:", repr(e))
    S["bake"] = None; S["static"] = {}; S["lw"] = {}
