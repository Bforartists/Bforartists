"""Skel with selectable joint-limit rules. Settings changed from the spike (skel.py is untouched):
  ankle/hip/spine limits relative to the anatomical neutral pose instead of to the rest pose.
Rule: an anatomical range [lo, hi] (degrees from the neutral standing pose, table ANAT below) is turned into a
range on the solver's rotation vector by subtracting the rest pose's own offset from neutral about the same axis
(measured on the rest skeleton: segment direction against its neutral direction, relative to the parent segment).
Clamp is done on the world-aligned components (flexion axis = lateral, abduction axis = forward, twist = up)."""
import os, sys, math, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "p2"))
import skel as _skel
from skel import Skel, unit, I3
from drags_gen import character_frame

# Anatomical ranges in degrees from neutral. FLEX: (extension/plantar, flexion/dorsi) ; ABD: (adduction, abduction) ; ROT: (-, +)
# Sources: AAOS "Joint motion: method of measuring and recording" values as commonly reproduced (hip flex 120, ext 30,
# abd 45, add 30, rot 45/45; knee 135; ankle plantar 50, dorsi 20; thoracolumbar flex 80, ext 20-30, lat 35, rot 45; cervical 45/45/45/60).
# NOT re-checked against the book in this work (secondary tables disagree, e.g. plantarflexion 20 vs 50, hip flexion 100 vs 120).
# Totals for a region are shared equally between the solver's joints of that region (3 spine joints; neck and head 2).
ANAT = {
    "thigh": dict(FLEX=(-30, 120), ABD=(-30, 45), ROT=(-45, 45)),
    "spine": dict(FLEX=(-20 / 3, 80 / 3), ABD=(-35 / 3, 35 / 3), ROT=(-45 / 3, 45 / 3)),
    "neck":  dict(FLEX=(-22.5, 22.5), ABD=(-22.5, 22.5), ROT=(-30, 30)),
    "head":  dict(FLEX=(-22.5, 22.5), ABD=(-22.5, 22.5), ROT=(-30, 30)),
}
ANKLE_PLANTAR = 50.0
KNEE_MAX = 135.0; ELBOW_MAX = 150.0

def _ang_about(axis, n, d):
    """signed angle of rotation about unit `axis` taking the projection of n to the projection of d"""
    n = n - (n @ axis) * axis; d = d - (d @ axis) * axis
    if np.linalg.norm(n) < 1e-9 or np.linalg.norm(d) < 1e-9: return 0.0
    return math.atan2(np.cross(n, d) @ axis, n @ d)

