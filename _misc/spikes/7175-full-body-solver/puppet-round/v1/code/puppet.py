"""Puppet mode test library. Generic: no rig bone names. Everything rig specific comes from the rig map (JSON).
Runs inside Bforartists (bpy). The solver comes unmodified from ./solver (copies of the 7175 spike code).

Pieces
  Rig        : loads the map, builds the puppet skeleton (solver Skel2) from the rig's rest pose, state helpers
  Writer     : puppet pose -> rig controls (FK or IK limbs), dependency ordered, stale parent frames re-read each update
  fit()      : write + depsgraph update, repeated until the deform joints stop moving
  read_pose(): rig -> puppet pose (the read direction)
  MeshProbe  : mesh vertices of the rig against a rigid-per-joint prediction from a puppet pose
"""
import os, sys, json, math, time
import numpy as np
import bpy
from mathutils import Matrix, Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
SOLVER = os.path.join(HERE, "solver")
if SOLVER not in sys.path: sys.path.insert(0, SOLVER)
from skel import Skel, Pose, unit, frame, swing, exp_b, log_b, I3
from skel2 import Skel2
from solver_as import M2DLS2AS
from drags_gen import character_frame

SIDES = "LR"
ORDER = [("hips", None), ("spine1", "hips"), ("spine2", "spine1"), ("spine3", "spine2"), ("neck", "spine3"), ("head", "neck"), ("head_end", "head")]
for _s in SIDES:
    ORDER += [("clav_" + _s, "spine3"), ("uarm_" + _s, "clav_" + _s), ("farm_" + _s, "uarm_" + _s), ("hand_" + _s, "farm_" + _s), ("hand_end_" + _s, "hand_" + _s),
              ("thigh_" + _s, "hips"), ("shin_" + _s, "thigh_" + _s), ("foot_" + _s, "shin_" + _s), ("toe_" + _s, "foot_" + _s), ("toe_end_" + _s, "toe_" + _s)]
VOC = [o[0] for o in ORDER]

# recommended defaults of the settings study (7175 part 4), see SETTINGS_FINDINGS.md
DEFAULTS = dict(w_pin=3000.0, w_drag=30.0, orient_w=3000.0, ankle_dorsi=50.0, limits="anat_ankle")

def M4(m): return np.array(m, dtype=float)

def dumpj(path, obj):
    def conv(o):
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, (np.bool_,)): return bool(o)
        return str(o)
    with open(path, "w") as f: json.dump(obj, f, indent=1, default=conv)

def rot_angle_deg(Ra, Rb):
    R = Ra.T @ Rb
    c = (np.trace(R) - 1.0) / 2.0
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))

def stat(a):
    a = np.asarray(a, float)
    if a.size == 0: return {}
    return dict(max=float(a.max()), median=float(np.median(a)), mean=float(a.mean()), p95=float(np.percentile(a, 95)), n=int(a.size))

