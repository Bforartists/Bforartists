"""Does mathutils Quaternion(axis, angle) keep an angle past 180 deg, or wrap it?"""
import math
from mathutils import Quaternion
for d in (120, 200, 240, 360, 400, 480):
    q = Quaternion((0.3, 0.5, 0.81), math.radians(d)); n = Quaternion((0, 0, 1), math.radians(d))
    print("deg %4d  oblique %s  z-axis %s  expected z (cos, sin) of half: %.4f %.4f" % (d, tuple(round(x, 4) for x in q), tuple(round(x, 4) for x in n), math.cos(math.radians(d) / 2), math.sin(math.radians(d) / 2)))
