"""V59: CONTACTS. One track: the rig's own action. A contact = "this joint is stuck in place from frame A to frame B", stored as ordinary 0/1 keys (constant interpolation) of a custom property
(`contact`, `contact_rot`) on the pose bone the joint belongs to. The plant is DERIVED (the joint's place on frame A as the user keys give it). The in-betweens inside a contact (and a short ease after it)
are a CACHE of 'GENERATED' keys that this module keeps up to date by itself (scan -> dirty frames -> sliced re-solve -> stamp). Nothing here is a button.
Every change is marked `# V59 (item N): why` in the window files; this file is new.

Frame semantics: key value 1 at frame A, key value 0 at frame B (the frame of the OFF key). The contact HOLDS frames A..B inclusive (the joint is still at the plant on B, free from B+1) and eases out over
`ease` frames after B. No off key: held to the last user key of the rig (at least A).
"""
import re, json, math, time, hashlib, zlib
import numpy as np
import bpy
import puppet_v57 as V57
from bpy.app.handlers import persistent

STAMP_KEY = "_puppet_contacts_v59"          # hidden ID property on the armature object: what the cache wrote (hash per generated key), the contacts and the hash of every user f-curve it was made for. It lives in the object, so undo / redo / save carry it with the keys
CP_LOC = "contact"; CP_ROT = "contact_rot"
RE_BONE = re.compile(r'^pose\.bones\["(.+)"\]\["(contact(?:_rot)?(?:_head)?)"\]$')
RE_OBJ = re.compile(r'^\["(contact(?:_rot)?(?:_head)?)__(.+)"\]$')
SLOTS = ("location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale")
GEN = 5; AUTO_H = (1, 4)                    # enum values read from Blender 5.4: key type GENERATED, handle types AUTO / AUTO_CLAMPED (their handle positions are derived: not part of a hash)
TOL_V = 1e-7
SLICE_MS = 30.0
METHODS = ("KEYS", "HOLDER", "RIG_IK")
FORCE_METHOD = [None]                      # V59 (item 8): hidden setting for the tests: None = chosen automatically; "KEYS" / "HOLDER" / "RIG_IK" = forced
MAX_ACTIVE = 3
REFINE = 2; REFINE_MM = 0.1                  # V59 (item 4): extra solving passes from the pose the first pass left, until every held joint is within this many mm of its plant
HALF_FRAMES = True; HALF_MM = 0.3             # V59 (item 8): after the whole frames, a held joint is probed at the middle of each frame; where it drifts more than this (mm) from the plant the cache also gets a key on the half frame (FK in-between keys drift between whole frames, IK does not)
ROOT_GIVE_MM = 1.0; ROOT_GIVE_FRAC = 0.05          # V59 (item 4): the root may move up to this part of the character height (and only when the held joint was more than ROOT_GIVE_MM short) to keep a plant
PIN_ROOT_ROT = False                        # V59 (item 4): the root orientation is free (a pinned root rotation fought the solver: feet missed their plant by 6-13 mm on the bipeds; root position only: 0.7 mm)
PIN_ROOT = True                            # V59 (item 4): the solve holds the root at the animation (a contact the chain cannot reach is reported, the shoulder is not dragged along)


# ======================================================================================================================================================
# names: which pose bone carries which contact property
# ======================================================================================================================================================
def joint_bone(R, jn):
    b = R.map["joints"][jn]["bone"]
    return b if b in R.pb else R.org[R.S.idx[jn]]


def prop_for(R, jn, kind):
    """`contact` / `contact_rot` on the bone of the joint. A bone with two joints (head joint and tail end joint) gives the HEAD joint the suffix _head: the tip keeps the plain name"""
    base = CP_LOC if kind == "loc" else CP_ROT
    J = R.map["joints"][jn]; bn = J["bone"]
    if J.get("end") == "head" and any(o != jn and v["bone"] == bn and v.get("end") == "tail" for o, v in R.map["joints"].items()): base += "_head"
    return base


def joint_for(R, bone, prop):
    head = prop.endswith("_head"); js = [(jn, v) for jn, v in R.map["joints"].items() if v["bone"] == bone and jn in R.S.idx]
    tails = [jn for jn, v in js if v.get("end") == "tail"]; heads = [jn for jn, v in js if v.get("end") != "tail"]
    if head: return heads[0] if heads else None
    return tails[0] if tails else (heads[0] if heads else None)


def can_carry(R, bone):
    """pose bones of a linked or overridden armature cannot carry a keyed property of ours: then the armature object does (reported)"""
    ob = R.ob
    return not (ob.library is not None or ob.override_library is not None or ob.data.library is not None)


def dp_for(R, jn, kind):
    bone = joint_bone(R, jn); prop = prop_for(R, jn, kind)
    if can_carry(R, bone): return 'pose.bones["%s"]["%s"]' % (bone, prop), bone, prop, "bone"
    return '["%s__%s"]' % (prop, bone), bone, prop, "object"


# ======================================================================================================================================================
# f-curve arrays, hashes
# ======================================================================================================================================================
def _arrays(fc):
    kp = fc.keyframe_points; n = len(kp); co = np.zeros(n * 2); hl = np.zeros(n * 2); hr = np.zeros(n * 2); ty = np.zeros(n, np.int32); ip = np.zeros(n, np.int32); hlt = np.zeros(n, np.int32); hrt = np.zeros(n, np.int32)
    if n:
        kp.foreach_get("co", co); kp.foreach_get("handle_left", hl); kp.foreach_get("handle_right", hr); kp.foreach_get("type", ty); kp.foreach_get("interpolation", ip); kp.foreach_get("handle_left_type", hlt); kp.foreach_get("handle_right_type", hrt)
    return dict(co=co.reshape(-1, 2), hl=hl.reshape(-1, 2), hr=hr.reshape(-1, 2), ty=ty, ip=ip, hlt=hlt, hrt=hrt)


def _rows(A, mask=None):
    """one row per key for a hash: frame, value, interpolation, handle types and the handle positions of the non-auto handles only (an auto handle follows its neighbours, which includes our own keys)"""
    hl = np.where(np.isin(A["hlt"], AUTO_H)[:, None], 0.0, A["hl"]); hr = np.where(np.isin(A["hrt"], AUTO_H)[:, None], 0.0, A["hr"])
    r = np.column_stack([A["co"], A["ip"], A["hlt"], A["hrt"], hl, hr])
    return r if mask is None else r[mask]


def _h(a): return hashlib.md5(np.round(np.asarray(a, float), 6).tobytes()).hexdigest()[:12]


def _gen_hash(row): return zlib.crc32(np.round(np.asarray(row, float), 6).tobytes()) & 0xffffffff


def remove_points(fc, pred):
    """remove the keys whose (index, point) satisfy pred, highest index first (a point reference is dead after a removal before it). Returns how many"""
    kp = fc.keyframe_points; idx = [i for i in range(len(kp)) if pred(kp[i])]
    for i in reversed(idx): kp.remove(kp[i])
    return len(idx)


def fkey(fc): return "%s|%d" % (fc.data_path, fc.array_index)


def ik(x): return int(round(float(x) * 1000.0))


HOLDER_CHAIN = (2, 3)                       # V59 (item 8): a native IK holder is built for a chain of this many bones (contact joint toward the root, up to the next contact, a branch or the chain start)


def chain_len(eng, c, tip):
    """bones from the tip bone toward the root until the next contact joint's bone, a branching bone or the chain start"""
    R = eng.R; others = {R.org[R.S.idx[o["jn"]]] for o in eng.cache_list() if o["jn"] != c["jn"]} if hasattr(eng, "cache_list") else set()
    n = 1; b = R.bones[tip]
    while n < 40:
        p = b.parent
        if p is None or b.name in others or len(p.children) > 1: break
        n += 1; b = p
    return n