# ----------------------------------------------------------------------------------------------
class Rig:
    def __init__(self, map_path, tmp_dir):
        self.map = json.load(open(map_path))
        self.ob = bpy.data.objects[self.map["armature"]]
        self.pb = self.ob.pose.bones; self.bones = self.ob.data.bones
        self.vl = bpy.context.view_layer
        self.tmp_dir = tmp_dir; os.makedirs(tmp_dir, exist_ok=True)
        self.Mw = M4(self.ob.matrix_world); self.Minv = np.linalg.inv(self.Mw)
        sc = np.cbrt(abs(np.linalg.det(self.Mw[:3, :3]))); self.Rn = self.Mw[:3, :3] / sc
        self.R4 = {b.name: M4(b.matrix_local) for b in self.bones}
        self.R3 = {n: m[:3, :3] for n, m in self.R4.items()}
        self.switches = []     # (bone, prop) of every limb switch and pole enable
        for lm in self.map["limbs"].values():
            self.switches.append((lm["switch"]["bone"], lm["switch"]["prop"]))
            self.switches.append((lm["ik"]["pole"]["enable"]["bone"], lm["ik"]["pole"]["enable"]["prop"]))
        self.reset_pose()
        self._build_skeleton()
        self.depth = self._dep_depth()
        self.has_cons = {b.name: len(self.pb[b.name].constraints) > 0 for b in self.bones}
        self.height = float(self.S.P0[:, 2].max() - self.S.P0[:, 2].min())
        self.scale = (self.S.P0[0][2] - min(self.S.P0[self.S.idx["foot_L"]][2], self.S.P0[self.S.idx["foot_R"]][2])) / 0.925

    def rebind(self):
        """re-fetch the Blender data after an undo or a file load (the old references are dead then)"""
        self.ob = bpy.data.objects[self.map["armature"]]
        self.pb = self.ob.pose.bones; self.bones = self.ob.data.bones; self.vl = bpy.context.view_layer
        self.Mw = M4(self.ob.matrix_world); self.Minv = np.linalg.inv(self.Mw)

    # ---- state
    def reset_pose(self, mode="ik"):
        for p in self.pb:
            p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
        self.set_mode(mode)
        self.vl.update()

    def set_mode(self, mode):
        """mode 'fk' or 'ik': the limb switch values (the pole enable is on only in ik mode)"""
        for lm in self.map["limbs"].values():
            sw = lm["switch"]; pe = lm["ik"]["pole"]["enable"]
            self.setprop(sw["bone"], sw["prop"], sw["fk"] if mode == "fk" else sw["ik"])
            self.setprop(pe["bone"], pe["prop"], pe["on"] if mode == "ik" else pe["off"])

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

    def setprop(self, bone, prop, val):
        cur = self.pb[bone][prop]
        self.pb[bone][prop] = type(cur)(val) if isinstance(cur, (bool, int, float)) else val

    def _dep_depth(self):
        memo = {}
        def d(n, stack=()):
            if n in memo: return memo[n]
            if n in stack: return 0
            b = self.bones[n]; best = 0
            if b.parent: best = d(b.parent.name, stack + (n,)) + 1
            for c in self.pb[n].constraints:
                t = getattr(c, "target", None); st = getattr(c, "subtarget", "")
                if t == self.ob and st and st in self.bones and not c.mute and c.type != 'IK':
                    best = max(best, d(st, stack + (n,)) + 1)
            memo[n] = best; return best
        for b in self.bones: d(b.name)
        return memo

    # ---- skeleton from the map (same construction as the 7175 writer's build_skeleton, driven by the map)
    def _build_skeleton(self):
        J = self.map["joints"]; bones = self.bones
        names = VOC; idx = {n: i for i, n in enumerate(names)}
        P, org, ends, parent, Q = [], [], [], [], []
        for n, par in ORDER:
            e = J[n]; b = bones[e["bone"]]
            h = np.array(b.head_local if e["end"] == "head" else b.tail_local)
            P.append(self.Mw[:3, :3] @ h + self.Mw[:3, 3]); org.append(e["bone"]); ends.append(e["end"]); parent.append(idx[par] if par else -1)
        P = np.array(P)
        fwd0 = np.zeros(3)
        for s in SIDES:
            d = P[idx["toe_end_" + s]] - P[idx["foot_" + s]]; d[2] = 0; fwd0 += d
        fwd0 = fwd0 / (np.linalg.norm(fwd0) + 1e-12); lat0 = np.cross(np.array([0, 0, 1.0]), fwd0)
        for i, n in enumerate(names):
            b = bones[org[i]]
            hd = self.Mw[:3, :3] @ np.array(b.head_local); tl = self.Mw[:3, :3] @ np.array(b.tail_local)
            y = tl - hd; y = y / (np.linalg.norm(y) + 1e-12)
            ref = lat0 if abs(y @ lat0) < 0.85 else np.array([0, 0, 1.0])
            x = ref - (ref @ y) * y; x = x / np.linalg.norm(x); z = np.cross(x, y)
            Q.append(np.stack([x, y, z], 1))
        height = P[:, 2].max() - P[:, 2].min()
        K = 1.0 if 1.0 <= height <= 2.6 else 1.75 / height
        P = P * K
        fwd = fwd0
        hinge = {}
        for s in SIDES:
            for a, b, c in (("uarm_", "farm_", "hand_"), ("thigh_", "shin_", "foot_")):
                pa, pb_, pc = P[idx[a + s]], P[idx[b + s]], P[idx[c + s]]
                d1, d2 = pb_ - pa, pc - pb_
                cr = np.cross(d1, d2); sn = np.linalg.norm(cr) / (np.linalg.norm(d1) * np.linalg.norm(d2) + 1e-12)
                bonex = Q[idx[b + s]][:, 0]
                if sn > 0.10: nrm = cr / np.linalg.norm(cr)
                else:
                    dd = pc - pa; nrm = np.cross(dd / np.linalg.norm(dd), fwd); nrm = nrm / (np.linalg.norm(nrm) + 1e-12)
                nrm = nrm * (np.sign(nrm @ bonex) if abs(nrm @ bonex) > 1e-6 else 1.0)
                hinge[a + s] = nrm.tolist(); hinge[b + s] = nrm.tolist()
            hinge["toe_" + s] = Q[idx["toe_" + s]][:, 0].tolist()
        path = os.path.join(self.tmp_dir, "puppet_skeleton.json")
        json.dump(dict(names=names, parent=parent, P=P.tolist(), Q=[q.tolist() for q in Q], ctrlQ=[None] * len(names), org=org, ctrl=[None] * len(names), hinge=hinge), open(path, "w"))
        self.K = K
        self.S = Skel2(path, locked=[], mode=DEFAULTS["limits"], ankle_dorsi=DEFAULTS["ankle_dorsi"])
        self.org = org; self.ends = ends
        # deform bone -> joint for the mesh
        self.bone2j = {b: idx[j] for b, j in self.map["mesh_follow"].items()}

    # ---- solver
    def make_solver(self, **kw):
        a = dict(scheme="soft", w_pin=DEFAULTS["w_pin"], w_drag=DEFAULTS["w_drag"], orient_w=DEFAULTS["orient_w"])
        a.update(kw)
        return M2DLS2AS(self.S, vec=True, drag_clamp=0.10 * self.scale, **a)

    def rest_pose(self): return Pose(self.S)

    def pins_at(self, pose, pinned=None):
        """pins (joint, position) for the pinned parts (default: the map's default pins), taken at the pose's current positions"""
        pinned = self.map["pins"]["default"] if pinned is None else pinned
        out = []
        for pid in pinned:
            for jn in self.map["pins"]["parts"][pid]: out.append((self.S.idx[jn], pose.P[self.S.idx[jn]].copy()))
        return out

    # ---- reading the rig
    def joint_world(self):
        """(P (N,3) world positions of the deform bone ends the joints stand for, D (N,3,3) world rotation deltas of those bones)"""
        S = self.S; P = np.zeros((S.N, 3)); D = np.zeros((S.N, 3, 3))
        for i in range(S.N):
            pbn = self.pb[self.org[i]]
            h = np.array(pbn.head if self.ends[i] == "head" else pbn.tail)
            P[i] = (self.Mw[:3, :3] @ h + self.Mw[:3, 3]) * self.K
            M = np.array(pbn.matrix)[:3, :3]
            cols = M / np.maximum(np.linalg.norm(M, axis=0), 1e-12)
            Da = cols @ self.R3[self.org[i]].T
            D[i] = self.Rn @ Da @ self.Rn.T
        return P, D

    def read_pose(self, clamp=True):
        """rig -> puppet pose. Joint rotations from the deform bones (world delta from rest), root = the first joint's position."""
        P, D = self.joint_world(); S = self.S
        W = D.copy()
        for i in range(S.N):
            if S.is_end[i]: W[i] = W[S.parent[i]]
        rv = S.local_from_world(W)
        mask = np.zeros(S.N, bool); mask[S.dof_joints] = True; rv[~mask] = 0
        if clamp: rv = S.clamp(rv)      # the solver can only hold poses its joints can make: hinge off-axis parts and limit overshoot are dropped
        pose = Pose(S, P[0].copy(), rv)
        return pose, P, D

    # ---- the writer
    def predicted(self, name, M_t, st):
        if name in M_t: return M_t[name]
        if self.has_cons[name]:
            st["stale"] = True; return M4(self.pb[name].matrix)
        par = self.bones[name].parent; local = M4(self.pb[name].matrix_basis)
        if par is None: return self.R4[name] @ local
        return self.predicted(par.name, M_t, st) @ np.linalg.inv(self.R4[par.name]) @ self.R4[name] @ local

    def plan(self, mode):
        """list of write items for a mode: (control, kind, joint, extra) sorted by dependency depth"""
        m = self.map; S = self.S; items = []; limb_joints = {}
        for ln, lm in m["limbs"].items():
            for j in lm["joints"]: limb_joints[j] = ln
        for j, e in m["fk"].items():
            if mode == "ik" and j in limb_joints:
                lm = m["limbs"][limb_joints[j]]
                ex = lm["ik"]["extra"].get(j)
                if ex: items.append((ex["control"], "rot", j, ex.get("gain", 1.0)))
                continue
            items.append((e["control"], "rot", j, e.get("gain", 1.0)))
        if mode == "ik":
            for ln, lm in m["limbs"].items():
                t = lm["ik"]["target"]; items.append((t["control"], "ik_target", t["joint"], 1.0))
                pl = lm["ik"]["pole"]; items.append((pl["control"], "pole", ln, 1.0))
        tr = m.get("translate")
        if tr: items.append((tr["control"], "translate", tr["anchor"], 1.0))
        items.sort(key=lambda it: self.depth[it[0]])
        return items

    def pole_pos(self, pose, ln):
        """pole target (armature space) for a limb: the rest offset of the pole from the middle joint, carried in the limb's bend frame"""
        S = self.S; lm = self.map["limbs"][ln]; r, mi, e = [S.idx[j] for j in lm["joints"][:3]]
        ctrl = lm["ik"]["pole"]["control"]
        if not hasattr(self, "_pole_rest"): self._pole_rest = {}
        if ln not in self._pole_rest:
            P0 = S.P0
            def frm(P, Wf=None):
                a = unit(P[e] - P[r]); pr = P[mi] - (P[r] + ((P[mi] - P[r]) @ a) * a); n = np.linalg.norm(pr)
                return a, pr, n
            a0, pr0, n0_ = frm(P0)
            hp = M4(self.pb[ctrl].bone.head_local) if False else np.array(self.bones[ctrl].head_local)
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

    def write(self, pose, items, corr=None, mode_keys=True):
        """write the pose to the controls. Returns dict(stale=bool, written=[controls])"""
        S = self.S; st = dict(stale=False); M_t = {}; corr = corr if corr is not None else {}
        for c, kind, j, gain in items:
            par = self.bones[c].parent
            base = self.R4[c] if par is None else self.predicted(par.name, M_t, st) @ np.linalg.inv(self.R4[par.name]) @ self.R4[c]
            rb = base[:3, :3]
            head_t = None
            if kind in ("rot", "ik_target"):
                Wj = pose.W[S.idx[j]]
                Ra = self.Rn.T @ Wj @ self.Rn @ self.R3[c]
                if kind == "ik_target":
                    jb = self.bones[self.org[S.idx[j]]]
                    jp = np.array(jb.head_local if self.ends[S.idx[j]] == "head" else jb.tail_local)
                    off = self.R3[c].T @ (jp - np.array(self.bones[c].head_local))
                    tgt = (self.Minv @ np.append(pose.P[S.idx[j]] / self.K, 1.0))[:3]
                    head_t = tgt - Ra @ off
            elif kind == "pole":
                Ra = rb.copy(); head_t = self.pole_pos(pose, j) + corr.get("pole:" + j, 0.0)
            else:  # translate
                Ra = rb.copy()
                jb = self.bones[self.org[S.idx[j]]]
                jp = np.array(jb.head_local if self.ends[S.idx[j]] == "head" else jb.tail_local)
                off = self.R3[c].T @ (jp - np.array(self.bones[c].head_local))
                tgt = (self.Minv @ np.append(pose.P[S.idx[j]] / self.K, 1.0))[:3]
                head_t = tgt - Ra @ off
            B = np.eye(4); Rl = rb.T @ Ra
            if abs(gain - 1.0) > 1e-9 and kind == "rot":
                q = Matrix(Rl.tolist()).to_quaternion(); ax, an = q.to_axis_angle(); Rl = np.array(Quaternion(ax, an * gain).to_matrix())
            B[:3, :3] = Rl
            rl = rb if self.bones[c].use_local_location else rb @ self.R3[c].T     # location axes: the bone's own, or the parent's (Local Location off)
            if head_t is not None: B[:3, 3] = rl.T @ (head_t - base[:3, 3])
            if kind == "translate" and c in corr: B[:3, 3] = B[:3, 3] + corr[c]
            self._set_basis(c, B)
            Mc = np.eye(4); Mc[:3, :3] = Ra; Mc[:3, 3] = base[:3, 3] + rl @ B[:3, 3]
            M_t[c] = Mc
        st["written"] = [it[0] for it in items]
        return st

    def _set_basis(self, name, B):
        p = self.pb[name]; m = Matrix(B.tolist())
        p.location = m.to_translation(); q = m.to_quaternion()
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = q
        elif p.rotation_mode == 'AXIS_ANGLE': a, ang = q.to_axis_angle(); p.rotation_axis_angle = (ang, *a)
        else: p.rotation_euler = q.to_euler(p.rotation_mode)

    def translate_residual(self, pose):
        """armature-space position error of the translate anchor joint, and the base frame of the translate control"""
        tr = self.map.get("translate")
        if not tr: return None
        S = self.S; j = S.idx[tr["anchor"]]; c = tr["control"]
        h = np.array(self.pb[self.org[j]].head if self.ends[j] == "head" else self.pb[self.org[j]].tail)
        tgt = (self.Minv @ np.append(pose.P[j] / self.K, 1.0))[:3]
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
        """segment length of the limb joints in the rig against rest (the IK solver may squash or stretch)"""
        P, _ = self.joint_world(); S = self.S; out = {}
        for ln, lm in self.map["limbs"].items():
            js = [S.idx[j] for j in lm["joints"][:3]]
            for a, b in zip(js[:-1], js[1:]):
                out[S.names[a] + ">" + S.names[b]] = float(np.linalg.norm(P[b] - P[a]) / np.linalg.norm(S.P0[b] - S.P0[a]))
        return out

    def fit(self, pose, mode, cap=10, tol_mm=0.01, items=None, corr=None, min_updates=2, refine_poles=False, hook=None):
        """write -> update, repeated until the deform joints move less than tol_mm between updates (cap updates).
        Returns dict(updates, change_mm history, ms per update, settled)"""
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
                r = self.translate_residual(pose)
                corr[tc] = corr.get(tc, np.zeros(3)) + r
            if refine_poles and mode == "ik":
                for ln, lm in self.map["limbs"].items():
                    mi = self.S.idx[lm["joints"][1]]
                    err = self.Mw[:3, :3].T @ (pose.P[mi] - cur[mi]) / self.K
                    corr["pole:" + ln] = corr.get("pole:" + ln, 0.0) + err
        return dict(updates=it + 1, change_mm=hist, ms_update=[u * 1e3 for u in ups], ms_write=[w * 1e3 for w in wr], settled=bool(hist and hist[-1] < tol_mm), items=items)

    # ---- comparing a puppet pose with the rig
    def shift(self, pose):
        """per joint: distance (m, world) and angle (deg) between the puppet joint and the deform bone it stands for"""
        P, D = self.joint_world(); S = self.S
        dist = np.linalg.norm(P - pose.P, axis=1)
        ang = np.array([rot_angle_deg(D[i], pose.W[i]) if not S.is_end[i] else 0.0 for i in range(S.N)])
        return dist, ang

    # ---- keys
    def key_controls(self, controls, frame, key_type='KEYFRAME', switch_props=True):
        n = 0
        for c in controls:
            p = self.pb[c]
            rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
            for dp in ("location", rp, "scale"):
                p.keyframe_insert(data_path=dp, frame=frame, group=c, keytype=key_type); n += 1
        if switch_props:
            for b, pr in self.switches:
                self.pb[b].keyframe_insert(data_path='["%s"]' % pr, frame=frame, group=b, keytype=key_type); n += 1
        return n

    def count_keys(self):
        ad = self.ob.animation_data
        if not ad or not ad.action: return 0
        return sum(len(fc.keyframe_points) for fc in ad.action.fcurves) if hasattr(ad.action, "fcurves") else self._count_keys_slots(ad.action)

    def _count_keys_slots(self, act):
        n = 0
        try:
            for layer in act.layers:
                for strip in layer.strips:
                    for cb in strip.channelbags: n += sum(len(fc.keyframe_points) for fc in cb.fcurves)
        except Exception: pass
        return n

    def clear_animation(self):
        if self.ob.animation_data and self.ob.animation_data.action:
            act = self.ob.animation_data.action
            self.ob.animation_data.action = None
            try: bpy.data.actions.remove(act)
            except Exception: pass


