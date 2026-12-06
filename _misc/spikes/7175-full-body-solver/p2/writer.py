"""Generic write-back of a solver pose to the rig's own controls, plus the skeleton builder and drag helpers for any rig.
Runs inside Blender. The solver (../skel.py, ../solvers.py) is the one of part 1, unchanged.

Skeleton coordinates: world space (object matrix applied), scaled by K so the character is about 1.75 m (K = 1 for metre rigs).
Writing: for every written control, in hierarchy order,
   base = M_parent_posed @ inv(R_parent_rest) @ R_control_rest        (armature space)
   target rotation R_a = Rn^T W_j Rn R3_rest(control)                   (W_j: solver world rotation delta of the joint)
   basis matrix B = [[base_rot^T R_a, t], [0, 1]], t only for the translation control
The posed matrix of a parent that is not written is predicted as rigid (basis identity) when it has no constraints,
otherwise read from the previous evaluation (stale). If a stale parent was used a second update is done and the
write is repeated once (mode 2upd); with only predictable parents the rig is evaluated once (mode 1upd).
"""
import bpy, os, sys, math, time, json
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from skel import Skel, Pose, swing, unit, frame
from drags import STEPS, smooth, sm_range

SIDES = "LR"
def M4(m): return np.array(m)

# ------------------------------------------------------------------ skeleton from a mapping
def build_skeleton(rig, mapping, ctrl_map, path):
    """mapping: joint -> (bone, 'head'/'tail') for the 20 body joints. ctrl_map: joint -> control bone or None.
    Writes a skeleton json (same schema as part 1) in scaled world coordinates. Returns (Skel, extra)."""
    bones = rig.data.bones
    Mw = M4(rig.matrix_world); Rw = Mw[:3, :3]
    sc = np.cbrt(abs(np.linalg.det(Rw))); Rn = Rw / sc
    order = [("hips", None), ("spine1", "hips"), ("spine2", "spine1"), ("spine3", "spine2"), ("neck", "spine3"), ("head", "neck"), ("head_end", "head")]
    for s in SIDES:
        order += [("clav_" + s, "spine3"), ("uarm_" + s, "clav_" + s), ("farm_" + s, "uarm_" + s), ("hand_" + s, "farm_" + s), ("hand_end_" + s, "hand_" + s),
                  ("thigh_" + s, "hips"), ("shin_" + s, "thigh_" + s), ("foot_" + s, "shin_" + s), ("toe_" + s, "foot_" + s), ("toe_end_" + s, "toe_" + s)]
    names = [o[0] for o in order]; idx = {n: i for i, n in enumerate(names)}
    locked = []
    def pos(bone, end):
        b = bones[bone]
        h = np.array(b.head_local if end == "head" else (b.tail_local if end == "tail" else (np.array(b.head_local) + np.array(b.tail_local)) / 2))
        return Mw[:3, :3] @ h + Mw[:3, 3]
    P, Q, CQ, org, ctrl, parent = [], [], [], [], [], []
    for j, par in order:
        if j.endswith("_end") or "_end_" in j or j == "head_end":
            base = j.replace("_end", "") if j != "head_end" else "head"
            bone = mapping[base][0]; end = "tail"
        else:
            bone, end = mapping[j]
            if end == "mid": locked.append(j)        # virtual joint inside a bone (the rig has fewer bones than joints): no degrees of freedom of its own
        P.append(pos(bone, end)); org.append(bone)
        Q.append(np.array(bones[bone].matrix_local.to_3x3()))      # replaced below by a synthetic anatomical frame
        c = ctrl_map.get(j)
        ctrl.append(c); CQ.append((Rn @ np.array(bones[c].matrix_local.to_3x3())).tolist() if c else None)
        parent.append(idx[par] if par else -1)
    P = np.array(P)
    height = P[:, 2].max() - P[:, 2].min()
    # Rest frames of the rotation vectors (and so of the joint limit boxes): the bone's own X/Z axes depend on how the rig was authored
    # (roll), but the limits of part 1 assume X = lateral, Y = along the bone. So build a synthetic frame: Y = bone direction (head to tail,
    # world), X = the character's lateral axis made orthogonal to Y (or the up axis when the bone is nearly lateral), Z = X x Y.
    fwd0 = np.zeros(3)
    for s_ in SIDES:
        d = P[idx["toe_end_" + s_]] - P[idx["foot_" + s_]]; d[2] = 0; fwd0 += d
    fwd0 = fwd0 / (np.linalg.norm(fwd0) + 1e-12); lat0 = np.cross(np.array([0, 0, 1.0]), fwd0)
    for i, (j, par) in enumerate(order):
        bone = org[i]; b = bones[bone]
        hd = Mw[:3, :3] @ np.array(b.head_local); tl = Mw[:3, :3] @ np.array(b.tail_local)
        y = tl - hd; y = y / (np.linalg.norm(y) + 1e-12)
        ref = lat0 if abs(y @ lat0) < 0.85 else np.array([0, 0, 1.0])
        x = ref - (ref @ y) * y; x = x / np.linalg.norm(x); z = np.cross(x, y)
        Q[i] = np.stack([x, y, z], 1)
    K = 1.0 if 1.0 <= height <= 2.6 else 1.75 / height
    P *= K
    hinge = {}
    # character forward direction (horizontal): from the heels to the toe tips
    fwd = np.zeros(3)
    for s in SIDES:
        d = P[idx["toe_end_" + s]] - P[idx["foot_" + s]]; d[2] = 0; fwd += d
    fwd = fwd / (np.linalg.norm(fwd) + 1e-12)
    hinge_how = {}
    for s in SIDES:
        for a, b, c in (("uarm_", "farm_", "hand_"), ("thigh_", "shin_", "foot_")):
            pa, pb_, pc = P[idx[a + s]], P[idx[b + s]], P[idx[c + s]]
            d1, d2 = pb_ - pa, pc - pb_
            cr = np.cross(d1, d2); sn = np.linalg.norm(cr) / (np.linalg.norm(d1) * np.linalg.norm(d2) + 1e-12)
            bonex = Q[idx[b + s]][:, 0]
            if sn > 0.10:            # the rest pose bends enough (> about 6 degrees): the normal of the bend plane is the hinge axis
                n = cr / np.linalg.norm(cr); how = "rest bend plane (%.0f deg)" % math.degrees(math.asin(min(sn, 1.0)))
            else:                    # straight limb: flexes towards the character's front, axis = limb direction x forward
                dd = (pc - pa); n = np.cross(dd / np.linalg.norm(dd), fwd); n = n / (np.linalg.norm(n) + 1e-12); how = "straight limb: limb x forward"
            n = n * (np.sign(n @ bonex) if abs(n @ bonex) > 1e-6 else 1.0)
            hinge[a + s] = n.tolist(); hinge[b + s] = n.tolist(); hinge_how[a + s] = how; hinge_how[b + s] = how
        hinge["toe_" + s] = Q[idx["toe_" + s]][:, 0].tolist()
    json.dump(dict(names=names, parent=parent, P=P.tolist(), Q=[q.tolist() for q in Q], ctrlQ=CQ, org=org, ctrl=ctrl, hinge=hinge), open(path, "w"))
    S = Skel(path)
    return S, dict(K=K, Rn=Rn, Mw=Mw, height_raw=float(height), scale=float(sc), hinge_how=hinge_how, locked=locked)

