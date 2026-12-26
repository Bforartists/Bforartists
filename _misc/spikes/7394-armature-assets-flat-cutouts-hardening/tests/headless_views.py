"""Headless views for the tests: orthographic and perspective, same interface as the viewport view."""
import math
from mathutils import Vector, Matrix

# name -> (direction the camera looks along, up vector)
S = math.sqrt(0.5)
VIEWS = {
    "front":       (Vector((0, 1, 0)),      Vector((0, 0, 1))),   # character faces -Y: looking along +Y sees the front
    "back":        (Vector((0, -1, 0)),     Vector((0, 0, 1))),
    "left_side":   (Vector((-1, 0, 0)),     Vector((0, 0, 1))),
    "top":         (Vector((0, 0, -1)),     Vector((0, 1, 0))),
    "three_q_fl":  (Vector((S, S, 0)),      Vector((0, 0, 1))),   # 45 degrees, camera in front-left (-X,-Y)
    "three_q_fr":  (Vector((-S, S, 0)),     Vector((0, 0, 1))),   # camera in front-right (+X,-Y)
    "low_front_up": (Vector((0, math.cos(math.radians(20)), math.sin(math.radians(20)))), Vector((0, -math.sin(math.radians(20)), math.cos(math.radians(20))))),
}


class MatView:
    """focus = the character's centre; the eye sits 5 m back from it. Pixels are metres on the image plane (scale 1)."""
    def __init__(self, name, focus, perspective, dist=5.0, lens_mm=50.0, sensor_mm=36.0):
        self.name, self.persp = name, perspective
        fwd, up = VIEWS[name]
        fwd = fwd.normalized()
        self.fwd = fwd
        self.right = fwd.cross(up).normalized()
        self.up = self.right.cross(fwd).normalized()
        self.focus, self.dist = Vector(focus), dist
        self.eye = self.focus - fwd * dist
        self.f = lens_mm / sensor_mm      # focal length in image-width units (image plane width = 1)

    def ray_at(self, xy):
        x, y = xy
        if self.persp:
            p = self.eye + self.fwd * self.f + self.right * x + self.up * y
            return self.eye.copy(), (p - self.eye).normalized()
        # like the viewport: the orthographic origin lies far behind the eye (clip_end / 2, 500 m with the default clip_end)
        return self.eye - self.fwd * 500.0 + self.right * x + self.up * y, self.fwd.copy()

    def project(self, pt):
        v = Vector(pt) - self.eye
        z = v.dot(self.fwd)
        if z <= 1e-6:
            return None
        x, y = v.dot(self.right), v.dot(self.up)
        if self.persp:
            return (x * self.f / z, y * self.f / z)
        return (x, y)

    def world_per_unit(self, pt):
        """metres at the point per image unit (to jitter by a world length)"""
        if not self.persp:
            return 1.0
        z = (Vector(pt) - self.eye).dot(self.fwd)
        return z / self.f

VIEWS["three_q_bl"] = (Vector((S, -S, 0)), Vector((0, 0, 1)))       # round 3: eighth view, camera behind-left