# ======================================================================================================================================================
# the engine
# ======================================================================================================================================================
class Contact(dict):
    @property
    def span(self): return (self["a"], self["eb"] + self["ease"])

    def key(self): return (self["jn"], self["kind"], self["a"], self["b"])


def new_state(): return dict(v=1, hashes={}, contacts=[], gen={}, created=[], adj={})


class Engine:
    def __init__(self, core):
        self.core = core; self.job = None; self.enabled = True; self.dirty_hint = True; self.last_digest = None; self.stable = 0; self.mem = {}; self.plants = {}; self.msgs = []; self.last_report = {}
        self.ease = 4; self.method_choice = {}; self.method_cache = {}; self.log = []; self.t_edit = None; self.status = "up to date"; self.max_slice_ms = 0.0; self.slices = []; self.invalid_mem = False

    # ---- stamp ------------------------------------------------------------------------------------------------------------------------------------
    @property
    def R(self): return self.core.R

    @property
    def ob(self): return self.core.R.ob

    def load_stamp(self):
        t = self.ob.get(STAMP_KEY)
        try: st = json.loads(t) if t else new_state()
        except Exception: st = new_state()
        st["gen"] = {k: {int(f): int(h) for f, h in v.items()} for k, v in st.get("gen", {}).items()}
        st["adj"] = {k: {int(f): list(v) for f, v in a.items()} for k, a in st.get("adj", {}).items()}
        return st

    def save_stamp(self, st):
        o = dict(st); o["gen"] = {k: {str(f): h for f, h in v.items()} for k, v in st["gen"].items() if v}; o["adj"] = {k: {str(f): v for f, v in a.items()} for k, a in st["adj"].items() if a}
        self.ob[STAMP_KEY] = json.dumps(o)

    # ---- reading the animation --------------------------------------------------------------------------------------------------------------------
    def curves(self):
        """[(fcurve, owner)] of every f-curve the contacts depend on: the pose bone channels, the contact properties"""
        return [(fc, ow) for fc, ow in V57.all_fcurves(self.ob) if fc.data_path.startswith("pose.bones[") or RE_OBJ.match(fc.data_path)]

    def read_all(self, st, convert=True):
        """per f-curve: arrays + user mask (a key is the cache's only when it is in the stamp AND still of type GENERATED with the hash the cache gave it). A stamped key the animator edited (value, handle, type)
        becomes a user key: type KEYFRAME, out of the stamp. A stamped key that is gone is forgotten. Returns (dict fkey -> info, n converted)"""
        out = {}; conv = 0
        for fc, ow in self.curves():
            k = fkey(fc); A = _arrays(fc); n = len(A["ty"]); g = st["gen"].get(k)
            isgen = (A["ty"] == GEN)   # every GENERATED key is cache (ours, or the ones the v5.8 holder / rig IK methods write); a stamped key the animator edited is his
            if g:
                have = set()
                rows = _rows(A)
                for i in range(n):
                    f = ik(A["co"][i, 0])
                    if f in g:
                        have.add(f)
                        if A["ty"][i] == GEN and _gen_hash(rows[i]) == g[f]: pass
                        else:
                            if convert and A["ty"][i] == GEN: fc.keyframe_points[i].type = 'KEYFRAME'; conv += 1
                            isgen[i] = False; g.pop(f, None)
                for f in [f for f in g if f not in have]: g.pop(f, None)
            ad = st["adj"].get(k); has_adj = False
            if ad:   # a user key the cache corrected in place: the user's own value (the one he keyed) is what the animation is; our correction does not count as an edit
                seen = set()
                for i in range(n):
                    f = ik(A["co"][i, 0])
                    if f in ad:
                        seen.add(f)
                        if abs(A["co"][i, 1] - ad[f][1]) < 1e-5 and not isgen[i]: A["co"][i, 1] = ad[f][0]; has_adj = True
                        else: ad.pop(f, None)
                for f in [f for f in ad if f not in seen]: ad.pop(f, None)
            out[k] = dict(fc=fc, owner=ow, A=A, isgen=isgen, user=~isgen, has_adj=has_adj)
        for k in [k for k in list(st["gen"]) if k not in out]: st["gen"].pop(k)
        return out, conv

    def hashes(self, info):
        return {k: _h(_rows(v["A"], v["user"])) for k, v in info.items()}

    def contacts_from(self, info, ease=None):
        ease = self.ease if ease is None else ease; R = self.R; out = []
        last = self.last_user_key(info)
        for k, v in info.items():
            dp = v["fc"].data_path; m = RE_BONE.match(dp)
            if m: bone, prop = m.group(1), m.group(2)
            else:
                m = RE_OBJ.match(dp)
                if not m: continue
                prop, bone = m.group(1), m.group(2)
            if v["fc"].array_index != 0: continue
            kind = "rot" if prop.startswith("contact_rot") else "loc"; base = prop
            jn = joint_for(R, bone, base)
            if jn is None: continue
            co = v["A"]["co"][v["user"]]; co = co[np.argsort(co[:, 0], kind="stable")]; cur = None
            for f, val in co:
                if val > 0.5 and cur is None: cur = int(round(f))
                elif val <= 0.5 and cur is not None:
                    out.append(Contact(jn=jn, kind=kind, bone=bone, prop=prop, a=cur, b=int(round(f)), eb=int(round(f)), ease=ease, off=int(round(f)), dp=dp)); cur = None
            if cur is not None: out.append(Contact(jn=jn, kind=kind, bone=bone, prop=prop, a=cur, b=None, eb=max(cur, last), ease=ease if last > cur else 0, off=None, dp=dp))
        return sorted(out, key=lambda c: (c["a"], c["jn"], c["kind"]))

    def last_user_key(self, info):
        m = 0
        for k, v in info.items():
            if "contact" in v["fc"].data_path: continue
            if v["user"].any(): m = max(m, int(round(v["A"]["co"][v["user"], 0].max())))
        return m

    # ---- the changes since the cache was written ----------------------------------------------------------------------------------------------------
    def scan(self, st=None):
        """-> dict(clean, dirty frames, contacts, info, st, converted ...). Cheap: numpy arrays of the f-curves, no evaluation"""
        st = st or self.load_stamp(); info, conv = self.read_all(st); cons = self.contacts_from(info)
        if self.restore_adjusted(st, info, cons): info, c2 = self.read_all(st); conv += c2; cons = self.contacts_from(info)
        hs = self.hashes(info)
        old_h = st.get("hashes", {}); old_c = [tuple(c) for c in st.get("contacts", [])]
        new_c = [(c["jn"], c["kind"], c["a"], c["b"], c["eb"], c["ease"]) for c in cons]
        changed = [k for k in set(hs) | set(old_h) if hs.get(k) != old_h.get(k)]
        ccount = set(new_c) ^ set(old_c)
        res = dict(st=st, info=info, hashes=hs, contacts=cons, converted=conv, changed=changed, clean=False, D=set(), plants_stale=set(), coarse=False)
        if conv: res["note"] = "%d of your edited in-between keys became your keys" % conv
        if not changed and not ccount and not conv:
            # a pure bookkeeping difference (a key the animator deleted from the cache) also leaves the cache valid for what is left
            res["clean"] = True; return res
        D = set(); stale = set()
        spans_old = [(c[2], c[4] + c[5]) for c in old_c if c in ccount]
        spans_new = {tuple(c): (c["a"], c["eb"] + c["ease"]) for c in cons}
        for c in cons:
            t = (c["jn"], c["kind"], c["a"], c["b"], c["eb"], c["ease"])
            if t in ccount: D |= set(range(c["a"], c["eb"] + c["ease"] + 1)); stale.add(c.key())
        for a, b in spans_old: D |= set(range(a, b + 1))
        iv = []
        for k in changed:
            if "contact" in k.split("|")[0]: continue
            v = info.get(k); old = self.mem.get(k)
            newrows = None if v is None else _rows(v["A"], v["user"])
            if old is not None and old[0] == old_h.get(k) and newrows is not None:   # fine diff: the frames of the keys that differ, plus two keys either side (the auto handles of the neighbours move)
                fr_new = {ik(r[0]): _gen_hash(r) for r in newrows}; fr_old = {ik(r[0]): _gen_hash(r) for r in old[1]}
                diffs = sorted(f for f in set(fr_new) | set(fr_old) if fr_new.get(f) != fr_old.get(f))
                allf = sorted(set(fr_new) | set(fr_old))
                for f in diffs:
                    i = allf.index(f); lo = allf[max(i - 2, 0)] / 1000.0; hi = allf[min(i + 2, len(allf) - 1)] / 1000.0; iv.append((lo, hi))
            else: res["coarse"] = True
        if res["coarse"]:
            for c in cons: D |= set(range(c["a"], c["eb"] + c["ease"] + 1)); stale.add(c.key())
        for lo, hi in iv:
            for c in cons:
                a, e = c["a"], c["eb"] + c["ease"]
                if lo <= a <= hi: D |= set(range(a, e + 1)); stale.add(c.key())
                else: D |= set(range(max(a, int(math.floor(lo))), min(e, int(math.ceil(hi))) + 1))
        res.update(D=D, plants_stale=stale)
        return res

    def restore_adjusted(self, st, info, cons):
        """a user key the cache corrected in place goes back to the value the animator keyed when no contact holds its frame any more (the contact was deleted or moved): deleting a contact gives the original animation back"""
        n = 0
        for k, ad in st["adj"].items():
            v = info.get(k)
            if v is None: continue
            fc = v["fc"]
            for f in list(ad):
                if any(c["a"] <= f / 1000.0 <= c["eb"] for c in cons): continue
                for q in fc.keyframe_points:
                    if ik(q.co.x) == f:
                        dy = ad[f][0] - q.co.y; q.co.y = ad[f][0]
                        if q.handle_left_type not in ('AUTO', 'AUTO_CLAMPED'): q.handle_left.y += dy
                        if q.handle_right_type not in ('AUTO', 'AUTO_CLAMPED'): q.handle_right.y += dy
                        break
                ad.pop(f); n += 1
            fc.update()
        return n

    # ---- the pure animation (user keys only) ---------------------------------------------------------------------------------------------------------
    def build_pure(self, info):
        """{(control, slot, index): evaluator}. A curve with cache keys is copied into a scratch action that holds the user keys only (Blender's own bezier math), the others evaluate directly"""
        R = self.R; self.tmp_action = None; ev = {}; pb = R.pb
        for k, v in info.items():
            m = re.match(r'^pose\.bones\["(.+)"\]\.(location|rotation_quaternion|rotation_euler|rotation_axis_angle|scale)\|(\d+)$', k)
            if not m or m.group(1) not in pb: continue
            fc = v["fc"]
            if True:
                if self.tmp_action is None:
                    act = bpy.data.actions.new("PuppetContactsPure"); sl = act.slots.new(id_type='OBJECT', name="x"); ly = act.layers.new("L"); strip = ly.strips.new(type='KEYFRAME'); self.tmp_action = act; self.tmp_cb = strip.channelbag(sl, ensure=True)
                u = v["user"]; A = v["A"]; n = int(u.sum()); t = self.tmp_cb.fcurves.new(fc.data_path, index=fc.array_index); t.extrapolation = fc.extrapolation
                try: t.auto_smoothing = fc.auto_smoothing   # the curve's handle smoothing (default: continuous acceleration) couples every key to every other: the scratch copy must smooth the same way
                except Exception: pass
                if n:
                    t.keyframe_points.add(n); kp = t.keyframe_points
                    kp.foreach_set("co", A["co"][u].ravel()); kp.foreach_set("handle_left_type", A["hlt"][u]); kp.foreach_set("handle_right_type", A["hrt"][u]); kp.foreach_set("interpolation", A["ip"][u])
                    kp.foreach_set("handle_left", A["hl"][u].ravel()); kp.foreach_set("handle_right", A["hr"][u].ravel()); t.update()
                ev[(m.group(1), SLOTS.index(m.group(2)), int(m.group(3)))] = t
            else: ev[(m.group(1), SLOTS.index(m.group(2)), int(m.group(3)))] = fc
        return ev

    def free_pure(self):
        if getattr(self, "tmp_action", None) is not None:
            try: bpy.data.actions.remove(self.tmp_action)
            except Exception: pass
        self.tmp_action = None

    def pure_snapshot(self, ev, static, f):
        snap = {}
        for c, v in static.items():
            snap[c] = [list(x) for x in v] if not isinstance(c, tuple) else v
        for (c, slot, i), fc in ev.items():
            if c in snap: snap[c][slot][i] = fc.evaluate(f)
        return {c: (tuple(tuple(x) for x in v) if not isinstance(c, tuple) else v) for c, v in snap.items()}

    # ---- plants ---------------------------------------------------------------------------------------------------------------------------------------
    def compute_plants(self, cons, ev, static, controls, which=None):
        """the joint's place (and orientation) on the contact's first frame, as the user keys give it: frame_set(A), the pure pose written, read from the evaluated rig"""
        R = self.R; sc = bpy.context.scene; out = {}
        for c in cons:
            if which is not None and c.key() not in which and c.key() in self.plants: continue
            sc.frame_set(c["a"]); R.rebind(); R.restore(self.pure_snapshot(ev, static, c["a"])); R.vl.update(); P, D = R.joint_world(); j = R.S.idx[c["jn"]]
            self.plants[c.key()] = dict(loc=P[j].copy(), rot=D[j].copy())
        return self.plants

    # ---- methods ---------------------------------------------------------------------------------------------------------------------------------------
    def choose_method(self, c, probe=False):
        """V59 (item 8): ONE function that decides how a contact is enforced. M1 rig IK (the map knows IK controls for the limb), M2 native IK holder (2-3 bones between the joint and the chain start, armature editable),
        M3 generated in-between keys (everything else). A hidden setting can force one. The thresholds live here"""
        if FORCE_METHOD[0] in METHODS: return FORCE_METHOD[0]
        core = self.core; R = self.R; jn = c["jn"]
        if not probe: return self.method_cache.get(c.key(), "KEYS")
        try:
            ln = V57.ik_limb_of(core, jn)
            if ln is not None and self.limb_in_ik(ln, c): return "RIG_IK"   # M1 for a limb that is in IK on every frame of the contact. A limb in FK would need the tool to key the switch and snap IK to FK: not built, it falls through to M2 / M3
            if V57.holders_blocked(core) is None:
                j = R.S.idx[jn]; tip = V57.tip_bone(R, j)
                if tip is not None and chain_len(self, c, tip) in HOLDER_CHAIN: return "HOLDER"
        except Exception as e: print("puppet choose_method:", repr(e))
        return "KEYS"

    def limb_in_ik(self, ln, c):
        R = self.R; sc = bpy.context.scene; f0 = sc.frame_current
        try:
            for f in range(c["a"], c["eb"] + 1):
                sc.frame_set(f); R.rebind()
                if R.limb_mode_found(ln) != "ik": return False
        finally: sc.frame_set(f0); R.rebind()
        return True

    def chain_len(self, c, tip): return chain_len(self, c, tip)

    # ---- the v5.8 methods (native IK holder, rig IK), now chosen by choose_method and driven by the same refresh ----------------------------------------------------------------
    def v58_records(self):
        ob = self.ob; return any(ob.get(k) for k in (V57.EK_KEY, V57.BAKE_KEY, V57.IK_KEY, V57.HOLD_KEY))

    def compute_plants_simple(self, cons, sc_, which=None):
        core = self.core; R = self.R; scene = bpy.context.scene; f0 = scene.frame_current; R.rebind(); controls = [it[0] for it in R.plan(core.mode)]; static = R.snapshot(controls); ev = self.build_pure(sc_["info"])
        try: self.compute_plants(cons, ev, static, controls, which=which)
        finally:
            self.free_pure()
            try: R.restore(static)
            except Exception: pass
            scene.frame_set(f0); R.rebind(); R.vl.update()

    def run_other(self, others):
        """contacts of method HOLDER / RIG_IK: the v5.8 machinery builds (or, with none left, removes) exactly what it added: an Empty in the collection `Puppet Contacts` + IK constraint with keyed influence + end keys of type GENERATED, or two keys on the rig's IK control. The contact's plant is the derived one"""
        core = self.core; saved = (core.tracks, core.holds); tr = {}; ho = {}
        for c in others:
            pl = self.plants.get(c.key())
            if pl is None: continue
            tr.setdefault(c["jn"], []).append(dict(a=c["a"], b=c["eb"], loc=np.array(pl["loc"], float) if c["kind"] == "loc" else None, rot=np.array(pl["rot"], float) if c["kind"] == "rot" else None, stop=False, lrot=False))
            ho[c["jn"]] = dict(method="IK" if c["method"] == "RIG_IK" else "HOLDER", sig=None, blend=0)
        core.tracks = tr; core.holds = ho
        try:
            rep = V57.apply_all(core, 0, 1) if tr else dict(per={}, removed=V57.remove_all(core))
            self.other_report = rep
            for jn, (m, msg) in rep.get("per", {}).items():
                if m == "none": self.msgs.append(msg)
        finally: core.tracks = {}; core.holds = {}

    # ---- one refresh job ---------------------------------------------------------------------------------------------------------------------------------
    def begin(self, sc_):
        """sc_ = the result of scan(). Builds the job (no solving yet). Returns None when nothing has to be solved (the stamp is just brought up to date)"""
        core = self.core; R = self.R; st = sc_["st"]; scene = bpy.context.scene
        cons = sc_["contacts"]; D = set(sc_["D"])
        self.msgs = []
        self.method_cache = {}
        for c in cons: c["method"] = self.choose_method(c, probe=True); self.method_cache[c.key()] = c["method"]
        others = [c for c in cons if c["method"] != "KEYS"]
        if others or self.v58_records():
            self.compute_plants_simple(cons, sc_, which=sc_["plants_stale"])
            if D or others: self.run_other(others)
        keep = {c.key() for c in cons}; self.plants = {k: v for k, v in self.plants.items() if k in keep}
        if not D:
            st["hashes"] = sc_["hashes"]; st["contacts"] = [[c["jn"], c["kind"], c["a"], c["b"], c["eb"], c["ease"]] for c in cons]; self.save_stamp(st); self.remember(sc_); return None
        f0 = scene.frame_current; R.rebind(); items = R.plan(core.mode); controls = [it[0] for it in items]
        static = R.snapshot(controls)
        job = dict(sc=sc_, st=st, cons=cons, D=sorted(D, key=lambda f: (abs(f - f0), f)), done=0, f0=f0, controls=controls, static=static, solved={}, pure={}, kset=set(), t0=time.perf_counter(), solve_ms=[], miss={}, adj={}, written=set(), touched=set(), conv=sc_["converted"], n=len(D), started=time.perf_counter(),
                   stale=set(sc_["plants_stale"]))
        job["ev"] = self.build_pure(sc_["info"])
        for k, g in st["gen"].items():   # a channel the cache has keyed once stays keyed on every frame of the contact (a channel keyed on some frames only bends between the user keys: Blender's auto handles are solved over the whole curve)
            m = re.match(r'^pose\.bones\["(.+)"\]\.(location|rotation_quaternion|rotation_euler|rotation_axis_angle|scale)\|\d+$', k)
            if m and g and m.group(1) in R.pb: job["kset"].add((m.group(1), SLOTS.index(m.group(2))))
        ukf = set()
        for k, v in sc_["info"].items():
            if k.startswith("pose.bones[") and '["contact' not in k and v["user"].any(): ukf |= {int(round(x)) for x in v["A"]["co"][v["user"], 0]}
        job["ukf"] = ukf
        # the contacts of method KEYS are the ones this solver handles; the others go to the v5.8 machinery (rig IK / holder)
        job["keys_cons"] = [c for c in cons if c["method"] == "KEYS"]; job["other_cons"] = [c for c in cons if c["method"] != "KEYS"]
        hl = set()   # the frames whose middle gets probed: every held frame of the contacts of this method that has a held frame after it
        for c in job["keys_cons"]:
            for f in range(c["a"], c["eb"]):
                if f in D: hl.add(f)
        job["half_list"] = sorted(hl, key=lambda f: (abs(f - f0), f)); job["half_i"] = 0; job["half_keys"] = []
        self.compute_plants(cons, job["ev"], static, controls, which=job["stale"])
        self.job = job; self.status = "updating"; return job

    def pins_at(self, job, f, P_pure, D_pure):
        """the pin state of frame f: {joint: dict(loc, rot, stop, lrot)} from every contact held (weight 1 on A..B) or easing out (weight falling to 0 after B)"""
        S = self.R.S; pins = {}; ws = {}
        for c in job["keys_cons"]:
            a, b, e, ease = c["a"], c["eb"], c["eb"], c["ease"]
            if f < a or f > b + ease: continue
            w = 1.0 if f <= b else 1.0 - (f - b) / (ease + 1.0)
            if w <= 0: continue
            pl = self.plants[c.key()]; j = S.idx[c["jn"]]; st = pins.setdefault(c["jn"], dict(loc=None, rot=None, stop=False, lrot=False))
            if c["kind"] == "loc": st["loc"] = np.asarray(pl["loc"], float) * w + np.asarray(P_pure[j], float) * (1 - w)
            else: st["rot"] = _rot_lerp(D_pure[j], pl["rot"], w)
            ws[(c["jn"], c["kind"])] = w
        if pins and PIN_ROOT:   # the root (shoulder, hips) is the animator's: its keys are not changed to keep a contact. When the contact cannot be reached the contact gives way, not the root
            r0 = S.names[0]; st0 = pins.setdefault(r0, dict(loc=None, rot=None, stop=False, lrot=False))
            if st0["loc"] is None: st0["loc"] = np.asarray(P_pure[0], float).copy()
            if st0["rot"] is None and PIN_ROOT_ROT: st0["rot"] = np.asarray(D_pure[0], float).copy()
        return pins, ws

    def solve_frame(self, job, f):
        import puppet_window as PW
        core = self.core; R = self.R; sc = bpy.context.scene; controls = job["controls"]
        if not job["keys_cons"]: job["pure"][f] = job["solved"][f] = self.pure_snapshot(job["ev"], job["static"], f); return 0.0   # nothing for this solver to hold: the cache of this frame is simply removed
        sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f)); R.rebind(); pure = self.pure_snapshot(job["ev"], job["static"], f); R.restore(pure); R.vl.update(); job["pure"][f] = pure
        P, D = R.joint_world(); pins, ws = self.pins_at(job, f, P, D)
        if not pins: job["solved"][f] = pure; return 0.0
        held = core.pins; mem0 = core.mem; wp0 = core.wp; wpf = core.wp_frame; core.pins = pins; core.mem = None; core.dirty = True
        t0 = time.perf_counter(); passes = 0; root = R.S.names[0]
        def attempt(pins_use):
            core.pins = pins_use; prev_worst = 1e9
            for n_ in range(1, REFINE + 2):   # one solve, then up to REFINE more from the pose it left, until the held joints are within REFINE_MM (the kit stops at its own tolerance, a few tenths of a mm, and the result depended on the order the frames were solved in)
                core.mem = None; pose, its, ctrls, key, fm = core.get_pose(); jd = V57.pick_bake_joint(core)
                d = PW.Drag(core, jd, pose, its, ctrls, key, fm); core.drag = d; d.sess.w57_vec = np.array([0.0, 0.0, 1.0]); d.sess._dirty = True
                d.move(R.to_world(d.pose0.P[jd])); V57.settle_all(d); d.finish(False, f); core.end_drag(); R.pending_key_filter = None
                R.rebind(); R.vl.update(); P2_, D2_ = R.joint_world()
                worst = max([float(np.linalg.norm(R.to_world(P2_[R.S.idx[jn]]) - R.to_world(st_["loc"])) * 1e3) for jn, st_ in pins_use.items() if st_["loc"] is not None and jn != root or (jn == root and (jn, "loc") in ws)] or [0.0])
                if worst <= REFINE_MM or (n_ > 1 and worst > 0.9 * prev_worst): break   # reached, or the extra pass did not help (a contact the chain cannot reach)
                prev_worst = worst
            return worst, n_
        try:
            worst, passes = attempt(pins)
            if PIN_ROOT and worst > ROOT_GIVE_MM and root in pins and (root, "loc") not in ws:
                # the chain alone (root as the animation has it) cannot hold the plant: let the root give a little. Accepted only when it helps a lot and the root moves by a small part of the height (a plant that is simply out of reach stays a reported miss)
                snap1 = R.snapshot(controls); R.restore(pure); R.vl.update(); pins2 = {k: v for k, v in pins.items() if k != root}
                worst2, p2 = attempt(pins2); passes += p2; R.rebind(); R.vl.update(); P3, _D3 = R.joint_world(); rootd = float(np.linalg.norm(R.to_world(P3[0]) - R.to_world(P[0])) * 1e3)
                if worst2 < 0.5 * worst and rootd <= ROOT_GIVE_FRAC * R.height_world * 1e3: job.setdefault("root_gave", {})[f] = rootd; worst = worst2
                else: R.restore(snap1); R.vl.update()
        finally:
            core.pins = held; core.mem = mem0; core.drag = None; core.wp = wp0; core.wp_frame = wpf
        job["passes"] = job.get("passes", 0) + passes
        R.rebind(); R.vl.update(); P2, D2 = R.joint_world(); job["solved"][f] = R.snapshot(controls)
        for (jn, kind), w in ws.items():
            j = R.S.idx[jn]; tgt = pins[jn]["loc"] if kind == "loc" else None
            if tgt is not None: job["miss"][(jn, f)] = float(np.linalg.norm(R.to_world(P2[j]) - R.to_world(tgt)) * 1e3)
        dmax = float(np.linalg.norm(P2 - P, axis=1).max() / R.K * 1e3); job["adj"][f] = dmax
        return (time.perf_counter() - t0) * 1e3

    def step(self, budget_ms=SLICE_MS):
        """one slice of the running job: solves frames until the budget is used (at least one) and writes their keys. Returns True while more is to come"""
        job = self.job
        if job is None: return False
        t0 = time.perf_counter(); R = self.R; scene = bpy.context.scene; n0 = job["done"]
        try:
            while True:
                if job["done"] < len(job["D"]):
                    f = job["D"][job["done"]]; ms = self.solve_frame(job, f); job["solve_ms"].append(ms); job["done"] += 1; self.write_frame(job, f)
                elif HALF_FRAMES and job["keys_cons"] and job["half_i"] < len(job["half_list"]):
                    if not job.get("half_dropped"): self.drop_half(job); job["half_dropped"] = True   # the half-frame keys of the earlier solve go first: the probe must see the curve as the whole frames alone make it
                    f = job["half_list"][job["half_i"]]; job["half_i"] += 1; self.half_frame(job, f)
                else: break
                el = (time.perf_counter() - t0) * 1e3; n_ = max(job["done"] - n0, 1)
                if el + el / n_ > budget_ms: break   # the next frame would run over the slice: leave it for the next tick
        finally:
            self.restore_view(job)
        ms = (time.perf_counter() - t0) * 1e3; self.slices.append(ms); self.max_slice_ms = max(self.max_slice_ms, ms)
        self.status = "updating contacts %d/%d" % (job["done"], len(job["D"]))
        if job["done"] >= len(job["D"]) and (not HALF_FRAMES or not job["keys_cons"] or job["half_i"] >= len(job["half_list"])): self.finish(job); return False
        return True

    def drop_half(self, job):
        st = job["st"]; info = job["sc"]["info"]; Dset = set(job["D"]); n = 0
        for k, g in st["gen"].items():
            v = info.get(k)
            if v is None: continue
            hs = [f for f in g if f % 1000 != 0 and math.floor(f / 1000.0 + 1e-6) in Dset]
            if hs:
                n += remove_points(v["fc"], lambda q: ik(q.co.x) in hs and q.type == 'GENERATED'); [g.pop(f, None) for f in hs]; v["fc"].update()
        return n

    def half_frame(self, job, f):
        """probe the middle of frame f: a held joint more than HALF_MM from its plant gets a solved key at f + 0.5 too"""
        R = self.R; sc = bpy.context.scene; h = f + 0.5
        sc.frame_set(f, subframe=0.5); R.rebind(); R.vl.update(); P, D = R.joint_world(); pins, ws = self.pins_at(job, h, P, D); worst = 0.0
        for jn, st_ in pins.items():
            if st_["loc"] is not None and jn != R.S.names[0] and (jn, "loc") in ws: worst = max(worst, float(np.linalg.norm(R.to_world(P[R.S.idx[jn]]) - R.to_world(st_["loc"])) * 1e3))
        job["probe_ms"] = job.get("probe_ms", 0) + 1
        if worst <= HALF_MM: return
        self.solve_frame(job, h); job["half_keys"].append(h); self.write_frame(job, h)

    def restore_view(self, job):
        R = self.R; scene = bpy.context.scene
        try: R.restore(job["static"])
        except Exception: pass
        scene.frame_set(job["f0"]); R.rebind(); R.vl.update()

    # ---- writing the cache ---------------------------------------------------------------------------------------------------------------------------------
    def fcurve(self, job, dp, idx):
        k = "%s|%d" % (dp, idx); info = job["sc"]["info"]
        if k in info: return info[k]["fc"], False
        act = self.ob.animation_data.action if self.ob.animation_data else None
        if act is None: raise RuntimeError("the rig has no action")
        fc = act.fcurve_ensure_for_datablock(self.ob, dp, index=idx, group_name=dp.split('"')[1] if dp.startswith("pose.bones") else ""); info[k] = dict(fc=fc, owner=None, A=None, isgen=np.zeros(0, bool), user=np.zeros(0, bool), fresh=True); job["st"]["created"].append(k)
        return fc, True

    def write_frame(self, job, f):
        """key the controls the cache had to change so far on frame f (and, when a control is new to the set, on the frames already done)"""
        solved = job["solved"]; pure = job["pure"]; R = self.R; st = job["st"]
        newk = set()
        for c in job["controls"]:
            p = R.pb[c]; rs = {"QUATERNION": 1, "AXIS_ANGLE": 3}.get(p.rotation_mode, 2)
            for slot in (0, rs, 4):
                if (c, slot) in job["kset"]: continue
                if f in solved and np.abs(np.asarray(solved[f][c][slot]) - np.asarray(pure[f][c][slot])).max() > TOL_V: newk.add((c, slot))
        span = set()
        for c_ in job["keys_cons"]: span |= set(range(c_["a"], c_["eb"] + c_["ease"] + 1))
        outside = sorted(span - set(job["D"]))
        for ks in newk:
            job["kset"].add(ks)
            for g in sorted(job["written"] | ({f} if f in solved else set())):
                if g != f: self.put(job, g, [ks])
            # a channel new to the cache is keyed on every frame of the contacts, also the ones this job does not solve (their value there is the animation's own): a channel keyed only on some frames would bend
            # between the user key and the first cache key (found: the tip of a hold slid 1.4 mm on frames that were not re-solved)
            for g in outside:
                pg = self.pure_snapshot(job["ev"], job["static"], g); self.put(job, g, [ks], pair=(pg, pg), skip_user=True)
        self.put(job, f, sorted(job["kset"]))
        job["written"].add(f)

    def put(self, job, f, kss, pair=None, skip_user=False):
        solved = job["solved"]; pure = job["pure"]; st = job["st"]; info = job["sc"]["info"]
        for c, slot in kss:
            sv, pu = pair if pair is not None else (solved[f], pure[f])
            v = np.asarray(sv[c][slot], float); pv = np.asarray(pu[c][slot], float)
            if slot == 1 and float(v @ pv) < 0: v = -v
            if slot == 2: v = pv + ((v - pv + math.pi) % (2 * math.pi) - math.pi)
            dp = 'pose.bones["%s"].%s' % (c, SLOTS[slot])
            for i in range(len(v)):
                fc, fresh = self.fcurve(job, dp, i); k = "%s|%d" % (dp, i); job["touched"].add(k)
                if fresh and not st["gen"].get(k) and len(fc.keyframe_points) == 0:   # a channel that had no curve: anchors one frame before / after keep everything outside the contact on the static value
                    lo = job["D"][0] if False else min(job["D"]) - 1; hi = max(job["D"]) + 1
                    for af in (lo, hi):
                        fc.keyframe_points.insert(af, float(job["static"][c][slot][i]), options={'FAST'}, keyframe_type='GENERATED'); st["gen"].setdefault(k, {})[ik(af)] = 0
                kp = None
                for q in fc.keyframe_points:
                    if abs(q.co.x - f) < 1e-3: kp = q; break
                gk = st["gen"].get(k, {})
                if skip_user and kp is not None: continue
                if kp is not None and not (ik(f) in gk and kp.type == 'GENERATED'):   # a user key on this frame: the contact wins for the held joint, the key is corrected in place (stays a user key)
                    dy = float(v[i]) - float(kp.co.y)
                    ad = st["adj"].setdefault(k, {})
                    if ik(f) not in ad: ad[ik(f)] = [float(kp.co.y), float(v[i])]
                    else: ad[ik(f)][1] = float(v[i])
                    if abs(dy) > 0: kp.co.y = float(v[i]); kp.handle_left.y += dy if kp.handle_left_type not in ('AUTO', 'AUTO_CLAMPED') else 0.0; kp.handle_right.y += dy if kp.handle_right_type not in ('AUTO', 'AUTO_CLAMPED') else 0.0
                    job["adj"].setdefault(("user", f), 0.0)
                else:
                    kp = fc.keyframe_points.insert(f, float(v[i]), options={'FAST'}, keyframe_type='GENERATED'); kp.type = 'GENERATED'; st["gen"].setdefault(k, {})[ik(f)] = 0

    def finish(self, job):
        """leftover cache keys inside the dirty frames (a control the new solve no longer needs) go; the stamp gets the hash of every key; the contacts the other methods hold are made; messages"""
        st = job["st"]; R = self.R; info = job["sc"]["info"]; Dset = set(job["D"]); removed = 0
        for k, g in list(st["gen"].items()):
            v = info.get(k)
            if v is None: continue
            fc = v["fc"]
            if k in job["touched"]: continue
            kill = [f for f in g if math.floor(f / 1000.0 + 1e-6) in Dset]   # a cache curve the new solve did not need: its keys in the dirty frames go (half frames with them)
            if kill:
                removed += remove_points(fc, lambda q: ik(q.co.x) in kill and q.type == 'GENERATED')
                for f in kill: g.pop(f, None)
                fc.update()
        # leftover: stamped keys in dirty frames on touched curves that were not written this time
        for k in list(job["touched"]):
            fc = info[k]["fc"]; g = st["gen"].get(k, {})
            wik = {ik(x_) for x_ in job["written"]}
            gone = [ik(q.co.x) for q in fc.keyframe_points if q.type == 'GENERATED' and ik(q.co.x) in g and math.floor(q.co.x + 1e-6) in Dset and ik(q.co.x) not in wik]
            if gone: removed += remove_points(fc, lambda q: ik(q.co.x) in gone and q.type == 'GENERATED'); [g.pop(f, None) for f in gone]
            fc.update()
        # hash of every cache key as it stands now
        for k in job["touched"]:
            fc = info[k]["fc"]; A = _arrays(fc); rows = _rows(A); g = st["gen"].setdefault(k, {})
            for i in range(len(A["ty"])):
                f = ik(A["co"][i, 0])
                if f in g and A["ty"][i] == GEN: g[f] = _gen_hash(rows[i])
        # an f-curve we made that has no key left goes
        for k in list(st["created"]):
            v = info.get(k)
            if v is not None and len(v["fc"].keyframe_points) == 0:
                try: v["fc"].id_data.animation_data.action  # noqa
                except Exception: pass
                self.remove_fc(v["fc"]); st["created"].remove(k); info.pop(k, None)
        self.free_pure()
        R.rebind(); info2, _ = self.read_all(st, convert=False)
        job["sc"]["info"] = info2
        st["hashes"] = self.hashes(info2); st["contacts"] = [[c["jn"], c["kind"], c["a"], c["b"], c["eb"], c["ease"]] for c in job["cons"]]
        self.save_stamp(st); self.remember(dict(info=info2, hashes=st["hashes"]))
        miss = {}
        for (jn, f), mm in job["miss"].items(): miss.setdefault(jn, []).append((f, mm))
        rep = dict(frames=len(job["D"]), ms_total=(time.perf_counter() - job["started"]) * 1e3, solve_ms_mean=float(np.mean(job["solve_ms"])) if job["solve_ms"] else 0.0, keys=int(sum(len(v) for v in st["gen"].values())),
                   removed=removed, controls=len(job["kset"]), max_adjust_mm=max([v for k, v in job["adj"].items() if not isinstance(k, tuple)], default=0.0), miss={jn: dict(max_mm=max(m for _, m in v), frames=[f for f, m in v if m > 1.0]) for jn, v in miss.items()}, slices=list(self.slices))
        rg = job.get("root_gave", {})
        if rg: self.msgs.append("the root was moved up to %.0f mm on %d frames to keep a plant within reach (the hips / shoulder key is the animation's; see the Contacts list)" % (max(rg.values()), len(rg)))
        rep["root_gave"] = dict(frames=len(rg), max_mm=max(rg.values(), default=0.0))
        adjusted = []
        for f in sorted(Dset):
            if f in job["ukf"] and job["adj"].get(f, 0.0) > 0.5:
                act = [c for c in job["cons"] if c["a"] <= f <= c["eb"]]
                if act: adjusted.append((V57.pretty(act[0]["jn"]), f, job["adj"][f]))
        rep["adjusted"] = adjusted; rep["half_keys"] = len(job["half_keys"]); rep["probes"] = job.get("probe_ms", 0)
        for nm, f, mmv in adjusted: self.msgs.append("%s contact: your key on frame %d was adjusted %.0f mm to keep the contact" % (nm, f, mmv))
        self.last_report = rep; self.job = None; self.status = "up to date"
        for jn, m in rep["miss"].items():
            if m["frames"]: self.msgs.append("%s contact: it cannot reach the plant on frames %d-%d (up to %.0f mm short); it follows as close as it can" % (V57.pretty(jn), min(m["frames"]), max(m["frames"]), m["max_mm"]))
        self.core.contact_msgs = list(self.msgs)
        if self.msgs: self.core.say(self.msgs[0])
        self.core.dirty = True

    def remove_fc(self, fc):
        for f_, ow in V57.all_fcurves(self.ob):
            if f_ == fc:
                try: ow.remove(fc)
                except Exception as e: print("puppet remove fcurve:", repr(e))
                return

    def remember(self, sc_):
        self.mem = {k: (sc_["hashes"][k], _rows(v["A"], v["user"])) for k, v in sc_["info"].items() if k in sc_["hashes"] and v.get("A") is not None}

    # ---- the whole thing, for the tests and for "Rebuild all" ---------------------------------------------------------------------------------------------
    def refresh_now(self, force_all=False, budget_ms=1e9):
        """scan -> job -> all slices. Returns dict(report, scan, slices_ms ...). The timer path calls scan() / begin() / step(SLICE_MS) separately"""
        t0 = time.perf_counter(); self.slices = []; self.max_slice_ms = 0.0
        sc_ = self.scan()
        if force_all:
            sc_["clean"] = False; sc_["D"] = set(); sc_["plants_stale"] = set()
            for c in sc_["contacts"]: sc_["D"] |= set(range(c["a"], c["eb"] + c["ease"] + 1)); sc_["plants_stale"].add(c.key())
            for k, g in sc_["st"]["gen"].items():
                for f in g: sc_["D"].add(round(f / 1000.0))
        if sc_["clean"]: return dict(clean=True, ms=(time.perf_counter() - t0) * 1e3)
        # frames of contacts that vanished: their cache keys are in the stamp; the dirty frames above include their old spans only when the contact list changed
        job = self.begin(sc_)
        if job is None:
            self.cleanup_orphans(sc_["st"], sc_["info"], sc_["contacts"]); return dict(clean=False, solved=0, ms=(time.perf_counter() - t0) * 1e3)
        while self.step(budget_ms): pass
        self.cleanup_orphans(self.load_stamp(), None, None)
        return dict(clean=False, solved=len(job["D"]), ms=(time.perf_counter() - t0) * 1e3, report=self.last_report, slices=list(self.slices), converted=sc_["converted"])

    def cleanup_orphans(self, st, info, cons):
        """no contact at all: every cache key goes (user keys untouched), the curves we made go, the stamp is cleared"""
        info2, _ = self.read_all(st, convert=False); cons = self.contacts_from(info2)
        if cons: return 0
        n = 0
        if self.v58_records():
            try: V57.remove_all(self.core); info2, _ = self.read_all(st, convert=False)
            except Exception as e: print("puppet remove v58:", repr(e))
        for k, g in list(st["gen"].items()):
            v = info2.get(k)
            if v is None: continue
            fc = v["fc"]
            n += remove_points(fc, lambda q: ik(q.co.x) in g and q.type == 'GENERATED')
            fc.update()
        for k in list(st["created"]):
            v = info2.get(k)
            if v is not None and len(v["fc"].keyframe_points) == 0: self.remove_fc(v["fc"])
        st["gen"] = {}; st["created"] = []; info3, _ = self.read_all(st, convert=False); st["hashes"] = self.hashes(info3); st["contacts"] = []; self.save_stamp(st); self.remember(dict(info=info3, hashes=st["hashes"]))
        return n

    def state_text(self, c):
        if self.job is not None: return "updating"
        return "up to date" if self.status in ("up to date",) else ("updating" if self.status.startswith("updating") else "up to date" if self.dirty_hint is False else "checking")

    # ---- what the sidebar / overlay / drag need --------------------------------------------------------------------------------------------------------------
    def list(self):
        """contacts as they stand now (from the keys), with the plant when known"""
        st = self.load_stamp(); info, _ = self.read_all(st, convert=False); cons = self.contacts_from(info)
        for c in cons: c["method"] = self.choose_method(c)
        return cons


