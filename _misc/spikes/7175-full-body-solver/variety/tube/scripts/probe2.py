import sys, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
from mathutils import Quaternion
G = tl.init("T12"); R = G["R"]; pb = R.pb["t03"]
for lab, q in [("twist y 20", Quaternion((0,1,0), math.radians(20))), ("bend x 20", Quaternion((1,0,0), math.radians(20))), ("mix", Quaternion((1,0,0), math.radians(20)) @ Quaternion((0,1,0), math.radians(20)))]:
    tl.reset(); pb.rotation_quaternion = q; R.vl.update()
    b, t, rv = tl.bend_twist(); P, D = R.joint_world()
    print(lab, "bend", np.round(b[:5],1), "twist", np.round(t[:5],1), "roll", tl.twist_report(D)["roll_deg"][:5])
