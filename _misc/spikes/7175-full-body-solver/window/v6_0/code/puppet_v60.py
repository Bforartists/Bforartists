"""V60: CONTACTS, ONE-WAY. (replaces puppet_v59.py; the keys of a contact and the plant rule are the same idea, the refresh machinery is gone)

The model (the animator's decisions):
 * ONE-WAY. The write-down happens ONLY as the result of the animator's own puppet action (a drag released with Auto key, a pin / lock switched, "Rebuild all"). There is NO depsgraph handler, NO timer that scans
   the action, no refresh: in normal mode and whenever the tool is not the one acting, this module changes nothing. (register() only remembers the core; undo_post only forgets caches.)
 * A contact = a 0/1 property key pair on the pose bone (`contact`, `contact_rot`; locks: `lock_stop`, `lock_rot`), constant interpolation. Value 1 at frame A, value 0 at frame B (the frame of the OFF key):
   the joint is held on the whole frames A .. B-1 and free from B (B is where the animator poses the foot off the plant). No off key: held to the last key of the rig.
 * The plant is not stored: it is the joint's world place on the contact's first frame, read from the animation (re-read on re-entry).
 * How a contact is held (choose_method, shown as grey text): M1 the rig's own IK (switching FK->IK by itself when needed), M2 a native IK holder (Empty + IK constraint, keyed influence), long chains M2-long,
   M3 reduced in-between keys (few keys that keep the held joint within a tolerance of the plant). Keys the tool generates have key type GENERATED; keys the animator makes by posing in the puppet are EXTREME.
Every change vs v5.9 is marked `# V60 (item N): why` in the window files; this file is new.
"""
import re, json, math, time
import numpy as np
import bpy
import puppet_v57 as V57
from bpy.app.handlers import persistent

STATE_KEY = "_puppet_v60"
PROPS = {"loc": "contact", "rot": "contact_rot", "stop": "lock_stop", "lrot": "lock_rot"}
RE_BONE = re.compile(r'^pose\.bones\["(.+)"\]\["((?:contact_rot|contact|lock_stop|lock_rot)(?:_head)?)"\]$')
RE_OBJ = re.compile(r'^\["((?:contact_rot|contact|lock_stop|lock_rot)(?:_head)?)__(.+)"\]$')
SLOTS = ("location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale")
RE_CH = re.compile(r'^pose\.bones\["(.+)"\]\.(location|rotation_quaternion|rotation_euler|rotation_axis_angle|scale)$')
TOL_V = 1e-7
HOLD_TOL_MM = 1.0                     # V60 (item 3, M3): the held joint stays within this of the plant on every whole and half frame (setting)
OTHER_TOL_MM = 3.0                    # V60 (item 3, M3): the other joints stay within this of the dense solve
REFINE = 2; REFINE_MM = 0.1           # as v5.9: extra solving passes until every held joint is within this of its plant
ROOT_GIVE_MM = 1.0; ROOT_GIVE_FRAC = 0.05; PIN_ROOT = True
METHODS = ("KEYS", "HOLDER", "HOLDER_LONG", "RIG_IK", "LAYER")
MECHANISM = ["LAYER"]                  # V60 (method L): "AUTO" = IK first (M1, M2, M3), "LAYER" = the generated holding goes to a separate NLA layer
FORCE_METHOD = [None]                 # tests: None = automatic
M2_LONG = ["b"]                       # V60 (item 3): which prototype holds long chains ("a" Spline IK, "b" plain IK with stiffness); set by the decision of the measurements
KIND_ORDER = ("loc", "rot", "stop", "lrot")
KEY_TYPE_POSE = 'EXTREME'; KEY_TYPE_AUTO = 'GENERATED'


def ik(x): return int(round(float(x) * 1000.0))


# ======================================================================================================================================================
# names: which pose bone carries which property
# ======================================================================================================================================================
def joint_bone(R, jn):
    b = R.map["joints"][jn]["bone"]
    return b if b in R.pb else R.org[R.S.idx[jn]]


def prop_for(R, jn, kind):
    base = PROPS[kind]; J = R.map["joints"][jn]; bn = J["bone"]
    if J.get("end") == "head" and any(o != jn and v["bone"] == bn and v.get("end") == "tail" for o, v in R.map["joints"].items()): base += "_head"
    return base


def joint_for(R, bone, prop):
    head = prop.endswith("_head"); js = [(jn, v) for jn, v in R.map["joints"].items() if v["bone"] == bone and jn in R.S.idx]
    tails = [jn for jn, v in js if v.get("end") == "tail"]; heads = [jn for jn, v in js if v.get("end") != "tail"]
    if head: return heads[0] if heads else None
    return tails[0] if tails else (heads[0] if heads else None)


def kind_of(prop):
    p = prop.replace("_head", "")
    return {"contact": "loc", "contact_rot": "rot", "lock_stop": "stop", "lock_rot": "lrot"}[p]


def can_carry(R):
    ob = R.ob
    return not (ob.library is not None or ob.override_library is not None or ob.data.library is not None)