def _rot_lerp(Wa, Wb, w):
    if w >= 1.0: return np.asarray(Wb, float).copy()
    from mathutils import Matrix
    qa = Matrix(np.asarray(Wa, float).tolist()).to_quaternion(); qb = Matrix(np.asarray(Wb, float).tolist()).to_quaternion()
    return np.array(qa.slerp(qb, w).to_matrix())


# ======================================================================================================================================================
# making contacts (what the tool's P / O do with Auto key on) and removing them
# ======================================================================================================================================================
def key_contact(core, jn, kind, f, on):
    """key the contact property of the joint's bone at frame f (constant interpolation). Returns the data path"""
    R = core.R; dp, bone, prop, where = dp_for(R, jn, kind); ob = R.ob
    if where == "bone": owner = R.pb[bone]; owner[prop] = 1.0 if on else 0.0; path = '["%s"]' % prop
    else: owner = ob; owner["%s__%s" % (prop, bone)] = 1.0 if on else 0.0; path = '["%s__%s"]' % (prop, bone)
    try:
        ui = owner.id_properties_ui(path.strip('[]"')); ui.update(min=0.0, max=1.0, description="Puppet contact: 1 = this joint is stuck in place (the in-between keys are kept up to date by the puppet tool)")
    except Exception: pass
    owner.keyframe_insert(data_path=path, frame=f, group=bone, keytype='KEYFRAME')
    for fc, ow in V57.all_fcurves(ob):
        if fc.data_path == dp:
            for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
            fc.update()
    ENGINE_HINT(core)
    return dp


