"""v611_release.py - V611 (K3): the release blend of a contact.

Rule (behaviour spec for the C++ port): a contact that has an off key (b) holds the joint on frames a..e (e = b - 1). With Release Blend N > 0 (property puppet_w5.release_blend,
default 3, 0 = a hard cut as before) the hold does not stop on frame b: on the N free frames e+1 .. e+N the pose is the animator's own pose mixed with the held pose,
  pose(t) = animator(t) + w * (held(t) - animator(t)),   w = 1 - (t - e) / (N + 1)      (N = 3: w = 3/4, 2/4, 1/4 on e+1, e+2, e+3; w = 0 from e+4 on)
where held(t) is the solve of frame t as if the contact still held (the plant stays where it was). All controls are mixed (quaternions by normalised linear blend, like the animator-edit fade
of puppet_v62_edit.blend). Frames inside a contact are untouched. The animator's own keys on the release frames ARE mixed too (as a constraint influence that fades out): a key put on
the first free frame shows 1/(N+1) of its offset. Fractional frames use the same formula. Live solve and bake share it: both call puppet_v60_build.solve_at, which calls release_solve() first.
V611 (B2): a key frame keeps the pose the animator made. PER CONTROL: the weight of a control is 0 from the animator's first key of that control after the last held frame (any channel of the control), and the ramp of the frames before it
runs to that key: w = 1 - (t - e) / min(N + 1, kc - e) for e < t < kc (kc = first key frame of the control after e). A control with no later key uses the plain ramp above. A frame where every control is keyed is not blended at all.
V611 (B1c): the length is stored in the file: the armature object carries the custom property KEY (mirrored from the Release Blend property on every change and at every bake; adopted back into the property when a file is opened),
and every bake records the length it was made with (signature, rec["rel"]).
Used by puppet_v60_build.solve_at (wrapper hook), puppet_v61_live.evaluate_frame (frames that have only a release), puppet_v60_layer.build (samples reach e + N)."""
import math
import bpy


OFF = set()   # V611: tests only (v611k_test.py): names of fixes to switch off ("B1a", "B1b", "B1c", "B2", "S10"), to show that a check can fail; empty in normal use
KEY = "puppet_release_blend"   # V611 (B1c): the armature object's custom property that keeps the length in the .blend (WindowManager properties are never saved)
_SEEN = [None]                 # V611 (B1c): the last value of the property this module has seen or written; None = not read since the tool started / a file was loaded


def _ob():
    try:
        import puppet_window as PW
        return PW.CORE.R.ob
    except Exception: return None


def reset_seen():
    """the next frames() call adopts the value stored in the file (called when a file is loaded and when the tool starts)"""   # V611 (B1c)
    _SEEN[0] = None


def frames():
    try: v = max(0, int(bpy.context.window_manager.puppet_w5.release_blend))
    except Exception: return 0
    ob = _ob()
    if ob is None: return v
    try:
        if _SEEN[0] is None:   # V611 (B1c): first read since the file was opened: the saved length wins over the property's default (a v6.10 file has none stored: the property stays as it is)
            s = ob.get(KEY)
            if s is not None and int(s) != v and "B1c" not in OFF:
                try: bpy.context.window_manager.puppet_w5.release_blend = int(s); v = int(s)
                except Exception: pass
            _SEEN[0] = v
        elif v != _SEEN[0]:   # V611 (B1c): the animator changed the property: it goes into the file now (no update callback is needed in the UI file)
            ob[KEY] = int(v); _SEEN[0] = v
    except Exception: pass
    return v


def mirror(n):
    """a bake stores the length it used next to the other saved settings of the rig"""   # V611 (B1c)
    ob = _ob()
    if ob is not None:
        try: ob[KEY] = int(n); _SEEN[0] = int(n)
        except Exception: pass


def _key_table(c):
    """V611 (B2): {control: sorted key frames of any channel of that control} from the animator's action (the rig's slot), read once per context"""
    tab = c.__dict__.get("_rel_keys")
    if tab is not None: return tab
    import numpy as np, puppet_v57 as V57, puppet_v60 as V60
    cs = set(c.controls); acc = {}
    for fc, _ in V57.all_fcurves(c.R.ob):
        m = V60.RE_CH.match(fc.data_path)
        if not m or m.group(1) not in cs: continue
        n = len(fc.keyframe_points)
        if not n: continue
        buf = np.empty(2 * n); fc.keyframe_points.foreach_get("co", buf); acc.setdefault(m.group(1), []).append(buf[0::2])
    tab = {k: np.unique(np.concatenate(v)) for k, v in acc.items()}
    c._rel_keys = tab; return tab