def dp_for(R, jn, kind):
    bone = joint_bone(R, jn); prop = prop_for(R, jn, kind)
    if can_carry(R): return 'pose.bones["%s"]["%s"]' % (bone, prop), bone, prop, "bone"
    return '["%s__%s"]' % (prop, bone), bone, prop, "object"


def remove_points(fc, pred):
    kp = fc.keyframe_points; idx = [i for i in range(len(kp)) if pred(kp[i])]
    for i in reversed(idx): kp.remove(kp[i])
    return len(idx)


def pretty(jn): return V57.pretty(jn)


class Contact(dict):
    def key(self): return (self["jn"], self["kind"], self["a"])

    @property
    def span(self): return (self["a"], self["e"])


def range_text(c): return ("%d-%d" % (c["a"], c["e"])) if c["b"] is not None else ("from %d" % c["a"])


# ======================================================================================================================================================
# the engine: reading, plants, methods
# ======================================================================================================================================================
class Engine:
    def __init__(self, core):
        self.core = core; self.enabled = True; self.plants = {}; self.methods = {}; self.loose = {}; self.msgs = []; self.last_report = {}; self.hold_tol = HOLD_TOL_MM; self.status = "up to date"; self.in_build = False; self.ease = 0
        self.log = []; self.entered = False; self.notes = []

    @property
    def R(self): return self.core.R

    @property
    def ob(self): return self.core.R.ob

    # ---- state on the object (travels with undo / save) ----------------------------------------------------------------------------------------------
    def load(self):
        t = self.ob.get(STATE_KEY)
        try: st = json.loads(t) if t else {}
        except Exception: st = {}
        st.setdefault("rec", {}); st.setdefault("adj", {}); st.setdefault("coll_created", False)
        return st

    def save(self, st): self.ob[STATE_KEY] = json.dumps(st)

    # ---- reading the keys -----------------------------------------------------------------------------------------------------------------------------
    def last_key(self):
        m = 0
        for fc, _ in V57.all_fcurves(self.ob):
            if fc.data_path.startswith("pose.bones[") and "contact" not in fc.data_path and "lock_" not in fc.data_path and len(fc.keyframe_points):
                m = max(m, int(round(max(k.co.x for k in fc.keyframe_points))))
        return m

    def read(self):
        """the contacts and locks the keys say, sorted. Held whole frames a .. e (e = b - 1; no off key: the last key of the rig)"""
        R = self.R; out = []; last = None
        for fc, ow in V57.all_fcurves(self.ob):
            dp = fc.data_path; m = RE_BONE.match(dp)
            if m: bone, prop = m.group(1), m.group(2)
            else:
                m = RE_OBJ.match(dp)
                if not m: continue
                prop, bone = m.group(1), m.group(2)
            if fc.array_index != 0: continue
            jn = joint_for(R, bone, prop)
            if jn is None: continue
            kind = kind_of(prop); co = sorted((k.co.x, k.co.y) for k in fc.keyframe_points); cur = None; cur_v = None  # RV60 (finding 8)
            for f, v in co:
                if v > 0.5 and cur is not None and abs(v - cur_v) > 0.25 and int(round(f)) > cur:  # RV60 (finding 8): another ON value (1 -> 2 -> 1) on the frame where a contact ends: that contact ends there and a new one starts (two contacts with no free frame between them)
                    out.append(Contact(jn=jn, kind=kind, bone=bone, prop=prop, a=cur, b=int(round(f)), e=int(round(f)) - 1, dp=dp)); cur = int(round(f)); cur_v = v; continue  # RV60 (finding 8)
                if v > 0.5 and cur is None: cur = int(round(f)); cur_v = v  # RV60 (finding 8)
                elif v <= 0.5 and cur is not None:
                    b = int(round(f))
                    if b > cur: out.append(Contact(jn=jn, kind=kind, bone=bone, prop=prop, a=cur, b=b, e=b - 1, dp=dp))
                    cur = None
            if cur is not None:
                if last is None: last = self.last_key()
                out.append(Contact(jn=jn, kind=kind, bone=bone, prop=prop, a=cur, b=None, e=max(cur, last), dp=dp))
        for c in out: c["method"] = self.methods.get(c.key(), "")
        return sorted(out, key=lambda c: (c["a"], c["jn"], KIND_ORDER.index(c["kind"])))

    cache_list = read                                         # the window's name

    def list(self): return self.read()

    def holding(self):
        return [c for c in self.read() if c["kind"] in ("loc", "rot")]

    # ---- plants ---------------------------------------------------------------------------------------------------------------------------------------
    def compute_plants(self, cons=None, force=True, raw=False):
        """V60 (item 2): the joint's world place (and orientation) on the contact's first frame, read from the animation as it is now. No writing"""
        R = self.R; sc = bpy.context.scene; f0 = sc.frame_current; sub0 = sc.frame_subframe; cons = self.holding() if cons is None else cons
        muted = False
        if raw:   # method L: the layer may be stale (keys moved in normal mode): the place is read from the animator's own keys
            import puppet_v60_layer as LAY
            tr = LAY.layer_parts(self.core)[0]
            if tr is not None and not tr.mute: tr.mute = True; muted = True; R.vl.update()
        try:
            for fa in sorted({c["a"] for c in cons if force or c.key() not in self.plants}):
                sc.frame_set(fa); R.rebind(); R.vl.update(); P, D = R.joint_world()
                for c in cons:
                    if c["a"] == fa: j = R.S.idx[c["jn"]]; self.plants[c.key()] = dict(loc=P[j].copy(), rot=D[j].copy())
        finally:
            if muted: LAY.layer_parts(self.core)[0].mute = False
            sc.frame_set(f0, subframe=sub0); R.rebind(); R.vl.update()
        return self.plants

    def plant_of(self, c):
        pl = self.plants.get(c.key())
        if pl is not None: return pl
        if self.core.drag is not None or _playing(): return None
        self.compute_plants([c], force=True); return self.plants.get(c.key())

    def distance_to_plant(self, c, frames, sub=0.0):
        """max distance (mm) of the contact's joint from its plant over the given frames (the rig as evaluated now)"""
        R = self.R; sc = bpy.context.scene; f0 = sc.frame_current; sub0 = sc.frame_subframe; pl = self.plant_of(c); j = R.S.idx[c["jn"]]; w = 0.0; worst_f = None
        try:
            for f in frames:
                sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f)); R.rebind(); R.vl.update(); P, D = R.joint_world()
                d = float(np.linalg.norm(R.to_world(P[j]) - R.to_world(pl["loc"])) * 1e3)
                if d > w: w, worst_f = d, f
        finally: sc.frame_set(f0, subframe=sub0); R.rebind(); R.vl.update()
        return w, worst_f

    # ---- methods --------------------------------------------------------------------------------------------------------------------------------------
    def choose_method(self, c):
        """V60 (item 3): ONE function. M1 the rig's own IK (the map knows the limb's IK controls and switch; an FK limb is switched by the tool itself), M2 a native IK holder (armature editable, no other IK, no overlapping chain; 2-3 bones plain,
        4+ bones M2-long), else M3 reduced keys. Orientation contacts are M3. Returns one of METHODS"""
        import puppet_v60_ik as IKM
        if c["kind"] not in ("loc", "rot"): return "NONE"
        if FORCE_METHOD[0] in METHODS: return FORCE_METHOD[0]
        if MECHANISM[0] == "LAYER":  # RV60 (finding 2)
            try:  # RV60 (finding 2)
                import puppet_v60_layer as LAY  # RV60 (finding 2)
                why = LAY.blocked(self.core)  # RV60 (finding 2)
            except Exception: why = None  # RV60 (finding 2)
            if why:  # RV60 (finding 2): not held at all (the contact keys stay), and said: in-between keys would adjust the animator's own keys (measured 456 mm left after removal)
                if why not in self.notes: self.notes.append(why); self.core.say("Contacts are not held: " + why)  # RV60 (finding 2)
                return "NONE"  # RV60 (finding 2)
            return "LAYER"  # RV60 (finding 2)
        if c["kind"] == "rot": return "KEYS"
        try: return IKM.choose(self, c)
        except Exception as e: print("puppet choose_method:", repr(e)); return "KEYS"

    def method_text(self, c):
        m = self.methods.get(c.key()) or c.get("method") or ""
        return {"KEYS": "in-between keys (reduced)", "HOLDER": "IK holder", "HOLDER_LONG": "IK holder (long chain)", "RIG_IK": "rig IK", "LAYER": "layer (NLA)", "NONE": "", "": ""}.get(m, m)