def ENGINE_HINT(core):
    e = getattr(core, "contacts", None)
    if e is not None: e.dirty_hint = True


def active_at(core, jn, kind, f):
    e = core.contacts
    for c in e.cache_list():
        if c["jn"] == jn and c["kind"] == kind and c["a"] <= f <= c["eb"]: return c
    return None


def on_toggle(core, jn, what, f, on):
    """P / O with Auto key on: the pin is a contact. On: key 1 at f. Off while a contact holds f: key 0 at f (the contact ends there). Returns a text for the status line"""
    kind = "loc" if what == "PIN_LOC" else "rot"
    if on:
        key_contact(core, jn, kind, f, True); return "contact keyed on at frame %d" % f
    c = active_at(core, jn, kind, f)
    if c is None: return None
    key_contact(core, jn, kind, f, False); return "contact keyed off at frame %d" % f


def delete_contact(core, c):
    """the delete button of the list: the keys of that contact's property go (its cache keys go at the next refresh)"""
    ob = core.R.ob; n = 0
    for fc, ow in V57.all_fcurves(ob):
        if fc.data_path == c["dp"] and fc.array_index == 0:
            n += remove_points(fc, lambda q: c["a"] - 1e-3 <= q.co.x <= (c["off"] if c["off"] is not None else 10 ** 9) + 1e-3)
            fc.update()
            if len(fc.keyframe_points) == 0: ow.remove(fc)
    try:
        owner = core.R.pb[c["bone"]] if c["dp"].startswith("pose.bones") else ob
        nm = c["prop"] if c["dp"].startswith("pose.bones") else "%s__%s" % (c["prop"], c["bone"])
        if not any(fc.data_path == c["dp"] for fc, _ in V57.all_fcurves(ob)) and nm in owner.keys(): del owner[nm]
    except Exception: pass
    ENGINE_HINT(core); return n


