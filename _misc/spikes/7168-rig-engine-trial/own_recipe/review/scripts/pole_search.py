"""Wide pole-flip search. The IK control of each limb is moved over a 3D grid around the limb root (in front of,
behind, above, across), the pole stays at one place, and the knee/elbow direction is read.

  bforartists -b --factory-startup <file> --python pole_search.py -- <pose adapter.json> <out.json>

A point counts if the target is reachable (distance < 0.97 of the rest limb length) and the pole is at least 15 deg
off the root-target line (otherwise the pole plane is undefined for any rig). 'wrong side' = knee more than 5 deg
off the pole direction around the root-target axis; 'jump' = knee direction changes by more than 30 deg between
grid neighbours 10 cm apart.
"""
import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rr import R, knee_metrics
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
AD = json.load(open(argv[0]))
r = R(AD["armature"])
C = AD["ctrl"]
res = {}
LIMBS = {"leg": ("DEF-thigh", "DEF-shin", "DEF-foot", "foot", "pole_leg", Vector((0, -0.5, 0)), "knee"),
         "arm": ("DEF-upper_arm", "DEF-forearm", "DEF-hand", "hand", "pole_arm", Vector((0, 0.4, 0)), "elbow")}


def settle():
    r.reset()
    r.apply_settings(AD["settings"])


for side in ("L", "R"):
    for limb, (a, b, c, ctl, pole, poff, joint) in LIMBS.items():
        A, B, Cc = "%s.%s" % (a, side), "%s.%s" % (b, side), "%s.%s" % (c, side)
        ctrl, polec = C["%s.%s" % (ctl, side)], C["%s.%s" % (pole, side)]
        root = r.bones[A].head_local.copy()
        L = (r.bones[A].head_local - r.bones[B].head_local).length + (r.bones[B].head_local - r.bones[Cc].head_local).length
        for pole_mode in ("rig_default", "common"):
            pts = {}
            stats = {"valid": 0, "wrong_side": 0, "worst_angle": 0.0, "worst_at": None, "max_off_plane_mm": 0.0,
                     "degenerate_or_unreachable": 0}
            rng = [i * 0.1 for i in range(-6, 7)]
            for ix, dx in enumerate(rng):
                for iy, dy in enumerate(rng):
                    for iz, dz in enumerate([i * 0.1 for i in range(-9, 5)]):
                        tgt = root + Vector((dx, dy, dz))
                        settle()
                        if pole_mode == "common":
                            r.move_to(polec, r.bones[B].head_local + poff)
                        r.upd()
                        # move the control so the limb end target lands at tgt (control keeps its orientation)
                        off = tgt - r.head(Cc)
                        r.move(ctrl, list(off))
                        reach = (tgt - root).length / L
                        off_mm, ang, pa = knee_metrics(r, A, B, Cc, polec)
                        miss = (r.head(Cc) - tgt).length * 1000
                        if reach <= 0.97 and reach >= 0.15:
                            stats["max_target_miss_mm"] = max(stats.get("max_target_miss_mm", 0), round(miss, 2))
                        if reach <= 0.97 and reach >= 0.15 and pa is not None and (pa < 15 or pa > 165):
                            stats["near_pole_line_points"] = stats.get("near_pole_line_points", 0) + 1
                            if ang is None or abs(ang) > 5:
                                stats["near_pole_line_wrong_side"] = stats.get("near_pole_line_wrong_side", 0) + 1
                        if reach > 0.97 or reach < 0.15 or ang is None or pa is None or pa < 15 or pa > 165:
                            stats["degenerate_or_unreachable"] += 1
                            continue
                        stats["valid"] += 1
                        pts[(ix, iy, iz)] = ang
                        stats["max_off_plane_mm"] = max(stats["max_off_plane_mm"], off_mm)
                        if abs(ang) > 5:
                            stats["wrong_side"] += 1
                        if abs(ang) > abs(stats["worst_angle"]):
                            stats["worst_angle"] = round(ang, 1)
                            stats["worst_at"] = [round(x, 2) for x in (dx, dy, dz)]
            jumps = 0
            worst_jump = 0.0
            for (ix, iy, iz), ang in pts.items():
                for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
                    q = (ix + d[0], iy + d[1], iz + d[2])
                    if q in pts:
                        j = abs(((pts[q] - ang + 180) % 360) - 180)
                        worst_jump = max(worst_jump, j)
                        if j > 30:
                            jumps += 1
            stats["neighbour_jumps_over_30deg"] = jumps
            stats["worst_neighbour_jump_deg"] = round(worst_jump, 1)
            stats["max_off_plane_mm"] = round(stats["max_off_plane_mm"], 2)
            res["%s.%s/%s" % (limb, side, pole_mode)] = stats
            print("POLE", limb, side, pole_mode, stats)
json.dump(res, open(argv[1], "w"), indent=1)
print("POLE_SEARCH DONE")