def _playing():
    try: return any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows)  # RV60 (finding 12): from an app timer bpy.context.screen can be None (then "not playing" was answered and the timer could rebuild during playback)
    except Exception: return False


# ======================================================================================================================================================
# re-entry: read, show, rewrite NOTHING
# ======================================================================================================================================================
def reenter(core):
    """V60 (item 2): the tool became active again. Contacts (times from the keys), plants (joint place on the first frame, re-read), the method that would hold each, and `loose by N mm` where the edited animation moves the
    joint during its contact. Writes nothing to any action, curve, key or object"""
    E = core.contacts; E.plants = {}; E.loose = {}; E.methods = {}; cons = E.holding(); E.compute_plants(cons, raw=True)
    for c in cons:
        E.methods[c.key()] = E.methods_known(c) if hasattr(E, "methods_known") else E.choose_method(c)
    st = E.load(); rec = st["rec"]
    for c in cons:
        if c["kind"] != "loc": continue
        r = rec.get(rec_key(c)); m = E.methods[c.key()]
        if r and r.get("method") in ("HOLDER", "HOLDER_LONG", "RIG_IK"): E.methods[c.key()] = r["method"]; continue   # a built IK holds it: the distance is the IK's, shown too
    for c in cons:
        if c["kind"] != "loc": continue
        w, f = E.distance_to_plant(c, list(range(c["a"], c["e"] + 1)))
        if w > 0.5: E.loose[c.key()] = (w, f)
    E.entered = True
    # method L only (the animator's keys are never written by it, so a rebuild is safe): the layer follows keys that changed in normal mode when the setting says so
    try:
        import puppet_v60_layer as LAY
        if LAY.SETTING[0] in ("ENTER", "ALWAYS") and LAY.layer_parts(core)[0] is not None and any(c.get("method") == "LAYER" or E.methods.get(c.key()) == "LAYER" for c in cons) and LAY.dirty_contacts(core):
            E.last_enter_rebuild = after_action(core, -10 ** 6, "enter")   # no acted frame: nothing is protected as "just posed"; E.plants = {}; E.compute_plants(E.holding(), raw=True)
    except Exception as ex: print("puppet enter rebuild:", repr(ex))
    return cons