def range_text(c): return ("%d-%d" % (c["a"], c["eb"])) if c["b"] is not None else ("from %d" % c["a"])


def apply_frame(core, f=None):
    """core.pins of the joints with contacts at frame f: the plant for the contacts that hold f (A..B), nothing outside. Timeless pins (no contact) are not touched. Returns the joints whose state changed"""
    e = core.contacts; f = bpy.context.scene.frame_current if f is None else f; ch = []; S = core.R.S
    cons = e.cache_list(); joints = {c["jn"] for c in cons}
    for jn in joints | set(getattr(core, "tracks", {})):
        if jn not in S.idx: continue
        new = dict(loc=None, rot=None, stop=False, lrot=False); any_ = False
        for c in cons:
            if c["jn"] != jn or not (c["a"] <= f <= c["eb"]): continue
            pl = e.plant_of(c)
            if pl is None: continue
            new["loc" if c["kind"] == "loc" else "rot"] = np.array(pl["loc"] if c["kind"] == "loc" else pl["rot"], float); any_ = True
        cur = core.pins.get(jn)
        if not any_:
            if cur is not None and jn in core.contact_pinned: core.pins.pop(jn, None); core.contact_pinned.discard(jn); ch.append(jn)
        else:
            if cur is None or not _eq(cur, new): core.pins[jn] = new; ch.append(jn)
            core.contact_pinned.add(jn)
    return ch