class Skel2(Skel):
    def __init__(self, path, locked=(), mode="rest46", ankle_dorsi=None, ankle_rest_deg=None):
        super().__init__(path)
        self.locked = list(locked)
        self.dof_joints = [i for i in self.dof_joints if self.names[i] not in self.locked]
        self.total_dof = 3 + sum(1 if self.is_hinge[j] else 3 for j in self.dof_joints)
        self.rules = {}      # joint index -> (A rows (3,3) flex/abd/twist, lo (3), hi (3) in rad, active mask)
        self.mode = mode
        self.ankle_rest_deg = ankle_rest_deg or 0.0
        self.set_mode(mode, ankle_dorsi, ankle_rest_deg)

    def set_mode(self, mode, ankle_dorsi=None, ankle_rest_deg=None):
        """mode: 'rest46' (spike), 'rest<deg>' (symmetric ankle flexion box in the rest frame, e.g. rest69),
        'anat_ankle' (rule on the ankle only), 'anat_lower' (ankle+hip), 'anat_all' (ankle, hip, spine, neck, head, knee/elbow max)"""
        self.mode = mode; self.rules = {}
        ix = self.idx
        for s in "LR":
            j = ix["foot_" + s]; self.lo[j] = _skel.LIMITS["foot"][0]; self.hi[j] = _skel.LIMITS["foot"][1]
        for n in range(self.N):
            b = self.names[n].split("_")[0]
            if b in _skel.LIMITS and b not in ("foot",): self.lo[n], self.hi[n] = _skel.LIMITS[b]
        for s in "LR":
            for j, mx in (("farm_", ELBOW_MAX if False else 150.0), ("shin_", 150.0)):
                pass
        self._hinge_max(150.0, 150.0)
        if mode.startswith("rest") and mode != "rest46":
            v = float(mode[4:]); rad = math.radians(v)
            for s in "LR":
                j = ix["foot_" + s]; self.lo[j, 0] = -rad; self.hi[j, 0] = rad
        if mode.startswith("anat"):
            self._build_rules(mode, ankle_dorsi if ankle_dorsi is not None else 20.0)
            if mode == "anat_all": self._hinge_max(ELBOW_MAX, KNEE_MAX)

    def _hinge_max(self, elbow, knee):
        for s in "LR":
            for jn, mx in (("farm_", elbow), ("shin_", knee)):
                ji = self.idx[jn + s]; f_lo, f_hi = -self.bend0[ji], math.radians(mx) - self.bend0[ji]
                if self.flex_sign[ji] > 0: self.hlo[ji] = f_lo; self.hhi[ji] = f_hi
                else: self.hlo[ji] = -f_hi; self.hhi[ji] = -f_lo

    def _seg(self, a, b): return unit(self.P0[self.idx[b]] - self.P0[self.idx[a]])

    def _build_rules(self, mode, dorsi):
        S = self; ix = S.idx
        fwd, lat, up = character_frame(S)
        P0 = S.P0
        spine_chain = ["hips", "spine1", "spine2", "spine3", "neck", "head", "head_end"]
        def seg_dir(j):
            n = S.names[j]
            if n.startswith("thigh"): return _s(n, "shin")
            if n.startswith("shin"): return _s(n, "foot")
            if n.startswith("foot"): return _s(n, "toe")
            if n in spine_chain[:-1]: return unit(P0[ix[spine_chain[spine_chain.index(n) + 1]]] - P0[j])
            return None
        def _s(n, other): return unit(P0[ix[other + "_" + n[-1]]] - P0[ix[n]])
        def neutral(n):
            if n.startswith(("thigh", "shin")): return -up
            if n.startswith("foot"): return fwd
            return up
        def make_rule(j, ranges_deg, parent_seg_j, flex_kind):
            n = S.names[j]; nd = neutral(n); d = seg_dir(j)
            side = 0.0
            if n.endswith(("_L", "_R")): side = np.sign((P0[j] - P0[0]) @ lat) or 1.0
            # flexion axis: positive rotation moves the segment tip forward (ankle: toes up)
            f = lat.copy(); tipdir = up if flex_kind == "ankle" else fwd
            if (np.cross(f, nd) @ tipdir) < 0: f = -f
            # abduction axis: positive rotation moves the tip away from the midline
            a = fwd.copy()
            if side != 0 and (np.cross(a, nd) @ (side * lat)) < 0: a = -a
            t = up.copy()
            pn = neutral_parent(j); pd = parent_dir(j)
            own_f = _ang_about(f, nd, d)
            if flex_kind == "ankle":
                # the ankle->toe line of a skeleton is tilted down by the ankle height, so it says nothing about the sole;
                # rule: the rest pose has the sole flat on the ground (own angle 0), unless the rig description says otherwise
                own_f = math.radians(S.ankle_rest_deg)
            rest_f = own_f - _ang_about(f, pn, pd)
            rest_a = _ang_about(a, nd, d) - _ang_about(a, pn, pd)
            A = np.stack([f, a, t]); lo = np.full(3, -1e9); hi = np.full(3, 1e9); act = np.zeros(3, bool)
            for k, key, rest in ((0, "FLEX", rest_f), (1, "ABD", rest_a), (2, "ROT", 0.0)):
                if key in ranges_deg:
                    l, h = ranges_deg[key]; lo[k] = math.radians(l) - rest; hi[k] = math.radians(h) - rest; act[k] = True
            S.rules[j] = (A, lo, hi, act, dict(rest_flex_deg=math.degrees(rest_f), rest_abd_deg=math.degrees(rest_a)))
            # the rest-frame box is switched off on the Q axis closest to each ruled anatomical axis
            for k in range(3):
                if act[k]:
                    kq = int(np.argmax(np.abs(S.Q[j].T @ A[k]))); S.lo[j, kq] = -3.14; S.hi[j, kq] = 3.14
        def neutral_parent(j):
            n = S.names[j]
            if n.startswith("thigh"): return up
            if n.startswith("foot"): return -up
            if n.startswith("spine1"): return up
            if n.startswith("spine"): return up
            return up
        def parent_dir(j):
            n = S.names[j]
            if n.startswith("thigh") or n == "spine1": return unit(P0[ix["spine1"]] - P0[ix["hips"]])
            if n.startswith("foot"): return _s("shin_" + n[-1], "foot")
            if n == "spine2": return seg_dir(ix["spine1"])
            if n == "spine3": return seg_dir(ix["spine2"])
            if n == "neck": return seg_dir(ix["spine3"])
            if n == "head": return seg_dir(ix["neck"])
            return up
        for s in "LR":
            make_rule(ix["foot_" + s], dict(FLEX=(-ANKLE_PLANTAR, dorsi)), None, "ankle")
        if mode in ("anat_lower", "anat_all"):
            for s in "LR": make_rule(ix["thigh_" + s], ANAT["thigh"], None, "hip")
        if mode == "anat_all":
            for n in ("spine1", "spine2", "spine3"):
                if ix[n] in S.dof_joints: make_rule(ix[n], ANAT["spine"], None, "spine")
            for n in ("neck", "head"): make_rule(ix[n], ANAT[n], None, "spine")

    def clamp(self, rv):
        rv = super().clamp(rv)
        for j, (A, lo, hi, act, _) in self.rules.items():
            if j not in self.dof_joints: continue
            rw = self.Q[j] @ rv[j]
            comp = A @ rw; c2 = np.clip(comp, lo, hi)
            rw = rw + A.T @ ((c2 - comp) * act)
            rv[j] = self.Q[j].T @ rw
        return rv

    def limit_state(self, rv_all, tol=1e-6):
        """per ruled joint, margin check: returns dict joint -> True if a ruled component sits at its bound"""
        out = {}
        for j, (A, lo, hi, act, _) in self.rules.items():
            comp = A @ (self.Q[j] @ rv_all[j]); at = (np.abs(comp - lo) < tol) | (np.abs(comp - hi) < tol)
            out[j] = bool((at & act).any())
        return out