def rec_key(c): return "%s|%s|%d" % (c["jn"], c["kind"], c["a"])


def loose_text(core, c):
    v = core.contacts.loose.get(c.key())
    return "loose by %.0f mm" % v[0] if v else ""


# ======================================================================================================================================================
# apply_frame: the pins and locks the keys say at frame f (tool time: it sets core.pins, never the animation)
# ======================================================================================================================================================
def apply_frame(core, f=None):
    """core.pins of the joints with a contact / lock keyed on at frame f: the plant for a contact, the lock flags for a lock. Timeless pins (no keys) are not touched. Returns the joints whose state changed"""
    e = core.contacts; sc = bpy.context.scene; f = sc.frame_current if f is None else f; ch = []; S = core.R.S
    cons = e.read(); joints = {c["jn"] for c in cons}
    for jn in joints | set(core.contact_pinned):
        if jn not in S.idx: continue
        new = dict(loc=None, rot=None, stop=False, lrot=False); any_ = False
        for c in cons:
            if c["jn"] != jn or not (c["a"] <= f and (c["b"] is None or f <= c["e"])): continue
            if c["kind"] in ("loc", "rot"):
                pl = e.plant_of(c)
                if pl is None: continue
                new["loc" if c["kind"] == "loc" else "rot"] = np.array(pl["loc"] if c["kind"] == "loc" else pl["rot"], float)
            else: new[c["kind"]] = True
            any_ = True
        cur = core.pins.get(jn)
        if not any_:
            if cur is not None and jn in core.contact_pinned:
                core.pins.pop(jn, None); core.contact_pinned.discard(jn); ch.append(jn)
        else:
            if cur is None or not _eq(cur, new): core.pins[jn] = new; ch.append(jn)
            core.contact_pinned.add(jn)
    return ch


def _eq(a, b):
    for k in ("loc", "rot"):
        if (a[k] is None) != (b[k] is None): return False
        if a[k] is not None and float(np.abs(np.asarray(a[k]) - np.asarray(b[k])).max()) > 1e-12: return False
    return bool(a["stop"]) == bool(b["stop"]) and bool(a["lrot"]) == bool(b["lrot"])


# ======================================================================================================================================================
# keys of the contact properties and the P / O / L / J / U matrix
# ======================================================================================================================================================
def key_prop(core, jn, kind, f, on, value=None):  # RV60 (finding 8): value = the ON value (1 or 2)
    """key the property at frame f (constant interpolation; a key already on f is replaced). Returns the data path"""
    R = core.R; dp, bone, prop, where = dp_for(R, jn, kind); ob = R.ob; val = (float(value) if value else 1.0) if on else 0.0  # RV60 (finding 8)
    if where == "bone": owner = R.pb[bone]; owner[prop] = val; path = '["%s"]' % prop  # RV60 (finding 8)
    else: owner = ob; owner["%s__%s" % (prop, bone)] = val; path = '["%s__%s"]' % (prop, bone)  # RV60 (finding 8)
    try:
        ui = owner.id_properties_ui(path.strip('[]"')); ui.update(min=0.0, max=2.0, description="Puppet: 1 or 2 = on (stuck / locked) from this frame (a change 1 <-> 2 starts a new contact), 0 = off")  # RV60 (finding 8)
    except Exception: pass
    owner.keyframe_insert(data_path=path, frame=f, group=bone, keytype='KEYFRAME')
    for fc, ow in V57.all_fcurves(ob):
        if fc.data_path == dp:
            for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
            fc.update()
    return dp


key_contact = key_prop


def remove_prop_key(core, jn, kind, f):
    R = core.R; dp, bone, prop, where = dp_for(R, jn, kind); n = 0
    for fc, ow in V57.all_fcurves(R.ob):
        if fc.data_path == dp and fc.array_index == 0:
            n += remove_points(fc, lambda q: abs(q.co.x - f) < 1e-3); fc.update()
            if len(fc.keyframe_points) == 0:
                ow.remove(fc)
                try:
                    owner = R.pb[bone] if where == "bone" else R.ob; nm = prop if where == "bone" else "%s__%s" % (prop, bone)
                    if nm in owner.keys(): del owner[nm]
                except Exception: pass
    return n


