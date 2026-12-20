"""V6 (marked "V6 (item N)", see FIX_REPORT_V6.md): soft joint limits (the press pose is read as the rig has it, the solver charges a soft cost outside the range), the grab point (a drag target attached to a bone),
waist (no orientation hold on a dragged share group joint), knee (springs below a dragged knee kept), chains (size guard, root in the normal group), time based fade of a switched off pin that release() no longer drops,
IK foot lever from the rig, relative "could not follow" compare.
V5.3 (marked "V53"): the budgeted step() no longer stalls (a cut sub-step counts as passed, the iterate of a cut solve is kept and shown, `pending` is False once the newest target is solved at the loose
tolerance, the damping floor and the stop rule of the staged solver were retuned), release() has a time cap and says if it stopped early, step() / settle() work with the old solver, a rotation pin switched on
in the middle of a drag keeps the orientation it had then, a pin switched off fades out over the next calls instead of letting go in one solve, the Rigify hips location pin no longer frees the pelvis orientation,
three carry modes (solver.carry_mode: rigid | hang | room), a pinned elbow does not fight the swivel term. See FIX_REPORT_V5_3.md in the folder above this one.
V5.2 (marked "V52"): DragSession is anytime (step() works within a time budget, settle() / pending / release() finish the job), the reference of everything that resists a move is the pose at PRESS for the
whole drag (a pin or lock switched on in the middle is captured where the joint is, nothing is rebased), the solver (solver/solve_puppet.py PuppetStaged) returns the minimiser of one problem instead of a blend
of stage solutions. See FIX_REPORT_V5_2.md in the folder above this one.
V5.1 (marked "V51"): the drag works during the drag, not only at release. DragSession: the reference of everything that resists a move is the pose at press (or at the last pin or lock change), the
previous move only warms the iteration; a pin switched on or off in the middle of a drag holds where the joint is; write_step iterates write + update until the rig has the solver's pose; unit
helpers (world <-> puppet); toggle_pin / toggle_lock / lock_joint; thresholds relative to the character; keys per channel. See the V5.1 notes in review/REVIEW.md of v5_1.
Puppet mode test library, version 5 stage 1 (write-back fixes of the 4.1 reviews, solver untouched; every change marked "V5").
Version 4.1 (v4 plus: a touch writes nothing, axis-angle continuity, quaternion length kept; marked "V4.1"). V5
Version 4 (write-back fixes on the v3 kit; the solver is unchanged; every v4 change is marked "V4").
Version 2 text follows. Runs inside Bforartists (bpy). No bone names and no joint names live in this file:
the skeleton (joints, parents, kinds, limits, hinge rules, frame, size), the pinnable parts, the solver rules and the test drags all
come from the rig map (JSON, format 2). The solver is ./solver (7175 numerical core, generalised).

Pieces
  Rig         : loads the map, builds the puppet skeleton from the rig's rest pose, state helpers
  writer      : puppet pose -> rig controls (FK or IK limbs per limb), dependency ordered; controls that follow another bone through a
                constraint (Child Of, Armature, Copy Transforms ...) get their base frame from the last evaluated matrix (R3)
  fit()       : write + depsgraph update, repeated until the deform joints stop moving
  read_pose() : rig -> puppet pose
  stretch     : report and switch off IK stretch in memory (R4)
  digest()    : what a drag changed on the rig besides the controls it was asked to move (R7)
  SkinProbe   : the mesh skinned with its own weights on the puppet joints against the rig's mesh (R5)
  DragSession : one drag (press, moves, release) with the reference pose and the solver
"""
import os, sys, json, math, time
import numpy as np
import bpy
from mathutils import Matrix, Vector, Quaternion

def _env(name, default):  # V52: environment overrides only for tuning runs (PUPPET_TUNING=1): a window session must not depend on the user's environment
    return os.environ.get(name, default) if os.environ.get("PUPPET_TUNING") == "1" else default  # V52


CHAIN_SPRING = float(_env("PUPPET_CHAIN_SPRING", "0.3"))   # V6 (item 5): strength of the mass springs on a chain without limbs (1.0 on a body)
HERE = os.path.dirname(os.path.abspath(__file__))
SOLVER = os.path.join(HERE, "solver")
if SOLVER not in sys.path: sys.path.insert(0, SOLVER)
from skel_gen import SkelGen, Pose, exp_b, log_b, unit, rot_angle_deg, I3
from solve_gen import PuppetSolver, Reference, PRESETS
import solve_puppet as SP          # V5: the solver that has the four switches, along-bone pins, springs and the staged preset "puppet"; solve_gen stays the default

DEFAULTS = dict(w_pin=3000.0, w_drag=30.0, orient_w=3000.0, mu=0.003, max_iter=15)
DEFAULT_PRESET = "press_e"   # chosen in the drift study, see ../../v2/PUPPET_REPORT_V2.md  # V52

FULL_INFL = 0.999       # V5 (a): a replacing constraint with this influence or more counts as a full override
PARENT_LIKE = {"CHILD_OF", "ARMATURE", "COPY_TRANSFORMS", "COPY_LOCATION", "COPY_ROTATION"}
# V5 (a): constraint types that REPLACE a channel of the bone they sit on (the bone's own basis then has no effect on the evaluated pose where the influence is 1).
# Parent-like constraints that add to the basis (Child Of, Armature, Copy with an additive mix mode) are not in this list. V5
REPLACING = {"COPY_TRANSFORMS", "COPY_ROTATION", "COPY_LOCATION", "TRACK_TO", "DAMPED_TRACK", "STRETCH_TO", "LOCKED_TRACK", "IK"}  # V5
# V5 (c): a control whose value a drag changed by less than this is put back to its press value and not keyed. Touch: the dragged joint ends nearer than TOUCH_MM to its press place.
KEY_TOL_MM = float(_env("PUPPET_KEY_TOL_MM", "0.005")); KEY_TOL_DEG = float(_env("PUPPET_KEY_TOL_DEG", "0.002")); TOUCH_MM = float(_env("PUPPET_TOUCH_MM", "0.005"))  # V5  # V52
# V5 (d): what the key step does for a written control that has no curve yet while the action has curves: "bracket" (hold keys with the press value at the neighbouring
# key frames) or "single" (one key, as Blender's own auto key does: the new value is held on every frame). Environment PUPPET_NEW_CURVES overrides. V5
NEW_CURVES = _env("PUPPET_NEW_CURVES", "bracket")  # V5  # V52
V51 = _env("PUPPET_V51", "1") != "0"   # V51: PUPPET_V51=0 switches the V5.1 changes of the write-back off (single update per move, absolute thresholds, per control keys, no constraint carry); the kit comparison with the v5 results uses it  # V52
REF_HEIGHT_M = 1.75   # V51 (F13): KEY_TOL_MM, TOUCH_MM and the basis tolerances are the values for a character of this height; they scale with the character (Rig.height_arm / world height)
SUB_STEP = float(_env("PUPPET_SUB_STEP", "0.02"))   # V51 (F1): longest single step, in character heights, that the solver is asked to take; longer mouse jumps are split  # V52
MU_SCALE52 = float(_env("PUPPET_MU_SCALE", "1.0"))   # V52: multiplier of the posture prior of the puppet preset (tuning)
BUDGET_MS = float(_env("PUPPET_BUDGET_MS", "25"))          # V52: solve time per step() call for a plain rig (ms); sub-steps that do not fit are continued by settle() / the next step() / release()
BUDGET_MS_RIGGED = float(_env("PUPPET_BUDGET_MS_RIGGED", "35"))   # V52: the same for a rig with constraint driven controls (Rigify): its write-back needs more rounds, the solve gets a little more
UNFOLLOW_MM = float(_env("PUPPET_UNFOLLOW_MM", "5.0"))     # V52 (F9): a write-back that stops with the rig this far (mm) from the solver's pose is recorded as `unfollowed`
LAM_MIN53 = float(_env("PUPPET_LAM_MIN", "0.01"))   # V53: damping floor of the staged solver's inner solves. 0.01 = the V5.2 value, kept: 1e-4 / 1e-3 / 3e-3 converge a little faster but break "same mouse point, same pose" on Rigify (chest erratic revisit 0.1 -> 30 mm, knee 0.3 -> 5 mm); tuning switch PUPPET_LAM_MIN
FADE_MS = float(_env("PUPPET_FADE_MS", "700"))   # V6 (item 6): a pin switched off in the middle of a drag fades out over this many milliseconds (time based; V5.3 counted solver calls: over a second with a still mouse). The shape: two decades in the first quarter, two in the rest
FADE_RELEASE = _env("PUPPET_FADE_RELEASE", "shown")   # V61 (item 5): "shown" = a release in the middle of an unpin fade writes the pose that was last shown (the fade is frozen there, no more solving: the tight solve of the newest target jumped 31.6 mm on the plain hand, 8.6 mm on Rigify); "solve" = V6 (the tight solve at the frozen fade strength)
FADE_RATE = float(_env("PUPPET_FADE_RATE", "0.5"))   # V53: a pin switched off in the middle of a drag fades out: its weight is multiplied by this at every solving call (step / settle) while it is above FADE_KNEE of the pin weight
FADE_SLOW = float(_env("PUPPET_FADE_SLOW", "0.85"))   # V53: below FADE_KNEE of the pin weight the pin fades at this rate: the joint only starts to move when its pin is about as strong as its spring (3 to 4 decades down), so the last two decades carry the whole relaxation and need small steps
FADE_KNEE = float(_env("PUPPET_FADE_KNEE", "1e-2"))  # V53
FADE_END = float(_env("PUPPET_FADE_END", "1e-4"))    # V53: the pin is gone below this fraction of its weight
JUMP_BUDGET = float(_env("PUPPET_JUMP_BUDGET", "1.6"))   # V53: longest call for a mouse jump, in budgets (1 = off)
LOOSE_DONE = _env("PUPPET_LOOSE_DONE", "1") != "0"   # V53: a goal solved at the loose tolerance is not `pending` (V5.2: pending until the tight settle, i.e. after almost every step())
RELEASE_CAP_MS = float(_env("PUPPET_RELEASE_CAP_MS", "250"))   # V53: release() stops after this many ms and writes the best pose so far (reported in the result)
CUM_ITERS = int(_env("PUPPET_CUM_ITERS", "80"))   # V52: iterations over several budgeted calls after which a solve that the deadline keeps cutting counts as finished
DRAG_UPDATES = int(_env("PUPPET_DRAG_UPDATES", "6"))        # V51 (F2): at most this many write + update rounds per mouse move  # V52
DRAG_TOL_MM = float(_env("PUPPET_DRAG_TOL_MM", "0.3"))      # V51 (F2): a move is settled when the rig's joints are within this of the solver's pose, or move less than this between two rounds  # V52


def M4(m): return np.array(m, dtype=float)


def dumpj(path, obj):
    def conv(o):
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, np.bool_): return bool(o)
        return str(o)
    with open(path, "w") as f: json.dump(obj, f, indent=1, default=conv)


def stat(a):
    a = np.asarray(a, float)
    if a.size == 0: return {}
    return dict(max=float(a.max()), median=float(np.median(a)), mean=float(a.mean()), p95=float(np.percentile(a, 95)), n=int(a.size))


DIRS = {"up": (0, 0, 1), "down": (0, 0, -1)}


def named_dir(name, frame):
    """character frame direction by name: up, down, forward, back, lateral (+lat), medial is not a direction"""
    if name == "up": return frame["up"]
    if name == "down": return -frame["up"]
    if name == "forward": return frame["fwd"]
    if name == "back": return -frame["fwd"]
    if name == "lateral": return frame["lat"]
    raise ValueError("unknown direction name %r" % name)


