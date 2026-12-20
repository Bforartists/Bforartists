"""v611a_hands.py - V611 (A3): fingers as solver chains, and the switch `puppet_hands`.
add_fingers(map, armature): for a Rigify body map (hand joint on DEF-hand.<S>, finger controls f_<finger>.0N.<S> / thumb.0N.<S>, ORG and DEF bones with the same names) it ADDS, in memory, one joint per finger bone
(hinge about the bone's x axis, read from the ORG bone, written to the FK finger control, skin from the DEF bone) and a tip joint per finger, so a fingertip pulled past its reach pulls the hand, the arm and then the body, and a fingertip
can be pinned. The json maps are not edited: the caller writes the changed map into the session folder. Maps of rigs without such bones (the automap of plain skeletons already has a joint per finger bone) are returned unchanged.
The control names are listed in map["_finger_controls"] so the face grab can still scan them when puppet_hands is CONTROLS.
finger_to_solver(name): True when the face grab must leave this control to the solver (puppet_hands == PUPPET and the map has finger joints). Read by face_grab.candidates_at."""
import re
import bpy

FINGERS = ("thumb", "f_index", "f_middle", "f_ring", "f_pinky")
HYPER = 0.25; CURL = 1.9   # V611 (M7): a finger may bend 1.9 rad towards the palm and 0.25 rad the other way (hyperextension); the old range was -1.9..1.9, so a finger could fold backwards
FINGER_RX = re.compile(r"(thumb|index|middle|ring|pinky|finger|palm)", re.I)


_WARNED = set()


def _warn_once(key, text):
    """V611 (R-S6): one printed warning per cause, never a silent fallback"""
    if key not in _WARNED: _WARNED.add(key); print("V611 (R-S6):", text)


def palm_frame(hand, knuckles, side_is_left):
    """V611 (R-S6): (palm unit normal, palm centre) from points in ONE space, no world axes. hand = the wrist (hand head), knuckles = the first finger bone heads in the order index .. pinky (any of them may be missing: the outermost two are used).
    f = along the fingers (wrist to the middle of the knuckles), across = from the first knuckle to the last (index side to pinky side). cross(f, across) points to the BACK of the right hand and to the PALM of the left hand when the hand is
    seen from the arm (derived: left hand flat, palm down, fingers forward, thumb to the body: f = +y, across = -x, f x across = +z = up = the back of the hand, so the palm is -(f x across); the right hand is the mirror image).
    Returns (None, centre) when the knuckles do not span a plane."""
    import numpy as np
    K = [np.asarray(k, float) for k in knuckles]; hand = np.asarray(hand, float); centre = np.mean([hand] + K, axis=0)
    if len(K) < 2: return None, centre
    f = np.mean(K, axis=0) - hand; across = K[-1] - K[0]; n = np.cross(f, across); ln = np.linalg.norm(n)
    if ln < 1e-9 or np.linalg.norm(f) < 1e-9: return None, centre
    n = n / ln
    return (-n if side_is_left else n), centre


def _bone_pts(arm, names):
    """positions (armature space) of the head_local of the bones in `names`, missing ones skipped"""
    import numpy as np
    B = arm.data.bones; return [np.array(B[n].head_local) for n in names if n in B]


def _vec_world(arm, v):
    import numpy as np
    return np.array(arm.matrix_world)[:3, :3] @ np.asarray(v, float)


def _palm_normal(arm, side):
    """V611 (M7, R-S6): unit WORLD vector pointing out of the palm of the `side` ('L' / 'R') Rigify hand and the palm centre (world), computed in armature space from the hand bone and the finger layout (palm_frame), then carried to the world with the
    object's matrix: a moved, rotated or scaled object, an A pose or a T pose and a hand without a pinky (the outermost two fingers are used) all give the same answer. Raises when the layout cannot be read."""
    import numpy as np
    Mw = np.array(arm.matrix_world); B = arm.data.bones
    hand = np.array(B["DEF-hand." + side].head_local); ks = _bone_pts(arm, ["DEF-%s.01.%s" % (f, side) for f in FINGERS[1:]])
    n, c = palm_frame(hand, ks, side == "L")
    if n is None: raise ValueError("fewer than two finger roots")
    return Mw[:3, :3] @ n, Mw[:3, :3] @ c + Mw[:3, 3]


def _numeric_axis(c, to_centre, palm):
    """V611 (R-S7): the axis of a one-sided hinge: a positive angle about it moves the tip (chain vector c from the joint to the tip) toward the palm centre (to_centre = palm centre - tip). The part of the wish that is across the bone decides:
    axis = c x wish; when the wish is along the bone (nothing to learn) the palm normal is used (axis = c x palm). Returns a unit vector or None."""
    import numpy as np
    ch = c / (np.linalg.norm(c) + 1e-12); w = to_centre - (to_centre @ ch) * ch
    if np.linalg.norm(w) < 0.2 * (np.linalg.norm(to_centre) + 1e-12): w = palm - (palm @ ch) * ch
    ax = np.cross(ch, w); nr = np.linalg.norm(ax)
    return None if nr < 1e-9 else ax / nr