def state_at(E, jn, kind, f):
    """(contact active at f or None, contact that ends at f or None): from the keys, never from a stored flag"""
    act = None; ended = None
    for c in E.read():
        if c["jn"] != jn or c["kind"] != kind: continue
        if c["a"] <= f and (c["b"] is None or f <= c["e"]): act = c   # an open contact (no off key) holds every frame from its first on
        if c["b"] == f: ended = c
    return act, ended


WHAT_KIND = {"PIN_LOC": ("loc",), "PIN_ROT": ("rot",), "LOCK_STOP": ("stop",), "LOCK_ROT": ("lrot",), "LOCK_JOINT": ("stop", "lrot")}


def keyed_toggle(core, jn, what, f):
    """V60 (item 6, 7): Auto key on: P / O / L / J / U key the property. The state shown is what the keys say after the press.
       on at f (a contact holds f):  first frame of the contact -> the contact is removed; any later frame -> keyed OFF at f (replacing a key there), i.e. the contact is shortened to end before f (the keys after f go with it)
       off at f: keyed ON at f (a new contact; when the previous one ended exactly at f the key at f is replaced by on: the contact goes on)
    Returns (text, touched kinds, now_on)"""
    E = core.contacts; kinds = WHAT_KIND[what]; txt = []; now = []
    if what == "LOCK_JOINT":   # both on, or both off: decided by the stop lock (as DragSession.toggle_lock)
        a0, _ = state_at(E, jn, "stop", f); a1, _ = state_at(E, jn, "lrot", f); target_on = not (a0 is not None and a1 is not None)
    else: target_on = None
    for kind in kinds:
        act, ended = state_at(E, jn, kind, f); want_on = (act is None) if target_on is None else target_on
        if want_on:
            if act is None and ended is not None:  # RV60 (finding 8): pressed on the off-key frame of a contact: a NEW contact from here, at the place the joint has now (was: the off key turned into on, the old contact ran on to the end and pulled the joint back to its old place: 130 mm)
                key_prop(core, jn, kind, f, True, value=_on_value(core, jn, kind, ended["a"]) % 2 + 1); txt.append("%s: a new contact from frame %d" % (kind, f))  # RV60 (finding 8)
            elif act is None: key_prop(core, jn, kind, f, True); txt.append("%s keyed on at frame %d" % (kind, f))  # RV60 (finding 8)
        else:
            if act is None: continue
            if act["a"] == f:
                # the contact starts here: remove it (its on key; and its off key, unless another contact follows that needs the off key as a separate state)
                prev = [c for c in E.read() if c["jn"] == jn and c["kind"] == kind and c["b"] == f and c["a"] < f]  # RV60 (finding 8): a contact that ends right here
                remove_prop_key(core, jn, kind, f)
                if prev: key_prop(core, jn, kind, f, False)  # RV60 (finding 8): the earlier contact keeps its end
                if act["b"] is not None:
                    nxt = [c for c in E.read() if c["jn"] == jn and c["kind"] == kind and c["a"] > f]
                    if not nxt or nxt[0]["a"] != act["b"]: remove_prop_key(core, jn, kind, act["b"])   # a lone off key is meaningless
                txt.append("%s removed" % kind)
            else:
                # off at f: every key after f up to the old off key is dropped (the old off key was the end of THIS contact; it becomes meaningless)
                if act["b"] is not None and act["b"] > f and not _on_key_between(core, jn, kind, f, act["b"] + 0.5): remove_prop_key(core, jn, kind, act["b"])   # RV60 (finding 5): an ON key between f and the old off key starts a later contact that needs that off key (was: always removed: a later contact became open to the end)
                key_prop(core, jn, kind, f, False); txt.append("%s keyed off at frame %d" % (kind, f))
        a_, _e = state_at(E, jn, kind, f); now.append(a_ is not None)
    return "; ".join(txt), kinds, now


def _on_value(core, jn, kind, f):  # RV60 (finding 8): the ON value keyed at frame f (1 or 2)
    dp = dp_for(core.R, jn, kind)[0]  # RV60 (finding 8)
    for fc, ow in V57.all_fcurves(core.R.ob):  # RV60 (finding 8)
        if fc.data_path == dp and fc.array_index == 0:  # RV60 (finding 8)
            for k in fc.keyframe_points:  # RV60 (finding 8)
                if abs(k.co.x - f) < 1e-3: return int(round(k.co.y)) if k.co.y > 0.5 else 1  # RV60 (finding 8)
    return 1  # RV60 (finding 8)


def _on_key_between(core, jn, kind, f0, f1):  # RV60 (finding 5)
    dp = dp_for(core.R, jn, kind)[0]  # RV60 (finding 5)
    for fc, ow in V57.all_fcurves(core.R.ob):  # RV60 (finding 5)
        if fc.data_path == dp and fc.array_index == 0 and any(f0 + 1e-3 < k.co.x < f1 - 1e-3 and k.co.y > 0.5 for k in fc.keyframe_points): return True  # RV60 (finding 5)
    return False  # RV60 (finding 5)