from drags_gen import character_frame, make_drag_gen

# ------------------------------------------------------------------ the writer
class Writer:
    def __init__(self, rig, S, X, ctrl_map, translate_ctrl, extra=()):
        self.rig = rig; self.pb = rig.pose.bones; self.bones = rig.data.bones; self.S = S; self.X = X
        self.ctrl_map = {j: c for j, c in ctrl_map.items() if c}
        self.R4 = {b.name: M4(b.matrix_local) for b in self.bones}
        self.R3 = {n: m[:3, :3] for n, m in self.R4.items()}
        self.tctrl = translate_ctrl
        # write list: unique controls (a control used by two joints is written once, by the first joint in joint order)
        seen = {}; self.items = []
        for j in S.names:
            c = self.ctrl_map.get(j)
            if c and c not in seen: seen[c] = j; self.items.append((c, j))
        if self.tctrl and self.tctrl not in seen: self.items.append((self.tctrl, None))
        for e in extra:
            if e not in seen and e != self.tctrl: self.items.append((e, None))
        self.override = {}      # bone -> (3x3 armature-space target rotation or None, armature-space target head or None)
        def depth(n):
            d = 0; p = self.bones[n].parent
            while p: d += 1; p = p.parent
            return d
        self.items.sort(key=lambda it: depth(it[0]))
        self.written = {c for c, _ in self.items}
        self.dyn_cache = {}
        self.has_cons = {b.name: len(self.pb[b.name].constraints) > 0 for b in self.bones}
        self.stale_used = False
        self.Kinv = 1.0 / X["K"]

    def _stale(self, name):
        return M4(self.pb[name].matrix)

    def predicted(self, name, M_t):
        """Posed armature-space matrix of a bone before the update. M_t: matrices of already written controls."""
        if name in M_t: return M_t[name]
        if self.has_cons[name] or (self.pb[name].bone.parent is None and False):
            self.stale_used = True; return self._stale(name)
        par = self.bones[name].parent
        pbn = self.pb[name]
        local = M4(pbn.matrix_basis)
        if par is None: return self.R4[name] @ local
        return self.predicted(par.name, M_t) @ np.linalg.inv(self.R4[par.name]) @ self.R4[name] @ local

    def set_basis(self, name, B):
        p = self.pb[name]
        m = Matrix(B.tolist())
        p.location = m.to_translation()
        q = m.to_quaternion()
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = q
        elif p.rotation_mode == 'AXIS_ANGLE': a, ang = q.to_axis_angle(); p.rotation_axis_angle = (ang, *a)
        else: p.rotation_euler = q.to_euler(p.rotation_mode)

    def write(self, pose):
        S = self.S; Rn = self.X["Rn"]; Mw = self.X["Mw"]; Kinv = self.Kinv
        M_t = {}; self.stale_used = False
        Minv = np.linalg.inv(Mw)
        for c, j in self.items:
            par = self.bones[c].parent
            if par is None: base = self.R4[c]
            else: base = self.predicted(par.name, M_t) @ np.linalg.inv(self.R4[par.name]) @ self.R4[c]
            if c in self.override:
                Ra, head_t = self.override[c]
                if Ra is None: Ra = base[:3, :3]
            elif j is not None:
                Wj = pose.W[S.idx[j]]
                Ra = Rn.T @ Wj @ Rn @ self.R3[c]
            else:      # translation control that has no joint of its own: keeps its rest orientation relative to its parent
                Ra = base[:3, :3]
            B = np.eye(4); B[:3, :3] = base[:3, :3].T @ Ra
            if c in self.override and self.override[c][1] is not None:
                B[:3, 3] = base[:3, :3].T @ (self.override[c][1] - base[:3, 3])
            if c == self.tctrl:
                # desired armature-space position of the hips joint
                hp = (Minv @ np.append(pose.P[0] * Kinv, 1.0))[:3]
                # the control's own head posed = hp - Ra @ offset (offset from control head to the deform joint head, rest, in control frame)
                bone_def = self.X["org_hips"]
                off = self.R3[c].T @ (np.array(self.bones[bone_def].head_local) - np.array(self.bones[c].head_local))
                head_t = hp - Ra @ off
                B[:3, 3] = base[:3, :3].T @ (head_t - base[:3, 3])
            self.set_basis(c, B)
            Mc = np.eye(4); Mc[:3, :3] = Ra; Mc[:3, 3] = base[:3, 3] + base[:3, :3] @ B[:3, 3]
            M_t[c] = Mc
        return self.stale_used

    def read_joint(self, j):
        """Posed head of the deform bone of joint j, scaled world space."""
        b = self.S.org[j]
        h = np.array(self.pb[b].head)
        if self.S.names[j] in self.X.get("locked", ()): h = (h + np.array(self.pb[b].tail)) / 2
        return (self.X["Mw"][:3, :3] @ h + self.X["Mw"][:3, 3]) * self.X["K"]

    def reset(self):
        for p in self.pb:
            p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0)
