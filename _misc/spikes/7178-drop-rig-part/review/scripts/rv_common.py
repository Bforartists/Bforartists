"""Review helpers, written independently of the prototype's test code.

PixView: a viewport-like camera in PIXELS (region 1500 x 900, origin bottom-left, like a 3D View region).
  persp: eye at `dist` from the target, horizontal field of view from a 50 mm lens on a 36 mm sensor.
  ortho: the visible width is `ortho_width` metres; rays start on a plane `dist` back from the target.
The camera is set by the direction FROM the target TO the eye (cam_dir) and an up hint.
"""
import os, sys, math, json, statistics, random
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.dirname(HERE)
WORK = os.path.dirname(REVIEW)
CODE = os.path.join(WORK, "code")
MASTER = os.path.dirname(os.path.dirname(WORK))          # .../master
RIGS = os.path.join(MASTER, "split", "rigs")


def argv():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


class PixView:
    W, H = 1500, 900

    def __init__(self, target, cam_dir, up_hint=(0, 0, 1), persp=True, dist=5.0, lens=50.0, sensor=36.0, ortho_width=2.5):
        self.persp = persp
        self.target = Vector(target)
        back = Vector(cam_dir).normalized()            # from target to eye
        self.eye = self.target + back * dist
        self.fwd = -back
        up = Vector(up_hint)
        if abs(up.normalized().dot(self.fwd)) > 0.999:
            up = Vector((0, 1, 0))
        self.right = self.fwd.cross(up).normalized()
        self.up = self.right.cross(self.fwd).normalized()
        self.tan_h = (sensor / 2.0) / lens               # tan(half horizontal fov)
        self.ortho_width = ortho_width

    def _ndc(self, xy):
        return 2.0 * xy[0] / self.W - 1.0, 2.0 * xy[1] / self.H - 1.0

    def ray_at(self, xy):
        nx, ny = self._ndc(xy)
        aspect = self.H / self.W
        if self.persp:
            d = self.fwd + self.right * (nx * self.tan_h) + self.up * (ny * self.tan_h * aspect)
            return self.eye.copy(), d.normalized()
        o = self.eye + self.right * (nx * self.ortho_width / 2) + self.up * (ny * self.ortho_width / 2 * aspect)
        return o, self.fwd.copy()

    def project(self, pt):
        v = Vector(pt) - self.eye
        z = v.dot(self.fwd)
        if z <= 1e-6:
            return None
        aspect = self.H / self.W
        x, y = v.dot(self.right), v.dot(self.up)
        if self.persp:
            nx, ny = x / (z * self.tan_h), y / (z * self.tan_h * aspect)
        else:
            nx, ny = x / (self.ortho_width / 2), y / (self.ortho_width / 2 * aspect)
        return ((nx + 1) * self.W / 2, (ny + 1) * self.H / 2)

    def metres_per_pixel(self, pt):
        if self.persp:
            z = (Vector(pt) - self.eye).dot(self.fwd)
            return 2 * z * self.tan_h / self.W
        return self.ortho_width / self.W


def view_set():
    """name -> (cam_dir from target to eye, up hint). The character faces -Y, its left is +X, up is +Z."""
    s20, c20 = math.sin(math.radians(20)), math.cos(math.radians(20))
    s30, c30 = math.sin(math.radians(30)), math.cos(math.radians(30))
    def yaw(deg):          # front camera turned toward the character's left (+X) by deg
        a = math.radians(deg)
        return (math.sin(a), -math.cos(a), 0)
    return {
        "front": ((0, -1, 0), (0, 0, 1)),
        "back": ((0, 1, 0), (0, 0, 1)),
        "side_along_left_arm": ((1, 0, 0), (0, 0, 1)),      # eye at the character's left, looks along the left arm
        "side_from_right": ((-1, 0, 0), (0, 0, 1)),         # eye at the character's right, the body is in front of the left arm
        "top": ((0, 0, 1), (0, 1, 0)),
        "q_front_charleft": ((math.sqrt(.5), -math.sqrt(.5), 0), (0, 0, 1)),   # 3/4, eye in front and on the character's left
        "q_front_charright": ((-math.sqrt(.5), -math.sqrt(.5), 0), (0, 0, 1)), # 3/4, eye in front and on the character's right
        "q_back_charleft": ((math.sqrt(.5), math.sqrt(.5), 0), (0, 0, 1)),
        "low_front_20up": ((0, -c20, -s20), (0, 0, 1)),     # eye below, looking up 20 degrees
        "high_front_30down": ((0, -c30, s30), (0, 0, 1)),
        "front_yaw15": (yaw(15), (0, 0, 1)),
        "front_yaw30": (yaw(30), (0, 0, 1)),
        "front_yaw60": (yaw(60), (0, 0, 1)),
    }