# ----------------------------------------------------------------------------------------------
class MeshProbe:
    """vertices of the rig's meshes. Prediction 1: rigid per puppet joint (dominant weight) with the puppet pose.
    Prediction 2 (model floor): rigid per deform bone (dominant weight) with the rig's own bone matrices.
    The rest vertices come from the rig evaluated at rest (call set_rest() with the rig at rest)."""
    def __init__(self, R):
        self.R = R; S = R.S; self.items = []
        for mn in R.map["meshes"]:
            ob = bpy.data.objects[mn]
            gname = {g.index: g.name for g in ob.vertex_groups}
            dom_j = np.full(len(ob.data.vertices), -1); dom_b = [None] * len(ob.data.vertices); share = np.zeros(len(ob.data.vertices))
            for v in ob.data.vertices:
                acc = {}; bacc = {}
                for g in v.groups:
                    nm = gname[g.group]
                    if nm in R.bone2j: acc[R.bone2j[nm]] = acc.get(R.bone2j[nm], 0.0) + g.weight
                    if nm in R.bones: bacc[nm] = bacc.get(nm, 0.0) + g.weight
                if not acc: continue
                j = max(acc, key=acc.get); dom_j[v.index] = j; share[v.index] = acc[j] / max(sum(acc.values()), 1e-9)
                dom_b[v.index] = max(bacc, key=bacc.get) if bacc else None
            self.items.append(dict(ob=ob, dom_j=dom_j, dom_b=dom_b, share=share, Mo=M4(ob.matrix_world)))

    def coords(self):
        dg = bpy.context.evaluated_depsgraph_get(); out = []
        for it in self.items:
            ev = it["ob"].evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
            co = a.reshape(-1, 3).astype(float); Mo = it["Mo"]
            out.append((co @ Mo[:3, :3].T + Mo[:3, 3]) * self.R.K)
        return out

    def set_rest(self):
        self.x0 = self.coords(); P, D = self.R.joint_world()
        self.bone_rest = {b.name: M4(self.R.pb[b.name].matrix) for b in self.R.bones if b.use_deform}
        self.Mrest_bone = {b: self.R.R4[b] for b in self.bone_rest}

    def measure(self, pose):
        R = self.R; S = R.S; xs = self.coords(); P_rig, D_rig = R.joint_world()
        e_puppet = []; e_floor = []; e_split = []; cache = {}
        for it, x, x0 in zip(self.items, xs, self.x0):
            dj = it["dom_j"]; ok = dj >= 0
            # puppet rigid
            T = pose.P[dj[ok]] + np.einsum("nab,nb->na", pose.W[dj[ok]], x0[ok] - S.P0[dj[ok]])
            ep = np.linalg.norm(x[ok] - T, axis=1) * 1e3
            # deform-bone rigid (the rig's own bone matrices, armature space)
            Tb = np.zeros_like(x0)
            for b in set(bb for bb in it["dom_b"] if bb is not None):
                if b not in cache: cache[b] = R.Mw @ (M4(R.pb[b].matrix) @ np.linalg.inv(self.Mrest_bone[b])) @ R.Minv
                vi = np.array([i for i, bb in enumerate(it["dom_b"]) if bb == b])
                xa = np.hstack([x0[vi] / R.K, np.ones((len(vi), 1))])
                Tb[vi] = (xa @ cache[b].T)[:, :3] * R.K
            ef = np.linalg.norm(x[ok] - Tb[ok], axis=1) * 1e3
            es = np.linalg.norm(T - Tb[ok], axis=1) * 1e3
            e_puppet.append(ep); e_floor.append(ef); e_split.append(es)
        c = np.concatenate
        return dict(puppet_vs_rig=stat(c(e_puppet)), bone_rigid_vs_rig=stat(c(e_floor)), puppet_vs_bone_rigid=stat(c(e_split)))

    def displacement(self, ref):
        """mesh vertex displacement (mm) between the current evaluation and a stored coords list"""
        xs = self.coords(); return np.concatenate([np.linalg.norm(a - b, axis=1) for a, b in zip(xs, ref)]) * 1e3