def chain_controls(core, jn, items):  # RV60 (finding 4): the controls that move the joint's own chain, from the puppet skeleton and the plan (works on control rigs: the bone walk of IKM.chain_bones finds ORG / DEF bones that are not controls, and key_seen_pose then keyed EVERY control: 27 bones on Rigify)
    S = core.R.S; j = S.idx[jn]; kids = {}  # RV60 (finding 4)
    for k in range(S.N): kids[int(S.parent[k])] = kids.get(int(S.parent[k]), 0) + 1  # RV60 (finding 4)
    js = set(); k = j  # RV60 (finding 4)
    while k >= 0 and len(js) < 7:  # RV60 (finding 4): up to the joint below a branch (hips, chest): the limb or the tail end of a chain
        js.add(S.names[k]); p = int(S.parent[k])  # RV60 (finding 4)
        if p < 0 or kids.get(p, 0) > 1: break  # RV60 (finding 4)
        k = p  # RV60 (finding 4)
    limbs = {ln for ln, lm in core.R.limbs.items() if js & set(lm["joints"])}  # RV60 (finding 4)
    return [it[0] for it in items if it[2] in js or (it[1] == "pole" and it[2] in limbs)]  # RV60 (finding 4)


def key_seen_pose(core, jn, f):
    """# V60b (decision 'what you see is what is keyed'): when a contact is switched ON at frame f or OFF at frame f, the pose the animator looks at on that frame is written as a key pose (EXTREME) on the bones of the joint's chain,
    so the animation continues from the plant and the animator's next pose decides how it leaves. OFF: the held pose (the puppet solve with the pins of that frame; the IK constraints muted while solving); ON: the pose as it is. Returns the bones keyed"""
    import puppet_v60_build as B, puppet_v60_ik as IKM
    E = core.contacts; R = core.R; cons = E.holding(); locks = [c for c in E.read() if c["kind"] in ("stop", "lrot")]
    ctx = B.make_ctx(core, f, cons, [], locks); E.compute_plants(cons, force=False)
    act, _ = state_at(E, jn, "loc", f); sc = bpy.context.scene
    c0 = next((c for c in cons if c["jn"] == jn), None)
    try:
        tip, chain = IKM.chain_bones(E, c0 if c0 else Contact(jn=jn, kind="loc", a=f, e=f, b=None), [c for c in cons if c["jn"] != jn]) if jn in R.S.idx else (None, [])
    except Exception: chain = []
    bones = [b for b in chain if b in ctx.controls] or chain_controls(core, jn, ctx.items) or list(ctx.controls)   # RV60 (finding 4)
    try:
        IKM.mute_all(ctx, True); R.restore(ctx.static); B.set_time(ctx, float(f)); R.vl.update()
        seen_ = R.snapshot(ctx.controls)  # RV60 (finding 1): the pose on screen before the switch
        if act is not None:
            r = B.solve_at(ctx, float(f))
            if r is not None: R.restore(r["snap"]); R.vl.update()
        import puppet_v60_layer as LAY  # RV60 (finding 1)
        R.pending_key_filter = None  # RV60 (finding 1)
        now_ = R.snapshot(ctx.controls); seen_.update({b_: now_[b_] for b_ in bones if b_ in now_}); core.seen_snap = (int(f), seen_)  # RV60 (finding 1): what the animator sees on this frame after the switch: the chain as held, the rest as it was
        R.restore(seen_); R.vl.update()  # RV60 (finding 7)
        allc = list(ctx.controls)  # RV60 (finding 7): the WHOLE pose seen is keyed (was: the chain only; the body above it stayed interpolated, so a later pose elsewhere moved the foot on the switch frame: the plant drifted from the cached one, the start frame was solved again, pops into the contact 31-74 mm, and re-entry re-read another place)
        with LAY.raw_keying(core): R.key_controls(allc, f, key_type=KEY_TYPE_POSE, switch_props=False)   # RV60 (finding 1, 7): the seen pose itself is keyed (not "seen pose minus the layer")
        set_pose_key_types(core, set(allc), f); bones = allc  # RV60 (finding 7)
    finally:
        IKM.mute_all(ctx, False); sc.frame_set(f); R.rebind(); R.vl.update()
    return bones


def on_toggle(core, jn, what, f, on=None):
    t, kinds, now = keyed_toggle(core, jn, what, f); return t


def delete_contact(core, c):
    """the delete button of the list: the contact's keys go, and what the tool built for it (generated keys, IK holder) goes with them. A puppet action"""
    E = core.contacts; R = core.R; n = 0
    prev_ends = any(o["jn"] == c["jn"] and o["kind"] == c["kind"] and o["b"] == c["a"] and o["a"] < c["a"] for o in E.read())  # RV60 (finding 8)
    for fc, ow in V57.all_fcurves(R.ob):
        if fc.data_path == c["dp"] and fc.array_index == 0:
            n += remove_points(fc, lambda q: c["a"] - 1e-3 <= q.co.x <= (c["b"] if c["b"] is not None else 10 ** 9) + 1e-3 and not (c["b"] is not None and abs(q.co.x - c["b"]) < 1e-3 and q.co.y > 0.5)); fc.update()  # RV60 (finding 8): an ON key on the end frame starts the next contact: it stays
            if len(fc.keyframe_points) == 0:
                ow.remove(fc)
                try:
                    owner = R.pb[c["bone"]] if c["dp"].startswith("pose.bones") else R.ob; nm = c["prop"] if c["dp"].startswith("pose.bones") else "%s__%s" % (c["prop"], c["bone"])
                    if nm in owner.keys(): del owner[nm]
                except Exception: pass
    if prev_ends: key_prop(core, c["jn"], c["kind"], c["a"], False)  # RV60 (finding 8): the contact before it keeps its end
    if c["kind"] in ("loc", "rot"): after_action(core, bpy.context.scene.frame_current, "delete", touched={c.key()} if hasattr(c, "key") else set())
    return n