# ==============================================================================================
class Rig:
    def __init__(self, map_path, tmp_dir):
        self.map = json.load(open(map_path)); self.map_path = map_path
        if self.map.get("format") != 2: raise ValueError("map format 2 required")
        self.ob = bpy.data.objects[self.map["armature"]]
        self.pb = self.ob.pose.bones; self.bones = self.ob.data.bones
        self.vl = bpy.context.view_layer
        self.tmp_dir = tmp_dir; os.makedirs(tmp_dir, exist_ok=True)
        self.Mw = M4(self.ob.matrix_world); self.Minv = np.linalg.inv(self.Mw)
        sc = np.cbrt(abs(np.linalg.det(self.Mw[:3, :3]))); self.Rn = self.Mw[:3, :3] / sc
        self.R4 = {b.name: M4(b.matrix_local) for b in self.bones}
        self.R3 = {n: m[:3, :3] for n, m in self.R4.items()}
        self.limbs = self.map["limbs"]
        self.switches = []          # (bone, prop) of every limb switch and every pole enable the map names
        for lm in self.limbs.values():
            sw = lm.get("switch")
            if sw: self.switches.append((sw["bone"], sw["prop"]))
            pe = (lm.get("ik") or {}).get("pole", {}) or {}
            if pe.get("enable"): self.switches.append((pe["enable"]["bone"], pe["enable"]["prop"]))
        self.switches = sorted(set(self.switches))
        self._build_skeleton()
        self.depth = self._dep_depth()
        self.has_cons = {b.name: any(c.type != 'IK' for c in self.pb[b.name].constraints) for b in self.bones}
        self.last_M_t = {}
        self._pole_rest = {}
        self.use_constraint_effect = True
        self._cbones = [n for n, h in self.has_cons.items() if h]; self._snap = {}; self._delta = {}; self._first_round = False   # V51 (F2)
        self.R4i = {n: np.linalg.inv(m) for n, m in self.R4.items()}   # V51: inverse rest matrices (the writer and the predictor used np.linalg.inv on every call)
        sc_ = float(np.cbrt(abs(np.linalg.det(self.Mw[:3, :3]))))  # V51 (F11, F13)
        self.height_arm = float(self.height / self.K / sc_)         # V51: character height in the armature's own units (what a bone's location channel is measured in)
        self.tscale_loc = self.height_arm / REF_HEIGHT_M if V51 else 1.0; self.tscale_world = self.height / self.K / REF_HEIGHT_M if V51 else 1.0   # V51 (F13): the absolute thresholds are the values for a 1.75 m character
        self.base = None                                      # V3 F1 (relative write, from the v2 review)
        self.changed = set(); self.pending_key_filter = None   # V4.1
        self.overridden = set()                                # V5 (a): controls the session did not write because a constraint replaces them

    # ---- V51 (F11): one clear conversion between the scene (world, metres, object scale included) and the puppet's units -----------------------------------------------------------------
    # puppet = world * K, K = 1 for a character 1.0 to 2.6 m tall, else 1.75 m / height (the map's size.normalise). Object scale is inside the world position already (joint_world uses V51
    # matrix_world), so these two functions are all a UI needs: pick with to_world(pose.P), drag with to_puppet(ray hit). V51
    def to_puppet(self, p_world): return np.asarray(p_world, float) * self.K  # V51
    def to_world(self, p_puppet): return np.asarray(p_puppet, float) / self.K  # V51
    @property  # V51
    def height_world(self): return self.height / self.K  # V51: character height in scene units (metres)

    def rebind(self):
        """re-fetch the Blender data after an undo or a file load (the old references are dead then)"""
        self.ob = bpy.data.objects[self.map["armature"]]
        self.pb = self.ob.pose.bones; self.bones = self.ob.data.bones; self.vl = bpy.context.view_layer
        self.Mw = M4(self.ob.matrix_world); self.Minv = np.linalg.inv(self.Mw)

    # ---- state ------------------------------------------------------------------------------
    def reset_pose(self, mode=None):
        self.pending_key_filter = None
        """test helper: zero every pose channel. mode 'fk'/'ik' also sets the limb switches (explicit); None leaves them"""
        for p in self.pb:
            p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
        if mode in ("fk", "ik"): self.set_mode(mode)
        self.vl.update()

    def limb_mode_found(self, ln):
        """'fk' or 'ik' from the limb's switch property as found on the rig (no switch: 'fk')"""
        lm = self.limbs[ln]; sw = lm.get("switch")
        if not sw or not (lm.get("ik") or {}).get("target"): return "fk"
        v = float(self.pb[sw["bone"]][sw["prop"]])
        return "fk" if abs(v - sw["fk"]) <= abs(v - sw["ik"]) else "ik"

    def resolve_modes(self, mode):
        """mode: 'fk' | 'ik' | 'keep' (each limb as found on the rig) | dict limb -> mode. Returns dict limb -> 'fk'|'ik'"""
        if isinstance(mode, dict): out = dict(mode)
        elif mode == "keep": out = {ln: self.limb_mode_found(ln) for ln in self.limbs}
        else: out = {ln: mode for ln in self.limbs}
        for ln in out:
            if out[ln] == "ik" and not (self.limbs[ln].get("ik") or {}).get("target"): out[ln] = "fk"
        return out

    def set_mode(self, mode):
        """write the switch properties for an explicit mode ('fk'/'ik'/dict). 'keep' changes nothing. Returns the list of changes."""
        if mode == "keep": return []
        modes = self.resolve_modes(mode); ch = []
        for ln, lm in self.limbs.items():
            sw = lm.get("switch")
            if not sw: continue
            m = modes[ln]
            ch += self._setprop_log(sw["bone"], sw["prop"], sw["fk"] if m == "fk" else sw["ik"])
            pe = ((lm.get("ik") or {}).get("pole") or {}).get("enable")
            if pe: ch += self._setprop_log(pe["bone"], pe["prop"], pe["on"] if m == "ik" else pe["off"])
        return [c for c in ch if c["old"] != c["new"]]

    def _setprop_log(self, bone, prop, val):
        cur = self.pb[bone][prop]
        new = type(cur)(val) if isinstance(cur, (bool, int, float)) else val
        self.pb[bone][prop] = new
        self.ob.update_tag()          # V5 (e): a custom property set from Python does not re-run the switch drivers until the object is tagged (found in the CloudRig review)
        return [dict(bone=bone, prop=prop, old=cur, new=new)]

    def setprop(self, bone, prop, val): self._setprop_log(bone, prop, val)

    def channel_value(self, name):
        p = self.pb[name]
        rot = p.rotation_quaternion if p.rotation_mode == 'QUATERNION' else (p.rotation_axis_angle if p.rotation_mode == 'AXIS_ANGLE' else p.rotation_euler)
        return np.concatenate([np.array(p.location), np.array(rot), np.array(p.scale)])

    def snapshot(self, controls):
        snap = {}
        for c in controls:
            p = self.pb[c]; snap[c] = (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale))
        for b, pr in self.switches: snap[(b, pr)] = self.pb[b][pr]
        return snap

    def restore(self, snap):
        for k, v in snap.items():
            if isinstance(k, tuple): self.pb[k[0]][k[1]] = v
            else:
                p = self.pb[k]; p.location, p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle, p.scale = v
        self.vl.update()

    def _dep_depth(self):
        memo = {}
        def d(n, stack=()):
            if n in memo: return memo[n]
            if n in stack: return 0
            b = self.bones[n]; best = 0
            if b.parent: best = d(b.parent.name, stack + (n,)) + 1
            for c in self.pb[n].constraints:
                t = getattr(c, "target", None); st = getattr(c, "subtarget", "")
                if c.type == "ARMATURE":
                    for tg in c.targets:
                        if tg.target == self.ob and tg.subtarget and tg.subtarget in self.bones: best = max(best, d(tg.subtarget, stack + (n,)) + 1)
                elif t == self.ob and st and st in self.bones and not c.mute and c.type != 'IK':
                    best = max(best, d(st, stack + (n,)) + 1)
            memo[n] = best; return best
        for b in self.bones: d(b.name)
        return memo

    # ---- skeleton from the map ---------------------------------------------------------------
    def _build_skeleton(self):
        m = self.map; J = m["joints"]; bones = self.bones
        names = self._topo_order(J)
        idx = {n: i for i, n in enumerate(names)}
        fr = m["frame"]; up = np.array(fr.get("up", [0, 0, 1.0]), float); up = up / np.linalg.norm(up)
        P, org, ends, parent = [], [], [], []
        for n in names:
            e = J[n]; b = bones[e["bone"]]
            h = np.array(b.head_local if e["end"] == "head" else b.tail_local)
            P.append(self.Mw[:3, :3] @ h + self.Mw[:3, 3]); org.append(e["bone"]); ends.append(e["end"]); parent.append(idx[e["parent"]] if e["parent"] else -1)
        P = np.array(P)
        if isinstance(fr["forward"], dict):
            fwd = np.zeros(3)
            for a, b in fr["forward"]["from_pairs"]:
                d = P[idx[b]] - P[idx[a]]; d = d - (d @ up) * up; fwd += d
            fwd = fwd / (np.linalg.norm(fwd) + 1e-12)
        else:
            fwd = np.array(fr["forward"], float); fwd = fwd - (fwd @ up) * up; fwd = fwd / np.linalg.norm(fwd)
        lat = np.cross(up, fwd)
        Q = []
        for i, n in enumerate(names):
            b = bones[org[i]]
            hd = self.Mw[:3, :3] @ np.array(b.head_local); tl = self.Mw[:3, :3] @ np.array(b.tail_local)
            y = tl - hd; y = y / (np.linalg.norm(y) + 1e-12)
            ref = lat if abs(y @ lat) < 0.85 else up
            x = ref - (ref @ y) * y; x = x / np.linalg.norm(x); z = np.cross(x, y)
            Q.append(np.stack([x, y, z], 1))
        height = max(float((P @ up).max() - (P @ up).min()), 0.5 * float(np.ptp(P, axis=0).max()))  # V6 (item 5): a chain lying flat has no extent along up; the size falls back to half its largest extent (tube review: ZeroDivisionError at solve_puppet.py:866 and a 406 mm miss on a nearly flat snake); a standing body is unchanged
        nz = m.get("size", {}).get("normalise", dict(height_m=1.75, accept=[1.0, 2.6]))
        K = 1.0 if nz["accept"][0] <= height <= nz["accept"][1] else nz["height_m"] / height
        P = P * K
        kinds = [J[n].get("kind", "ball") for n in names]
        box = {}; hinge = {}; rules = {}
        for i, n in enumerate(names):
            e = J[n]
            if e.get("box_rad"): box[n] = tuple(e["box_rad"])
            if kinds[i] == "hinge":
                h = e["hinge"]; ax = h.get("axis", "bone_x")
                if ax == "bone_x": axis = Q[i][:, 0]
                elif ax == "chain_normal":
                    a, c = parent[i], idx[h["child"]]
                    d1, d2 = P[i] - P[a], P[c] - P[i]
                    cr = np.cross(d1, d2); sn = np.linalg.norm(cr) / (np.linalg.norm(d1) * np.linalg.norm(d2) + 1e-12)
                    bonex = Q[i][:, 0]
                    if sn > 0.10: nrm = cr / np.linalg.norm(cr)
                    else:
                        dd = P[c] - P[a]; nrm = np.cross(dd / np.linalg.norm(dd), fwd); nrm = nrm / (np.linalg.norm(nrm) + 1e-12)
                    axis = nrm * (np.sign(nrm @ bonex) if abs(nrm @ bonex) > 1e-6 else 1.0)
                else:
                    # V3: an explicit hinge axis is made unit length. v2 used it as given, and an axis whose length was off by 1e-5 (a rounded vector) made the hinge
                    # drag fail (hips drag with both feet pinned moved 1.9 mm of 89 mm). Found while correcting the Rigify knee axis, see ../../v3/PUPPET_REPORT_V3.md V52
                    axis = np.array(ax, float); axis = axis / np.linalg.norm(axis)
                hinge[n] = dict(axis_world=axis, child=h.get("child"), bend_deg=h.get("bend_deg"), range_rad=h.get("range_rad"))
            if e.get("rule"):
                r = e["rule"]
                rules[n] = dict(axis=named_dir(r["axis"], dict(fwd=fwd, lat=lat, up=up)), neutral_dir=named_dir(r["neutral_dir"], dict(fwd=fwd, lat=lat, up=up)),
                                parent_neutral_dir=named_dir(r["parent_neutral_dir"], dict(fwd=fwd, lat=lat, up=up)),
                                positive_toward=named_dir(r["positive_toward"], dict(fwd=fwd, lat=lat, up=up)), range_deg=r["range_deg"], rest_deg=r.get("rest_deg", 0.0))
        spec = dict(names=names, parent=parent, P=P, Q=np.array(Q), kind=kinds, box_rad=box, hinge=hinge, rules=rules, frame=dict(fwd=fwd, lat=lat, up=up))
        self.K = K
        self.S = SkelGen(spec)
        self.org = org; self.ends = ends
        # V4 F-read (5.10): a joint may name a "read" bone. The joint's position and orientation are read from it. It need not be a deform bone
        # (Rigify ORG bone, CloudRig ORG bone: it carries the full twist). The rest geometry still comes from "bone".
        self.rorg = [J[n].get("read", J[n]["bone"]) for n in names]
        for n, rb_ in zip(names, self.rorg):
            if rb_ not in bones: raise ValueError("joint %s: read bone %s not in the armature" % (n, rb_))
        # V4 F-len (5.7): rest offsets and rest lengths are kept so that the lengths can be read from the rig at every press
        self.S.off0 = self.S.off.copy(); self.S.rest_len0 = dict(self.S.rest_len)
        # map field "live_lengths" (default false); the environment variable PUPPET_LIVE_LENGTHS (1 or 0) overrides it. Off by default: on Rigify it fixes
        # starts where a control changes a segment length, and it makes starts where an unwritten tweak control moves a joint worse (../../v4_1/PUPPET_REPORT_V4_1.md, section on the unwritten tweak controls) V52
        self.live_lengths = bool(self.map.get("live_lengths", False)) if "PUPPET_LIVE_LENGTHS" not in os.environ else os.environ["PUPPET_LIVE_LENGTHS"] != "0"
        self.bone2j = {b: idx[j] for b, j in m.get("mesh_follow", {}).items()}
        self.height = max(float((self.S.P0 @ up).max() - (self.S.P0 @ up).min()), 0.5 * float(np.ptp(self.S.P0, axis=0).max()))  # V6 (item 5): same rule as above
        sz = m["size"]; root = self.S.idx[sz["root"]]
        self.scale = float((self.S.P0[root] @ up - min(self.S.P0[self.S.idx[g]] @ up for g in sz["ground"])) / sz["ratio"])
        if "scale_m" in sz: self.scale = float(sz["scale_m"])         # V5 (stage 2): the character size given directly (a chain that does not stand up has no root height above ground); optional
        self.fwd, self.lat, self.up = fwd, lat, up

    @staticmethod
    def _topo_order(J):
        names = []; done = set()
        def add(n):
            if n in done: return
            p = J[n]["parent"]
            if p: add(p)
            done.add(n); names.append(n)
        for n in J: add(n)
        return names

    # ---- solver -----------------------------------------------------------------------------
    def joint_masses(self):  # V5
        """V5: share of the body mass per puppet joint (sums to 1), from the rest mesh: vertex area (a third of every adjacent triangle) split by skin weight onto joints; each segment's
        mass half to its own joint and half to its child joints (tips included), so masses sit at joint positions. Without a mesh: the rest segment lengths."""  # V5
        if getattr(self, "_mass", None) is not None: return self._mass  # V5
        S = self.S; seg = np.zeros(S.N)  # V5
        try:  # V5
            sp = SkinProbe(self)  # V5
            for it in sp.items:  # V5
                me = it["ob"].data; me.calc_loop_triangles(); F = np.array([t.vertices[:] for t in me.loop_triangles], int)  # V5
                V = np.zeros((len(me.vertices), 3)); a_ = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a_); V = a_.reshape(-1, 3).astype(float) @ it["Mo"][:3, :3].T + it["Mo"][:3, 3]  # V5
                ar = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)  # V5
                va = np.zeros(len(V)); np.add.at(va, F.ravel(), np.repeat(ar / 3.0, 3))  # V5
                seg += (it["Wj"] * it["ok"][:, None]).T @ va  # V5
        except Exception: seg = np.zeros(S.N)  # V5
        if seg.sum() <= 0:  # V5
            for i in range(1, S.N): seg[int(S.parent[i])] += float(np.linalg.norm(S.P0[i] - S.P0[int(S.parent[i])]))  # V5
        mj = np.zeros(S.N); kids = {i: [k for k in range(S.N) if S.parent[k] == i] for i in range(S.N)}  # V5
        for i in range(S.N):  # V5
            if seg[i] <= 0: continue  # V5
            if kids[i]:  # V5
                mj[i] += 0.5 * seg[i]  # V5
                for k in kids[i]: mj[k] += 0.5 * seg[i] / len(kids[i])  # V5
            else: mj[i] += seg[i]  # V5
        self._mass = mj / mj.sum(); return self._mass  # V5

    def make_solver(self, preset=None, **kw):
        """V5: preset "puppet" (hierarchy order + mass springs; kw spring = strength, default 1) and "press_e+" (the default solver's numbers from the V5 solver file, which also takes locks and
        pins along a bone). Every other preset is the v3 solver, unchanged. The default stays DEFAULT_PRESET."""  # V5
        if preset in ("puppet", "press_e+"): return self._make_v5_solver(preset, **kw)  # V5
        S = self.S; m = self.map; sv = m.get("solver", {})
        stiff = np.ones(S.N)
        for n, v in sv.get("stiffness", {}).items(): stiff[S.idx[n]] = v
        a = dict(w_pin=DEFAULTS["w_pin"], w_drag=DEFAULTS["w_drag"], orient_w=DEFAULTS["orient_w"], mu=DEFAULTS["mu"], max_iter=DEFAULTS["max_iter"],
                 drag_clamp=0.10 * self.scale, orient_joints=[S.idx[j] for j in m["pins"].get("orient", [])], stiffness=stiff,
                 hold_joints=[S.idx[j] for j in sv.get("hold_orientation", [])], hold_w=sv.get("hold_w", 300.0), hold_when_dragged=sv.get("hold_when_dragged", False),
                 share_groups=[[S.idx[j] for j in g] for g in sv.get("share_groups", [])], share_w=sv.get("share_w", 300.0),
                 swivel_chains=[tuple(S.idx[j] for j in lm["joints"][:3]) for lm in self.limbs.values()], swivel_w=sv.get("swivel_w", 100.0))
        a.update(kw)
        return PuppetSolver(S, preset=preset or DEFAULT_PRESET, **a)

    def _make_v5_solver(self, preset, spring=None, ramp=None, carry=None, solve_tol=None, pin_ramp_hi=None, max_iter_stage=None, **kw):  # V5, V51
        skw = {k: v for k, v in dict(ramp=ramp, carry=carry, solve_tol=solve_tol, pin_ramp_hi=pin_ramp_hi, max_iter=max_iter_stage).items() if v is not None}  # V51
        S = self.S; m = self.map; sv = m.get("solver", {}); stiff = np.ones(S.N)  # V5
        gs = sv.get("group_stiffness")  # V6 (item 2): the puppet preset's group stiffness (neck + clavicles, spine, hips, body position) from the map: a list of four numbers or a dict g2 / g3 / g4 / body. The per joint table solver.stiffness is only used by the older presets: the staged solver multiplies the prior of whole groups, a per joint table did nothing there (Mixamo and tube reviews)
        if gs is not None: skw["m_lo"] = tuple(float(gs[k]) for k in ("g2", "g3", "g4", "body")) if isinstance(gs, dict) else tuple(float(x) for x in gs)  # V6 (item 2)
        for n, v in sv.get("stiffness", {}).items(): stiff[S.idx[n]] = v  # V5
        a = dict(w_pin=DEFAULTS["w_pin"], w_drag=DEFAULTS["w_drag"], orient_w=DEFAULTS["orient_w"], mu=DEFAULTS["mu"], max_iter=DEFAULTS["max_iter"],  # V5
                 drag_clamp=0.10 * self.scale, orient_joints=[S.idx[j] for j in m["pins"].get("orient", [])], stiffness=stiff,  # V5
                 hold_joints=[S.idx[j] for j in sv.get("hold_orientation", [])], hold_w=sv.get("hold_w", 300.0), hold_when_dragged=sv.get("hold_when_dragged", False),  # V5
                 share_groups=[[S.idx[j] for j in g] for g in sv.get("share_groups", [])], share_w=float(_env("PUPPET_SHARE_W", sv.get("share_w", 300.0))),  # V5, V6 (tuning: PUPPET_SHARE_W)
                 swivel_chains=[tuple(S.idx[j] for j in lm["joints"][:3]) for lm in self.limbs.values()], swivel_w=sv.get("swivel_w", 100.0))  # V5
        a.update(kw)  # V5
        if "limit_w" in sv: a.setdefault("limit_w", float(sv["limit_w"]))
        if "limit_w_hinge" in sv: a.setdefault("limit_w_hinge", float(sv["limit_w_hinge"]))  # V6 (item 1)  # V6 (item 1): map: weight of the soft limit cost
        if "soft_limits" in sv: a.setdefault("soft_limits", bool(sv["soft_limits"]))  # V6 (item 1): map: false = the V5.3 hard clamp for this rig
        if "limit_mode" in sv: a.setdefault("limit_mode", str(sv["limit_mode"]))  # REVIEW PATCH (item 1): map: stops | hinge | soft (solve_puppet.LIMIT_MODE)
        a["orient_joints"] = []      # the V5 solvers take every orientation hold from the session (a pin of kind rot or both; part pins listed in pins.orient are turned into pin_rot by DragSession), so a pin of kind loc holds the position only
        if preset == "press_e+": return SP.PuppetSolver(S, preset="press_e", **a)  # V5
        a["lam_min"] = LAM_MIN53  # V53: damping floor of the puppet preset (the old solver keeps 0.01)
        a["mu"] = a["mu"] * MU_SCALE52      # V52: the posture prior of the puppet preset (the press_e+ preset above keeps DEFAULTS["mu"])
        a["root_w"] = 0.0          # the body position is held by its own spring (the root joint has mass), not by the old root weight  # V5
        st = SP.derive_stages(S, self.up, sv.get("stages"))  # V5
        if spring is None:  # V6 (item 5): mass springs hold the free parts of a body in the room; on a chain (no limbs) they make the bend bell shaped, weaker there. map: solver.spring
            spring = float(sv["spring"]) if "spring" in sv else (1.0 if st.get("has_limbs", True) else CHAIN_SPRING)
        return SP.PuppetStaged(S, lambda sp: SP.PuppetSolver(S, preset="press_e", pos_spring=sp, **a), self.joint_masses(), st, spring=spring, height=self.height, w_drag=a["w_drag"], mu=a["mu"], **skw)  # V5; V51 (skw: ramp, carry, solve_tol)

    # ---- V6 (item 3): the grab point ---------------------------------------------------------------------------------------------------------------------------------------
    def grab_from_world(self, pose, joint, point_world):
        """V6 (item 3): the offset (in the bone's own frame, puppet units) of a point in the scene (world units, e.g. where the mouse ray hit the skin) from the joint of `pose` (a joint name or index), as the bone sits in `pose`.
        Pass it as `grab=` to DragSession.press: the dragged point is then this point of the bone, and the bone turns when the point is pulled off its axis."""
        S = self.S; j = S.idx[joint] if isinstance(joint, str) else int(joint)
        return S.Q[j].T @ (pose.W[j].T @ (np.asarray(self.to_puppet(point_world), float) - pose.P[j]))

    def grab_world(self, pose, joint, off):
        """V6 (item 3): the scene position (world units) of the grab point `off` (bone frame offset) of `joint` in `pose`"""
        S = self.S; j = S.idx[joint] if isinstance(joint, str) else int(joint)
        return self.to_world(pose.P[j] + pose.W[j] @ (S.Q[j] @ np.asarray(off, float)))

    def rest_pose(self): return Pose(self.S)

    def refresh_lengths(self, P=None, lo=0.5, hi=2.0):  # V611 (SC-2): lo / hi = the clip of the length ratio; scale_sync passes 0.05 .. 20 (the Scale gesture reaches 0.1 .. 8 and the 2.0 ceiling cut a forearm scaled 2.5 short by 0.5 x its length: the hand and fingers hung 160 mm off the bones)
        """V4 (5.7): read the segment lengths from the rig as it is now (the distance between a puppet joint and its parent, from the read bones), and set
        the puppet's offsets to the rest direction times that length. Direction is not changed. Returns the largest relative change (0 if nothing)."""
        S = self.S; worst = 0.0
        if P is None: P, _ = self.joint_world()
        for i in range(1, S.N):
            p = int(S.parent[i]); d0 = float(np.linalg.norm(S.off0[i]))
            if d0 < 1e-4 * self.height: continue
            r = float(np.clip(np.linalg.norm(P[i] - P[p]) / d0, lo, hi))  # V611 (SC-2): clip from the arguments (defaults = the old 0.5 .. 2)
            if abs(r - 1.0) < 1e-6: r = 1.0
            worst = max(worst, abs(r - float(np.linalg.norm(S.off[i])) / d0))
            S.off[i] = S.off0[i] * r; S.rest_len[(p, i)] = S.rest_len0[(p, i)] * r
        return worst

    def pin_parts(self): return list(self.map["pins"]["parts"].keys())

    def pins_at(self, pose, pinned=None, exclude_joint=None):
        """pins (joint, position) for the pinned parts (default: the map's default pins), at the pose's positions"""
        pinned = self.map["pins"]["default"] if pinned is None else pinned
        out = []
        for pid in pinned:
            for jn in self.map["pins"]["parts"][pid]:
                if exclude_joint is not None and self.S.idx[jn] == exclude_joint: continue
                out.append((self.S.idx[jn], pose.P[self.S.idx[jn]].copy()))
        return out

    def part_of(self, joint_name):
        for pid, js in self.map["pins"]["parts"].items():
            if joint_name in js: return pid
        return None

    # ---- reading the rig --------------------------------------------------------------------
    def joint_world(self):
        S = self.S; P = np.zeros((S.N, 3)); D = np.zeros((S.N, 3, 3))
        for i in range(S.N):
            pbn = self.pb[self.rorg[i]]          # V4: read bone (default: the joint's bone)
            h = np.array(pbn.head if self.ends[i] == "head" else pbn.tail)
            P[i] = (self.Mw[:3, :3] @ h + self.Mw[:3, 3]) * self.K
            M = np.array(pbn.matrix)[:3, :3]
            cols = M / np.maximum(np.linalg.norm(M, axis=0), 1e-12)
            Da = cols @ self.R3[self.rorg[i]].T
            D[i] = self.Rn @ Da @ self.Rn.T
        return P, D

    def read_pose(self, clamp=None):
        """V6 (item 1): clamp=None (default) reads the pose exactly as the rig has it (soft limits: the pose of a hand made twist, a hyperextended elbow or an elbow turned out of its hinge plane is the pose the
        puppet starts from, a press without a move writes nothing and the read-back is 0.0 mm). clamp=True is the V5.3 read (every joint clamped to its box, hinges projected on their axis)."""
        if clamp is None: clamp = not SP.SOFT_LIMITS  # V6 (item 1)
        import scale_sync; scale_sync.sync(self)   # V611 (R-SC): pose scale is part of the model: the segment lengths are re-read from the rig when a read bone is scaled (see scale_sync.py); without it the solver's skeleton hung away from the scaled limb
        P, D = self.joint_world(); S = self.S
        if self.live_lengths: self.refresh_lengths(P)          # V4 (5.7): lengths read from the rig with the pose
        W = D.copy()
        for i in range(S.N):
            if S.is_end[i]: W[i] = W[S.parent[i]]
        rv = S.local_from_world(W)
        rv[~S.dof_mask] = 0
        if clamp: rv = S.clamp(rv)
        return Pose(S, P[0].copy(), rv), P, D

    def state_key(self, controls):
        """numbers that identify the rig state the tool wrote: every written channel, the switches, the frame. Used to check that a
        remembered puppet pose still belongs to the rig (R: remembered pose is valid only while the rig has not changed)."""
        v = [self.channel_value(c) for c in controls]
        sw = np.array([float(self.pb[b][p]) for b, p in self.switches])
        # V3 F2 (state key, from the v2 review): the rig's own result (every puppet joint as the rig evaluates it, and the object transform) is part of the key,
        # so an edit of something the tool does not write (root control, object, follow slider, parent switch) invalidates the remembered pose
        P, _ = self.joint_world()
        extra = [P.ravel(), np.array(self.ob.matrix_world).ravel()]
        return np.concatenate(v + [sw, [bpy.context.scene.frame_current]] + extra) if v else np.concatenate([sw] + extra)

    # ---- the writer (R3) ------------------------------------------------------------------------
    def predicted(self, name, M_t, st):
        if name in M_t: return M_t[name]
        if not V51:  # the v5 predictor: a bone with constraints is taken as the last evaluated matrix
            if self.has_cons[name]: st["stale"] = True; return M4(self.pb[name].matrix)  # V51
            par = self.bones[name].parent; local = M4(self.pb[name].matrix_basis)  # V51
            if par is None: return self.R4[name] @ local  # V51
            return self.predicted(par.name, M_t, st) @ self.R4i[par.name] @ self.R4[name] @ local  # V51
        mem = st.setdefault("_pred", {})  # V51 (F2): per write call: a bone's prediction only depends on controls written before the controls that use it (they are written in dependency order)
        if name in mem: return mem[name]  # V51
        out = None  # V51
        if self.has_cons[name]:
            act = [k for k in self.pb[name].constraints if not k.mute and k.influence > 0 and k.type != 'IK']  # V51
            if not act: out = self._predict_plain(name, M_t, st)  # V51: muted constraints only
            elif not self._depends_on(name, set(M_t), set()): out = M4(self.pb[name].matrix)  # V51 (F2): nothing it follows has been written in this call: its evaluated matrix is still the right one
            else:  # V51
                out = self._predict_constrained(name, act, M_t, st)  # V51 (F2): carry the move of what it follows through its constraints
                if out is None:  # a constraint the carry does not know (Rigify's spine bones copy a bone at influence 0.5 in local space): the last evaluated matrix moved on by what it moved in the move before  # V51
                    st["stale"] = True; out = M4(self.pb[name].matrix); d_ = self._delta.get(name) if self._first_round else None  # V51
                    if d_ is not None: out = d_ @ out   # V51 (F2): first order extrapolation; write_step repeats write + update until the rig is there
        else: out = self._predict_plain(name, M_t, st)  # V51
        mem[name] = out; return out  # V51

    def _pre_constraint(self, name, M_t, st):  # V51
        """matrix of a bone before its own constraints: parent (predicted) @ rest offset @ basis"""  # V51
        par = self.bones[name].parent; local = M4(self.pb[name].matrix_basis)
        if par is None: return self.R4[name] @ local
        return self.predicted(par.name, M_t, st) @ self.R4i[par.name] @ self.R4[name] @ local  # V51

    def _predict_plain(self, name, M_t, st): return self._pre_constraint(name, M_t, st)  # V51

    def _predict_constrained(self, name, act, M_t, st):  # V51 (F2)
        """V51 (F2): the evaluated matrix of a bone that is not written but follows written controls through Copy Transforms / Copy Rotation / Copy Location / Copy Scale (full influence, world
        space, replace): the location comes from its parent chain (or the location target), the rotation from the constraint target's change since the last update. None for anything else."""
        M_old = M4(self.pb[name].matrix); loc = self._pre_constraint(name, M_t, st)[:3, 3].copy(); rot = M_old[:3, :3].copy()  # V51
        for k in act:  # V51
            tgt = getattr(k, "subtarget", "") if getattr(k, "target", None) == self.ob else ""  # V51
            if k.influence < FULL_INFL or tgt not in self.bones: return None  # V51
            if k.type == "COPY_SCALE": continue                        # scale of an unwritten bone: the old scale stays  # V51
            if getattr(k, "owner_space", "WORLD") != "WORLD" or getattr(k, "target_space", "WORLD") != "WORLD": return None  # V51
            Mn = self.predicted(tgt, M_t, st); Mo = M4(self.pb[tgt].matrix)  # V51
            if k.type == "COPY_TRANSFORMS":  # V51
                if getattr(k, "mix_mode", "REPLACE") != "REPLACE": return None  # V51
                M = Mn @ np.linalg.inv(Mo) @ M_old; loc = M[:3, 3].copy(); rot = M[:3, :3].copy()  # V51
            elif k.type == "COPY_ROTATION":  # V51
                if not (getattr(k, "mix_mode", "REPLACE") == "REPLACE" and k.use_x and k.use_y and k.use_z and not k.invert_x and not k.invert_y and not k.invert_z): return None  # V51
                rot = Mn[:3, :3] @ np.linalg.inv(Mo[:3, :3]) @ rot  # V51
            elif k.type == "COPY_LOCATION":  # V51
                if k.use_offset or not (k.use_x and k.use_y and k.use_z) or k.invert_x or k.invert_y or k.invert_z: return None  # V51
                loc = Mn[:3, 3] + (M_old[:3, 3] - Mo[:3, 3])  # V51
            else: return None  # V51
        M = np.eye(4); M[:3, :3] = rot; M[:3, 3] = loc; return M  # V51

    def _constraint_effect(self, c):
        """C such that the evaluated matrix M = C @ P, with P the matrix before the constraints (parent chain and own basis), from the last
        update. None when the control has no parent-like constraint. Also returns the tracked target bone (written earlier in this call)."""
        pbn = self.pb[c]
        cons = [k for k in pbn.constraints if k.type in PARENT_LIKE and not k.mute and k.influence > 0]
        if not cons: return None, None
        Bb = M4(pbn.matrix_basis); par = self.bones[c].parent
        if par is None: Mp = self.R4[c]
        else: Mp = M4(self.pb[par.name].matrix) @ self.R4i[par.name] @ self.R4[c]  # V51
        # location of the basis in the bone's own axes unless Local Location is off: handled like the writer does it
        R3c = self.R3[c]; rb = Mp[:3, :3]
        rl = rb if self.bones[c].use_local_location else rb @ R3c.T
        Pm = np.eye(4); Pm[:3, :3] = rb @ Bb[:3, :3]; Pm[:3, 3] = Mp[:3, 3] + rl @ Bb[:3, 3]
        C = M4(pbn.matrix) @ np.linalg.inv(Pm)
        tgt = None
        if len(cons) == 1:
            k = cons[0]
            if k.type == "ARMATURE":
                if len(k.targets) == 1 and k.targets[0].target == self.ob: tgt = k.targets[0].subtarget
            elif getattr(k, "target", None) == self.ob: tgt = k.subtarget
        return C, tgt

    def replace_info(self, c):  # V5
        """V5 (a): how much a constraint replaces the location and the rotation of control c right now: (loc, rot), each 0..1, the influences of all replacing constraints
        combined (1 - prod(1 - i)). Found by constraint type and settings, not by name: Copy Transforms and Copy Rotation / Copy Location in Replace mode on all axes, V5
        Track To, Damped Track, Locked Track, Stretch To and IK (rotation). 1 means the control's own channel has no effect on the evaluated pose."""  # V5
        lo = ro = 0.0  # V5
        for k in self.pb[c].constraints:  # V5
            if k.mute or k.influence <= 0 or k.type not in REPLACING: continue  # V5
            if k.type != "IK" and getattr(k, "target", 1) is None: continue  # V5
            i = float(k.influence); t = k.type; L = R_ = False  # V5
            if t == "COPY_TRANSFORMS": L = R_ = (getattr(k, "mix_mode", "REPLACE") == "REPLACE")  # V5
            elif t == "COPY_ROTATION": R_ = getattr(k, "mix_mode", "REPLACE") == "REPLACE" and k.use_x and k.use_y and k.use_z  # V5
            elif t == "COPY_LOCATION": L = (not k.use_offset) and k.use_x and k.use_y and k.use_z  # V5
            else: R_ = True  # V5
            if L: lo = 1.0 - (1.0 - lo) * (1.0 - i)  # V5
            if R_: ro = 1.0 - (1.0 - ro) * (1.0 - i)  # V5
        return lo, ro  # V5

    def plan(self, mode):
        """list of write items for a mode: (control, kind, joint, extra) sorted by dependency depth. mode: 'fk'|'ik'|'keep'|dict limb->mode"""
        m = self.map; S = self.S; items = []; modes = self.resolve_modes(mode); limb_of = {}
        for ln, lm in self.limbs.items():
            for j in lm["joints"]: limb_of[j] = ln
        tr0 = m.get("translate")  # V5
        for j, e in m["fk"].items():
            if tr0 and tr0.get("rotates") and e["control"] == tr0["control"]: continue          # V5 (f): that control is written once, by the translate entry
            if j in limb_of and modes[limb_of[j]] == "ik":
                ex = (self.limbs[limb_of[j]]["ik"].get("extra") or {}).get(j)
                if ex: items.append((ex["control"], "rot", j, ex.get("gain", 1.0)))
                continue
            items.append((e["control"], "rot", j, e.get("gain", 1.0)))
        for ln, lm in self.limbs.items():
            if modes[ln] != "ik": continue
            t = lm["ik"]["target"]; items.append((t["control"], "ik_target", t["joint"], 1.0))
            pl = lm["ik"].get("pole")
            if pl and pl.get("control"): items.append((pl["control"], "pole", ln, 1.0))
        tr = m.get("translate")
        # V5 (f): "rotates": true on the translate entry means the body control is also the rotating control of its anchor joint (a root bone that is both). One item writes
        # rotation and location together (kind ik_target, which does exactly that), so the location item no longer overwrites the rotation. V5
        if tr: items.append((tr["control"], "ik_target" if tr.get("rotates") else "translate", tr["anchor"], 1.0))  # V5
        items.sort(key=lambda it: self.depth[it[0]])
        return items

    def pole_pos(self, pose, ln):
        S = self.S; lm = self.limbs[ln]; r, mi, e = [S.idx[j] for j in lm["joints"][:3]]
        ctrl = lm["ik"]["pole"]["control"]
        if ln not in self._pole_rest:
            P0 = S.P0
            def frm(P):
                a = unit(P[e] - P[r]); pr = P[mi] - (P[r] + ((P[mi] - P[r]) @ a) * a); n = np.linalg.norm(pr)
                return a, pr, n
            a0, pr0, n0_ = frm(P0)
            hp = np.array(self.bones[ctrl].head_local)
            hp_w = (self.Mw[:3, :3] @ hp + self.Mw[:3, 3]) * self.K
            v0 = hp_w - P0[mi]
            if n0_ > 1e-3: b0 = pr0 / n0_
            else:
                b0 = v0 - (v0 @ a0) * a0; b0 = b0 / np.linalg.norm(b0)
            nn0 = np.cross(a0, b0)
            self._pole_rest[ln] = (np.array([v0 @ a0, v0 @ b0, v0 @ nn0]), b0, S.P0[mi].copy())
        coef, b0, _ = self._pole_rest[ln]
        P = pose.P; a = unit(P[e] - P[r]); pr = P[mi] - (P[r] + ((P[mi] - P[r]) @ a) * a); n = np.linalg.norm(pr)
        if n > 5e-3: b = pr / n
        else:
            bb = pose.W[r] @ b0; b = bb - (bb @ a) * a; b = b / np.linalg.norm(b)
        v = coef[0] * a + coef[1] * b + coef[2] * np.cross(a, b)
        pw = P[mi] + v
        return (self.Minv @ np.append(pw / self.K, 1.0))[:3]

    # V3 F1 (relative write, from the v2 review). At press the evaluated matrix of every control and the press pose are stored; while a drag runs, a
    # control gets its press matrix composed with the puppet's change of its joint. A joint the solve did not change keeps its control exactly, so
    # whatever the puppet cannot represent (wrist, twist, an off-axis knee, an IK pose) survives a drag.
    # V4 changes: (e) a limb whose mode the tool flips is written by the same code. Its controls were not driving the pose at press (an IK target
    # in FK mode, an FK control in IK mode), so their press matrix is the one that puts them on the press pose ("virtual", same formulas as the
    # old absolute write, evaluated at the press pose). flip_base = "stale" keeps the press matrix the rig has (kept only for the measurement in the report).
    # (d) a control with a gain other than 1 is written relative too (its basis rotation at press is stored). The location of a control written by rotation
    # and the rotation of the body control and of a pole are no longer reset.
    flip_base = _env("PUPPET_FLIP_BASE", "virtual")  # V52

    def capture_base(self, pose, items, mode):
        modes = self.resolve_modes(mode); limb_of = {}
        for ln, lm in self.limbs.items():
            limb_of[ln] = ln
            for jn in lm["joints"]: limb_of[jn] = ln
        M = {}; Bb = {}; flipped = set()
        for c, kind, j, gain in items:
            ln = limb_of.get(j)
            if ln is not None and modes[ln] != self.limb_mode_found(ln) and self.flip_base != "stale":
                M[c] = self.virtual_matrix(c, kind, j, pose); flipped.add(c)
            else:
                M[c] = M4(self.pb[c].matrix); Bb[c] = self._basis_rot(c)
        # V4 (5.1): where the rig's anchor joint is against the puppet's at press. A control moved by hand (an FK control's location, a scaled segment, a tweak
        # control) moves joints in a way the puppet cannot hold; the body control must keep that difference, not remove it (translate_residual adds it)
        off = np.zeros(3); tr = self.map.get("translate")
        if tr:
            Pr, _ = self.joint_world(); ja = self.S.idx[tr["anchor"]]; off = Pr[ja] - pose.P[ja]
        # V5 (a): which controls a constraint replaces (taken once, at press) and, for a partly replaced one, the constraint effect C at press (not after every update:
        # at influence 1 the evaluated matrix does not depend on the basis, so a C taken after a write absorbs the written basis and the change since press is counted again) V5
        over = {}; Cb = {}  # V5
        for c, kind, j, gain in items:  # V5
            if not self.has_cons[c]: continue  # V5
            lo, ro = self.replace_info(c)  # V5
            if lo > 0 or ro > 0:  # V5
                over[c] = (lo, ro)  # V5
                if max(lo, ro) < FULL_INFL: Cb[c] = self._constraint_effect(c)  # V5
        # V5 (c): channel values at press, to put back what a drag changed by less than the tolerance and to bracket new curves
        chan0 = {c: self._chan_now(c) for c, kind, j, gain in items}  # V5
        Prig, _ = self.joint_world()  # V6 (items 7): where the rig's own joints are at press (the model's FK of the read pose differs from it where the rig is stretched or has a part the puppet cannot hold)
        self.base = dict(pose=pose.copy(), M=M, B=Bb, flipped=flipped, anchor_off=off, over=over, C=Cb, chan0=chan0, Prig=Prig, gap0=Prig - pose.P)  # V5, V6 (item 7)
        self.changed = set(); self.pending_key_filter = None; self.overridden = set()          # V4.1: controls whose channels this session really wrote  # V5
        self._snap = {}; self._delta = {}   # V51 (F2)

    def virtual_matrix(self, c, kind, j, pose):
        """the matrix a control would have if it put the rig on the press pose (the formulas of the absolute write, at zero change)"""
        S = self.S; Mv = np.eye(4); Mc0 = M4(self.pb[c].matrix)
        if kind == "pole":
            Ra = Mc0[:3, :3] / np.maximum(np.linalg.norm(Mc0[:3, :3], axis=0), 1e-12); Mv[:3, :3] = Ra; Mv[:3, 3] = self.pole_pos(pose, j); return Mv
        Ra = self.Rn.T @ pose.W[S.idx[j]] @ self.Rn @ self.R3[c]; Mv[:3, :3] = Ra; Mv[:3, 3] = Mc0[:3, 3]
        if kind == "ik_target":
            tgt_p = (self.Minv @ np.append(pose.P[S.idx[j]] / self.K, 1.0))[:3]
            jb = self.bones[self.org[S.idx[j]]]; jp = np.array(jb.head_local if self.ends[S.idx[j]] == "head" else jb.tail_local)
            off = self.R3[c].T @ (jp - np.array(self.bones[c].head_local)); Mv[:3, 3] = tgt_p - Ra @ off
        return Mv

    def clear_base(self): self.base = None

    def _basis_rot(self, c):
        """the control's current basis rotation (3x3, scale removed)"""
        B = M4(self.pb[c].matrix_basis)[:3, :3]
        return B / np.maximum(np.linalg.norm(B, axis=0), 1e-12)

    @staticmethod
    def _scale_rot(Rl, gain):
        q = Matrix(Rl.tolist()).to_quaternion(); ax, an = q.to_axis_angle()
        return np.array(Quaternion(ax, an * gain).to_matrix())

    def write(self, pose, items, corr=None):
        """write the pose to the controls. Returns dict(stale, written, constrained)"""
        S = self.S; st = dict(stale=False); M_t = {}; corr = corr if corr is not None else {}; constrained = []; overridden = []  # V5
        B0 = getattr(self, "base", None); wrote = set()
        for c, kind, j, gain in items:
            rel = B0 is not None and c in B0["M"]                 # V4: a gain other than 1 and a flipped limb are relative too
            if rel:
                R0 = B0["M"][c][:3, :3]; R0 = R0 / np.maximum(np.linalg.norm(R0, axis=0), 1e-12); h0 = B0["M"][c][:3, 3]
            par = self.bones[c].parent
            # V5 (a): a control that a constraint fully replaces is not written at all (its channel has no effect, it would only leave a hidden value and keys behind);
            # its evaluated matrix is what its children follow. The session reports it. V5
            lo_, ro_ = (B0["over"].get(c, (0.0, 0.0)) if B0 is not None else (self.replace_info(c) if self.has_cons[c] else (0.0, 0.0)))  # V5
            need_loc = kind in ("pole", "translate", "ik_target"); need_rot = kind in ("rot", "ik_target")  # V5
            skip_loc = lo_ >= FULL_INFL; skip_rot = ro_ >= FULL_INFL  # V5
            if (not need_loc or skip_loc) and (not need_rot or skip_rot):  # V5
                M_t[c] = M4(self.pb[c].matrix); overridden.append(c); self.overridden.add(c); continue  # V5
            if B0 is not None and c in B0.get("C", {}): Cm, tgt = B0["C"][c]            # V5 (a): the constraint effect of a partly replaced control, from press
            else: Cm, tgt = self._constraint_effect(c) if (self.has_cons[c] and self.use_constraint_effect) else (None, None)  # V5
            if par is None: base = self.R4[c].copy()
            else: base = self.predicted(par.name, M_t, st) @ self.R4i[par.name] @ self.R4[c]  # V51
            if Cm is not None:
                if tgt is not None and tgt in M_t:      # the constraint target was written earlier in this call: carry its move into C
                    Cm = M_t[tgt] @ np.linalg.inv(M4(self.pb[tgt].matrix)) @ Cm
                else: st["stale"] = True
                base = Cm @ base; constrained.append(c)
            rb = base[:3, :3]
            head_t = None; Rkeep = None
            if kind in ("rot", "ik_target"):
                Wj = pose.W[S.idx[j]]
                if rel:
                    Wd = self.Rn.T @ (Wj @ B0["pose"].W[S.idx[j]].T) @ self.Rn       # the joint's change since press, armature axes
                    Ra = Wd @ R0
                else:
                    Ra = self.Rn.T @ Wj @ self.Rn @ self.R3[c]
                if kind == "ik_target":
                    tgt_p = (self.Minv @ np.append(pose.P[S.idx[j]] / self.K, 1.0))[:3]
                    if rel:
                        j0 = (self.Minv @ np.append(B0["pose"].P[S.idx[j]] / self.K, 1.0))[:3]
                        jr0 = (self.Minv @ np.append(B0["Prig"][S.idx[j]] / self.K, 1.0))[:3]  # V6 (item 7): the lever is taken from the rig's own joint at press, not the model's: on a stretched IK leg the model's foot sits at rest length, the lever was the stretch and the free foot turned with it (22.6 / 45.7 / 68.8 mm foot slide at 50 / 100 / 150 mm stretch, v5.5 review finding 4)
                        head_t = h0 + (tgt_p - j0) + (Wd - np.eye(3)) @ (h0 - jr0)  # V6 (item 7): the same as tgt_p + Wd (h0 - j0) while the leg is not stretched
                    else:
                        jb = self.bones[self.org[S.idx[j]]]
                        jp = np.array(jb.head_local if self.ends[S.idx[j]] == "head" else jb.tail_local)
                        off = self.R3[c].T @ (jp - np.array(self.bones[c].head_local))
                        head_t = tgt_p - Ra @ off
            elif kind == "pole":
                Rkeep = self._basis_rot(c); Ra = rb @ Rkeep                             # V4: the pole's own rotation is not reset
                if rel: head_t = h0 + (self.pole_pos(pose, j) - self.pole_pos(B0["pose"], j)) + corr.get("pole:" + j, 0.0)
                else: head_t = self.pole_pos(pose, j) + corr.get("pole:" + j, 0.0)
            else:  # translate
                Rkeep = self._basis_rot(c); Ra = rb @ Rkeep                             # V4 (5.2): the body control keeps the rotation it has
                tgt_p = (self.Minv @ np.append(pose.P[S.idx[j]] / self.K, 1.0))[:3]
                if rel:
                    j0 = (self.Minv @ np.append(B0["pose"].P[S.idx[j]] / self.K, 1.0))[:3]
                    head_t = h0 + (tgt_p - j0)
                else:
                    jb = self.bones[self.org[S.idx[j]]]
                    jp = np.array(jb.head_local if self.ends[S.idx[j]] == "head" else jb.tail_local)
                    off = self.R3[c].T @ (jp - np.array(self.bones[c].head_local))
                    head_t = tgt_p - Ra @ off
            # V4.1 (a touch writes nothing): the solved change of this control's joint is nil (the same pose as at press), the control is not part of a flipped limb, and nothing
            # it depends on (bone parents, the target of a constraint it follows) was written in this call: leave the channels alone. The evaluated matrix stays what children see.
            if rel and _env("PUPPET_NIL", "1") != "0" and c not in B0["flipped"] and (c not in self.changed or not V51) and self._nil_change(c, kind, j, pose, B0, corr, Wd if kind in ("rot", "ik_target") else None, tgt, wrote, Cm):  # V51 (F12): a control this session already wrote is written again (the solved change may be nil because the pose came back)  # V52
                M_t[c] = M4(self.pb[c].matrix); continue
            wrote.add(c)
            B = np.eye(4)
            Rl = Rkeep if Rkeep is not None else rb.T @ Ra
            if abs(gain - 1.0) > 1e-9 and kind == "rot":
                Lp = B0["B"].get(c) if rel else None                                    # V4 (5.6): scale the change since press, or the whole rotation if there is no press basis
                Rl = (Lp @ self._scale_rot(Lp.T @ Rl, gain)) if Lp is not None else self._scale_rot(Rl, gain)
                Ra = rb @ Rl                                                            # V4 (5.6): children are predicted from what is really written
            if need_rot and skip_rot: Rl = self._basis_rot(c); Ra = rb @ Rl              # V5 (a): the rotation channel is replaced by a constraint, only the location is written
            B[:3, :3] = Rl
            rl = rb if self.bones[c].use_local_location else rb @ self.R3[c].T
            if head_t is not None: B[:3, 3] = rl.T @ (head_t - base[:3, 3])
            else: B[:3, 3] = np.array(self.pb[c].location)                              # V4 (5.1): a control written by rotation keeps its location
            if kind == "translate" and c in corr: B[:3, 3] = B[:3, 3] + corr[c]
            if need_loc and skip_loc: B[:3, 3] = np.array(self.pb[c].location)         # V5 (a): the location channel is replaced by a constraint, only the rotation is written
            w_loc = kind != "rot" and not (need_loc and skip_loc)                       # V5 (b): a control written by rotation keeps its location channel untouched
            w_rot = kind in ("rot", "ik_target") and not skip_rot                       # V5 (b): the body control and a pole keep their rotation: the rotation channel is not written
            # V4.1 (touch writes nothing): if the solved basis equals the one the control has (rotation within 2e-5 rad, location within 2e-6 m) the channel
            # is left alone: no rewrite, no change of Euler turns, quaternion length or axis-angle, and no key later (key_controls keys only written controls)
            if _env("PUPPET_SAMEB", "1") == "0" or not self._same_basis(c, B, rot=w_rot, loc=w_loc):  # V5  # V52
                self._set_basis(c, B, rot=w_rot, loc=w_loc); self.changed.add(c)  # V5
            Mc = np.eye(4); Mc[:3, :3] = Ra; Mc[:3, 3] = base[:3, 3] + rl @ B[:3, 3]
            M_t[c] = Mc
        self.last_M_t = M_t
        st["written"] = [it[0] for it in items if it[0] not in overridden]; st["constrained"] = constrained; st["overridden"] = overridden  # V5
        st.pop("_pred", None)  # V51
        return st

    def control_residuals(self):
        """after an update: how far each written control is from where the last write put it (mm, deg). A control a constraint overrides shows here."""
        out = {}
        for c, Mc in self.last_M_t.items():
            M = M4(self.pb[c].matrix)
            dp = float(np.linalg.norm(M[:3, 3] - Mc[:3, 3]) * 1e3)
            Rm = M[:3, :3] / np.maximum(np.linalg.norm(M[:3, :3], axis=0), 1e-12)
            out[c] = (dp, rot_angle_deg(Rm, Mc[:3, :3]))
        return out

    def _nil_change(self, c, kind, j, pose, B0, corr, Wd, tgt, wrote, Cm):
        S = self.S; eps = 1e-9
        if kind in ("rot", "ik_target"):
            if np.abs(Wd - np.eye(3)).max() > eps: return False
        if kind in ("ik_target", "translate"):
            d = (self.Minv @ np.append(pose.P[S.idx[j]] / self.K, 1.0))[:3] - (self.Minv @ np.append(B0["pose"].P[S.idx[j]] / self.K, 1.0))[:3]
            if np.linalg.norm(d) > eps: return False
            if kind == "translate" and c in corr and np.linalg.norm(corr[c]) > 1e-6: return False
        if kind == "pole":
            if np.linalg.norm(self.pole_pos(pose, j) - self.pole_pos(B0["pose"], j)) > eps: return False
            if abs(float(np.sum(np.abs(corr.get("pole:" + j, 0.0))))) > 1e-6: return False
        if self._depends_on(c, wrote, set()): return False
        if Cm is not None and (tgt is None or tgt in wrote): return False
        return True

    def _depends_on(self, name, wrote, seen):
        """V4.1: does bone `name` follow a written control through its bone parents or through a constraint target (Copy Transforms, Child Of, Armature...)?"""
        if name in seen: return False
        seen.add(name)
        b = self.bones[name].parent
        if b is not None:
            if b.name in wrote or self._depends_on(b.name, wrote, seen): return True
        for k in self.pb[name].constraints:
            if k.mute or k.influence <= 0: continue
            tl = []
            if k.type == "ARMATURE": tl = [t.subtarget for t in k.targets if t.target == self.ob and t.subtarget]
            elif getattr(k, "target", None) == self.ob and getattr(k, "subtarget", ""): tl = [k.subtarget]
            for t in tl:
                if t in self.bones and (t in wrote or self._depends_on(t, wrote, seen)): return True
        return False

    def _same_basis(self, name, B, ang_tol=2e-5, loc_tol=2e-6, rot=True, loc=True):  # V5
        """V4.1: is B (basis rotation and location) the control's present basis, within the tolerances"""
        loc_tol = loc_tol * self.tscale_loc          # V51 (F13): relative to the character
        p = self.pb[name]; cur = self._basis_rot(name); Rn_ = B[:3, :3] / np.maximum(np.linalg.norm(B[:3, :3], axis=0), 1e-12)
        ang = float(np.linalg.norm(cur.T @ Rn_ - np.eye(3)))          # Frobenius distance to the identity (about 1.4 times the angle); the trace of a scaled matrix would hide a difference
        return (not rot or ang < 1.5 * ang_tol) and (not loc or float(np.linalg.norm(B[:3, 3] - np.array(p.location))) < loc_tol)      # V5 (b): only the channels that are written

    def _set_basis(self, name, B, rot=True, loc=True):  # V5
        """set location and rotation of a control from a basis matrix. V4 (5.3): the rotation is written continuous with the value the control has now
        (Euler: the equivalent angles nearest to the current ones; quaternion: the sign with a positive dot product with the current one)."""
        p = self.pb[name]; m = Matrix(B.tolist())
        if loc: p.location = m.to_translation()  # V5
        if not rot: return                                       # V5 (b): the rotation channel is not touched (body control, pole, a rotation a constraint replaces)
        q = m.to_quaternion()  # V5
        if p.rotation_mode == 'QUATERNION':
            cur = p.rotation_quaternion
            if q.dot(cur) < 0: q.negate()
            L = cur.magnitude
            if L > 1e-6: q = q * L               # V5 (b): keep the length the channel has whenever it is above 1e-6 (4.1 floor of 0.2 broke keys 314 to 406 deg apart: unit length written where the curve is 0.17)
            p.rotation_quaternion = q
        elif p.rotation_mode == 'AXIS_ANGLE':
            a, ang = q.to_axis_angle(); cur = p.rotation_axis_angle
            if a.dot(Vector(cur[1:])) < 0: a = -a; ang = -ang
            ang += 2 * math.pi * round((cur[0] - ang) / (2 * math.pi))     # V4.1: the turn nearest to the current angle (a key at 240 deg stays 240, not -120)
            p.rotation_axis_angle = (ang, *a)
        else: p.rotation_euler = q.to_euler(p.rotation_mode, p.rotation_euler)

    # ---- V5 (c): what a session really changed ---------------------------------------------------------------
    def _chan_now(self, c):  # V5
        p = self.pb[c]  # V5
        return dict(loc=tuple(p.location), eul=tuple(p.rotation_euler), quat=tuple(p.rotation_quaternion), aa=tuple(p.rotation_axis_angle), scale=tuple(p.scale), mode=p.rotation_mode)  # V5

    @staticmethod  # V5
    def _rot_quat(ch):  # V5
        if ch["mode"] == 'QUATERNION': q = Quaternion(ch["quat"]); return q.normalized() if q.magnitude > 1e-12 else Quaternion((1, 0, 0, 0))  # V5
        if ch["mode"] == 'AXIS_ANGLE': return Quaternion(ch["aa"][1:], ch["aa"][0]) if Vector(ch["aa"][1:]).length > 1e-12 else Quaternion((1, 0, 0, 0))  # V5
        from mathutils import Euler  # V5
        return Euler(ch["eul"], ch["mode"]).to_quaternion()  # V5

    def settle(self, dj_travel_mm):  # V5
        """V5 (c): at release. A control whose value the session changed by less than the tolerance (location KEY_TOL_MM, rotation KEY_TOL_DEG) is put back to its press value
        and is not keyed. When the dragged joint ended nearer than TOUCH_MM to where it started (a press that did not move), every written channel is put back: a press V5
        below the movement threshold writes and keys nothing. Returns dict(touch, restored, kept) with the control names."""  # V5
        B0 = self.base; touch = dj_travel_mm < TOUCH_MM; restored = []; kept = []  # V5
        if B0 is None: return dict(touch=touch, restored=[], kept=sorted(self.changed))  # V5
        for c in sorted(self.changed):  # V5
            c0 = B0["chan0"][c]; c1 = self._chan_now(c); p = self.pb[c]  # V5
            dl = float(np.linalg.norm(np.array(c1["loc"]) - np.array(c0["loc"]))) * 1e3 / self.tscale_loc  # V5; V51 (F13): in mm of a 1.75 m character
            qd = self._rot_quat(c1).rotation_difference(self._rot_quat(c0)); da = math.degrees(2.0 * math.atan2(math.sqrt(qd.x ** 2 + qd.y ** 2 + qd.z ** 2), abs(qd.w)))      # the vector part: acos of w loses everything below 0.03 deg in single precision  # V5
            keep_loc = (dl > KEY_TOL_MM) and not touch; keep_rot = (da > KEY_TOL_DEG) and not touch  # V5
            if not keep_loc: p.location = c0["loc"]  # V5
            if not keep_rot:  # V5
                p.rotation_euler = c0["eul"]; p.rotation_quaternion = c0["quat"]; p.rotation_axis_angle = c0["aa"]  # V5
            if keep_loc or keep_rot: kept.append(c)  # V5
            else: restored.append(c)  # V5
        if restored: self.vl.update()  # V5
        self.changed = set(kept)  # V5
        return dict(touch=touch, restored=restored, kept=kept)  # V5

    def translate_residual(self, pose):
        tr = self.map.get("translate")
        if not tr: return None
        S = self.S; j = S.idx[tr["anchor"]]; c = tr["control"]
        h = np.array(self.pb[self.rorg[j]].head if self.ends[j] == "head" else self.pb[self.rorg[j]].tail)      # V4: read bone
        off = self.base["anchor_off"] if getattr(self, "base", None) is not None else 0.0          # V4 (5.1)
        tgt = (self.Minv @ np.append((pose.P[j] + off) / self.K, 1.0))[:3]
        M = M4(self.pb[c].matrix); Bm = M4(self.pb[c].matrix_basis); base = M @ np.linalg.inv(Bm)
        rb = base[:3, :3]; rl = rb if self.bones[c].use_local_location else rb @ self.R3[c].T
        return rl.T @ (tgt - h)

    def update(self):
        t0 = time.perf_counter(); self.vl.update(); return time.perf_counter() - t0

    def step(self, pose, items, corr):
        """one drag move: write, one dependency update, translate-anchor residual into corr. Returns (write s, update s)"""
        t0 = time.perf_counter(); self.write(pose, items, corr); t1 = time.perf_counter(); u = self.update()
        tr = self.map.get("translate")
        if tr and not tr.get("rotates"):          # V5 (f): with "rotates" the body item is an ik_target item (no anchor residual)
            r = self.translate_residual(pose); corr[tr["control"]] = corr.get(tr["control"], np.zeros(3)) + r
        return t1 - t0, u

    def step_converged(self, pose, items, corr, cap=None, tol_mm=None):  # V51 (F2)
        """V51 (F2): one drag move written so that the rig HAS the solver's pose when the call returns: write, update, read the joints back; write and update again while the rig is not there
        yet (a control that hangs under a constraint driven bone is written in the frame that bone had before this move, so every round of updates moves the error one level up the constraint
        chain). Stops when the joints are within tol_mm of the solver's pose, or move less than tol_mm between two rounds (what the rig cannot do is not chased), or after `cap` rounds.
        Returns (write s, update s) summed over the rounds; the number of rounds is in self.last_rounds and the last disagreement in self.last_gap_mm."""
        cap = DRAG_UPDATES if cap is None else cap; tol = (DRAG_TOL_MM if tol_mm is None else tol_mm) * 1e-3 * self.K  # V51
        tr = self.map.get("translate"); tc = tr["control"] if (tr and not tr.get("rotates")) else None  # V51
        tw = tu = 0.0; prev = None; gap = 0.0; self.last_gaps = []  # V51
        now = {n: M4(self.pb[n].matrix) for n in self._cbones}      # V51 (F2): what every constraint driven bone did in the move before (the prediction of the ones the carry does not know)
        self._delta = {n: now[n] @ np.linalg.inv(self._snap[n]) for n in now if n in self._snap}; self._snap = now  # V51
        for it in range(cap):  # V51
            self._first_round = (it == 0)      # V51: the extrapolation is only right while the evaluated matrices are still those of the move before
            t0 = time.perf_counter(); self.write(pose, items, corr); tw += time.perf_counter() - t0; tu += self.update()  # V51
            if tc: corr[tc] = corr.get(tc, np.zeros(3)) + self.translate_residual(pose)  # V51
            cur, _ = self.joint_world()  # V51
            g0_ = self.base["gap0"] if getattr(self, "base", None) is not None else 0.0  # V6 (item 7): what the rig had different from the puppet at press (a pose the map cannot read) is not a failure to follow
            gap = float(np.linalg.norm(cur - pose.P - g0_, axis=1).max()); self.last_gaps.append(gap / self.K * 1e3)   # V51: gap in mm after each round (diagnostic)
            if gap < tol: break  # V51
            if prev is not None and float(np.linalg.norm(cur - prev, axis=1).max()) < tol: break  # V51
            prev = cur  # V51
        self.last_rounds = it + 1; self.last_gap_mm = gap / self.K * 1e3  # V51
        return tw, tu  # V51

    def limb_ratios(self):
        P, _ = self.joint_world(); S = self.S; out = {}
        for ln, lm in self.limbs.items():
            js = [S.idx[j] for j in lm["joints"][:3]]
            for a, b in zip(js[:-1], js[1:]):
                out[S.names[a] + ">" + S.names[b]] = float(np.linalg.norm(P[b] - P[a]) / np.linalg.norm(S.P0[b] - S.P0[a]))
        return out

    def fit(self, pose, mode, cap=10, tol_mm=0.01, items=None, corr=None, min_updates=2, hook=None):
        """write -> update, repeated until the deform joints move less than tol_mm between updates (cap updates)"""
        items = items if items is not None else self.plan(mode)
        corr = {} if corr is None else corr
        tr = self.map.get("translate"); tc = tr["control"] if (tr and not tr.get("rotates")) else None  # V5
        prev = None; hist = []; ups = []; wr = []
        for it in range(cap):
            t0 = time.perf_counter(); self.write(pose, items, corr); t1 = time.perf_counter()
            ups.append(self.update()); wr.append(t1 - t0)
            if hook: hook(it)
            cur, _ = self.joint_world()
            if prev is not None:
                ch = float(np.linalg.norm(cur - prev, axis=1).max() * 1e3); hist.append(ch)
                if ch < tol_mm and it + 1 >= min_updates: break
            prev = cur
            if tc:
                r = self.translate_residual(pose); corr[tc] = corr.get(tc, np.zeros(3)) + r
        return dict(updates=it + 1, change_mm=hist, ms_update=[u * 1e3 for u in ups], ms_write=[w * 1e3 for w in wr], settled=bool(hist and hist[-1] < tol_mm), items=items)

    def shift(self, pose):
        P, D = self.joint_world(); S = self.S
        dist = np.linalg.norm(P - pose.P, axis=1)
        ang = np.array([rot_angle_deg(D[i], pose.W[i]) if not S.is_end[i] else 0.0 for i in range(S.N)])
        return dist, ang

    # ---- IK stretch (R4) -----------------------------------------------------------------------
    def ik_stretch_report(self):
        """every unmuted IK constraint, its chain bones with their ik_stretch, use_stretch, and every property the map names"""
        chains = []
        for p in self.ob.pose.bones:
            for c in p.constraints:
                if c.type == 'IK' and not c.mute:
                    b = p; chain = []
                    for _ in range(c.chain_count or 1):
                        if b is None: break
                        chain.append((b.name, round(b.ik_stretch, 4))); b = b.parent
                    chains.append(dict(owner=p.name, constraint=c.name, use_stretch=bool(c.use_stretch), chain=chain,
                                       can_change_length=bool(c.use_stretch and any(s > 0 for _, s in chain))))
        props = []
        for e in self.map.get("ik_stretch", {}).get("report", []):
            try: props.append(dict(bone=e["bone"], prop=e["prop"], value=self.pb[e["bone"]][e["prop"]]))
            except Exception as ex: props.append(dict(bone=e["bone"], prop=e["prop"], error=str(ex)))
        return dict(chains=chains, props=props, any_can_change_length=any(c["can_change_length"] for c in chains),
                    how_off=self.map.get("ik_stretch", {}).get("how_off"))

    def stretch_off(self):
        """switch IK stretch off in memory, as the map says. Returns a token for stretch_restore()"""
        steps = self.map.get("ik_stretch", {}).get("off") or [dict(type="constraints_use_stretch", value=False), dict(type="ik_chain_bones_ik_stretch", value=0.0)]
        tok = dict(cons=[], bones=[], props=[])
        for s in steps:
            t = s["type"]
            if t == "constraints_use_stretch":
                for p in self.ob.pose.bones:
                    for c in p.constraints:
                        if c.type == 'IK': tok["cons"].append((p.name, c.name, c.use_stretch)); c.use_stretch = bool(s.get("value", False))
            elif t == "ik_chain_bones_ik_stretch":
                for ch in self.ik_stretch_report()["chains"]:
                    for bn, _ in ch["chain"]:
                        tok["bones"].append((bn, self.pb[bn].ik_stretch)); self.pb[bn].ik_stretch = float(s.get("value", 0.0))
            elif t == "custom_prop":
                for bn in s["bones"]:
                    tok["props"].append((bn, s["prop"], self.pb[bn][s["prop"]])); self.pb[bn][s["prop"]] = s["value"]
            elif t == "bone_ik_stretch":
                for bn in s["bones"]:
                    tok["bones"].append((bn, self.pb[bn].ik_stretch)); self.pb[bn].ik_stretch = float(s.get("value", 0.0))
            else: raise ValueError("unknown ik_stretch step " + t)
        self.update(); return tok

    def stretch_restore(self, tok):
        for pn, cn, v in tok["cons"]: self.pb[pn].constraints[cn].use_stretch = v
        for bn, v in tok["bones"]: self.pb[bn].ik_stretch = v
        for bn, pr, v in tok["props"]: self.pb[bn][pr] = v
        self.update()

    # ---- what changed on the rig (R7) -------------------------------------------------------------
    def digest(self):
        """everything a drag could touch on the rig object, as plain data: every pose channel, every custom property of pose bones
        and the object, constraint states, IK stretch, bone selection, object selection, active object, mode, frame, animation"""
        d = {}
        for p in self.pb:
            d["chan:" + p.name] = tuple(np.round(self.channel_value(p.name), 9)) + tuple(np.round(np.array(p.rotation_quaternion), 9))
            for k in p.keys():
                try: v = p[k]
                except Exception: continue
                if isinstance(v, (int, float, str, bool)): d["prop:%s[%s]" % (p.name, k)] = v
            for c in p.constraints: d["con:%s/%s" % (p.name, c.name)] = (bool(c.mute), round(float(c.influence), 6), bool(getattr(c, "use_stretch", False)) if c.type == 'IK' else None)
            d["ikst:" + p.name] = round(float(p.ik_stretch), 6)
        for b in self.bones:
            try: d["sel:" + b.name] = (bool(b.select), bool(b.select_head), bool(b.select_tail))
            except Exception: pass
        for k in self.ob.keys():
            try: v = self.ob[k]
            except Exception: continue
            if isinstance(v, (int, float, str, bool)): d["obprop:" + k] = v
        vl = bpy.context.view_layer
        d["objects_selected"] = tuple(sorted(o.name for o in vl.objects if o.select_get()))
        d["active_object"] = vl.objects.active.name if vl.objects.active else None
        d["mode"] = self.ob.mode; d["frame"] = bpy.context.scene.frame_current
        ad = self.ob.animation_data
        d["action"] = ad.action.name if ad and ad.action else None
        d["nkeys"] = self.count_keys()
        d["nfcurves"] = len(self._fcurves())
        return d

    def diff_digest(self, a, b, expected_controls=()):
        """list of changes between two digests, split into: channels of the controls the tool was asked to write (expected) and everything else"""
        exp = set("chan:" + c for c in expected_controls); out_exp = []; out_other = []
        for k in sorted(set(a) | set(b)):
            if a.get(k) == b.get(k): continue
            if k in exp: out_exp.append(k)
            elif k.startswith("chan:"): out_other.append((k, "channel changed"))
            elif k in ("nkeys", "nfcurves", "action"): out_other.append((k, "%s -> %s" % (a.get(k), b.get(k))))
            else: out_other.append((k, "%s -> %s" % (a.get(k), b.get(k))))
        return dict(controls_changed=[k[5:] for k in out_exp], other=out_other)

    # ---- keys -----------------------------------------------------------------------------------
    def key_controls(self, controls, frame, key_type='KEYFRAME', switch_props='changed', changed_switches=(), continuous=True):
        """key the channels of the controls. switch_props: 'changed' keys only the switches the tool flipped, 'all' every switch, False none"""
        n = 0
        flt = getattr(self, "pending_key_filter", None)
        if flt is not None and flt[1] == frame:          # V4.1: after a release, key only the controls that session wrote (a touch keys nothing)
            controls = [c for c in controls if c in flt[0]]
        press = flt[2] if (flt is not None and len(flt) > 2 and flt[1] == frame) else {}  # V5
        self.pending_key_filter = None
        allcurves = self._fcurves(); have = set()  # V5
        for fc in allcurves:  # V5
            if fc.data_path.startswith('pose.bones["'): have.add((fc.data_path.split('"')[1], fc.data_path.rsplit(".", 1)[-1]))  # V51 (F5): per channel (bone, location | rotation_* | scale), not per bone
        kfr = sorted(set(round(kp.co.x, 3) for fc in allcurves for kp in fc.keyframe_points))  # V5
        for c in controls:
            p = self.pb[c]
            rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
            # V5 (d): a control with no curve while the action has curves: Blender's own auto key gives it one key, which holds the new pose on every frame (75 to 98 mm at frames
            # away from the drag in the CloudRig review). "bracket" first keys the press value at the key frames before and after this frame, so the new value lives between them. V5
            miss_dp = [dp for dp in ("location", rp, "scale") if (c, dp) not in have] if V51 else ([] if any(h_[0] == c for h_ in have) else ["location", rp, "scale"])  # V51 (F5): the channels of this control that have no curve (a rotation-only animation: location and scale)
            if NEW_CURVES == "bracket" and miss_dp and kfr and c in press:  # V5, V51
                pre = [f for f in kfr if f < frame - 1e-3]; post = [f for f in kfr if f > frame + 1e-3]  # V5
                cur = self._chan_now(c); v0 = press[c]  # V5
                for f in ([pre[-1]] if pre else []) + ([post[0]] if post else []):  # V5
                    p.location = v0["loc"]; p.rotation_euler = v0["eul"]; p.rotation_quaternion = v0["quat"]; p.rotation_axis_angle = v0["aa"]; p.scale = v0["scale"]  # V5
                    for dp in miss_dp: p.keyframe_insert(data_path=dp, frame=f, group=c, keytype=key_type); n += 1  # V51 (F5): only the channels without a curve
                p.location = cur["loc"]; p.rotation_euler = cur["eul"]; p.rotation_quaternion = cur["quat"]; p.rotation_axis_angle = cur["aa"]; p.scale = cur["scale"]  # V5
            if continuous: self.make_continuous(c, frame)
            for dp in ("location", rp, "scale"):
                p.keyframe_insert(data_path=dp, frame=frame, group=c, keytype=key_type); n += 1
        if switch_props:
            sw = self.switches if switch_props == "all" else sorted(set((ch["bone"], ch["prop"]) for ch in changed_switches))
            for b, pr in sw:
                self.pb[b].keyframe_insert(data_path='["%s"]' % pr, frame=frame, group=b, keytype=key_type); n += 1
        return n

    def make_continuous(self, c, frame):
        """V4 (5.3): before a key is inserted, make the rotation channels of control c continuous with the curve that is already there: Euler angles are
        shifted by whole turns to the value nearest to the curve at this frame, a quaternion gets the sign that has a positive dot product with the curve.
        The pose does not change (the same rotation, another way to write it). No curve, no change."""
        p = self.pb[c]; fcs = {(fc.data_path, fc.array_index): fc for fc in self._fcurves()}
        if p.rotation_mode == 'QUATERNION':
            dp = 'pose.bones["%s"].rotation_quaternion' % c; f4 = [fcs.get((dp, i)) for i in range(4)]
            if all(f4):
                ref = Quaternion([f.evaluate(frame) for f in f4])
                if p.rotation_quaternion.dot(ref) < 0: q = p.rotation_quaternion.copy(); q.negate(); p.rotation_quaternion = q
        elif p.rotation_mode == 'AXIS_ANGLE':      # V4.1
            dp = 'pose.bones["%s"].rotation_axis_angle' % c; f4 = [fcs.get((dp, i)) for i in range(4)]
            if all(f4):
                ref = [f.evaluate(frame) for f in f4]; cur = list(p.rotation_axis_angle); ang, ax = cur[0], Vector(cur[1:])
                if ax.dot(Vector(ref[1:])) < 0: ax = -ax; ang = -ang
                ang += 2 * math.pi * round((ref[0] - ang) / (2 * math.pi))
                p.rotation_axis_angle = (ang, *ax)
        else:
            dp = 'pose.bones["%s"].rotation_euler' % c; e = list(p.rotation_euler); chg = False
            for i in range(3):
                fc = fcs.get((dp, i))
                if fc is None: continue
                k = round((fc.evaluate(frame) - e[i]) / (2 * math.pi))
                if k: e[i] += 2 * math.pi * k; chg = True
            if chg: p.rotation_euler = e

    def _fcurves(self):
        ad = self.ob.animation_data
        if not ad or not ad.action: return []
        act = ad.action
        if hasattr(act, "fcurves"):
            try: return list(act.fcurves)
            except Exception: pass
        out = []
        try:
            for layer in act.layers:
                for strip in layer.strips:
                    for cb in strip.channelbags: out += list(cb.fcurves)
        except Exception: pass
        return out

    def count_keys(self): return sum(len(fc.keyframe_points) for fc in self._fcurves())

    def clear_animation(self):
        self.pending_key_filter = None
        if self.ob.animation_data and self.ob.animation_data.action:
            act = self.ob.animation_data.action
            self.ob.animation_data.action = None
            try: bpy.data.actions.remove(act)
            except Exception: pass

    # ---- test drags from the map -----------------------------------------------------------------
    def scenario(self, name, size, steps=40, start=None):
        """a drag from the map's scenario table, in the character frame, scaled by the character's height. start: pose whose positions are the origin"""
        sc = self.map["scenarios"][name]; S = self.S; ix = S.idx; P0 = (start.P if start is not None else S.P0); H = self.height
        fwd, lat, up = self.fwd, self.lat, self.up
        t = np.linspace(0, 1, steps); sm = t * t * (3 - 2 * t)
        jn = sc["joint"]; dj = ix[jn]
        side = 1.0 if (P0[dj] - P0[0]) @ lat > 0 else -1.0
        disp = (fwd * sc.get("fwd", 0.0) + up * sc.get("up", 0.0) - lat * side * sc.get("inward", 0.0)) * H * size
        tg = P0[dj] + sm[:, None] * disp[None, :]
        return dict(pinned=list(sc["pins"]) if isinstance(sc["pins"], list) else list(self.map["pins"]["default"]), drag_joint=dj, targets=tg, name=name, size=size)

    def role(self, r): return self.S.idx[self.map["roles"][r]]


