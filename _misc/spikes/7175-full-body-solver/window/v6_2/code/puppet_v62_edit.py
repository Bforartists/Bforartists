"""V62 (item 1): the animator's explicit edit wins on its frame.

The rule (tests in tests/p62):
 * A pose key the animator makes OUTSIDE the puppet tool (normal mode: I key, Auto key, Dope Sheet / Graph Editor edits) on a control, on a frame that lies inside a contact, is an EXPLICIT EDIT of that control on that frame.
 * On that frame the live solve (and the bake, which uses the same solve) keeps the control exactly as keyed: its joint is locked (rotation lock; an IK target is pinned) and the rest of the body is solved around it to meet the
   hold if it still can. If it cannot, the key wins: the hold is broken on that frame by N mm and the tool says so. The bone itself never moves.
 * Between the edited frame and the neighbouring keys of that control the edit fades out along a smooth hat (weight 1 on the frame, 0 at the neighbouring key, 3 to 12 frames away): the explicit control is set to
   free-solve + weight * (the animator's curve - free-solve) and locked at that value, the rest solves around it. No pop beyond the animator's own curve.
 * HOW the tool tells the animator's key from its own: not by key type (the animator may change a key made by the puppet, and Blender keeps the type), but by who was acting. Every puppet action (drag release, pin switch,
   contact toggle) calls note_tool_action() before the keys are read again: those changes are never explicit edits, and a puppet pose on a frame clears every explicit edit of that frame (the frame is the puppet's again).
   Every other change of a pose key (new key, moved value) that the keys show at the next read is an edit, if it lies inside a contact and the keyed value differs from what the tool had shown on that frame
   (a whole-pose key that stores the shown pose marks only the controls the animator really changed).
 * What is stored: records (control, frame) -> {channel: keyed value}, kept in memory for the whole session (so undo / redo of the key brings its edit back by value) and written into the object's property
   `_puppet_edits` before every save (so it survives save and reload). A record is ACTIVE only while the keys still hold exactly its values: delete the key, or change it with the puppet, and it is off. A key moved in time
   (Dope Sheet) takes its record along (matched by value); a key changed in the Graph Editor becomes a new record with the new value.
 * Never written into the animator's action: nothing here writes an f-curve."""
# V62 (item 1): every line of this file is new (the rule of the animator's explicit edit)
import json, math, os  # RV62 (finding 1)
import bpy
import puppet_v57 as V57
import puppet_v60 as V60

PROP = "_puppet_edits"
EPS = 1e-5
SHOWN_EPS = 1e-4
H_MIN = 3.0; H_MAX = 12.0; H_NONE = 3.0
RULE_B = os.environ.get("PUPPET_RV62_RULE", "b") != "a"  # RV62 (finding 1): rule b (default): the key wins and nothing else moves on its frame; the fade around it carries the animator's change and ends at the neighbouring key. PUPPET_RV62_RULE=a gives v6.2 as delivered (the body re-solved around the key), for comparisons
X = dict(edits={}, keysnap=None, resync=True, tool=False, active=[], loaded=False, shown={}, clear_frames=set(), detected=0, last=[], raw={}, pre={}, vis={}, cleared={})  # RV62 (finding 1): vis = what the frame showed of the edited channels before the first edit; raw = the animator's pose per frame before the solve; pre = the edited channels' values before the edit; cleared = records a puppet pose took off (an undo brings them back)
SLOTS = V60.SLOTS


def reset():
    X.update(edits={}, keysnap=None, resync=True, tool=False, active=[], loaded=False, shown={}, clear_frames=set(), last=[], raw={}, pre={}, vis={}, cleared={})  # RV62 (finding 1)


def key_snapshot(R, controls):
    """{(ctrl, slot_index, array_index): {frame: value}} of the pose channel keys of the given controls (the animator's action only)"""
    ctrls = set(controls); out = {}
    for fc, _ in V57.all_fcurves(R.ob):
        m = V60.RE_CH.match(fc.data_path)
        if not m or m.group(1) not in ctrls: continue
        out[(m.group(1), SLOTS.index(m.group(2)), fc.array_index)] = {round(k.co.x, 3): float(k.co.y) for k in fc.keyframe_points}
    return out


