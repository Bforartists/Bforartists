"""Reviewer helpers shared by the probes (run inside Bforartists)."""
import bpy, math, json
from mathutils import Vector, Matrix, Quaternion

vl = bpy.context.view_layer


class R:
    def __init__(self, name):
        self.ob = bpy.data.objects[name]
        self.pb = self.ob.pose.bones
        self.bones = self.ob.data.bones
        self.MW = self.ob.matrix_world.copy()
        self.MWi = self.MW.inverted()

    def upd(self):
        self.ob.update_tag()
        vl.update()

    # all positions in rig space (the rig object's own frame; feet on z = 0)
    def M(self, n):
        return self.pb[n].matrix.copy()

    def head(self, n):
        return self.pb[n].head.copy()

    def tail(self, n):
        return self.pb[n].tail.copy()

    def rest(self, n):
        return self.bones[n].matrix_local.copy()

    def reset(self):
        for p in self.pb:
            p.location = (0, 0, 0)
            p.rotation_euler = (0, 0, 0)
            p.rotation_quaternion = (1, 0, 0, 0)
            p.rotation_axis_angle = (0, 0, 1, 0)
            p.scale = (1, 1, 1)

    def set_path(self, path, value):
        if path.endswith('"]') and path.rfind('["') > path.rfind("."):
            i = path.rfind('["')
            self.ob.path_resolve(path[:i])[path[i + 2:-2]] = value
        else:
            head, _, last = path.rpartition(".")
            setattr(self.ob.path_resolve(head), last, value)

    def apply_settings(self, items):
        for it in items:
            self.set_path(it["path"], it["value"])
        self.upd()

    def set_world(self, n, Mnew):
        """set a control so that its pose matrix (rig space) becomes Mnew"""
        self.upd()
        self.pb[n].matrix = Mnew
        self.upd()

    def move(self, n, off=(0, 0, 0), rot=None, pivot=None):
        """translate by off (rig space) and rotate by rot (axis, deg; rig space) about pivot (default: own head)"""
        self.upd()
        Mc = self.M(n)
        P = Vector(pivot) if pivot is not None else Mc.translation.copy()
        Rm = Matrix.Identity(4)
        if rot:
            Rm = Quaternion(Vector(rot[0]).normalized(), math.radians(rot[1])).to_matrix().to_4x4()
        Mnew = Matrix.Translation(Vector(off)) @ Matrix.Translation(P) @ Rm @ Matrix.Translation(-P) @ Mc
        self.set_world(n, Mnew)

    def move_to(self, n, pos):
        self.upd()
        Mc = self.M(n)
        Mc.translation = Vector(pos)
        self.set_world(n, Mc)

    def local_rot(self, n, axis_idx, deg, add=False):
        p = self.pb[n]
        if p.rotation_mode == 'QUATERNION':
            v = [0, 0, 0]
            v[axis_idx] = 1
            q = Quaternion(v, math.radians(deg))
            p.rotation_quaternion = (p.rotation_quaternion @ q) if add else q
        elif p.rotation_mode == 'AXIS_ANGLE':
            raise RuntimeError("axis angle")
        else:
            e = p.rotation_euler.copy() if add else Vector((0, 0, 0))
            e[axis_idx] += math.radians(deg)
            p.rotation_euler = e

    def mesh_verts(self, mesh_name):
        dg = bpy.context.evaluated_depsgraph_get()
        mo = bpy.data.objects[mesh_name]
        ev = mo.evaluated_get(dg)
        me = ev.to_mesh()
        T = self.MWi @ mo.matrix_world
        out = [tuple(T @ v.co) for v in me.vertices]
        ev.to_mesh_clear()
        return out


def knee_metrics(r, hip, knee, ank, pole):
    """knee off the hip-ankle-pole plane (mm) and knee angle around the hip-ankle axis from the pole (deg)"""
    H, K, A, P = r.head(hip), r.head(knee), r.head(ank), r.head(pole)
    ax = (A - H)
    if ax.length < 1e-6:
        return None, None, None
    ax.normalize()
    k = (K - H) - ax * (K - H).dot(ax)
    p = (P - H) - ax * (P - H).dot(ax)
    pole_axis_deg = math.degrees((P - H).angle(A - H)) if (P - H).length > 1e-6 else 0
    if k.length < 1e-5 or p.length < 1e-6:
        return None, None, pole_axis_deg
    n = ax.cross(p).normalized()
    off = abs((K - H).dot(n)) * 1000
    ang = math.degrees(k.angle(p))
    sgn = 1 if ax.dot(p.cross(k)) >= 0 else -1
    return off, sgn * ang, pole_axis_deg


def edge_ratio(rest, posed, edges, sel=None):
    worst = (9.0, None)
    for a, b in edges:
        if sel is not None and a not in sel and b not in sel:
            continue
        l0 = (Vector(rest[a]) - Vector(rest[b])).length
        if l0 < 1e-7:
            continue
        rr_ = (Vector(posed[a]) - Vector(posed[b])).length / l0
        if rr_ < worst[0]:
            worst = (rr_, (a, b))
    return worst


def volume(verts, polys):
    v = 0.0
    for p in polys:
        a = Vector(verts[p[0]])
        for i in range(1, len(p) - 1):
            b, c = Vector(verts[p[i]]), Vector(verts[p[i + 1]])
            v += a.dot(b.cross(c)) / 6.0
    return v