THUMB_CONE = 0.9   # V611 (R-S7): the first thumb bone is a ball joint, a rotation vector up to this many rad on every axis of its rest frame (about 50 degrees: a cone, no twist range of its own)


def _curl_axis(arm, side, f, i, palm, centre=None):
    """V611 (M7, R-S7): (axis, sign) of finger bone `f`.0`i`.`side` for a hinge. The axis is found from the geometry (not from the bone roll, which is often not curl-aligned): the fingers: chain x palm normal, so a POSITIVE angle moves the tip along the palm
    normal; the thumb bones 2 and 3: the axis about which the tip moves toward the palm centre (_numeric_axis). Sign is always +1 (positive = towards the palm). Returns (axis, 1.0, quality in 0..1)."""
    import numpy as np
    Mw = np.array(arm.matrix_world); B = arm.data.bones; nm = "%s.%02d.%s" % (f, i, side)
    head = Mw[:3, :3] @ np.array(B["DEF-" + nm].head_local) + Mw[:3, 3]; tip = Mw[:3, :3] @ np.array(B["DEF-%s.03.%s" % (f, side)].tail_local) + Mw[:3, 3]
    c = tip - head
    ax = _numeric_axis(c, (centre - tip) if (f == "thumb" and centre is not None) else palm * np.linalg.norm(c), palm)
    if ax is None: raise ValueError("no hinge axis for " + nm)
    return ax, 1.0, 1.0


def add_fingers(m, arm):
    J = m["joints"]; fk = m["fk"]; mf = m.setdefault("mesh_follow", {}); pb = arm.pose.bones; added = 0; ctrls = []
    for side in ("L", "R"):
        hand = next((k for k, v in J.items() if v.get("bone") == "DEF-hand." + side and v.get("end") == "head"), None)
        if hand is None or not any(("DEF-%s.01.%s" % (f, side)) in pb for f in FINGERS): continue   # V611 (R-S6): a hand without finger bones (simple hands) has nothing to curl and nothing to warn about
        try: palm, centre = _palm_normal(arm, side)   # V611 (M7, R-S6): which way the palm faces, from the rig's own frame, to tell the curl from the hyperextension
        except Exception as e: palm = centre = None; _warn_once("palm" + side, "palm direction not found for the %s hand (%r): its fingers keep the symmetric +-%.1f rad range" % (side, e, CURL))
        for f in FINGERS:
            names = ["%s.%02d.%s" % (f, i, side) for i in (1, 2, 3)]
            if not all(n in pb and "DEF-" + n in pb and "ORG-" + n in pb for n in names): continue
            prev = hand
            for i, n in enumerate(names, 1):
                jn = "%s_%d_%s" % (f, i, side)
                hg = dict(axis="bone_x", range_rad=[-CURL, CURL]); kind = "hinge"   # V611 (M7): without a palm direction the old symmetric range stays (warned above)
                if palm is not None:
                    if f == "thumb" and i == 1: kind = "ball"   # V611 (R-S7): the first thumb bone is a ball joint with a cone
                    else:
                        try: ax, sg, q = _curl_axis(arm, side, f, i, palm, centre); hg = dict(axis=[float(x) for x in ax], range_rad=[-HYPER, CURL])   # V611 (R-S7): geometric axis, positive = towards the palm (centre)
                        except Exception as e: _warn_once("axis" + n, "no hinge axis for %s (%r): symmetric range" % (n, e))
                J[jn] = dict(parent=prev, bone="DEF-" + n, end="head", kind=kind, read="ORG-" + n)
                if kind == "hinge": J[jn]["hinge"] = hg
                else: J[jn]["box_rad"] = [[-THUMB_CONE] * 3, [THUMB_CONE] * 3]   # V611 (R-S7): cone of the first thumb bone
                fk[jn] = dict(control=n, gain=1.0); mf["DEF-" + n] = jn; ctrls.append(n); prev = jn; added += 1
            J["%s_tip_%s" % (f, side)] = dict(parent=prev, bone="DEF-" + names[-1], end="tail", kind="tip"); added += 1
    if added: m["_finger_controls"] = ctrls; m["_finger_joints"] = added
    return added