# ==============================================================================================
class HomeMemory:
    """Return magnet (an option). A trail of the poses a joint has been dragged through, kept while the drags are consecutive drags of the same
    joint and the rig is exactly as the last drag left it. When the target of a new drag comes back near a place on the trail (r_in: exactly,
    up to r_out: blended), the pose is pulled onto the pose stored for that place. A drag out and back, repeated any number of times, then
    returns to the same pose every time, and a tour that revisits places gets the same pose there. Everything else about the solve is untouched."""
    def __init__(self, R, r_in=0.003, r_out=0.015, max_trail=24):
        self.R = R; self.r_in = r_in * R.height; self.r_out = r_out * R.height; self.trail = []; self.last_end = None; self.last_j = None; self.last_key = None; self.max_trail = max_trail
    def valid(self, dj, pose, key=None):
        ok = self.last_end is not None and self.last_j == dj
        if ok:
            if key is not None and self.last_key is not None: ok = key.shape == self.last_key.shape and np.abs(key - self.last_key).max() < 1e-9
            else: ok = np.abs(self.last_end.P - pose.P).max() < 1e-6
        if not ok: self.trail = []
        return ok
    def nearest(self, x):
        best = None; bd = 1e9
        for e in self.trail:
            d = float(np.linalg.norm(x - e["x"]))
            if d < bd: best, bd = e, d
        return best, bd
    def _add(self, x, pose):
        e, d = self.nearest(x)
        if e is not None and d <= self.r_in * 1.5: return
        self.trail.append(dict(x=x.copy(), pose=pose.copy()))
        if len(self.trail) > self.max_trail: del self.trail[0]
    def commit(self, dj, sess, key_end=None):
        """call at release. sess: the DragSession that just ended"""
        if not self.trail or self.last_j != dj: self.trail = []
        self._add(sess.pose0.P[dj], sess.pose0)
        e, d = self.nearest(sess.pose.P[dj])
        end_pose = sess.pose
        if e is not None and d <= self.r_in * 1.5: end_pose = e["pose"]            # the drag came back to a place on the trail
        else: self._add(sess.pose.P[dj], sess.pose)
        self.last_end = end_pose.copy(); self.last_j = dj; self.last_key = key_end
    def clear(self): self.trail = []; self.last_end = None; self.last_j = None


