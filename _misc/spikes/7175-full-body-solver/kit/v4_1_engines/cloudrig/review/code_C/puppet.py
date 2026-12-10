"""Puppet mode test library, version 4.1 (v4 plus: a touch writes nothing, axis-angle continuity, quaternion length kept; marked "V4.1").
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

HERE = os.path.dirname(os.path.abspath(__file__))
SOLVER = os.path.join(HERE, "solver")
if SOLVER not in sys.path: sys.path.insert(0, SOLVER)
from skel_gen import SkelGen, Pose, exp_b, log_b, unit, rot_angle_deg, I3
from solve_gen import PuppetSolver, Reference, PRESETS

DEFAULTS = dict(w_pin=3000.0, w_drag=30.0, orient_w=3000.0, mu=0.003, max_iter=15)
DEFAULT_PRESET = "press_e"   # chosen in the drift study, see PUPPET_REPORT_V2.md

PARENT_LIKE = {"CHILD_OF", "ARMATURE", "COPY_TRANSFORMS", "COPY_LOCATION", "COPY_ROTATION"}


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
        self.base = None                                      # V3 F1 (relative write, from the v2 review)
        self.changed = set(); self.pending_key_filter = None   # V4.1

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
        height = float((P @ up).max() - (P @ up).min())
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
                    # drag fail (hips drag with both feet pinned moved 1.9 mm of 89 mm). Found while correcting the Rigify knee axis, see PUPPET_REPORT_V3.md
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
        # starts where a control changes a segment length, and it makes starts where an unwritten tweak control moves a joint worse (PUPPET_REPORT_V4.md)
        self.live_lengths = bool(self.map.get("live_lengths", False)) if "PUPPET_LIVE_LENGTHS" not in os.environ else os.environ["PUPPET_LIVE_LENGTHS"] != "0"
        self.bone2j = {b: idx[j] for b, j in m.get("mesh_follow", {}).items()}
        self.height = float((self.S.P0 @ up).max() - (self.S.P0 @ up).min())
        sz = m["size"]; root = self.S.idx[sz["root"]]
        self.scale = float((self.S.P0[root] @ up - min(self.S.P0[self.S.idx[g]] @ up for g in sz["ground"])) / sz["ratio"])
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
    def make_solver(self, preset=None, **kw):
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

    def rest_pose(self): return Pose(self.S)

    def refresh_lengths(self, P=None):
        """V4 (5.7): read the segment lengths from the rig as it is now (the distance between a puppet joint and its parent, from the read bones), and set
        the puppet's offsets to the rest direction times that length. Direction is not changed. Returns the largest relative change (0 if nothing)."""
        S = self.S; worst = 0.0
        if P is None: P, _ = self.joint_world()
        for i in range(1, S.N):
            p = int(S.parent[i]); d0 = float(np.linalg.norm(S.off0[i]))
            if d0 < 1e-4 * self.height: continue
            r = float(np.clip(np.linalg.norm(P[i] - P[p]) / d0, 0.5, 2.0))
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

    def read_pose(self, clamp=True):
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
        if self.has_cons[name]:
            st["stale"] = True; return M4(self.pb[name].matrix)
        par = self.bones[name].parent; local = M4(self.pb[name].matrix_basis)
        if par is None: return self.R4[name] @ local
        return self.predicted(par.name, M_t, st) @ np.linalg.inv(self.R4[par.name]) @ self.R4[name] @ local

    def _constraint_effect(self, c):
        """C such that the evaluated matrix M = C @ P, with P the matrix before the constraints (parent chain and own basis), from the last
        update. None when the control has no parent-like constraint. Also returns the tracked target bone (written earlier in this call)."""
        pbn = self.pb[c]
        cons = [k for k in pbn.constraints if k.type in PARENT_LIKE and not k.mute and k.influence > 0]
        if not cons: return None, None
        Bb = M4(pbn.matrix_basis); par = self.bones[c].parent
        if par is None: Mp = self.R4[c]
        else: Mp = M4(self.pb[par.name].matrix) @ np.linalg.inv(self.R4[par.name]) @ self.R4[c]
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

    def plan(self, mode):
        """list of write items for a mode: (control, kind, joint, extra) sorted by dependency depth. mode: 'fk'|'ik'|'keep'|dict limb->mode"""
        m = self.map; S = self.S; items = []; modes = self.resolve_modes(mode); limb_of = {}
        for ln, lm in self.limbs.items():
            for j in lm["joints"]: limb_of[j] = ln
        for j, e in m["fk"].items():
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
        if tr: items.append((tr["control"], "translate", tr["anchor"], 1.0))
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
    flip_base = os.environ.get("PUPPET_FLIP_BASE", "virtual")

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
        Cb = {c: self._constraint_effect(c) for c, kind, j, gain in items if self.has_cons[c] and any(k.type == 'COPY_TRANSFORMS' and not k.mute and k.influence > 0 for k in self.pb[c].constraints)}   # REVIEW PATCH C
        self.base = dict(pose=pose.copy(), M=M, B=Bb, flipped=flipped, anchor_off=off, C=Cb)
        self.changed = set(); self.pending_key_filter = None          # V4.1: controls whose channels this session really wrote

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
        S = self.S; st = dict(stale=False); M_t = {}; corr = corr if corr is not None else {}; constrained = []
        B0 = getattr(self, "base", None); wrote = set()
        for c, kind, j, gain in items:
            rel = B0 is not None and c in B0["M"]                 # V4: a gain other than 1 and a flipped limb are relative too
            if rel:
                R0 = B0["M"][c][:3, :3]; R0 = R0 / np.maximum(np.linalg.norm(R0, axis=0), 1e-12); h0 = B0["M"][c][:3, 3]
            par = self.bones[c].parent
            Cm, tgt = self._constraint_effect(c) if (self.has_cons[c] and self.use_constraint_effect) else (None, None)
            if B0 is not None and c in B0.get("C", {}): Cm, tgt = B0["C"][c]          # REVIEW PATCH C: C taken at press, not after the last update
            if par is None: base = self.R4[c].copy()
            else: base = self.predicted(par.name, M_t, st) @ np.linalg.inv(self.R4[par.name]) @ self.R4[c]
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
                        head_t = tgt_p + Wd @ (h0 - j0)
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
            if rel and os.environ.get("PUPPET_NIL", "1") != "0" and c not in B0["flipped"] and self._nil_change(c, kind, j, pose, B0, corr, Wd if kind in ("rot", "ik_target") else None, tgt, wrote, Cm):
                M_t[c] = M4(self.pb[c].matrix); continue
            wrote.add(c)
            B = np.eye(4)
            Rl = Rkeep if Rkeep is not None else rb.T @ Ra
            if abs(gain - 1.0) > 1e-9 and kind == "rot":
                Lp = B0["B"].get(c) if rel else None                                    # V4 (5.6): scale the change since press, or the whole rotation if there is no press basis
                Rl = (Lp @ self._scale_rot(Lp.T @ Rl, gain)) if Lp is not None else self._scale_rot(Rl, gain)
                Ra = rb @ Rl                                                            # V4 (5.6): children are predicted from what is really written
            B[:3, :3] = Rl
            rl = rb if self.bones[c].use_local_location else rb @ self.R3[c].T
            if head_t is not None: B[:3, 3] = rl.T @ (head_t - base[:3, 3])
            else: B[:3, 3] = np.array(self.pb[c].location)                              # V4 (5.1): a control written by rotation keeps its location
            if kind == "translate" and c in corr: B[:3, 3] = B[:3, 3] + corr[c]
            # V4.1 (touch writes nothing): if the solved basis equals the one the control has (rotation within 2e-5 rad, location within 2e-6 m) the channel
            # is left alone: no rewrite, no change of Euler turns, quaternion length or axis-angle, and no key later (key_controls keys only written controls)
            if os.environ.get("PUPPET_SAMEB", "1") == "0" or not self._same_basis(c, B):
                self._set_basis(c, B); self.changed.add(c)
            Mc = np.eye(4); Mc[:3, :3] = Ra; Mc[:3, 3] = base[:3, 3] + rl @ B[:3, 3]
            M_t[c] = Mc
        self.last_M_t = M_t
        st["written"] = [it[0] for it in items]; st["constrained"] = constrained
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

    def _same_basis(self, name, B, ang_tol=2e-5, loc_tol=2e-6):
        """V4.1: is B (basis rotation and location) the control's present basis, within the tolerances"""
        p = self.pb[name]; cur = self._basis_rot(name); Rn_ = B[:3, :3] / np.maximum(np.linalg.norm(B[:3, :3], axis=0), 1e-12)
        ang = float(np.linalg.norm(cur.T @ Rn_ - np.eye(3)))          # Frobenius distance to the identity (about 1.4 times the angle); the trace of a scaled matrix would hide a difference
        return ang < 1.5 * ang_tol and float(np.linalg.norm(B[:3, 3] - np.array(p.location))) < loc_tol

    def _set_basis(self, name, B):
        """set location and rotation of a control from a basis matrix. V4 (5.3): the rotation is written continuous with the value the control has now
        (Euler: the equivalent angles nearest to the current ones; quaternion: the sign with a positive dot product with the current one)."""
        p = self.pb[name]; m = Matrix(B.tolist())
        p.location = m.to_translation(); q = m.to_quaternion()
        if p.rotation_mode == 'QUATERNION':
            cur = p.rotation_quaternion
            if q.dot(cur) < 0: q.negate()
            L = cur.magnitude
            if 0.2 < L < 5.0: q = q * L          # V4.1: keep the length the channel has (a curve between keys can have length below 1)
            p.rotation_quaternion = q
        elif p.rotation_mode == 'AXIS_ANGLE':
            a, ang = q.to_axis_angle(); cur = p.rotation_axis_angle
            if a.dot(Vector(cur[1:])) < 0: a = -a; ang = -ang
            ang += 2 * math.pi * round((cur[0] - ang) / (2 * math.pi))     # V4.1: the turn nearest to the current angle (a key at 240 deg stays 240, not -120)
            p.rotation_axis_angle = (ang, *a)
        else: p.rotation_euler = q.to_euler(p.rotation_mode, p.rotation_euler)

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
        if tr:
            r = self.translate_residual(pose); corr[tr["control"]] = corr.get(tr["control"], np.zeros(3)) + r
        return t1 - t0, u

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
        tr = self.map.get("translate"); tc = tr["control"] if tr else None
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
        self.pending_key_filter = None
        for c in controls:
            p = self.pb[c]
            rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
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
    def __init__(self, R, solver, mode="keep", pinned=None, memory=None):
        self.R = R; self.solver = solver; self.mode = mode; self.memory = memory
        self.pinned = list(R.map["pins"]["default"]) if pinned is None else list(pinned)

    def press(self, pose, drag_joint, pinned=None, key=None):
        R = self.R; S = R.S
        pinned = self.pinned if pinned is None else pinned
        if getattr(R, "live_lengths", False) and R.refresh_lengths() > 1e-9: pose = Pose(S, pose.root.copy(), pose.rv.copy())       # V4 (5.7): lengths read at every press
        self.pose0 = pose.copy(); self.pose = pose; self.ref = Reference.from_pose(pose); self.dj = drag_joint
        released = R.part_of(S.names[drag_joint])
        pins = []
        for pid in pinned:
            if pid == released: continue                     # the part that is dragged is released for the drag
            for jn in R.map["pins"]["parts"][pid]: pins.append((S.idx[jn], pose.P[S.idx[jn]].copy()))
        self.pins = pins; self.released = released
        self.items = R.plan(self.mode); self.corr = {}; self.controls = [it[0] for it in self.items]
        R.capture_base(pose, self.items, self.mode)          # V3 F1 (relative write, from the v2 review); the pose must be the rig's current pose
        self.n_moves = 0; self.iters = []
        self.home = bool(self.memory is not None and self.memory.valid(drag_joint, pose, key))
        self.magnet_w = []
        return self

    def move(self, target):
        # V4.1 (a touch writes nothing): a target that is where the dragged joint already is (within 1e-6 of the height) gives the press pose itself. The press pose has
        # zero cost for the solver (pins, holds and priors are all at the press pose), but the solver stops at its tolerance and returns a pose that differs from it
        # by up to 0.05 deg per joint, which was then written to the rig.
        if self.solver.start == "press" and float(np.linalg.norm(np.asarray(target, float) - self.pose0.P[self.dj])) < 1e-6 * self.R.height:   # only the forms that start every move from the press pose (not the v1 form `legacy`, which the solver studies keep measuring)
            p = self.pose0.copy(); p.iters = 0; self.pose = p; self.n_moves += 1; self.iters.append(0); return p
        start = self.pose0 if self.solver.start == "press" else self.pose
        p = self.solver.solve(start, self.pins, (self.dj, np.asarray(target, float)), ref=self.ref)
        if self.home:
            m = self.memory; e, d = m.nearest(np.asarray(target, float))
            if e is not None:
                t = 1.0 - min(max((d - m.r_in) / (m.r_out - m.r_in), 0.0), 1.0); w = t * t * (3 - 2 * t)
                self.magnet_w.append(w)
                if w > 0: it_ = p.iters; p = blend_pose(self.R.S, p, e["pose"], w); p.iters = it_
        self.pose = p
        self.n_moves += 1; self.iters.append(p.iters)
        return self.pose

    def write_step(self): return self.R.step(self.pose, self.items, self.corr)

    def release(self):
        fr = self.R.fit(self.pose, self.mode, items=self.items, corr=self.corr)
        self.R.clear_base()                                   # V3 F1 (relative write, from the v2 review)
        self.R.pending_key_filter = (set(getattr(self.R, 'changed', set())), bpy.context.scene.frame_current)   # V4.1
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
