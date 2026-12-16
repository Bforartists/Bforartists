"""Build the test rigs into ../blend: straight6, s12, branch, arms (each: armature + tube mesh(es) with automatic weights).
Run: run_bfa.sh - tests/make_fixtures.py"""
import os, math, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *


def save(name):
    os.makedirs(BLEND, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, name + ".blend"), compress=True)
    print("saved", name)


def chain_from_path(path, count, prefix):
    pts = resample(path, count)
    return ([("%s.%03d" % (prefix, i + 1)) for i in range(count)], pts)


def build_straight():
    clear_scene()
    path = path_points('straight')
    names, pts = chain_from_path(path, 6, "Tail")
    arm = make_armature("Rig", [(names, pts)])
    tube = make_tube("Tube", path, 0.1, 60)
    bind_auto(arm, [tube])
    save("straight6")


def build_s():
    clear_scene()
    path = path_points('s')
    names, pts = chain_from_path(path, 12, "Snake")
    arm = make_armature("Rig", [(names, pts)])
    tube = make_tube("Tube", path, 0.1, 120)
    bind_auto(arm, [tube])
    save("s12")


def build_branch():
    clear_scene()
    trunk = path_points('straight')
    tn, tp = chain_from_path(trunk, 6, "Trunk")
    # side branch leaves at joint 3 (z = 1.5), 3 bones, going up and out
    bp = [tp[3] + Vector((0.4 * i, 0.0, 0.3 * i)) for i in range(4)]
    bn = ["Branch.%03d" % (i + 1) for i in range(3)]
    arm = make_armature("Rig", [(tn, tp), (bn, bp, "Trunk.003", True)])
    t1 = make_tube("TubeTrunk", trunk, 0.1, 60)
    t2 = make_tube("TubeBranch", resample(bp, 30), 0.07, 30)
    bind_auto(arm, [t1, t2])
    save("branch")


def build_arms():
    clear_scene()
    # T-pose arms with an elbow bend, root bone "chest"; mirrored pair, X-mirror on
    L = [Vector(p) for p in [(0.15, 0, 1.5), (0.5, -0.04, 1.5), (0.85, 0.1, 1.5), (1.1, 0.12, 1.5)]]
    R = [Vector((-p.x, p.y, p.z)) for p in L]
    names_l = ["upper_arm.L", "forearm.L", "hand.L"]
    names_r = ["upper_arm.R", "forearm.R", "hand.R"]
    arm = make_armature("Rig", [(["chest"], [Vector((0, 0, 1.3)), Vector((0, 0, 1.6))]),
                                (names_l, L, "chest", False), (names_r, R, "chest", False)], mirror=True)
    tl = make_tube("TubeL", resample(L, 40), 0.05, 40)
    tr = make_tube("TubeR", resample(R, 40), 0.05, 40)
    bind_auto(arm, [tl, tr])
    save("arms")


for f in (build_straight, build_s, build_branch, build_arms):
    f()