def blend_pose(S, a, b, w):
    """(1-w) a + w b on the root position and the rotation vectors (the differences are small)"""
    return Pose(S, (1 - w) * a.root + w * b.root, (1 - w) * a.rv + w * b.rv)


class DragSession:
    """one drag as pure logic: press -> moves -> release. The same object is used by the headless tests and by the modal operator."""
    def __init__(self, R, solver, mode="keep", pinned=None, memory=None, converge=None, budget_ms=None):  # V51 (converge), V52 (budget_ms)
        self.R = R; self.solver = solver; self.mode = mode; self.memory = memory
        self.budget_ms = budget_ms if budget_ms is not None else (BUDGET_MS_RIGGED if len(getattr(R, "_cbones", ()) or ()) > 0 else BUDGET_MS)  # V52: solve time per step() call (ms); a rig with constraint driven bones needs more write rounds
        self.unfollowed = []; self._goal = None; self._cum_goal = None; self._cum_it = 0; self._t_prev = None; self._tight = True; self._done = True; self._dirty = False; self._sig0 = None; self.n_substeps = 0; self.sub_ms = []  # V52
        self.fading = []; self._fade_frozen = False; self.clock_fn = time.perf_counter; self.grab = None  # V53, V6 (items 3, 6): clock_fn: the clock of the fade (a test may run a simulated clock)
        self.pinned = list(R.map["pins"]["default"]) if pinned is None else list(pinned)
        self.converge = V51 if converge is None else converge; self.n_moves = 0; self._rebased = False; self._t_prev = None; self.rounds = []; self.gaps = []        # V51: converge = write_step repeats write + update until the rig has the solver's pose (F2)

    # ---- V51: the API a UI calls (the V5.1 API, as reviewed in ../../v5_1/review/REVIEW.md; V5.2 additions: settle(), pending, budget_ms, unfollowed, see ../FIX_REPORT_V5_2.md) ------------------------------------------------------------------------------------------------ V52
    #   press(pose, joint, ...)           as before V51
    #   step(target_world)                the one call per mouse move: units converted, solve, write, update until the rig matches; returns the pose V51
    #   move(target) + write_step()       the same in two calls (target in puppet units), as before V51
    #   toggle_pin(joint, kind) / toggle_lock(joint, stop, rot) / lock_joint(joint)   switch on or off in the middle of a drag: the joint holds where it is NOW (no jump) V51
    #   joint_positions_world()           (N, 3) puppet joints in scene units, for picking; to_puppet / to_world for single points V51
    def to_puppet(self, p_world): return self.R.to_puppet(p_world)  # V51
    def to_world(self, p_puppet): return self.R.to_world(p_puppet)  # V51
    def joint_positions_world(self, pose=None): return self.R.to_world((self.pose if pose is None else pose).P)  # V51
    def dragged_world(self): return self.R.to_world(self._pt(self.pose))  # V51, V6 (item 3): the grab point if there is one

    def _pt(self, pose):  # V6 (item 3): the dragged point of `pose`: the joint, or the grab point attached to its bone
        if self.grab is None: return pose.P[self.dj]
        return pose.P[self.dj] + pose.W[self.dj] @ (self.R.S.Q[self.dj] @ self.grab)

    def step(self, target_world, budget_ms=None):  # V51, V52, V53
        """one mouse event: target in scene units. V52: anytime. Solve toward the newest target for at most `budget_ms` (default self.budget_ms; at least one sub-step), write, update until the rig
        matches the solver's pose. The pose returned (puppet units) is always a pose on the way to the target: a solved sub-step, or the iterate of a solve that the budget cut (V53: kept as the warm start of
        the next call and shown, every accepted iteration lowered the cost). `pending` is True only while the newest target is not solved within the tolerance of the solver (V53: the loose tolerance, the pose
        is then within about 1 mm of the tight solution; before V53 it stayed True after almost every call): call `settle()` (from a timer while the mouse is still) or step() again; release() does the tight
        solve. V53: with the old solver (no budget, no warm start) step() is move() + write: unbudgeted, `pending` False."""  # V52, V53
        if not getattr(self.solver, "uses_warm", False):  # V53: the old solver has no warm / deadline / final arguments: one unbudgeted solve per call
            self._goal = np.asarray(self.R.to_puppet(target_world), float).copy(); self.move(self._goal); self._done = True; self._tight = True; self.write_step(); return self.pose  # V53
        self._goal = np.asarray(self.R.to_puppet(target_world), float).copy(); self.last_target = self._goal.copy(); self.n_moves += 1  # V52
        self._tight = False if (self._last_t is None or not np.array_equal(self._last_t, self._goal)) else self._tight  # V52
        self._advance(self.budget_ms if budget_ms is None else budget_ms, tight=False); self.iters.append(self.pose.iters); self.write_step(); return self.pose  # V52

    @property  # V52
    def pending(self): return self._goal is not None and not self._done  # V52, V53: the pose shown is not yet the pose of the solver for the newest target (still on its way, or the solve was cut by the time budget)

    def settle(self, budget_ms=None):  # V52, V53
        """V52: continue toward the newest target for at most `budget_ms` (default self.budget_ms), write, update. Returns True while still `pending`. Safe to call at any time (does nothing when settled).
        V53: continues with the same (loose) tolerance as step(); the tight solve belongs to release(). Works with the old solver (nothing pending)."""  # V52, V53
        if not self.pending: return False  # V52
        self._advance(self.budget_ms if budget_ms is None else budget_ms, tight=False); self.write_step(); return self.pending  # V52, V53

    @property  # V53
    def is_tight(self):  # V53: the pose shown is the tight (final tolerance) solution of the newest target. After a loose solve it is not pending but not tight either; release() makes it tight
        return (not getattr(self.solver, "uses_warm", False)) or self._goal is None or (self._tight and self._done)  # V53

    def polish(self, budget_ms=None):  # V53
        """V53: the mouse is still: solve the newest target to the tight tolerance (the pose that release() would write), at most `budget_ms` per call (default self.budget_ms), write, update. Returns True while not yet tight.
        Does nothing while the pose is `pending` (settle() first) or already tight, and never makes the pose `pending` (the loose pose is already within its tolerance; the iterate of a cut tight solve is an improvement)."""  # V53
        if not getattr(self.solver, "uses_warm", False) or self._goal is None or self.pending or self._tight: return False  # V53
        self._advance(self.budget_ms if budget_ms is None else budget_ms, tight=True); self._done = True; self.write_step(); return not self._tight  # V53

    def tick(self, idle, budget_ms=None):  # V53
        """V53: what a window's 30 ms timer calls: settle() while the pose is pending; when it is not and the mouse has been idle since the last tick, polish(). Returns True when another tick is needed."""  # V53
        if self.pending: return bool(self.settle(budget_ms)) or (bool(idle) and not self.is_tight)  # V53
        if idle and not self.is_tight: return bool(self.polish(budget_ms))  # V53
        return False  # V53

    def move_world(self, target_world): return self.move(self.R.to_puppet(target_world))  # V51

    # ---- V5: the four switches per joint (pins and locks) -----------------------------------------------------------------------------------------
    # A pin: dict(joint, kind in "loc" | "rot" | "both", along=None | (child_joint, t)) (loc / both: the point joint + t (child - joint), held where it is at press; rot / both: V5
    # the joint's world orientation, held; "rot" needs no position pin). A lock: dict(joint, stop=bool, rot=bool) (stop: the solve does not reach past this joint, body position V5
    # included; rot: this joint does not bend). Several at once, on any joints. Authored pins and locks live in the map (pins.authored, locks; "on": false by default). V5
    def _authored(self):  # V5
        m = self.R.map; pl = [dict(e) for e in m.get("pins", {}).get("authored", []) if e.get("on")]; ll = [dict(e) for e in m.get("locks", []) if e.get("on")]  # V5
        return pl, ll  # V5

    def _now(self): return self.pose if self.n_moves > 0 else self.pose0  # V51: the pose the rig is in right now (the solver's last result, or the press pose before the first move)

    def _rebase(self):  # V51 (F4), V52
        """V52: a pin or lock was switched in the middle of a drag. Nothing is rebased any more (V51 made the bent pose the new reference: after any toggle the body no longer came back, and out of
        reach the toggle moved the body). The reference of everything that resists a move stays the pose at PRESS; a new pin or lock is captured where it is switched on (set_pin, set_lock); the warm
        starts are kept. The press shortcut (target at the press place gives the press pose) is switched off when the pins and locks are not those of the press any more (`_dirty`)."""  # V52
        self._complete = False; self._tight = False  # V52: the next solve re-solves the same target with the new problem
        if not getattr(self.solver, "uses_warm", False) and self.n_moves > 0:  # V52: the old default solver keeps its V51 behaviour (the reference becomes the pose the drag is in), so that it stays unchanged
            self.ref_pose = self.pose.copy(); self.ref = Reference.from_pose(self.ref_pose); self._warm = {}; self._rebased = True  # V52

    def _sig(self):  # V52: the pins and locks as they are (joint, kind, along, where captured)
        return (tuple(sorted((int(q[0]), tuple(np.round(np.asarray(q[1], float), 9))) for q in self.part_pins)), tuple(sorted(self.part_rot)),  # V52
                tuple(sorted((p["joint"], p["kind"], p.get("along"), tuple(np.round(np.asarray(p["P0"][self.R.S.idx[p["joint"]]], float), 9)) if "P0" in p else None) for p in self.pin_list)),  # V52
                tuple(sorted((l["joint"], bool(l.get("stop")), bool(l.get("rot")), tuple(np.round(l["rv0"].ravel(), 9)) if "rv0" in l else None) for l in self.lock_list)))  # V52

    def _check_dirty(self): self._dirty = (self._sig() != self._sig0)  # V52

    def set_pin(self, joint, kind="loc", along=None, id=None):  # V5, V51
        """add or replace the pin on a joint (same joint, same along-point replaces); takes effect from the next move. kind: loc | rot | both. V51: the pin holds the point where it is NOW
        (press pose before the first move, the drag's current pose after), orientation likewise."""  # V51
        self._rebase()  # V51
        self.fading = [f for f in self.fading if f["j"] != self.R.S.idx[joint]]  # V53
        self.pin_list = [p for p in self.pin_list if not (p["joint"] == joint and p.get("along") == along)]  # V5
        self.pin_list.append(dict(joint=joint, kind=kind, along=along, id=id, P0=self._now().P.copy(), W0=self._now().W.copy())); self._rebuild(); self._check_dirty()  # V5, V51, V52, V53 (W0: the orientation where the pin is switched on)

    def clear_pin(self, joint=None, id=None):  # V5, V51
        """V51: also removes a part pin (the pins of the map's parts at press) of that joint; the joint is free from here on without a jump"""  # V51
        self._rebase()  # V51
        gone = set(self.R.S.idx[p["joint"]] for p in self.pin_list if ((joint is not None and p["joint"] == joint) or (id is not None and p.get("id") == id)))  # V53
        if joint is not None: gone.add(self.R.S.idx[joint])  # V53
        self._start_fade(gone)  # V53: before the pins are removed
        self.pin_list = [p for p in self.pin_list if not ((joint is not None and p["joint"] == joint) or (id is not None and p.get("id") == id))]  # V5  # V51
        if joint is not None:  # V51
            j_ = self.R.S.idx[joint]; self.part_pins = [q for q in self.part_pins if q[0] != j_]; self.part_rot = [q for q in self.part_rot if q != j_]  # V51
        self._rebuild(); self._check_dirty()  # V5, V51, V52

    def _start_fade(self, joints):  # V53
        """V53: a pin switched off in the middle of a drag does not let go in one solve (the joint would jump to where its spring and posture prior want it: 9.8 mm plain, 11.9 mm Rigify): the pin (position
        as it was captured, orientation likewise) goes on as a soft pin whose weight is multiplied by FADE_RATE at every solving call until it is gone; the joint's spring comes in as the pin goes out."""  # V53
        if self.n_moves == 0 or not getattr(self.solver, "uses_warm", False): return  # V53: before the first move nothing has moved: no pose to hold
        rw = self.extra_w.get("pin_rot_w", {}) if hasattr(self, "extra_w") else {}  # V53
        for j in joints:  # V53
            for t in [t_ for t_ in self.pins if t_[0] == j]: self.fading.append(dict(kind="loc", j=int(j), pt=np.asarray(t[1], float).copy(), c=(t[2] if len(t) > 2 else None), s=1.0, t0=self.clock_fn()))  # V53, V6 (item 6): t0
            if j in self.extra.get("pin_rot", ()): self.fading.append(dict(kind="rot", j=int(j), W=np.asarray(rw[j] if j in rw else self.ref.W[j], float).copy(), s=1.0, t0=self.clock_fn()))  # V53, V6
        self._complete = False; self._tight = False; self._done = False; self._fade_frozen = False  # V53: the next solve has a different problem

    @staticmethod
    def _fade_curve(x):  # V6 (item 6): weight scale of a fading pin after the fraction x of the fade time: 1 -> 1e-4, two decades in the first quarter of the time and two in the rest (the joint only starts to move when the pin is about as strong as its spring, the last two decades carry the relaxation)
        if x >= 1.0: return 0.0
        return 10.0 ** (-2.0 * x / 0.25) if x < 0.25 else 10.0 ** (-2.0 - 2.0 * (x - 0.25) / 0.75)

    def _fade_tick(self):  # V53: one solving call: every fading pin gets weaker
        if self._fade_frozen: return  # V6 (item 6): release() holds the fade where it is
        now = self.clock_fn(); T = max(FADE_MS, 1.0) * 1e-3  # V6 (item 6): time based, not counted in solver calls
        for f in self.fading: f["s"] = self._fade_curve((now - f["t0"]) / T)  # V6 (item 6)
        self.fading = [f for f in self.fading if f["s"] > FADE_END]  # V53

    def has_pin(self, joint, kind=None):  # V51
        j_ = self.R.S.idx[joint]  # V51
        for p in self.pin_list:  # V51
            if p["joint"] == joint and (kind is None or p["kind"] == kind or p["kind"] == "both"): return True  # V51
        return (kind in (None, "loc", "both") and any(q[0] == j_ for q in self.part_pins)) or (kind in (None, "rot", "both") and j_ in self.part_rot)  # V51

    def toggle_pin(self, joint, kind="loc", along=None):  # V51
        """V51: switch the pin of this kind on a joint on if it is off, off if it is on, in the middle of a drag or before it. Returns True if the pin is on afterwards. The joint holds where it is now."""  # V51
        if along is None and self.has_pin(joint, kind): self.clear_pin(joint); return False  # V51
        self.set_pin(joint, kind, along); return True  # V51

    def set_lock(self, joint, stop=False, rot=False, id=None):  # V5
        self._rebase()  # V51
        self.lock_list = [l for l in self.lock_list if l["joint"] != joint]  # V5
        if stop or rot: self.lock_list.append(dict(joint=joint, stop=bool(stop), rot=bool(rot), id=id, rv0=self._now().rv.copy(), root0=self._now().root.copy()))  # V5, V52: the lock holds the turns where it is switched on
        self._rebuild(); self._check_dirty()  # V5, V52

    def clear_lock(self, joint=None, id=None):  # V5
        self._rebase()  # V51
        self.lock_list = [l for l in self.lock_list if not ((joint is not None and l["joint"] == joint) or (id is not None and l.get("id") == id))]; self._rebuild(); self._check_dirty()  # V5, V52

    def lock_joint(self, joint, id=None):  # V51 (F7)
        """V51 (F7): "lock the joint" as an animator means it: LOCK stop + LOCK rotation. The joint keeps its own turn and the IK influence stops there (what hangs below it is carried rigidly)."""  # V51
        self.set_lock(joint, stop=True, rot=True, id=id)  # V51

    def toggle_lock(self, joint, stop=True, rot=True):  # V51
        on = any(l["joint"] == joint for l in self.lock_list)  # V51
        if on: self.clear_lock(joint); return False  # V51
        self.set_lock(joint, stop=stop, rot=rot); return True  # V51

    def toggle_authored(self, id, on):  # V5
        """switch an authored pin or lock (by its id in the map) on or off for this session"""  # V5
        for e in self.R.map.get("pins", {}).get("authored", []):  # V5
            if e.get("id") == id:  # V5
                self.clear_pin(id=id)  # V5
                if on: self.set_pin(e["joint"], e.get("kind", "loc"), tuple(e["along"]) if e.get("along") else None, id=id)  # V5
        for e in self.R.map.get("locks", []):  # V5
            if e.get("id") == id:  # V5
                self.clear_lock(id=id)  # V5
                if on: self.set_lock(e["joint"], e.get("stop", False), e.get("rot", False), id=id)  # V5

    def _rebuild(self):  # V5
        """pins (solver tuples) and the solver's extra arguments from the part pins, the pin list and the lock list, at the press pose"""  # V5
        R = self.R; S = R.S; pins = list(self.part_pins); rot = set(getattr(self, "part_rot", ())); frozen = set(); froot = False; rotw_ = {}  # V5  # V51  # V53
        for pn in self.pin_list:  # V5
            j = S.idx[pn["joint"]]; al = pn.get("along"); P0 = pn["P0"] if "P0" in pn else self.pose0.P  # V51: each pin holds the place it was switched on at
            if pn["kind"] in ("loc", "both"):  # V5
                if al: c = S.idx[al[0]]; pins.append((j, P0[j] + float(al[1]) * (P0[c] - P0[j]), (c, float(al[1]))))  # V5
                else: pins.append((j, P0[j].copy()))  # V5
            if pn["kind"] in ("rot", "both"): rot.add(j); rotw_[j] = pn["W0"][j].copy() if "W0" in pn else None  # V5, V53: a rotation pin switched on in the middle of a drag holds the orientation it had then (V5.2 snapped back to the press orientation: 31 mm, 179 mm out of reach)
        dj = self.dj; lock_rv = {}; lock_root = None  # V5, V52
        for lk in self.lock_list:  # V5
            j = S.idx[lk["joint"]]; sub = set([j] + [k for k in range(S.N) if S.anc[k, j]])  # V5
            fz_ = set()  # V52
            if lk.get("rot"): fz_.add(j)  # V5, V52
            if lk.get("stop"):  # V5
                if dj in sub: fz_ |= set(k for k in S.dof_joints if k not in sub); froot = True; lock_root = lk["root0"] if "root0" in lk else self.pose0.root      # the drag is below the lock: freeze the rest of the body and the body position  # V5, V52
                else: fz_ |= set(k for k in S.dof_joints if k in sub and k != j)                      # the drag is elsewhere: freeze what hangs below the lock  # V5, V52
            rv0_ = lk["rv0"] if "rv0" in lk else self.pose0.rv  # V52: the values these joints are frozen at: where the lock was switched on (the press pose for a lock set before the drag)
            for k in fz_: lock_rv[k] = rv0_[k]  # V52
            frozen |= fz_  # V52
        self.pins = pins; self.extra = {}  # V5
        if rot: self.extra["pin_rot"] = sorted(rot)  # V5
        if frozen: self.extra["frozen"] = sorted(frozen)  # V5
        if froot: self.extra["frozen_root"] = True  # V5
        self.extra_w = dict(lock_rv=lock_rv, lock_root=lock_root) if (lock_rv or lock_root is not None) else {}  # V52: for the staged solver only (the old solver freezes at the pose it is given)
        rotw_ = {j_: w_ for j_, w_ in rotw_.items() if w_ is not None}  # V53
        if rotw_ and getattr(self.solver, "uses_warm", False): self.extra_w["pin_rot_w"] = rotw_  # V53
        if (self.pin_list and any(len(p) > 2 for p in pins)) or self.extra:  # V5
            if not getattr(self.solver, "supports_locks", False): raise ValueError("this solver cannot take pins along a bone, PIN rotation or locks: use preset 'puppet' or 'press_e+'")  # V5

    def press(self, pose, drag_joint, pinned=None, key=None, pin_specs=None, locks=None, authored=True, grab=None):  # V5, V6 (item 3)
        """V6 (item 3): grab = None (the joint itself is dragged) or the offset, in the bone's own frame and in puppet units, of the point of the bone that is dragged (Rig.grab_from_world turns a scene point into it).
        The mouse target is then where that point should go; pulling it off the bone's axis turns the bone. Needs the puppet preset."""
        R = self.R; S = R.S
        pinned = self.pinned if pinned is None else pinned
        if getattr(R, "lengths_epoch", 0) != getattr(self.solver, "_v611_epoch", 0):   # V611 (R-SC): the lengths were re-read from a scaled rig since this solver last looked: its length based caches are dropped
            import scale_sync; scale_sync.drop_caches(self.solver); self.solver._v611_epoch = R.lengths_epoch; pose = Pose(S, pose.root.copy(), pose.rv.copy())
        if getattr(R, "live_lengths", False) and R.refresh_lengths() > 1e-9: pose = Pose(S, pose.root.copy(), pose.rv.copy())       # V4 (5.7): lengths read at every press
        self.grab = None if grab is None else np.asarray(grab, float).copy()  # V6 (item 3)
        if self.grab is not None and not getattr(self.solver, "uses_warm", False): raise ValueError("a grab point needs the puppet preset")  # V6 (item 3)
        self.pose0 = pose.copy(); self.pose = pose; self.ref = Reference.from_pose(pose); self.dj = drag_joint
        self.ref_pose = pose.copy(); self._warm = {}; self._rebased = False; self._t_prev = None; self.n_moves = 0; self.rounds = []; self.gaps = []        # V51: the solver's reference (pose0 stays the press for the write-back)
        self.unfollowed = []; self._goal = None; self._cum_goal = None; self._cum_it = 0; self._done = True; self._dirty = False; self._complete = True; self.n_substeps = 0; self.sub_ms = []; self._est = None; self._last_t = None; self._tight = True; self.fading = []; self._fade_frozen = False        # V52, V53, V6
        released = R.part_of(S.names[drag_joint])
        pins = []
        for pid in pinned:
            if pid == released: continue                     # the part that is dragged is released for the drag
            for jn in R.map["pins"]["parts"][pid]: pins.append((S.idx[jn], pose.P[S.idx[jn]].copy()))
        self.part_pins = pins; self.released = released  # V5
        self.pin_list = []; self.lock_list = []  # V51 (so that set_pin works before the first move too)
        self.part_rot = [S.idx[j] for j in R.map["pins"].get("orient", []) if any(S.idx[j] == q[0] for q in pins)] if getattr(self.solver, "supports_locks", False) else []      # V5: the map's orientation pins (a part pin of such a joint also holds its orientation) as pin_rot
        pl, ll = self._authored() if authored else ([], [])  # V5
        self.pin_list = [dict(joint=e["joint"], kind=e.get("kind", "loc"), along=tuple(e["along"]) if e.get("along") else None, id=e.get("id")) for e in pl] + [dict(p) for p in (pin_specs or [])]  # V5
        self.lock_list = [dict(joint=e["joint"], stop=bool(e.get("stop")), rot=bool(e.get("rot")), id=e.get("id")) for e in ll] + [dict(l) for l in (locks or [])]  # V5
        self._rebuild(); self._sig0 = self._sig()  # V5, V52
        self.items = R.plan(self.mode); self.corr = {}; self.controls = [it[0] for it in self.items]
        R.capture_base(pose, self.items, self.mode)          # V3 F1 (relative write, from the v2 review); the pose must be the rig's current pose
        self.n_moves = 0; self.iters = []
        self.home = bool(self.memory is not None and self.memory.valid(drag_joint, pose, key))
        self.magnet_w = []
        return self

    def _solve_at(self, t, deadline=None, final=True):  # V52: one solve of the staged solver at the target t, from the pose of the last one
        if not self._dirty and float(np.linalg.norm(t - self._pt(self.ref_pose))) < 1e-6 * self.R.height:   # the target is where the dragged joint is at the press and no pin or lock was switched: the press pose itself (V51: touch writes nothing)  # V52
            p = self.ref_pose.copy(); p.iters = 0; self.pose = p; self.solver.complete = True; return p  # V52
        kw = dict(self.extra); kw.update(getattr(self, "extra_w", {}))  # V52
        if self.fading:  # V53: pins that are being switched off
            kw["soft_pins"] = [(f["j"], f["pt"], f["c"], f["s"]) for f in self.fading if f["kind"] == "loc"]; kw["soft_rot"] = {f["j"]: (f["W"], f["s"]) for f in self.fading if f["kind"] == "rot"}  # V53
        p = self.solver.solve(self.pose, self.pins, ((self.dj, t) if self.grab is None else (self.dj, t, self.grab)), ref=self.ref, warm=self._warm, deadline=deadline, final=final, **kw)  # V52, V6 (item 3)
        self.pose = p; return p  # V52

    def _advance(self, budget_ms, tight=True, jump=True):  # V52, V53
        """V52: sub-steps toward self._goal along the straight line from the last solved target, at most SUB_STEP x height each (so a flick ends in the pose a slow drag ends in), until the goal is solved or
        the time budget is used up (budget None: no limit). Always at least one sub-step. A sub-step is a complete solve, so the pose after each is a valid pose on the way. tight: the solve at the goal itself
        runs to the tight tolerances (the settled pose); step() solves it loose.
        V53: (1) a sub-step on the way that the deadline cuts counts as passed (V5.2 solved the same sub-step again and again while the mouse ran away: stalls of up to 1.4 s); its iterate is the warm start of
        the next. (2) A solve at the goal that the deadline cuts keeps its iterate (shown) and continues in the next call from there. (3) `_done` (not pending) is set when the goal is solved at the loose
        tolerance; the tight solve (`tight`) is for release()."""  # V52, V53
        goal = self._goal; smax = SUB_STEP * self.R.height; t0 = time.perf_counter()  # V52
        if self.fading and not self._fade_frozen: self._fade_tick(); self._complete = False; self._tight = False  # V53: fading pins weaken once per call; the problem changed  # V6 (item 6): not after release() froze the fade
        prev = self._t_prev if self._t_prev is not None else np.array(self._pt(self.ref_pose), float); n = 0  # V52  # V53  # V6 (item 3)
        if budget_ms is not None and jump and JUMP_BUDGET > 1.0:  # V53: a mouse jump (several sub-steps away) gets a longer call, once, instead of 3 calls of 25 ms over 100 ms: up to JUMP_BUDGET x the budget
            need = int(math.ceil(float(np.linalg.norm(goal - prev)) / max(smax, 1e-12)))  # V53
            if need > 2: budget_ms = min(max(budget_ms, need * 1.2 * (self._est if self._est is not None else 0.008) * 1e3), JUMP_BUDGET * budget_ms)  # V53
        deadline = None if budget_ms is None else t0 + budget_ms * 1e-3 + 0.003  # V52
        if self._cum_goal is None or not np.array_equal(self._cum_goal, goal): self._cum_goal = goal.copy(); self._cum_it = 0  # V52: iterations spent on the solve at this goal over several budgeted calls
        while True:  # V52
            d = goal - prev; dist = float(np.linalg.norm(d))  # V52
            same = dist <= 1e-12 and self._complete and self._last_t is not None and np.array_equal(self._last_t, goal)  # V52
            if same and (self._tight or not tight): self._done = True; break   # nothing to do: the same target, already solved (a still mouse changes nothing)  # V52
            nxt = goal if dist <= smax else prev + d * (smax / dist); at_goal = bool(np.array_equal(nxt, goal))  # V52
            ts = time.perf_counter()  # V52
            p = self._solve_at(nxt, deadline, final=bool(at_goal and tight)); self.n_substeps += 1  # V52
            ok = bool(getattr(self.solver, "complete", True))  # V52
            if at_goal:  # V52: a solve at the goal that is cut by the deadline continues in the next call; after CUM_ITERS iterations in all it counts as done (a flat valley never reaches the tight tolerance)
                self._cum_it = 0 if ok else self._cum_it + int(getattr(p, "iters", 0))  # V52
                if not ok and self._cum_it >= CUM_ITERS: ok = True; self._cum_it = 0  # V52
            self._complete = ok; self._last_t = nxt.copy()  # V52
            if ok or not at_goal: prev = nxt  # V52, V53: a cut sub-step on the way counts as passed (its iterate is the next start); only a cut solve at the goal itself is continued
            if at_goal: self._tight = bool(tight and ok)  # V52
            dt = time.perf_counter() - ts; self.sub_ms.append(dt * 1e3); self._est = dt if self._est is None else 0.7 * self._est + 0.3 * dt; n += 1  # V52
            if ok and at_goal: self._done = (bool(tight) or LOOSE_DONE) and not (self.fading and not self._fade_frozen); break  # V52, V53: solved at the loose tolerance = not pending (release() runs the tight solve)
            if budget_ms is not None and (time.perf_counter() - t0 + (self._est or 0.0)) > budget_ms * 1e-3: self._done = False; break  # V52
        self._t_prev = prev  # V52

    def move(self, target):
        self.last_target = np.asarray(target, float).copy()          # V5 (c)
        # V4.1 (a touch writes nothing): a target that is where the dragged joint already is (within 1e-6 of the height) gives the press pose itself. The press pose has
        # zero cost for the solver (pins, holds and priors are all at the press pose), but the solver stops at its tolerance and returns a pose that differs from it
        # by up to 0.05 deg per joint, which was then written to the rig.
        if self.solver.start == "press" and float(np.linalg.norm(np.asarray(target, float) - self.pose0.P[self.dj])) < 1e-6 * self.R.height:   # only the forms that start every move from the press pose (not the v1 form `legacy`, which the solver studies keep measuring)
            p = self.pose0.copy(); p.iters = 0; self.pose = p; self.n_moves += 1; self.iters.append(0); return p
        if getattr(self.solver, "uses_warm", False):  # V51 (F1, F3): the solver measures everything from the reference pose and uses the previous result only as the start of its iteration
            t_ = np.asarray(target, float)  # V52
            self._goal = t_.copy(); self._tight = False if (self._last_t is None or not np.array_equal(self._last_t, self._goal)) else self._tight; self._advance(None, tight=True)  # V52: exact: every sub-step toward the target, no time limit (step() is the budgeted call)
            self.n_moves += 1; self.iters.append(self.pose.iters); return self.pose  # V52
        start = self.pose0 if self.solver.start == "press" else self.pose
        p = self.solver.solve(start, self.pins, (self.dj, np.asarray(target, float)), ref=self.ref, **self.extra)      # V5: PIN rotation, LOCK arguments (empty for the default solver)
        if self.home:
            m = self.memory; e, d = m.nearest(np.asarray(target, float))
            if e is not None:
                t = 1.0 - min(max((d - m.r_in) / (m.r_out - m.r_in), 0.0), 1.0); w = t * t * (3 - 2 * t)
                self.magnet_w.append(w)
                if w > 0: it_ = p.iters; p = blend_pose(self.R.S, p, e["pose"], w); p.iters = it_
        self.pose = p
        self.n_moves += 1; self.iters.append(p.iters)
        return self.pose

    def write_step(self, converge=None):  # V51 (F2)
        """write the pose to the rig and update. V51: with converge (default: the session's setting, on) the write and update repeat until the rig's joints are at the solver's pose (usually
        1 round on a plain rig, 2 to 5 on a rig whose controls hang under constraint driven bones); converge=False is the old single round."""  # V51
        if converge is None: converge = self.converge  # V51
        if not converge: self.rounds.append(1); return self.R.step(self.pose, self.items, self.corr)  # V51
        out = self.R.step_converged(self.pose, self.items, self.corr); self.rounds.append(self.R.last_rounds); self.gaps.append(self.R.last_gap_mm)  # V51  # V52
        if self.R.last_gap_mm > UNFOLLOW_MM:  # V52 (F9): the rounds stopped and the rig is still this far from the solver's pose (a constraint overrides a written control): say which joint and how far
            cur, _ = self.R.joint_world(); g0_ = self.R.base["gap0"] if getattr(self.R, "base", None) is not None else 0.0; dd = np.linalg.norm(cur - self.pose.P - g0_, axis=1) / self.R.K * 1e3; jx = int(np.argmax(dd))  # V52, V6 (item 7): relative to the press
            self.unfollowed.append(dict(move=self.n_moves, joint=self.R.S.names[jx], mm=round(float(dd[jx]), 2), rounds=int(self.R.last_rounds)))  # V52
        return out  # V51  # V52

    def release(self, max_ms=None):  # V53 (max_ms)
        """V53: the tight solve of the newest target, then the write-back and the fit. The solve has a time cap (max_ms, default RELEASE_CAP_MS = 250): when it is used up the best pose so far is written
        (every iterate is a valid improvement) and the result says so: result["release"] = dict(stopped_early, solve_ms, cap_ms, substeps)."""  # V53
        cap = RELEASE_CAP_MS if max_ms is None else float(max_ms); t_rel = time.perf_counter(); early = False; ns0 = self.n_substeps  # V53
        if self.fading: self._fade_frozen = True; self._complete = False; self._tight = False; self._done = False  # V6 (item 6): the rest of the fade is not dropped (V5.3 let the pin go at once: up to 287 mm jump at release): the tight solve holds the pins at the strength they have now, the pose written is the pose that was shown
        if getattr(self.solver, "uses_warm", False) and self._goal is not None and not (self.fading and FADE_RELEASE == "shown"):  # V53, V61 (item 5): a fade in progress: the shown pose is written as it is
            while self.pending or not self._tight:  # V52, V53: finish the job: every sub-step toward the newest target, then the tight solve at it
                left = cap - (time.perf_counter() - t_rel) * 1e3  # V53
                if left <= 0.0: early = True; break  # V53
                self._advance(left, tight=True, jump=False)  # V53
                if not self.pending and self._tight: break  # V53
                if self.pending and (time.perf_counter() - t_rel) * 1e3 >= cap: early = True; break  # V53
        solve_ms = (time.perf_counter() - t_rel) * 1e3  # V53
        fr = self.R.fit(self.pose, self.mode, items=self.items, corr=self.corr)
        # V5 (c): put back what changed by less than the tolerance; a press that did not move writes and keys nothing
        tgt = getattr(self, "last_target", None)  # V5
        travel = float(np.linalg.norm(np.asarray(tgt, float) - self._pt(self.pose0))) / self.R.K * 1e3 / self.R.tscale_world if tgt is not None else 0.0  # V5; V51 (F13): in mm of a 1.75 m character, so the touch rule scales with the character
        st = self.R.settle(travel); fr["session"] = dict(st, overridden=sorted(self.R.overridden), dragged_target_travel_mm=travel)  # V5
        fr["overridden"] = sorted(self.R.overridden)  # V5
        worst = {}  # V52 (F9): the joints the rig could not follow: worst gap per joint over the drag
        for u in self.unfollowed: worst[u["joint"]] = max(worst.get(u["joint"], 0.0), u["mm"])  # V52
        fr["unfollowed"] = [dict(joint=j_, mm=m_) for j_, m_ in sorted(worst.items(), key=lambda kv: -kv[1])]; fr["session"]["unfollowed"] = fr["unfollowed"]; fr["substeps"] = self.n_substeps  # V52
        fr["release"] = dict(stopped_early=bool(early), solve_ms=round(solve_ms, 1), cap_ms=cap, substeps=self.n_substeps - ns0); fr["session"]["release"] = fr["release"]  # V53
        pf = {c: self.R.base["chan0"][c] for c in self.R.base["chan0"]} if self.R.base is not None else {}  # V5
        self.R.clear_base()                                   # V3 F1 (relative write, from the v2 review)
        self.R.pending_key_filter = (set(getattr(self.R, 'changed', set())), bpy.context.scene.frame_current, pf)   # V4.1; V5 (d): the press values for the bracket keys
        self.key_end = self.R.state_key(self.controls)
        if self.memory is not None: self.memory.commit(self.dj, self, self.key_end)
        return fr


