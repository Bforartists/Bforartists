import sys; sys.dont_write_bytecode = True
import numpy as np
from drawrc import *
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/rigcreator/results/")
zb = np.load(V + "tasks_base/caps_rigcreator_v53_base.npz"); zr = np.load(V + "tasks_read/caps_rigcreator_v53_read.npz")
feet = ["foot_L", "foot_R", "toe_L", "toe_R"]
sheet("rc_4_went_wrong.png", "Rig Creator light biped: what went wrong (first map = deform bones read; read map = rot_* bones read)", [
    col(zb, "T01_A", "first map, T01:\nhand 53 mm short", ["hips"]),
    col(zb, "T09_A", "first map, T09:\nhand 150 mm short", feet),
    col(zr, "T09_A", "read map, T09:\nsame task, 10 mm miss", feet),
    col(zr, "T02_A", "read map, T02:\nspine twist not followed", ["hips", "head"])],
    "Ghost = start, solid = end (rig mesh), red ring = pin at start, yellow x = mouse target. First map: arm and leg are read from deform bones that carry only part of the twist,\n"
    "so the solver thinks the arm is elsewhere than the rig shows it (53-160 mm). T02 (right): the lower spine cannot be followed (rig-solver gap 166 mm at the left hand).", size=(18, 10))