# ======================================================================================================================================================
# the write-down
# ======================================================================================================================================================
def after_action(core, frame, what="drag", touched=(), controls=(), all_=False):
    """V60 (item 1, 4): called by the window after the animator's own puppet action. (Re)builds the contacts whose range contains or borders `frame`, or whose keys were just switched (`touched`), and
    every contact that overlaps one of those in time; takes back what no contact explains any more. Never called from a handler or a timer"""
    import puppet_v60_build as B
    E = core.contacts
    if not E.enabled or E.in_build: return None
    try:  # RV60 (finding 2)
        import puppet_v60_layer as LAY  # RV60 (finding 2)
        why = LAY.foreign(core)  # RV60 (finding 2)
    except Exception: why = None  # RV60 (finding 2)
    if why: core.say("Puppet contacts: " + why + " (nothing written)"); return None  # RV60 (finding 2)
    return B.write_down(core, frame, what, set(touched), tuple(controls), all_)


def rebuild_all(core):
    """the emergency button: every contact is rebuilt from the current keys (a puppet action)"""
    return after_action(core, bpy.context.scene.frame_current, "rebuild", all_=True)


# ======================================================================================================================================================
# selection and key types (Dope Sheet readability)
# ======================================================================================================================================================
def set_pose_key_types(core, controls, frame):
    """V60 (item 5): Blender keeps the type of a key that already sits on the frame (a Generated anchor of an earlier write-down): the keys of the pose the animator just made are EXTREME for certain"""
    n = 0
    for fc, _ in V57.all_fcurves(core.R.ob):
        m = RE_CH.match(fc.data_path)
        if m and m.group(1) in controls:
            for k in fc.keyframe_points:
                if abs(k.co.x - frame) < 1e-3 and k.type != KEY_TYPE_POSE: k.type = KEY_TYPE_POSE; n += 1
    return n


def select_after_write(core, frame, controls, extra_bones=()):
    """V60 (item 5): after a puppet write, every key of the action is deselected except the pose key(s) just created on `frame`; the pose bones the tool keyed (and the bones that carry a contact property) are selected, the others are not"""
    R = core.R
    try:
        keyed = set(controls)
        for fc, _ in V57.all_fcurves(R.ob):
            m = re.match(r'^pose\.bones\["(.+?)"\]', fc.data_path); b = m.group(1) if m else None
            for k in fc.keyframe_points:
                sel = bool(b in keyed and abs(k.co.x - frame) < 1e-3 and RE_CH.match(fc.data_path) and k.type == KEY_TYPE_POSE)
                k.select_control_point = sel; k.select_left_handle = sel; k.select_right_handle = sel
        for p in R.pb: p.select = False
        for c in list(keyed) + list(extra_bones):
            if c in R.pb: R.pb[c].select = True
    except Exception as e: print("puppet select_after_write:", repr(e))


def select_keyed(core, controls, snap_before):
    """kept name: the pose bones the drag changed (used by Drag.finish before the write-down; the final selection is made by select_after_write)"""
    R = core.R
    try:
        ch = []
        for c in controls:
            p = R.pb[c]; now = (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale))
            if V57._differs(snap_before.get(c), now): ch.append(c)
        return ch
    except Exception as e: print("puppet select_keyed:", repr(e)); return []


# ======================================================================================================================================================
# registration: NO depsgraph handler, NO timer. undo_post only forgets the cached plants (it changes nothing in the scene)
# ======================================================================================================================================================
_CORE = [None]


@persistent
def on_undo(*a):
    c = _CORE[0]; e = getattr(c, "contacts", None) if c is not None else None
    if e is None: return
    try: c.R.rebind()
    except Exception: pass
    e.plants = {}; e.loose = {}; e.methods = {}
    e.__dict__.pop("_rv_cache", None); e._rv_pending = False  # RV60 (finding 3): the cache of solves belongs to the state before the undo
    import puppet_v60_layer as LAY_  # RV60 (finding 10)
    if LAY_.SETTING[0] == "ALWAYS" or getattr(e, "_rv_sliced", False) or LAY_.BUDGET_S[0] > 0:  # RV60 (finding 10)
        e._all_dirty = True; e._rv_sliced = False  # RV60 (finding 10)
        if LAY_.BUDGET_S[0] > 0 and LAY_.layer_parts(c)[0] is not None:  # RV60 (finding 3, 10): the layer of this undo step may be part-way through its slices: they go on
            e._rv_pending = True  # RV60 (finding 3, 10)
            try:  # RV60 (finding 3, 10)
                if not bpy.app.timers.is_registered(_rv_continue): bpy.app.timers.register(_rv_continue, first_interval=0.2)  # RV60 (finding 3, 10)
            except Exception: pass  # RV60 (finding 3, 10)
    # RV60 (finding 10): a layer the "also after edits" timer wrote after the last undo step is NOT taken back by Blender's undo (the action did not change between the two steps, so it is kept as it is): every contact is rebuilt at the next chance