def solve_drag(R, solver, sc, pose0=None, collect=False, mode="fk"):
    """solver only (no rig): the whole scenario as one drag. returns final pose, pins, ms per move, poses"""
    pose = pose0 if pose0 is not None else R.rest_pose()
    sess = DragSession(R, solver, mode, pinned=sc["pinned"]).press(pose, sc["drag_joint"])
    ms = []; poses = []
    for k in range(len(sc["targets"])):
        t0 = time.perf_counter(); sess.move(sc["targets"][k]); ms.append((time.perf_counter() - t0) * 1e3)
        if collect: poses.append(sess.pose)
    return sess.pose, sess.pins, ms, poses


def solver_report(R, pose, pins, sc, ref=None):
    S = R.S
    pin_err = [float(np.linalg.norm(pose.P[j] - p) * 1e3) for j, p in pins]
    ref_W = ref.W if ref is not None else np.tile(I3, (S.N, 1, 1))
    pinned_j = set(j for j, _ in pins)
    foot_rot = [rot_angle_deg(ref_W[S.idx[jn]], pose.W[S.idx[jn]]) for jn in R.map["pins"].get("orient", []) if S.idx[jn] in pinned_j]
    return dict(drag_miss_mm=float(np.linalg.norm(pose.P[sc["drag_joint"]] - sc["targets"][-1]) * 1e3), pin_err_mm_max=max(pin_err) if pin_err else 0.0,
                pinned_orient_change_deg_max=max(foot_rot) if foot_rot else 0.0, iters=pose.iters)


