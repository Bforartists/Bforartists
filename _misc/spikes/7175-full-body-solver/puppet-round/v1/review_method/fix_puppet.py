"""Review fixes to the frozen puppet.py (new file; puppet.py itself is unchanged and imported from code_copy).

RigFix(pp.Rig) changes three things, all generic (no bone names):
  1. write(): a control with NO parent but with constraints (Child Of / Armature constraint used as a parent, as in the
     Mixamo control rig's IK hands, feet and poles) takes its base frame from the evaluated pose
     (matrix @ inverse(matrix_basis), read back from the last update, like predicted() already does for constrained
     parents). The frozen code takes the rest matrix, which is wrong as soon as the Child Of target has moved.
  2. a limb's pole "enable" entry is optional (Mixamo has no pole on/off property; the frozen code raises KeyError).
  3. ik_stretch_report(): lists every IK constraint chain whose bones can change length (bone ik_stretch > 0 and the
     constraint's use_stretch on). On Rigify this is what makes the IK fit 4 to 29 mm off (review X2).
Nothing else changes; on rigify__biped_light the fit numbers are identical (review run x_fixcheck).
"""
import numpy as np
import bpy
import puppet as pp
from puppet import M4


class RigFix(pp.Rig):
    def __init__(self, map_path, tmp_dir):
        # tolerate a missing pole enable before the base constructor reads it
        m = __import__("json").load(open(map_path))
        self._no_enable = {ln for ln, lm in m["limbs"].items() if not lm["ik"].get("pole", {}).get("enable")}
        if self._no_enable:
            for ln in self._no_enable:      # a harmless stand-in: the switch itself (read only by snapshot/key code)
                sw = m["limbs"][ln]["switch"]
                m["limbs"][ln]["ik"].setdefault("pole", {})["enable"] = dict(bone=sw["bone"], prop=sw["prop"], on=sw["ik"], off=sw["fk"], _standin=True)
            import json, os, tempfile
            path = os.path.join(tmp_dir, "_map_with_standin.json"); os.makedirs(tmp_dir, exist_ok=True)
            json.dump(m, open(path, "w")); map_path = path
        super().__init__(map_path, tmp_dir)
        # constrained, parentless controls among the written ones
        self.cons_parentless = sorted({it[0] for mode in ("fk", "ik") for it in self.plan(mode)
                                       if self.bones[it[0]].parent is None and self.has_cons[it[0]]})

    def set_mode(self, mode):
        for lm in self.map["limbs"].values():
            sw = lm["switch"]; pe = lm["ik"]["pole"]["enable"]
            self.setprop(sw["bone"], sw["prop"], sw["fk"] if mode == "fk" else sw["ik"])
            if not pe.get("_standin"):
                self.setprop(pe["bone"], pe["prop"], pe["on"] if mode == "ik" else pe["off"])

    def write(self, pose, items, corr=None, mode_keys=True):
        """frozen write() with fix 1: base frame of a parentless constrained control from its evaluated matrix"""
        S = self.S; st = dict(stale=False); M_t = {}; corr = corr if corr is not None else {}
        for c, kind, j, gain in items:
            par = self.bones[c].parent
            if par is None:
                if self.has_cons[c]:
                    # constraint effect C (left-multiplying, e.g. Child Of) from the last update: M = C @ P, with P the
                    # pre-constraint pose matrix built from the current basis (location in the bone's own axes or, with
                    # Local Location off, in armature axes). The writer's base frame is then C @ rest.
                    Bb = M4(self.pb[c].matrix_basis); P = np.eye(4); R3c = self.R3[c]; h = np.array(self.bones[c].head_local)
                    P[:3, :3] = R3c @ Bb[:3, :3]
                    P[:3, 3] = h + (R3c @ Bb[:3, 3] if self.bones[c].use_local_location else Bb[:3, 3])
                    C = M4(self.pb[c].matrix) @ np.linalg.inv(P)
                    base = C @ self.R4[c]; st["stale"] = True
                else:
                    base = self.R4[c]
            else:
                base = self.predicted(par.name, M_t, st) @ np.linalg.inv(self.R4[par.name]) @ self.R4[c]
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
            else:
                Ra = rb.copy()
                jb = self.bones[self.org[S.idx[j]]]
                jp = np.array(jb.head_local if self.ends[S.idx[j]] == "head" else jb.tail_local)
                off = self.R3[c].T @ (jp - np.array(self.bones[c].head_local))
                tgt = (self.Minv @ np.append(pose.P[S.idx[j]] / self.K, 1.0))[:3]
                head_t = tgt - Ra @ off
            B = np.eye(4); Rl = rb.T @ Ra
            if abs(gain - 1.0) > 1e-9 and kind == "rot":
                from mathutils import Matrix, Quaternion
                q = Matrix(Rl.tolist()).to_quaternion(); ax, an = q.to_axis_angle(); Rl = np.array(Quaternion(ax, an * gain).to_matrix())
            B[:3, :3] = Rl
            rl = rb if self.bones[c].use_local_location else rb @ self.R3[c].T
            if head_t is not None: B[:3, 3] = rl.T @ (head_t - base[:3, 3])
            if kind == "translate" and c in corr: B[:3, 3] = B[:3, 3] + corr[c]
            self._set_basis(c, B)
            Mc = np.eye(4); Mc[:3, :3] = Ra; Mc[:3, 3] = base[:3, 3] + rl @ B[:3, 3]
            M_t[c] = Mc
        st["written"] = [it[0] for it in items]
        return st

    def ik_stretch_report(self):
        out = []
        for p in self.ob.pose.bones:
            for c in p.constraints:
                if c.type == 'IK' and not c.mute:
                    b = p; chain = []
                    for _ in range(c.chain_count or 1):
                        if b is None: break
                        chain.append((b.name, round(b.ik_stretch, 3))); b = b.parent
                    out.append(dict(owner=p.name, constraint=c.name, use_stretch=c.use_stretch, chain=chain,
                                    can_change_length=bool(c.use_stretch and any(s > 0 for _, s in chain))))
        return out
