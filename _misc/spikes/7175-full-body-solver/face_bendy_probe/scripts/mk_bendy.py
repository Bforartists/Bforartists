"""builds the three bendy test rigs (plain deform bones, bbone_segments > 1) into rigs/*.blend. bforartists -b --python mk_bendy.py -- <which> <out.blend>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
import rk
which, out = sys.argv[sys.argv.index("--") + 1:][:2]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

if which == "single":      # one bone, 16 segments, shaped by curve in/out + ease only; hangs along +X at z = 1, 1 m long
    bones = [dict(name="bend", head=(0, 0, 1), tail=(1, 0, 1), bbone_segments=16, bbone_curveinz=0.25, bbone_curveoutz=-0.25, bbone_curveinx=0.0, bbone_curveoutx=0.0, bbone_easein=1.6, bbone_easeout=0.6)]
    arm = rk.new_armature("BENDY SINGLE", bones)
    m = rk.tube_mesh("BENDY SINGLE mesh", [(0, 0, 1), (1, 0, 1)], 0.05, ring_step=0.02)
    rk.skin(m, arm, ["bend"], k=1)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='POSE')   # the animated part of a bendy bone: the POSE bone curve and ease values add to the rest ones; the deformation is pose shape minus rest shape
    pb = arm.pose.bones["bend"]; pb.bbone_curveinz = 0.35; pb.bbone_curveoutz = -0.35; pb.bbone_easein = 0.8; pb.bbone_easeout = -0.5
    bpy.ops.object.mode_set(mode='OBJECT')
elif which == "tail":      # chain of 5 deform bones, 10 segments each, automatic handles (connected chain), 2 m long, along +X, z=1
    N = 5; Ls = 0.4; bones = []
    for i in range(N):
        d = dict(name="tail.%02d" % (i + 1), head=(i * Ls, 0, 1), tail=((i + 1) * Ls, 0, 1), bbone_segments=10, bbone_handle_type_start='AUTO', bbone_handle_type_end='AUTO', bbone_x=0.04, bbone_z=0.04)
        if i: d.update(parent="tail.%02d" % i, connect=True)
        bones.append(d)
    arm = rk.new_armature("BENDY TAIL", bones)
    m = rk.tube_mesh("BENDY TAIL mesh", [(0, 0, 1), (N * Ls, 0, 1)], 0.06, ring_step=0.02, radius_fn=lambda t: 0.07 * (1 - 0.7 * t))
    rk.skin(m, arm, [b["name"] for b in bones], k=2, power=4.0)
elif which in ("arm", "arm_free"):  # arm_free = the same without Stretch To; fore is a connected child of upper; h_el follows upper, h_wr follows fore (handle bones that travel with the bones)
    FREE = which == "arm_free"       # two long bendy deform bones (upper arm, forearm) with tangent handles + Stretch To to control bones, as riggers build it
    U, F = 0.30, 0.28
    bones = [dict(name="root", head=(0, 0, 0.9), tail=(0, 0, 1.0), deform=False),
             dict(name="shoulder_ctl", head=(0, 0, 1.0), tail=(0.0, 0, 1.05), parent="root", deform=False),
             dict(name="elbow_ctl", head=(U, 0, 1.0), tail=(U, 0, 1.05), parent="root", deform=False),
             dict(name="wrist_ctl", head=(U + F, 0, 1.0), tail=(U + F, 0, 1.05), parent="root", deform=False),
             dict(name="h_sh", head=(0, 0, 1.0), tail=(0.06, 0, 1.0), parent="shoulder_ctl", deform=False),
             dict(name="h_el", head=(U - 0.03, 0, 1.0), tail=(U + 0.03, 0, 1.0), parent="elbow_ctl", deform=False),
             dict(name="h_wr", head=(U + F - 0.03, 0, 1.0), tail=(U + F + 0.03, 0, 1.0), parent="wrist_ctl", deform=False),
             dict(name="upper", head=(0, 0, 1.0), tail=(U, 0, 1.0), parent="shoulder_ctl", bbone_segments=12, bbone_handle_type_start='TANGENT', bbone_custom_handle_start="h_sh", bbone_handle_type_end='TANGENT', bbone_custom_handle_end="h_el", bbone_x=0.04, bbone_z=0.04),
             dict(name="fore", head=(U, 0, 1.0), tail=(U + F, 0, 1.0), parent="elbow_ctl", bbone_segments=12, bbone_handle_type_start='TANGENT', bbone_custom_handle_start="h_el", bbone_handle_type_end='TANGENT', bbone_custom_handle_end="h_wr", bbone_x=0.04, bbone_z=0.04)]
    if FREE:
        for d in bones:
            if d["name"] == "fore": d.update(parent="upper", connect=True)
            if d["name"] == "h_el": d.update(parent="upper")
            if d["name"] == "h_wr": d.update(parent="fore")
    arm = rk.new_armature("BENDY ARM", bones)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='POSE')
    for bn, tg in ((("upper", "elbow_ctl"), ("fore", "wrist_ctl")) if not FREE else ()):
        c = arm.pose.bones[bn].constraints.new('STRETCH_TO'); c.target = arm; c.subtarget = tg; c.volume = 'VOLUME_XZX'
    for bn in ("h_el",):
        pass
    bpy.ops.object.mode_set(mode='OBJECT')
    m = rk.tube_mesh("BENDY ARM mesh", [(0, 0, 1), (U + F, 0, 1)], 0.05, ring_step=0.02, radius_fn=lambda t: 0.06 * (1 - 0.5 * t))
    rk.skin(m, arm, ["upper", "fore"], k=2, power=4.0)
arm.show_in_front = True
bpy.ops.wm.save_as_mainfile(filepath=out); print("SAVED", out, [b.name for b in arm.data.bones])
