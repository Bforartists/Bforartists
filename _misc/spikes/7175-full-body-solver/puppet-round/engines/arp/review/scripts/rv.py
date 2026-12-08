"""Review helpers (own code). Uses the frozen kit in ../kit only as the thing under test (Rig, DragSession, solver).
Measurements here are my own: deform bone heads/tails and evaluated mesh vertices, read straight from Blender."""
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
REV = os.path.dirname(HERE)
KIT = REV + "/kit"
for p in (KIT, KIT + "/solver"):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Euler
import puppet as pp

OUT = REV + "/out"
MAP = OUT + "/map_tester.json"


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return a


def dump(name, obj):
    pp.dumpj(os.path.join(OUT, name), obj)


def log(*a): print(*a, flush=True)


class Ctx:
    def __init__(self, map_path=MAP):
        self.R = pp.Rig(map_path, REV + "/tmp")
        self.ob = self.R.ob; self.vl = bpy.context.view_layer; self.sc = bpy.context.scene
        self.H = self.R.height; self.HR = self.R.height / self.R.K
        self.mesh = bpy.data.objects[self.R.map["meshes"][0]]
        self.defs = [b.name for b in self.ob.data.bones if b.use_deform]
        self.SLV = self.R.make_solver()
        # vertex sets: vertices whose largest weight is on foot.l/toes_01.l etc (for "the foot on the mesh")
        gn = {g.index: g.name for g in self.mesh.vertex_groups}
        self.dom = []
        for v in self.mesh.data.vertices:
            best = (None, 0.0)
            for g in v.groups:
                if g.weight > best[1]: best = (gn[g.group], g.weight)
            self.dom.append(best[0])

    # ---------- state
    def update(self):
        self.ob.update_tag(); self.vl.update()

    def reset(self, mode="fk"):
        R = self.R
        for p in self.ob.pose.bones:
            p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
        R.set_mode(mode); self.update()

    def snap_props(self):
        s = {}
        for p in self.ob.pose.bones:
            for k in p.keys():
                v = p[k]
                if isinstance(v, (int, float)) and not isinstance(v, bool): s[(p.name, k)] = v
        return s

    def restore_props(self, s):
        for (b, k), v in s.items(): self.ob.pose.bones[b][k] = v
        self.update()

    # ---------- measuring
    def def_pts(self):
        Mw = np.array(self.ob.matrix_world); out = []
        for n in self.defs:
            pb = self.ob.pose.bones[n]
            for v in (pb.head, pb.tail): out.append(Mw[:3, :3] @ np.array(v) + Mw[:3, 3])
        return np.array(out)

    def mesh_pts(self):
        dg = bpy.context.evaluated_depsgraph_get(); ev = self.mesh.evaluated_get(dg)
        n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
        Mo = np.array(self.mesh.matrix_world)
        return a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]

    def bone_world(self, n, end="head"):
        Mw = np.array(self.ob.matrix_world); pb = self.ob.pose.bones[n]
        return Mw[:3, :3] @ np.array(pb.head if end == "head" else pb.tail) + Mw[:3, 3]

    def bone_rot(self, n):
        Mw = np.array(self.ob.matrix_world); M = np.array(self.ob.pose.bones[n].matrix)[:3, :3]
        M = M / np.linalg.norm(M, axis=0); return Mw[:3, :3] @ M

    def foot_state(self, side):
        """ankle head, toe tail and foot orientation of the deform bones (own measurement)"""
        return dict(ankle=self.bone_world("foot." + side), toe=self.bone_world("toes_01." + side, "tail"), rot=self.bone_rot("foot." + side))

    def foot_moved(self, a, b):
        d = max(np.linalg.norm(a["ankle"] - b["ankle"]), np.linalg.norm(a["toe"] - b["toe"])) * 1e3
        Rd = a["rot"].T @ b["rot"]; ang = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(Rd) - 1) / 2))))
        return float(d), float(ang)

    def mesh_region(self, M0, M1, names):
        idx = [i for i, n in enumerate(self.dom) if n in names]
        return float(np.linalg.norm(M0[idx] - M1[idx], axis=1).max() * 1e3) if idx else 0.0

    # ---------- user-style edits
    def rot(self, c, axis, deg):
        p = self.ob.pose.bones[c]; m = Matrix.Rotation(math.radians(deg), 4, "XYZ"[axis])
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = p.rotation_quaternion @ m.to_quaternion()
        elif p.rotation_mode == 'AXIS_ANGLE':
            q = Quaternion(p.rotation_axis_angle[1:], p.rotation_axis_angle[0]) @ m.to_quaternion(); a, ang = q.to_axis_angle(); p.rotation_axis_angle = (ang, *a)
        else:
            em =p.rotation_euler.to_matrix() @ m.to_3x3(); p.rotation_euler = em.to_euler(p.rotation_mode, p.rotation_euler)
        self.update()

    def move_world(self, c, dw):
        """move a control's head by the world vector dw (m) through its location channels (finite difference)"""
        p = self.ob.pose.bones[c]; l0 = np.array(p.location); self.update(); h0 = self.bone_world(c); J = np.zeros((3, 3))
        for i in range(3):
            v = l0.copy(); v[i] += 0.01; p.location = tuple(v); self.update(); J[:, i] = (self.bone_world(c) - h0) / 0.01
        free = [i for i in range(3) if not p.lock_location[i]]
        d = np.zeros(3)
        if free:
            x, *_ = np.linalg.lstsq(J[:, free], np.array(dw, float), rcond=None); d[free] = x
        p.location = tuple(l0 + d); self.update(); return free

    def prop(self, b, k, v):
        self.ob.pose.bones[b][k] = type(self.ob.pose.bones[b][k])(v); self.update()

    # ---------- the tool under test
    def read(self): return self.R.read_pose()[0]

    def drag(self, j, disp, mode="keep", n=20, pinned=None, slv=None):
        pose = self.read(); sess = pp.DragSession(self.R, slv or self.SLV, mode, pinned=pinned).press(pose.copy(), j); t0 = pose.P[j].copy()
        for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + np.asarray(disp) * k); sess.write_step()
        sess.release(); return sess, pose

    def jidx(self, name): return self.R.S.idx[name]