# ==============================================================================================
class SkinProbe:
    """R5. The rig's meshes skinned with their own vertex weights, but with the puppet joints as the bones (linear blend skinning).
    Compared with the mesh the rig really deforms to. The weights of the deform bones the map lists in mesh_follow are summed per joint."""
    def __init__(self, R, mesh_names=None):
        self.R = R; S = R.S; self.items = []
        bones = list(R.map["mesh_follow"].keys()); bi = {b: i for i, b in enumerate(bones)}
        jidx = np.array([S.idx[R.map["mesh_follow"][b]] for b in bones])
        for mn in (mesh_names or R.map["meshes"]):
            ob = bpy.data.objects[mn]; me = ob.data; nv = len(me.vertices)
            gname = {g.index: g.name for g in ob.vertex_groups}
            Wt = np.zeros((nv, len(bones))); unlisted = np.zeros(nv)
            for v in me.vertices:
                for g in v.groups:
                    nm = gname[g.group]
                    if nm in bi: Wt[v.index, bi[nm]] += g.weight
                    else: unlisted[v.index] += g.weight
            s = Wt.sum(1); ok = s > 1e-9
            Wj = np.zeros((nv, S.N))
            for k, j in enumerate(jidx): Wj[:, j] += Wt[:, k]
            Wj[ok] /= s[ok, None]
            dom = np.where(ok, Wj.argmax(1), -1)
            self.items.append(dict(ob=ob, Wj=Wj, ok=ok, dom=dom, unlisted=float(unlisted.sum() / max(1.0, Wt.sum() + unlisted.sum())), Mo=M4(ob.matrix_world)))

    def coords(self):
        dg = bpy.context.evaluated_depsgraph_get(); out = []
        for it in self.items:
            ev = it["ob"].evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
            co = a.reshape(-1, 3).astype(float); Mo = it["Mo"]
            out.append((co @ Mo[:3, :3].T + Mo[:3, 3]) * self.R.K)
        return out

    def set_rest(self): self.x0 = self.coords()

    def skinned(self, pose):
        S = self.R.S; out = []
        for it, x0 in zip(self.items, self.x0):
            Wj = pose.W; Pj = pose.P
            # y = sum_j w_vj ( W_j (x - P0_j) + P_j ) = sum_j w_vj W_j x + sum_j w_vj (P_j - W_j P0_j)
            Mx = np.einsum("vj,jab->vab", it["Wj"], Wj)
            Tj = Pj - np.einsum("jab,jb->ja", Wj, S.P0)
            y = np.einsum("vab,vb->va", Mx, x0) + it["Wj"] @ Tj
            y[~it["ok"]] = x0[~it["ok"]]
            out.append(y)
        return out

    def measure(self, pose, x=None):
        """puppet-skinned mesh vs the rig's evaluated mesh (mm): max, p95, median, and the worst regions (joint names)"""
        S = self.R.S; xs = x if x is not None else self.coords(); ys = self.skinned(pose)
        d = np.concatenate([np.linalg.norm(y - xx, axis=1)[it["ok"]] for it, y, xx in zip(self.items, ys, xs)]) * 1e3
        by = {}
        for it, y, xx in zip(self.items, ys, xs):
            e = np.linalg.norm(y - xx, axis=1) * 1e3
            for j in set(it["dom"][it["dom"] >= 0].tolist()):
                mk = (it["dom"] == j) & it["ok"]
                if mk.any(): by[S.names[j]] = max(by.get(S.names[j], 0.0), float(e[mk].max()))
        top = sorted(by.items(), key=lambda kv: -kv[1])[:4]
        return dict(max=float(d.max()), p95=float(np.percentile(d, 95)), median=float(np.median(d)), worst_regions=[(k, round(v, 1)) for k, v in top])

    @staticmethod
    def displacement(a, b): return np.concatenate([np.linalg.norm(x - y, axis=1) for x, y in zip(a, b)]) * 1e3