def _eq(a, b):
    for k in ("loc", "rot"):
        if (a[k] is None) != (b[k] is None): return False
        if a[k] is not None and float(np.abs(np.asarray(a[k]) - np.asarray(b[k])).max()) > 1e-12: return False
    return bool(a["stop"]) == bool(b["stop"]) and bool(a["lrot"]) == bool(b["lrot"])


def _cache_list(self):
    """the contacts from the keys, rebuilt only when a key changed (cheap hash of the contact f-curves); the plants are computed when somebody asks"""
    if getattr(self, "_busy", False): return getattr(self, "_cl", [])
    ob = self.ob; sig = []
    for fc, ow in V57.all_fcurves(ob):
        if RE_BONE.match(fc.data_path) or RE_OBJ.match(fc.data_path): sig.append((fc.data_path, fc.array_index, tuple((round(k.co.x, 3), round(k.co.y, 3)) for k in fc.keyframe_points)))
    last = max((int(round(fc.range()[1])) for fc, _ in V57.rig_fcurves(self.core) if len(fc.keyframe_points)), default=0) if sig else 0
    key = (tuple(sig), last, self.ease)
    if getattr(self, "_cl_key", None) != key:
        self._cl_key = key; st = self.load_stamp(); info, _ = self.read_all(st, convert=False); self._cl = self.contacts_from(info)
        self._busy = True
        try:
            for c in self._cl: c["method"] = self.choose_method(c)
        finally: self._busy = False
    return self._cl