def stats(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return dict(n=0)
    return dict(n=len(xs), median=statistics.median(xs), max=xs[-1], min=xs[0])


def rig_joints(rig_file, rig_name, mesh_name):
    """Appends the rig armature and its mesh from a rig file into this session (never saved).
    Returns joints in the ARMATURE's local space (head_local), the armature and rig-mesh matrices and the rig mesh's local vertices."""
    with bpy.data.libraries.load(rig_file, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in (rig_name, mesh_name)]
    arm = [o for o in dst.objects if o and o.type == 'ARMATURE'][0]
    me = [o for o in dst.objects if o and o.type == 'MESH'][0]
    J = {}
    for side in "LR":
        b = arm.data.bones
        J[side] = dict(shoulder=Vector(b["DEF-upper_arm." + side].head_local), elbow=Vector(b["DEF-forearm." + side].head_local),
                       wrist=Vector(b["DEF-hand." + side].head_local))
        # chain checks: upper arm (2 segments) tail meets forearm head, forearm tail meets hand head
        J[side + "_chain"] = dict(
            upper_tail_to_elbow_mm=(Vector(b["DEF-upper_arm.%s.001" % side].tail_local) - J[side]["elbow"]).length * 1000 if ("DEF-upper_arm.%s.001" % side) in b else None,
            forearm_tail_to_wrist_mm=(Vector(b["DEF-forearm.%s.001" % side].tail_local) - J[side]["wrist"]).length * 1000 if ("DEF-forearm.%s.001" % side) in b else None,
            clavicle_head=list(b["DEF-shoulder." + side].head_local) if ("DEF-shoulder." + side) in b else None)
    verts = [Vector(v.co) for v in me.data.vertices]
    # appended objects that are not in a scene have no evaluated matrix_world: use the stored basis and parent inverse
    if me.parent == arm:
        mesh_from_arm = (me.matrix_parent_inverse @ me.matrix_basis).inverted()
    else:
        mesh_from_arm = me.matrix_basis.inverted() @ arm.matrix_basis
    return dict(J=J, arm_matrix=arm.matrix_basis.copy(), mesh_matrix=me.matrix_basis.copy(), mesh_from_arm=mesh_from_arm,
                mesh_parent=me.parent.name if me.parent else None, verts=verts, arm=arm, mesh=me)


def is_inside(ob_eval, world_pt):
    """Inside test by the closest surface point: inside when the point lies behind the surface normal there.
    Also returns the parity of 3 axis rays (odd = inside for a closed mesh) as a second opinion."""
    Mi = ob_eval.matrix_world.inverted()
    p = Mi @ Vector(world_pt)
    ok, loc, nor, idx = ob_eval.closest_point_on_mesh(p)
    if not ok:
        return None, None
    sign_inside = (p - loc).dot(nor) < 0
    odd = 0
    for d in (Vector((0.577, 0.577, 0.577)), Vector((-0.6, 0.48, -0.64)), Vector((0.31, -0.9, 0.3))):
        d = d.normalized()
        n, o = 0, p.copy()
        for _ in range(64):
            hit, loc2, _n, _i = ob_eval.ray_cast(o, d)
            if not hit:
                break
            n += 1
            o = loc2 + d * 1e-5
        odd += n % 2
    return sign_inside, odd >= 2


def dump(path, data):
    def conv(x):
        if isinstance(x, Vector):
            return [round(v, 6) for v in x]
        if isinstance(x, Matrix):
            return [list(r) for r in x]
        if isinstance(x, float):
            return round(x, 4)
        if isinstance(x, dict):
            return {str(k): conv(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [conv(v) for v in x]
        if isinstance(x, bpy.types.ID):
            return x.name
        return x
    with open(path, "w") as f:
        json.dump(conv(data), f, indent=1)