def bake_dense_mesh(ob, levels):
    """R6. Replace the object's mesh by a baked plain mesh (subdivision applied, vertex weights kept) with only the Armature modifier.
    In memory only. Returns (new mesh, old mesh, removed modifiers, vertex count). The caller restores with restore_mesh()."""
    dg = bpy.context.evaluated_depsgraph_get()
    old = ob.data; removed = []
    arm_mods = [m for m in ob.modifiers if m.type == 'ARMATURE']
    saved_show = [(m, m.show_viewport) for m in ob.modifiers]
    for m in ob.modifiers:
        if m.type == 'ARMATURE': m.show_viewport = False
        elif m.type == 'SUBSURF': m.show_viewport = False
    sub = ob.modifiers.new("V2_SUBSURF", 'SUBSURF'); sub.levels = levels; sub.render_levels = levels
    try: ob.modifiers.move(len(ob.modifiers) - 1, 0)
    except Exception:
        with bpy.context.temp_override(object=ob, active_object=ob):
            bpy.ops.object.modifier_move_to_index(modifier=sub.name, index=0)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.remove(sub)
    for m, sv in saved_show:
        try: m.show_viewport = sv
        except Exception: pass
    for m in list(ob.modifiers):
        if m.type != 'ARMATURE': removed.append((m.name, m.type)); ob.modifiers.remove(m)
    for m in ob.modifiers:
        if m.type == 'ARMATURE': m.show_viewport = True
    ob.data = new
    return new, old, removed, len(new.vertices)


def twist_swing_deg(Rdiff, axis):
    """split a rotation into twist about `axis` and swing (degrees)"""
    import mathutils
    Q = Matrix(Rdiff.tolist()).to_quaternion(); a = Vector(axis).normalized()
    proj = a * Vector(Q[1:]).dot(a)
    tw = mathutils.Quaternion((Q[0], proj.x, proj.y, proj.z))
    if tw.magnitude < 1e-12: return 0.0, math.degrees(Q.angle)
    tw.normalize(); sw = Q @ tw.inverted()
    t = math.degrees(tw.angle); t = min(t, 360 - t); s = math.degrees(sw.angle); s = min(s, 360 - s)
    return t, s