def _plant_of(self, c):
    """the plant of a contact: from the cache; when unknown (new contact, after undo / load) computed now from the user keys (frame_set(A) with the cache keys left out)"""
    pl = self.plants.get(c.key())
    if pl is not None: return pl
    if self.core.drag is not None or bpy.context.screen is not None and bpy.context.screen.is_animation_playing: return None
    sc_ = self.scan(); core = self.core; R = self.R; scene = bpy.context.scene; f0 = scene.frame_current
    R.rebind(); controls = [it[0] for it in R.plan(core.mode)]; static = R.snapshot(controls); ev = self.build_pure(sc_["info"])
    try: self.compute_plants(sc_["contacts"], ev, static, controls, which={c.key()})
    finally:
        self.free_pure()
        try: R.restore(static)
        except Exception: pass
        scene.frame_set(f0); R.rebind(); R.vl.update()
    return self.plants.get(c.key())


Engine.cache_list = _cache_list
Engine.plant_of = _plant_of


# ======================================================================================================================================================
# automatic refresh: handlers and the slow timer (they stay while the add-on is registered)
# ======================================================================================================================================================
def _playing():
    try: return bool(bpy.context.screen.is_animation_playing)
    except Exception: return False


def _modal_running():
    try:
        for w in bpy.context.window_manager.windows:
            if len(w.modal_operators) > 0: return True
    except Exception: pass
    return False


