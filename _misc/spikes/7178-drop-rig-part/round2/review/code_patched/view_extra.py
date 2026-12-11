"""More headless views for round 2 (adds the 60 degree view to round 1's list)."""
import math
from mathutils import Vector
import headless_views as hv
a = math.radians(60)
hv.VIEWS["deg60_arm"] = (Vector((-math.sin(a), math.cos(a), 0)), Vector((0, 0, 1)))     # eye on the arm's side, turned 60 degrees from the front