def _rv_continue():  # RV60 (finding 3): one slice of the frames a write-down left over (layer only), nearest first; again until none is left
    c = _CORE[0]; E = getattr(c, "contacts", None) if c is not None else None  # RV60 (finding 3)
    if E is None or not getattr(E, "_rv_pending", False): return None  # RV60 (finding 3)
    if E.in_build or c.drag is not None or _playing(): return 0.1  # RV60 (finding 3)
    try:  # RV60 (finding 3)
        for w in bpy.context.window_manager.windows:  # RV60 (finding 3)
            if len(w.modal_operators) > 0: return 0.1  # RV60 (finding 3): a transform or a drag is running: later
    except Exception: pass  # RV60 (finding 3)
    try: after_action(c, -10 ** 6, "continue", all_=True); E._rv_sliced = True  # RV60 (finding 3): unchanged groups are skipped by their hashes, solved frames come from the cache; RV60 (finding 10): written outside an undo step
    except Exception as ex: print("puppet continue:", repr(ex)); E._rv_pending = False  # RV60 (finding 3)
    return 0.05 if getattr(E, "_rv_pending", False) else None  # RV60 (finding 3)


def register(core):
    _CORE[0] = core
    if getattr(core, "contacts", None) is None: core.contacts = Engine(core); core.contact_pinned = set(); core.contact_msgs = []
    for lst in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if on_undo not in lst: lst.append(on_undo)


def unregister():
    if bpy.app.timers.is_registered(_timer_always): bpy.app.timers.unregister(_timer_always)
    for lst in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        while on_undo in lst: lst.remove(on_undo)
    _CORE[0] = None


def set_enabled(core, on):
    e = getattr(core, "contacts", None)
    if e is not None: e.enabled = bool(on)


def set_ease(core, n): pass


def set_force(name): FORCE_METHOD[0] = None if name in (None, "AUTO") else name


# ======================================================================================================================================================
# V60b: how contacts are held (sidebar choice), the layer's rebuild policy and its debounced timer (only for "also after edits in normal mode"; touches only the layer)
# ======================================================================================================================================================
def set_mechanism(name):
    """"LAYER" (default): everything generated goes to the separate layer; "IK": IK when possible (M1 / M2), else in-between keys; "KEYS": in-between keys only"""
    if name == "LAYER": MECHANISM[0] = "LAYER"; FORCE_METHOD[0] = None
    elif name == "KEYS": MECHANISM[0] = "AUTO"; FORCE_METHOD[0] = "KEYS"
    else: MECHANISM[0] = "AUTO"; FORCE_METHOD[0] = None


_ALWAYS = dict(last=None, quiet=0)


def _timer_always():
    c = _CORE[0]
    if c is None or not getattr(c, "ready", False): return None
    import puppet_v60_layer as LAY
    if LAY.SETTING[0] != "ALWAYS": return None
    E = getattr(c, "contacts", None)
    if E is None or not E.enabled or E.in_build or c.drag is not None or _playing(): return 0.3
    try:
        for w in bpy.context.window_manager.windows:
            if len(w.modal_operators) > 0: return 0.3          # a transform or a drag is running: wait
    except Exception: pass
    try:
        if LAY.layer_parts(c)[0] is None: return 0.3
        dirty = LAY.dirty_contacts(c); sig = tuple(sorted(x.key() for x in dirty)) + tuple(LAY.signature(c, x) for x in dirty)
        if not dirty: _ALWAYS["last"] = None; return 0.3
        if _ALWAYS["last"] != sig: _ALWAYS["last"] = sig; return 0.3      # debounce: the keys are still changing (one more tick of quiet)
        _ALWAYS["last"] = None
        E.compute_plants(dirty, force=True, raw=True)  # RV60 (finding 9): the place is read again from the edited animation, as on entry (was: the cached place; entry then re-read another one: "loose by 97 mm" right after the timer had held it)
        after_action(c, -10 ** 6, "auto", touched={dirty[0].key()})        # one contact (and what overlaps it) per tick: sliced; only the layer is written
    except Exception as ex: print("puppet always-rebuild:", repr(ex))
    return 0.05


def set_policy(core, name):
    import puppet_v60_layer as LAY
    LAY.SETTING[0] = name
    if name == "ALWAYS":
        if not bpy.app.timers.is_registered(_timer_always): bpy.app.timers.register(_timer_always, first_interval=0.5, persistent=True)
    elif bpy.app.timers.is_registered(_timer_always): bpy.app.timers.unregister(_timer_always)