def tick(core, now=None, force=False, allow_job=True):
    """called by the timer every 0.1 s. One state machine: running job -> one slice; else when something may have changed (hint from the depsgraph handler, or once a second) and the data are the same as at the
    previous tick (the edit has ended: no key is moving) -> scan; dirty -> begin a job. Never during playback, a modal operator or the tool's own drag. Returns the seconds until the next call"""
    e = getattr(core, "contacts", None)
    if e is None or not core.ready or not e.enabled: return 0.25
    if core.drag is not None or _playing() or (not force and _modal_running()): return 0.25
    try:
        if e.job is not None:
            more = e.step(SLICE_MS); _status(e); return 0.01 if more else 0.1
        now = time.perf_counter() if now is None else now
        if not (e.dirty_hint or force or now - getattr(e, "_t_last_scan", 0) > 1.0): return 0.1
        e._t_last_scan = now; sc_ = e.scan()
        sig = (tuple(sorted(sc_["hashes"].items())), tuple((c["jn"], c["kind"], c["a"], c["b"]) for c in sc_["contacts"]))
        if sc_["clean"]: e.dirty_hint = False; e.last_digest = None; e.status = "up to date"; _status(e); return 0.1
        if e.last_digest != sig and not force: e.last_digest = sig; e.status = "waiting for the edit to end"; return 0.1   # the keys still move: wait one more tick
        e.last_digest = None; e.dirty_hint = False
        if not allow_job: return 0.1
        job = e.begin(sc_)
        if job is not None: more = e.step(SLICE_MS); _status(e)
        return 0.01
    except Exception as ex:
        import traceback; print("puppet contacts tick:", repr(ex)); traceback.print_exc(); e.job = None; e.free_pure(); e.dirty_hint = False; return 0.5


def _status(e):
    """the status bar shows "updating contacts 12/40" while a job runs, nothing else; it is cleared once, when the job ends (the tool's own hint line is not touched at other times)"""
    try:
        ws = bpy.context.workspace
        if ws is None: return
        if e.job is not None: ws.status_text_set("Puppet: " + e.status); e._status_set = True
        elif getattr(e, "_status_set", False): ws.status_text_set(None); e._status_set = False
    except Exception: pass


@persistent
def on_depsgraph(scene, depsgraph=None):
    e = getattr(_CORE[0], "contacts", None) if _CORE[0] is not None else None
    if e is None: return
    try:
        if depsgraph is None or depsgraph.id_type_updated('ACTION') or depsgraph.id_type_updated('OBJECT'): e.dirty_hint = True
    except Exception: e.dirty_hint = True


@persistent
def on_undo(*a):
    e = getattr(_CORE[0], "contacts", None) if _CORE[0] is not None else None
    if e is None: return
    try: _CORE[0].R.rebind()
    except Exception: pass
    e.dirty_hint = True; e.job = None; e.free_pure(); e._cl_key = None; e.plants = {}; e.mem = {}; e.status = "checking"


_CORE = [None]


def _timer():
    c = _CORE[0]
    if c is None: return None
    return tick(c)


def register(core):
    _CORE[0] = core
    if getattr(core, "contacts", None) is None: core.contacts = Engine(core); core.contact_pinned = set(); core.contact_msgs = []
    for lst, f in ((bpy.app.handlers.depsgraph_update_post, on_depsgraph), (bpy.app.handlers.undo_post, on_undo), (bpy.app.handlers.redo_post, on_undo)):
        if f not in lst: lst.append(f)
    if not bpy.app.timers.is_registered(_timer): bpy.app.timers.register(_timer, first_interval=0.3, persistent=True)


def unregister():
    for lst, f in ((bpy.app.handlers.depsgraph_update_post, on_depsgraph), (bpy.app.handlers.undo_post, on_undo), (bpy.app.handlers.redo_post, on_undo)):
        while f in lst: lst.remove(f)
    if bpy.app.timers.is_registered(_timer): bpy.app.timers.unregister(_timer)
    _CORE[0] = None


# ======================================================================================================================================================
# small helpers the window calls
# ======================================================================================================================================================
def select_keyed(core, controls, snap_before):
    """V59 (item 7): select the pose bones whose channels the drag changed (deselect the others)"""
    R = core.R
    try:
        ch = []
        for c in controls:
            p = R.pb[c]; now = (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale))
            if V57._differs(snap_before.get(c), now): ch.append(c)
        if not ch: return []
        for p in R.pb: p.select = False
        for c in ch: R.pb[c].select = True
        return ch
    except Exception as e: print("puppet select_keyed:", repr(e)); return []


def set_enabled(core, on):
    e = getattr(core, "contacts", None)
    if e is not None: e.enabled = bool(on); e.dirty_hint = bool(on)


def set_ease(core, n):
    e = getattr(core, "contacts", None)
    if e is not None: e.ease = int(n); e._cl_key = None; e.dirty_hint = True


def set_force(name): FORCE_METHOD[0] = None if name in (None, "AUTO") else name