def control_weight(keys, e, t, n):
    """V611 (B2): the release weight of ONE control at time t for a contact that held up to frame e (keys = that control's key frames, or None)"""
    d = t - e
    if not (1e-9 < d < n + 1 - 1e-9): return 0.0
    span = n + 1.0
    if keys is not None and "B2" not in OFF:
        i = int(keys.searchsorted(e + 1e-6, side="left"))
        if i < len(keys):
            kc = float(keys[i])
            if t >= kc - 1e-9: return 0.0          # on and after the animator's own key the control is theirs
            span = min(span, kc - e)               # the ramp ends at that key
    return max(0.0, 1.0 - d / span)


def releasing(cons, t):
    """[(contact, weight)] of the contacts whose release window contains time t (loc and rot contacts that ended with an off key)"""
    n = frames()
    if n <= 0: return []
    out = []
    for k in cons:
        if k["kind"] not in ("loc", "rot") or k.get("b") is None: continue
        d = t - k["e"]
        if 1e-9 < d < n + 1 - 1e-9: out.append((k, 1.0 - d / (n + 1.0)))
    return out


NOT = object()   # "no release at this time": the caller goes on with its normal solve


def release_solve(c, t, here, noedit):
    """solve time t with the release blend, or NOT. `c` is the puppet_v60_build context (c.cons = the contacts in play)."""
    import puppet_v60_build as B, puppet_v62_edit as EDIT
    if getattr(c, "norel", False): return NOT   # key_seen_pose reads the pose the animator sees to KEY it: the blend must not be written into the animator's keys (it is a live / bake effect only)
    rel = releasing(c.cons, t)
    if not rel: return NOT
    R = c.R; n_ = frames(); tab = _key_table(c)
    wc = {ctrl: max(control_weight(tab.get(ctrl), k["e"], t, n_) for k, _ in rel) for ctrl in c.controls}   # V611 (B2): a weight per control (was one weight for the whole pose)
    w = max(wc.values(), default=0.0)
    if w <= 1e-9: return NOT   # V611 (B2): every control that could blend is the animator's own key here: nothing to mix
    A = B.solve_at(c, t, here=here, _noedit=noedit, _norel=True)   # what holds at t without the release (other contacts), or None
    if A is not None: base = A["snap"]; raw = A["base"]; P0 = A["Pbase"]
    else:
        if not here:
            try: R.restore(c.static)
            except Exception: pass
            B.set_time(c, t); R.vl.update()
        raw = R.snapshot(c.controls); base = raw; P0, _ = R.joint_world(); P0 = P0.copy()
    # the held pose as if the releasing contacts still held at t: their ranges stretched to t (copies, the plant is looked up by the same key)
    R.restore(raw); R.vl.update(); Pr, Dr = R.joint_world()
    orig = c.cons; ext = []
    for k in orig:
        if any(k is k2 for k2, _ in rel): k = type(k)(k); k["e"] = int(math.ceil(t - 1e-9))
        ext.append(k)
    c.cons = ext
    try: pins_ext = B.pins_at(c, t, Pr, Dr)
    finally: c.cons = orig
    if not pins_ext: return NOT
    Bsol = B.solve_at(c, t, pins=pins_ext, here=True, _noedit=True, _norel=True)
    if Bsol is None: R.restore(base); R.vl.update(); return NOT
    final = {ctrl: (EDIT.blend(base[ctrl], Bsol["snap"][ctrl], wc[ctrl]) if wc[ctrl] > 1e-9 and ctrl in Bsol["snap"] and ctrl in base else base[ctrl]) for ctrl in c.controls}   # V611 (B2): per control weight
    R.restore(final); R.rebind(); R.vl.update(); P2, D2 = R.joint_world()
    if A is not None and A.get("pins"):   # the other contacts that hold at t were exact in both solves, but a blend of two exact poses is not (up to 0.4 mm measured on a foot): one more solve with ONLY those pins from the blended pose puts them back; the released chain has no pin and stays as blended
        Fx = B.solve_at(c, t, pins=A["pins"], here=True, _noedit=True, _norel=True)
        if Fx is not None: final = Fx["snap"]; P2, D2 = Fx["P"], Fx["D"]
    return dict(snap=final, P=P2.copy(), D=D2.copy(), base=raw, Pbase=P0, miss=0.0, pins=pins_ext, explicit=[], release=w)