# ----------------------------------------------------------------------------------------------
# drag scenarios (character frame, scaled by the character's size). Joints by puppet id.
def scenario(R, name, size, steps=40, start=None):
    S = R.S; ix = S.idx; P0 = (start.P if start is not None else S.P0)
    fwd, lat, up = character_frame(S); H = R.height
    t = np.linspace(0, 1, steps); sm = t * t * (3 - 2 * t)
    pinned = list(R.map["pins"]["default"])
    side = lat  # +lat points to the character's left side id "L" if P0 of L is on +lat
    sgn = lambda jn: 1.0 if (P0[ix[jn]] - P0[0]) @ lat > 0 else -1.0
    if name == "reach":
        dj = ix["hand_R"]; s_in = -sgn("hand_R")   # towards the midline
        disp = (fwd * 0.25 * H + lat * s_in * 0.15 * H) * size
        # arc-like: go forward first
        tg = P0[dj] + sm[:, None] * disp[None, :]
    elif name == "crouch":
        dj = 0; disp = (-up * 0.22 * H - fwd * 0.08 * H) * size
        tg = P0[dj] + sm[:, None] * disp[None, :]
    elif name == "step":
        dj = ix["foot_L"]; pinned = ["foot_R"]; disp = (fwd * 0.25 * H + up * 0.03 * H) * size
        tg = P0[dj] + sm[:, None] * disp[None, :]
    elif name == "twist":
        dj = ix["uarm_L"]; disp = (-fwd * 0.14 * H + lat * -sgn("uarm_L") * 0.03 * H) * size
        tg = P0[dj] + sm[:, None] * disp[None, :]
    elif name == "knee":
        dj = ix["shin_L"]; pinned = ["foot_R"]; disp = (up * 0.18 * H + fwd * 0.12 * H) * size
        tg = P0[dj] + sm[:, None] * disp[None, :]
    else:
        raise ValueError(name)
    return dict(pinned=pinned, drag_joint=dj, targets=tg, name=name, size=size)