def note_tool_action(frame=None, clear=True):
    """a puppet action is about to be read back: its changes are the tool's own; when it posed a frame, every explicit edit of that frame is cleared"""
    X["tool"] = True
    if clear and frame is not None:
        fk = round(float(frame), 3)
        for k in [k for k in X["edits"] if abs(k[1] - fk) < 1e-3]: X["cleared"][k] = X["edits"].pop(k)  # RV62 (finding 2): kept aside: an undo of the puppet pose brings the animator's key back, and its record with it
        X["clear_frames"].add(fk)


def after_undo():  # RV62 (finding 2)
    X["resync"] = True; X["loaded"] = False  # RV62 (finding 2): was one line
    for k, rec in X["cleared"].items(): X["edits"].setdefault(k, rec)  # RV62 (finding 2): a record acts only while the keys hold its values, so giving the cleared ones back is safe: after the undo of a puppet pose the animator's key is back and wins again
    X["cleared"] = {}  # RV62 (finding 2)


def load_persisted(c):
    try: d = json.loads(c.R.ob.get(PROP) or "[]")
    except Exception: d = []
    for row in d:  # RV62 (finding 1)
        ctrl, f, ch = row[0], row[1], row[2]  # RV62 (finding 1)
        X["edits"].setdefault((ctrl, round(float(f), 3)), {}).update({(int(s), int(i)): float(v) for s, i, v in ch})
        if len(row) > 3: X["pre"].setdefault((ctrl, round(float(f), 3)), {}).update({(int(s), int(i)): float(v) for s, i, v in row[3]})  # RV62 (finding 1): the values before the edit
        if len(row) > 4: X["vis"].setdefault((ctrl, round(float(f), 3)), {}).update({(int(s), int(i)): float(v) for s, i, v in row[4]})  # RV62 (finding 1)
    X["loaded"] = True


def save_persisted(c):
    """before a save: the active records go into the object (they are not an undo concern here: the session list keeps the rest)"""
    try:
        rows = [[ctrl, f, [[s, i, v] for (s, i), v in ch.items()], [[s, i, v] for (s, i), v in X["pre"].get((ctrl, f), {}).items()], [[s, i, v] for (s, i), v in X["vis"].get((ctrl, f), {}).items()]] for (ctrl, f), ch in X["edits"].items() if is_active(ctrl, f, ch)]  # RV62 (finding 1): the values before the edit travel with it
        if rows: c.R.ob[PROP] = json.dumps(rows)
        elif PROP in c.R.ob.keys(): del c.R.ob[PROP]
    except Exception as e: print("puppet edits save:", repr(e))


def is_active(ctrl, f, ch):
    ks = X["keysnap"]
    if not ks: return False
    for (s, i), v in ch.items():
        d = ks.get((ctrl, s, i))
        if d is None: return False
        kv = d.get(f)
        if kv is None or abs(kv - v) > EPS: return False
    return True


def _spans(hold):
    return [(k["a"], k["e"]) for k in hold]


def _inside(spans, f):
    return any(a - 1e-6 <= f <= e + 1e-6 for a, e in spans)


