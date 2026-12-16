"""Shared helpers of the review scripts (written for this review; independent of the prototype's test code).
Own pixel camera: a region of 1500 x 900 pixels, 50 mm lens on a 36 mm sensor (perspective), 2.5 m wide (orthographic, ray origin
500 m behind the eye as in the viewport). Views by azimuth (degrees around Z, 0 = eye in front of the character looking along +Y,
positive = eye moves to the character's left, +X) and elevation (positive = eye above, looking down)."""
import sys, os, json, math, random, statistics
import bpy
from mathutils import Vector, Matrix
RV = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # review/
WORK = os.path.dirname(RV)                                                 # the prototype's folder (read-only)
CODE = os.environ.get("RV_CODE") or os.path.join(WORK, "code")      # RV_CODE: run the same checks on review/code_patched
sys.path.insert(0, CODE)
W_PX, H_PX = 1500, 900


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def write_json(name, data):
    if os.environ.get("RV_CODE"):
        name = name[:-5] + "_patched.json"
    p = os.path.join(RV, "results", name)
    json.dump(data, open(p, "w"), indent=1, default=lambda o: list(o) if hasattr(o, "__len__") else str(o))
    return p


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


class PixCam:
    def __init__(self, target, az, el, mode, dist=5.0):
        self.mode, self.dist = mode, dist
        a, e = math.radians(az), math.radians(el)
        # eye direction from the target: front = -Y; azimuth turns toward +X
        eye_dir = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        self.fwd = -eye_dir.normalized()
        up0 = Vector((0, 0, 1)) if abs(self.fwd.z) < 0.99 else Vector((0, 1, 0))
        self.right = self.fwd.cross(up0).normalized()
        self.up = self.right.cross(self.fwd).normalized()
        self.target = Vector(target)
        self.eye = self.target - self.fwd * dist
        self.f_px = W_PX * 50.0 / 36.0                    # focal length in pixels
        self.ortho_m_per_px = 2.5 / W_PX

    def ray_px(self, px, py):
        x, y = px - W_PX / 2, py - H_PX / 2
        if self.mode == "ortho":
            o = self.eye - self.fwd * 500.0 + self.right * (x * self.ortho_m_per_px) + self.up * (y * self.ortho_m_per_px)
            return o, self.fwd.copy()
        d = (self.fwd * self.f_px + self.right * x + self.up * y).normalized()
        return self.eye.copy(), d

    def px_of(self, p):
        v = Vector(p) - self.eye
        z = v.dot(self.fwd)
        if self.mode == "ortho":
            return (W_PX / 2 + v.dot(self.right) / self.ortho_m_per_px, H_PX / 2 + v.dot(self.up) / self.ortho_m_per_px)
        return (W_PX / 2 + v.dot(self.right) * self.f_px / z, H_PX / 2 + v.dot(self.up) * self.f_px / z)

    def m_per_px(self, p):
        if self.mode == "ortho":
            return self.ortho_m_per_px
        return (Vector(p) - self.eye).dot(self.fwd) / self.f_px


def jitter_px(cam, p, rng, sigma=0.004, cut=0.010):
    """Gaussian aim error, sigma per axis in metres at the target, cut at `cut`"""
    while True:
        dx, dy = rng.gauss(0, sigma), rng.gauss(0, sigma)
        if math.hypot(dx, dy) <= cut:
            break
    px, py = cam.px_of(p)
    k = cam.m_per_px(p)
    return px + dx / k, py + dy / k


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length


def poly_dist(p, poly):
    return min(seg_dist(p, a, b) for a, b in zip(poly, poly[1:]))


def inside(dg, obj, p):
    """ray parity in +X and -X against obj only (Scene.ray_cast, other objects passed through)"""
    sc = dg.scene
    for sg in (1, -1):
        d = Vector((sg, 0, 0))
        o, n = Vector(p), 0
        for _ in range(64):
            hit, loc, nor, _f, ob, _m = sc.ray_cast(dg, o, d, distance=50.0)
            if not hit:
                break
            if ob == obj:
                n += 1
            o = loc + d * 1e-4
        if n % 2 == 0:
            return False
    return True
