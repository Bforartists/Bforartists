# What it is: load a bench case and measure weights on it (issue #7356), shared by the character tests.
# Must never: save .blend files or run scripts stored in the test files.
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "bench"))
from common import *
from benchlib import cases as C, skeleton as SK, poses as PS, metrics as M

POSES = {"biped": ["elbow90", "knee90", "fingers90"], "hand": ["fingers45", "fingers90", "only_index", "only_middle"]}


class Case:
    def __init__(self, name):
        self.case = case = C.load(name)
        self.kind, self.bones, self.parts = case["kind"], case["bones"], case["part_names"]
        self.pieces, self.height = case["pieces"], case["height"]
        self.co = np.vstack([p.co for p in self.pieces])
        self.faces, base = [], 0
        for p in self.pieces:
            self.faces += [[i + base for i in f] for f in p.faces]
            base += len(p.co)
        self.home = np.concatenate([p.home for p in self.pieces])
        self.allowed = np.vstack([p.allowed for p in self.pieces])
        self.tris = np.array([(f[0], f[i], f[i + 1]) for f in self.faces for i in range(1, len(f) - 1)], np.int64)
        self.edges = C.edges_of(self.faces)
        self.names = [b["name"] for b in self.bones]
        self.segs = M.segments(self.co, self.tris, self.bones, self.parts, self.home, self.kind)
        self.poses = PS.usable(PS.poses_for(self.kind), self.bones)
        self.chosen = [p for p in POSES.get(self.kind, []) if p in self.poses]

    def build(self, bones=None, turn=None):
        """A fresh scene. turn: 3x3 matrix applied to mesh and bones."""
        reset()
        bones = bones or self.bones
        if turn is not None:
            bones = [dict(b, head=list(turn @ np.array(b["head"])), tail=list(turn @ np.array(b["tail"])),
                          z_axis=list(turn @ np.array(b["z_axis"]))) for b in bones]
        arm = SK.build_armature(bones)
        meshes = [mesh(p.name, p.co if turn is None else p.co @ turn.T, p.faces) for p in self.pieces]
        return arm, meshes

    def ordered(self, session, w):
        """Blender lists the bones of the built armature in its own order; the measures need the case's."""
        return w[:, [session.names.index(n) for n in self.names]]

    def pose(self, w, name):
        vi, bi = np.nonzero(w > 0)
        return PS.skin(self.co, (vi, bi, w[vi, bi].astype(np.float64)),
                       PS.transforms(self.bones, self.poses[name], 1.0))

    def measure(self, w):
        out = {}
        for name in self.chosen:
            posed = self.pose(w, name)
            r = M.stretch_ratio(self.co, posed, self.edges, self.height)
            vol = M.volume_change(self.co, posed, self.segs, self.bones, self.poses[name])
            out[name] = dict(worst_stretch=float(r.max()), stretch_p999=float(np.quantile(r, 0.999)),
                             squash_p001=float(np.quantile(r, 0.001)),
                             volume_mean_abs=float(np.mean([abs(v) for v in vol.values()])) if vol else None)
        wrong = M.wrong_part(w.astype(np.float32), self.bones, self.parts, self.home, self.allowed, self.kind)[0]
        top = w.max(0)
        return dict(poses=out, unrelated={k: v["mean"] * 100 for k, v in wrong["pairs"].items()
                                          if k.startswith(("neighbour", "other_leg"))},
                    wrong_part_pct=wrong["mean"] * 100, without_weight=int((w.sum(1) < 0.5).sum()),
                    bones_never_over_half=int(((top < 0.5) & (top > 0)).sum()))