def update(c, hold, controls):
    """called by LIVE.refresh at the start of every read of the keys: compares the keys with the last read, makes the records, works out the active list"""
    R = c.R
    if not X["loaded"]: load_persisted(c)
    new = key_snapshot(R, controls); old = X["keysnap"]
    if old is None or X["resync"] or X["tool"]:
        X["keysnap"] = new; X["resync"] = False; X["tool"] = False; X["last"] = []
    else:
        X["last"] = detect(c, old, new, hold)
        X["keysnap"] = new
    X["active"] = [(ctrl, f) for (ctrl, f), ch in X["edits"].items() if is_active(ctrl, f, ch)]
    sp_ = _spans(hold); X["plant_frames"] = {a for a, e in sp_ if not any(a2 < a <= e2 + 1e-6 for a2, e2 in sp_)}  # RV62 (finding 5): a key on the first frame of a contact (no older contact running there) moves the plant itself: the hold already follows it, so it gets no fade of its own (the fade added the change twice: 5 mm off on the next frames)
    if X["last"]: save_persisted(c)  # RV62 (finding 2): written into the object at once, not only at a save: an autosave, a crash file or a file reopened after a crash keeps the animator's edits (it lost them, and their keys were overridden by the hold again)


def detect(c, old, new, hold):
    spans = _spans(hold); chg = {}; rem = {}; made = []
    for ch in set(old) | set(new):
        o = old.get(ch, {}); n = new.get(ch, {})
        for f, v in n.items():
            if f not in o or abs(o[f] - v) > EPS: chg.setdefault(ch[0], {}).setdefault(f, {})[(ch[1], ch[2])] = (v, f in o, o.get(f))  # RV62 (finding 1): the old key value too
        for f, v in o.items():
            if f not in n: rem.setdefault(ch[0], {}).setdefault(f, {})[(ch[1], ch[2])] = v
    for ctrl, rf in rem.items():   # keys moved in time: the same values reappear on another frame (all channels of the control that moved)
        for f0, vals in list(rf.items()):
            for f1, nv in list(chg.get(ctrl, {}).items()):
                if f1 == f0 or any(x_[1] for x_ in nv.values()): continue  # RV62 (finding 1)
                if all(k in nv and abs(nv[k][0] - v) <= EPS for k, v in vals.items()) and len(nv) == len(vals):
                    rec = X["edits"].get((ctrl, f0))
                    if rec is not None: X["edits"][(ctrl, f1)] = dict(rec); X["pre"][(ctrl, f1)] = dict(X["pre"].get((ctrl, f0), {})); X["vis"][(ctrl, f1)] = dict(X["vis"].get((ctrl, f0), {}))   # the old record stays (it is off while the key is away; an undo of the move brings it back)  # RV62 (finding 1)
                    chg[ctrl].pop(f1); break
    for ctrl, fr in chg.items():
        for f, vals in fr.items():
            if not _inside(spans, f): continue
            sh = X["shown"].get(round(f, 4)); edited = {}; rw = X["raw"].get(round(f, 4)); pre = {}; vis = {}  # RV62 (finding 1)
            others_as_shown = sh is not None and any(cc != ctrl and _keyed_as_shown(chg, cc, f, sh) for cc in chg)  # RV62 (finding 1): other controls keyed on this frame in the same read with what was shown (an I key on the whole pose)
            cand = {}  # RV62 (finding 1): per channel: (keyed value, shown before, value before, changed)
            for (s, i), (v, _, ov) in vals.items():  # RV62 (finding 1)
                shown_v = None
                if sh is not None and ctrl in sh:
                    try: shown_v = float(sh[ctrl][s][i])
                    except Exception: shown_v = None
                pv = shown_v if others_as_shown else (ov if ov is not None else None)  # RV62 (finding 1): what this channel held before the edit: the old key, or the animator's curve on this frame before the key (raw), or, after a whole-pose key, what was shown
                if pv is None and rw is not None and ctrl in rw:  # RV62 (finding 1)
                    try: pv = float(rw[ctrl][s][i])  # RV62 (finding 1)
                    except Exception: pv = None  # RV62 (finding 1)
                hit = shown_v is None or abs(shown_v - v) > SHOWN_EPS or (ctrl, f) in X["active"]  # RV62 (finding 2): a key that already was an edit stays one when it is nudged by less than the threshold (a Graph Editor nudge of 5e-5 dropped the record and the hold took the key over)
                if hit and pv is not None and ov is None and not others_as_shown and abs(pv - v) <= SHOWN_EPS and (ctrl, f) not in X["active"]: hit = False  # RV62 (finding 4): a new key that holds exactly the animator's own curve value changes nothing (Graph Editor "Bake keyframes", a key inserted on the curve): not an edit, the hold goes on (they all became edits and the foot slid up to 28 mm)
                cand[(s, i)] = (v, shown_v, pv, hit)  # RV62 (finding 1)
            slots = {s for (s, i), x_ in cand.items() if x_[3]}  # RV62 (finding 1): an edit takes the whole channel group (all four quaternion values): with only the values that moved by more than 1e-4 the pose before the edit was not rebuilt exactly (a toe moved 2.8 mm after the key)
            for (s, i), (v, shown_v, pv, hit) in cand.items():  # RV62 (finding 1)
                if s not in slots: continue  # RV62 (finding 1)
                edited[(s, i)] = v  # RV62 (finding 1)
                if pv is not None: pre[(s, i)] = pv  # RV62 (finding 1)
                if shown_v is not None: vis[(s, i)] = shown_v  # RV62 (finding 1)
            if edited:
                X["edits"].setdefault((ctrl, f), {}).update(edited); made.append((ctrl, f)); X["detected"] += 1
                if (ctrl, f) not in X["active"] or not X["pre"].get((ctrl, f)): X["pre"][(ctrl, f)] = pre; X["vis"][(ctrl, f)] = vis  # RV62 (finding 1): the first edit of a frame keeps what was there before the animator touched it (a second key on top of a live edit keeps it too)
    return made


