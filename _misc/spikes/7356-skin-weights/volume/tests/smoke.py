# What it is: first run of the method on a two-bone tube (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
reset()
ob = mesh("tube", *tube((-2, 0, 0), (2, 0, 0), 0.25, 24, 80))
arm = armature([("a", (-2, 0, 0), (0, 0, 0)), ("b", (0, 0, 0), (2, 0, 0))])
res = volume_heat.compute_weights(ob, arm, {"keep": True})
print(brief(res))
print(res["iterations"])