def solve_drag(R, solver, sc, pose0=None, collect=False):
    """solver only (no rig). returns final pose, list of per-step ms"""
    pose = pose0 if pose0 is not None else R.rest_pose()
    pins = R.pins_at(R.rest_pose() if pose0 is None else pose0, sc["pinned"])
    ms = []; poses = []
    for k in range(len(sc["targets"])):
        t0 = time.perf_counter(); pose = solver.solve(pose, pins, (sc["drag_joint"], sc["targets"][k])); ms.append((time.perf_counter() - t0) * 1e3)
        if collect: poses.append(pose)
    return pose, pins, ms, poses

def solver_report(R, pose, pins, sc):
    S = R.S
    pin_err = [float(np.linalg.norm(pose.P[j] - p) * 1e3) for j, p in pins]
    foot_rot = [rot_angle_deg(np.eye(3), pose.W[S.idx[jn]]) for jn in R.map["pins"]["orient"] if jn in [S.names[j] for j, _ in pins]]
    return dict(drag_miss_mm=float(np.linalg.norm(pose.P[sc["drag_joint"]] - sc["targets"][-1]) * 1e3), pin_err_mm_max=max(pin_err) if pin_err else 0.0,
                pinned_foot_rot_deg_max=max(foot_rot) if foot_rot else 0.0, iters=pose.iters)