def _keyed_as_shown(chg, cc, f, sh):  # RV62 (finding 1)
    v_ = chg.get(cc, {}).get(f)  # RV62 (finding 1)
    if not v_ or cc not in sh: return False  # RV62 (finding 1)
    try: return all(abs(float(sh[cc][s][i]) - x_[0]) <= SHOWN_EPS for (s, i), x_ in v_.items())  # RV62 (finding 1)
    except Exception: return False  # RV62 (finding 1)


def record_raw(f, snap):  # RV62 (finding 1): the animator's pose of a frame before the live solve (what a new key replaces)
    rw = X["raw"]  # RV62 (finding 1)
    if len(rw) > 6000: rw.clear()  # RV62 (finding 1)
    rw[round(float(f), 4)] = snap  # RV62 (finding 1)


def without_edit(base, xs):  # RV62 (finding 1)
    """the animator's pose at this time with their explicit edits taken out (weight w: w times the edit's change is taken back; on the keyed frame exactly the values before the edit)"""  # RV62 (finding 1)
    return _offset(base, xs, "pre", -1.0)  # RV62 (finding 1)


def with_edit(free, base, xs):  # RV62 (finding 1)
    """the shown pose: the free solve (the hold, as if there were no edit) plus the animator's change of the edited channels, weighted; on the keyed frame the control is exactly as keyed"""  # RV62 (finding 1)
    out = _offset(free, xs, "vis", 1.0)  # RV62 (finding 1)
    for ctrl, f, w in xs:  # RV62 (finding 1)
        if w >= 1.0 - 1e-9 and ctrl in base: out[ctrl] = base[ctrl]  # RV62 (finding 1)
    return out  # RV62 (finding 1)