def hinge_plain_fingers(m, arm):
    """V611 (M7, R-S6, R-S7): the finger bones of a plain skeleton (Mixamo: <prefix>LeftHandIndex1..3) are ball joints without limits in the automap, so a pulled fingertip folds backwards. Make index, middle, ring and pinky bones hinges that curl
    towards the palm: axis = chain direction x palm normal (so a positive angle moves the tip along the palm normal), range -0.25 .. 1.9 rad. The palm normal comes from the hand's own frame (palm_frame: wrist, knuckle row, which hand), in armature space,
    so the object's place, turn and scale do not matter; a hand without a pinky uses its outermost two fingers. Thumb: the first bone a ball joint with a cone (THUMB_CONE), the next ones one-sided hinges about the axis that moves the tip toward the palm centre.
    A hand whose layout cannot be read keeps its automap joints and one warning is printed. Returns the number of joints changed."""
    import numpy as np
    J = m["joints"]; B = arm.data.bones; Mw = np.array(arm.matrix_world); changed = 0
    def hd(n): return Mw[:3, :3] @ np.array(B[n].head_local) + Mw[:3, 3]
    def tl(n): return Mw[:3, :3] @ np.array(B[n].tail_local) + Mw[:3, 3]
    for side in ("Left", "Right"):
        hands = [b.name for b in B if b.name.endswith(side + "Hand")]
        if not hands: continue
        hand = hands[0]; pre = hand[:-len(side + "Hand")]; fb = lambda f, i: "%s%sHand%s%d" % (pre, side, f, i)
        ks = [fb(f, 1) for f in ("Index", "Middle", "Ring", "Pinky") if fb(f, 1) in B]
        pn_a, cen_a = palm_frame(np.array(B[hand].head_local), [np.array(B[k].head_local) for k in ks], side == "Left")
        if pn_a is None: _warn_once("plain" + side, "palm direction not found for %s (fewer than two finger roots): its finger joints stay as the automap made them" % hand); continue
        palm = Mw[:3, :3] @ pn_a; palm /= np.linalg.norm(palm) + 1e-12; centre = Mw[:3, :3] @ cen_a + Mw[:3, 3]
        for fg_ in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            bones = [fb(fg_, i) for i in (1, 2, 3, 4) if fb(fg_, i) in B]
            if len(bones) < 2: continue
            end = tl(bones[-1])
            for bi, bn in enumerate(bones):
                e = J.get(bn)
                if not e or e.get("kind", "ball") == "hinge" or e.get("end") != "head": continue
                if fg_ == "Thumb" and bi == 0:
                    e["kind"] = "ball"; e["box_rad"] = [[-THUMB_CONE] * 3, [THUMB_CONE] * 3]; changed += 1; continue   # V611 (R-S7): first thumb bone: a ball joint with a cone
                c = end - hd(bn)
                if np.linalg.norm(c) < 1e-6: continue
                ax = _numeric_axis(c, (centre - end) if fg_ == "Thumb" else palm * np.linalg.norm(c), palm)   # V611 (R-S7): thumb: the axis that moves the tip toward the palm centre; fingers: chain x palm
                if ax is None: continue
                e["kind"] = "hinge"; e["hinge"] = dict(axis=[float(x) for x in ax], range_rad=[-HYPER, CURL]); e.pop("box_rad", None); changed += 1
    return changed


FINGER_JOINT_RX = re.compile(r"(thumb|index|middle|ring|pinky)", re.I)   # V611 (R-S8): the joints that are solver finger joints (the palm and the finger masters of the old regex are not)


def solver_finger_controls(core):
    """V611 (R-S8): the set of control names the solver really writes for its finger joints: the fk control, the read bone and the bone of every finger joint, plus map["_finger_controls"]. Cached on the core (per map).
    Everything else that looks like a finger control (palm, finger master, tweaks) stays grabbable by the face grab in Puppet hands mode."""
    v = getattr(core, "_v611_fctl", None)
    if v is None or v[0] is not core.R.map:
        m = core.R.map; J = m["joints"]; fk = m.get("fk", {}); out = set(m.get("_finger_controls", []))
        for k, j in J.items():
            if j.get("kind") == "tip" or not (FINGER_JOINT_RX.search(k) or FINGER_JOINT_RX.search(str(j.get("bone", "")))): continue
            out.add(str(j.get("bone", ""))); out.add(str(j.get("read", "")))
            if k in fk: out.add(str(fk[k].get("control", "")))
        out.discard(""); v = (m, out); core._v611_fctl = v
    return v[1]


def solver_has_fingers(core):
    """does this rig's solver have a joint per finger bone? (cached on the core)"""
    v = getattr(core, "_v611_fingers", None)
    if v is None or v[0] is not core.R:
        J = core.R.map["joints"]; v = (core.R, sum(1 for k, j in J.items() if FINGER_RX.search(k) or FINGER_RX.search(str(j.get("bone", "")))) >= 5); core._v611_fingers = v
    return v[1]


def finger_to_solver(name):
    """True: the face grab leaves the finger control `name` to the body solver"""
    try:
        if bpy.context.window_manager.puppet_hands != 'PUPPET': return False
        import puppet_window as PW
        return bool(PW.CORE.ready and solver_has_fingers(PW.CORE) and name in solver_finger_controls(PW.CORE))   # V611 (R-S8): only the controls the solver writes (was: any name that looks like a finger or a palm)
    except Exception: return False
