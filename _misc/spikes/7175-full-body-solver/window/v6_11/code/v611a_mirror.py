"""v611a_mirror.py - V611 (A5): the Mirror option of the Puppet tool (WindowManager bool `puppet_mirror`; there was no mirror option in v6.10, this adds it).
With Mirror on, a drag of a joint on one side (left / right pair found by name: Left/Right, .L/.R, _L/_R, _l/_r) also drives the partner joint of the other side IN THE SAME SOLVE: the partner gets a
moving location pin whose target is the mirrored target (the drag displacement reflected in the sagittal plane, whose normal is the character's lateral axis NOW: the line between the mirrored joint pair nearest to the root, see lateral_now), updated at every mouse move like the lever pin of a
skin drag. The section of the partner is tinted with the section of the dragged joint (hover and drag).
Scope: joint drags (press on a dot) and plain surface drags; a swing / twist drag of a section (grab point) is not mirrored. A partner that has a pin or lock of the user is left alone (the user's pin wins).
Merge notes: Drag.__init__ calls mirror_pre() before the session is made and mirror_post() after the press; Drag.move calls mirror_move(); puppet_v57.section_entries calls partner() for the tint."""
import re
import numpy as np
import bpy

_SWAPS = ((re.compile(r"Left"), "Right"), (re.compile(r"Right"), "Left"), (re.compile(r"left"), "right"), (re.compile(r"right"), "left"), (re.compile(r"LEFT"), "RIGHT"), (re.compile(r"RIGHT"), "LEFT"))
_TOK = re.compile(r"(^|[._\- :])([LRlr])($|[._\- :])")


def pair_name(name):
    """candidate partner names of a joint name (not checked against the rig)"""
    out = []
    m = _TOK.search(name)
    if m:
        c = m.group(2); o = {"L": "R", "R": "L", "l": "r", "r": "l"}[c]; out.append(name[:m.start(2)] + o + name[m.end(2):])
    for rx, rep in _SWAPS:
        if rx.search(name): out.append(rx.sub(rep, name, count=1))
    return out


def partner(core, j):
    """index of the partner joint of joint j, or None; the table is built once per rig"""
    S = core.R.S; key = (str(core.R.map.get("armature", "")), tuple(S.names))   # V611 (R-S9, N6): the table is keyed by the armature and ALL joint names (it was the joint count: a rebuilt map with other names kept stale partners)
    tab = getattr(core, "_v611_pairs", None)
    if tab is None or tab[0] != key:
        t = []
        for i, n in enumerate(S.names):
            p = next((S.idx[c] for c in pair_name(n) if c in S.idx and S.idx[c] != i), None); t.append(p)
        tab = core._v611_pairs = (key, t)
    t = tab[1]
    return t[j] if 0 <= j < len(t) else None


def lateral_now(core, pose):
    """V611 (R-S9): the lateral axis (unit, world) of the character as it stands at the press, from the pose itself: the line between the two mirrored joints that sit nearest to the root (the thighs on a body: they turn with the hips),
    with the up component taken out. No rest frame is involved (pose.W is NOT in the frame of S.Q / R.lat: measured, it differs by the object's own turn), and the object's move, turn and scale are inside the joint positions already.
    Falls back to R.lat (the rest pose lateral axis, from the map frame) when no mirrored pair is found or the pair is degenerate."""
    S = core.R.S; lat = np.asarray(core.R.lat, float); lat = lat / max(np.linalg.norm(lat), 1e-12); up = np.asarray(core.R.up, float); up = up / max(np.linalg.norm(up), 1e-12)
    try:
        best = None
        for i in range(S.N):
            p = partner(core, i)
            if p is None or p < i or S.is_end[i]: continue
            if best is None or S.depth[i] < S.depth[best[0]]: best = (i, p)
        if best is None: return lat
        v = np.asarray(pose.P[best[0]], float) - np.asarray(pose.P[best[1]], float); v = v - (v @ up) * up; nv = np.linalg.norm(v)
        if nv < 0.02 * float(core.R.height): return lat
        v = v / nv
        return v if v @ lat >= 0 else -v
    except Exception as e: print("V611 (R-S9): mirror plane from the rest frame (%r)" % (e,)); return lat


def on(): return bool(getattr(bpy.context.window_manager, "puppet_mirror", False))


def mirror_pre(core, jd, surf, specs, pos, pose):
    """before the session is made: the partner of the dragged joint gets a location pin (press place); returns the mirror record or None"""
    if not on() or (surf is not None and getattr(surf, "kind", None) == "rot"): return None
    jm = partner(core, jd)
    if jm is None: return None
    S = core.R.S; jmn = S.names[jm]
    if jmn in core.pins and (core.pins[jmn].get("loc") is not None or core.pins[jmn].get("stop") or core.pins[jmn].get("lrot")): return None   # the user's own pin or lock on the partner wins
    specs.append(dict(joint=jmn, kind="loc", along=None, id=None)); pos[jm] = np.array(pose.P[jm], float).copy()
    lat = lateral_now(core, pose)   # V611 (R-S9): the character's lateral axis NOW (hips orientation at the press, world space), not the rest pose one
    return dict(jm=jm, jd=jd, P0d=np.array(pose.P[jd], float).copy(), P0m=np.array(pose.P[jm], float).copy(), M=np.eye(3) - 2.0 * np.outer(lat, lat))


def mirror_post(drag):
    """after the press: the default (map) pins of the partner's part are dropped, they would pull against the moving pin"""
    m = getattr(drag, "mirror", None)
    if not m: return
    sess = drag.sess
    sess.part_pins = [q for q in sess.part_pins if q[0] != m["jm"]]; sess._rebuild()


def mirror_move(drag, tw):
    """one mouse move: the partner's pin goes to the mirrored target (tw = the dragged target in scene units, solver frame)"""
    m = getattr(drag, "mirror", None)
    if not m: return
    sess = drag.sess; R = drag.core.R
    newp = m["P0m"] + m["M"] @ (np.asarray(R.to_puppet(tw), float) - m["P0d"]); jm = m["jm"]
    sess.w5_pos[jm] = newp
    sess.pins = [((q[0], newp.copy()) + tuple(q[2:])) if q[0] == jm else q for q in sess.pins]
    sess._complete = False; sess._tight = False; sess._last_t = None; sess._done = False