def _offset(snap, xs, ref, sign):  # RV62 (finding 1)
    """snap + sign * sum over the edits of weight * (keyed value - reference value) on the edited channels (reference: pre = the animator's curve before the edit, vis = what was shown before it)"""  # RV62 (finding 1)
    out = dict(snap); acc = {}  # RV62 (finding 1)
    for ctrl, f, w in xs:  # RV62 (finding 1)
        rec = X["edits"].get((ctrl, f)) or {}; rf = X[ref].get((ctrl, f)) or X["pre"].get((ctrl, f)) or {}  # RV62 (finding 1)
        for (s, i), kv in rec.items():  # RV62 (finding 1)
            if (s, i) in rf: acc.setdefault(ctrl, {})[(s, i)] = acc.get(ctrl, {}).get((s, i), 0.0) + w * (kv - rf[(s, i)])  # RV62 (finding 1)
    for ctrl, d in acc.items():  # RV62 (finding 1)
        if ctrl not in out: continue  # RV62 (finding 1)
        ent = [list(x) for x in out[ctrl]]  # RV62 (finding 1)
        for (s, i), dv in d.items(): ent[s][i] += sign * dv  # RV62 (finding 1)
        if any(s == 1 for s, _ in d):  # RV62 (finding 1): a quaternion stays a unit quaternion
            n = math.sqrt(sum(q * q for q in ent[1])) or 1.0; ent[1] = [q / n for q in ent[1]]  # RV62 (finding 1)
        out[ctrl] = tuple(tuple(x) for x in ent)  # RV62 (finding 1)
    return out  # RV62 (finding 1)


# ======================================================================================================================================================
# at solve time
# ======================================================================================================================================================
def weight(c, ctrl, f, t):
    """1 on the frame, 0 at the neighbouring key of that control (3 to 12 frames away), a smooth hat between"""
    if abs(t - f) < 1e-6: return 1.0
    ks = X["keysnap"] or {}; fr = sorted({x for (cc, _, _), d in ks.items() if cc == ctrl for x in d})
    prev = [x for x in fr if x < f - 1e-6]; nxt = [x for x in fr if x > f + 1e-6]
    h = (f - prev[-1] if prev else H_NONE) if t < f else (nxt[0] - f if nxt else H_NONE)
    h = min(h, H_MAX) if RULE_B else min(max(h, H_MIN), H_MAX); s = abs(t - f) / h  # RV62 (finding 1): the fade ends AT the neighbouring key (there the frame shows that key, or the hold): with at least 3 frames it ran past a key 1 or 2 frames away (a pop at that key)
    if s >= 1.0: return 0.0
    return 1.0 - (3 * s * s - 2 * s * s * s)


def at(c, t):
    """[(control, frame, weight)] of the active explicit edits that act at time t (weight > 0), nearest frame per control"""
    best = {}; allw = []  # RV62 (finding 1)
    for ctrl, f in X["active"]:
        if abs(t - f) > H_MAX + 1e-6: continue
        if RULE_B and any(abs(f - a) < 1e-6 for a in X.get("plant_frames", ())): continue  # RV62 (finding 5)
        w = weight(c, ctrl, f, t)
        if w > 1e-6: allw.append((ctrl, f, w))  # RV62 (finding 1)
        if w > 1e-6 and (ctrl not in best or w > best[ctrl][1]): best[ctrl] = (f, w)
    if RULE_B: return sorted(allw)  # RV62 (finding 1): every edit that acts here (two edits of one control next to each other add up to a smooth change from one to the other; picking the nearer one switched halfway)
    return [(ctrl, f, w) for ctrl, (f, w) in best.items()]


def frames_of_edits(): return sorted({f for _, f in X["active"]})


def joint_of(items, ctrl):
    """(joint name, kind) of the plan item that writes this control (rot, ik_target, pole, translate), or (None, None)"""
    for it in items:
        if it[0] == ctrl: return it[2], it[1]
    return None, None


def blend(a, b, w):
    """snapshot entry (5 tuples) a -> b with weight w; quaternions blended and renormalised"""
    out = []
    for slot, (x, y) in enumerate(zip(a, b)):
        v = [p + w * (q - p) for p, q in zip(x, y)]
        if slot == 1:
            n = math.sqrt(sum(q * q for q in v)) or 1.0; v = [q / n for q in v]
        out.append(tuple(v))
    return tuple(out)


def record_shown(f, snap):
    sh = X["shown"]
    if len(sh) > 6000: sh.clear()
    sh[round(float(f), 4)] = snap


def breaks_text(frame, mm): return "your key at frame %d breaks the contact by %.0f mm (puppet mode plants it again)" % (int(round(frame)), mm)  # RV62 (finding 1): with rule b the animator decides; the line says how to plant it again
