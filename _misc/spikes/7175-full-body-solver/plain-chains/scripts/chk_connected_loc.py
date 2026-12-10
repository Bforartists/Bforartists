import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, numpy as np
from mathutils import Vector
R, m, g, p = pl.make_rig("C1", tag="_chk")
m0 = pl.mesh_pts(R); R.pb["fore"].location = Vector((0.03, 0.02, 0.0)); R.vl.update()
print("CONNECTED_LOC_EFFECT mesh move mm:", pl.maxmm(pl.mesh_pts(R), m0), "use_connect", R.bones["fore"].use_connect)
