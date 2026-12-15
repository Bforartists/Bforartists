"""Q2 segment rule: what does a segment count buy? One bendy bone of 1 m on a tube of radius 0.1 (200 sections), bent 90 degrees
into a quarter circle (tail control moved to the arc end and turned 90 degrees). For 2..32 segments: largest angle between
neighbouring cross-sections (the ideal for a perfect arc is 90/199 = 0.45 degrees), largest distance of the section centres from the
true arc, and the smallest section radius relative to rest (pinching on the inner side of the bend). Same for a 40 mm radius tube.
Run: run_bfa.sh - tests/q2_segments.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
rows = []
RINGS, SIDES = 200, 12


def run(radius, seg):
    clear_scene()
    path = path_points('straight', length=1.0, n=40)
    arm = make_armature("Rig", [(["B"], [Vector((0, 0, 0)), Vector((0, 0, 1))])])
    tube = make_tube("Tube", path, radius, RINGS, SIDES)
    bind_auto(arm, [tube])
    convert(arm, units='ALL', segments_mode='FIXED', segments=seg, stretch=True)
    to_mode(arm, 'POSE')
    R = 2.0 / math.pi
    ang = math.pi / 2
    c1 = arm.pose.bones["B.ctrl.001"]; c2 = arm.pose.bones["B.ctrl.002"]
    # tail control: head at the arc end (R, 0, R), turned 90 degrees about Y; the head control stays
    rest3 = c2.bone.matrix_local.to_3x3()
    c2.matrix = Matrix.Translation(Vector((R, 0, R))).to_4x4() @ (Matrix.Rotation(ang, 3, Vector((0, 1, 0))) @ rest3).to_4x4()
    bpy.context.view_layer.update()
    V = eval_verts(tube)
    a = ring_angles(V, RINGS, SIDES)
    C = ring_centres(V, RINGS, SIDES)
    # ideal arc: arclength from the sections' own spacing (the rest sections are 1 m / 199 apart): point at s on the quarter circle
    s = np.linspace(0, 1.0, RINGS)
    ideal = np.stack([R * (1 - np.cos(s / R)), np.zeros_like(s), R * np.sin(s / R)], 1)
    ideal[:, 0] = R - R * np.cos(s / R)
    dev = np.linalg.norm(C - ideal, axis=1)
    Rr = V.reshape(RINGS, SIDES, 3)
    rad = np.linalg.norm(Rr - Rr.mean(1, keepdims=True), axis=2).mean(1)
    rows.append(dict(radius=radius, segments=seg, max_section_angle_deg=float(a.max()), ideal_deg=90.0 / (RINGS - 1),
                     centre_dev_max_m=float(dev.max()), min_section_radius_ratio=float(rad.min() / radius), unit_over_radius=1.0 / radius))
    print(rows[-1])

for radius in (0.1, 0.04):
    for seg in (2, 4, 8, 10, 16, 25, 32):
        run(radius, seg)
save_json("q2_segments.json", rows)
