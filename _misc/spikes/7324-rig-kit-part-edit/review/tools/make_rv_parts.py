# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7324: the reviewer's own test armatures, hand-made style, none of them seen by the builder. No part contract is written: Part Edit must guess.
  rv_finger   a three-bone finger (DEF bones, slight curl), an off-chain curl control that drives the two outer bones, a driver that reads a bone length, a custom shape of fixed size
  rv_wing     a two-segment wing with three feather bones hanging off each segment (deform), a tip control with a Damped Track, a fold control off the chain
  rv_hindleg  a quadruped hind leg of three segments plus a toe (hip, stifle, hock, fetlock, toe tip), an IK chain of three with a pole in front of the stifle, DEF bones copying it
  rv_neck     neck of two bones and a head (centre part), a head control and a look target with a Damped Track
Writes review/blend/rv_parts.blend (all four), rv_live_dog.blend (the dog subject mesh and the hind leg beside it), rv_live_wing.blend (the bird wing mesh and the wing)."""
import bpy, os, sys, math
from mathutils import Vector
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(R, "blend")
MESHES = "" + os.environ.get("RIG_TESTFILES", ".") + "/meshes"


def shape(name, kind="circle"):
    me = bpy.data.meshes.new(name)
    if kind == "circle":
        n = 16
        vs = [(math.cos(2 * math.pi * i / n) * 0.5, 0, math.sin(2 * math.pi * i / n) * 0.5) for i in range(n)]
        me.from_pydata(vs, [(i, (i + 1) % n) for i in range(n)], [])
    else:
        vs = [(x, y, z) for x in (-0.5, 0.5) for y in (0, 1) for z in (-0.5, 0.5)]
        me.from_pydata(vs, [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)], [])
    return bpy.data.objects.new(name, me)


def make(name, loc, specs):
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(rig)
    rig.location = loc
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones
    for n, (h, t, par, o) in specs.items():
        e = eb.new(n)
        e.head, e.tail = Vector(h), Vector(t)
        e.align_roll(Vector(o.get("z", (0, 0, 1))))
        e.use_deform = bool(o.get("deform"))
    for n, (h, t, par, o) in specs.items():
        if par:
            eb[n].parent = eb[par]
            eb[n].use_connect = bool(o.get("connect"))
    bpy.ops.object.mode_set(mode='OBJECT')
    cols = {}
    for n, (h, t, par, o) in specs.items():
        cn = o.get("coll", "Bones")
        cols.setdefault(cn, arm.collections.new(cn)).assign(arm.bones[n])
    return rig


def driver(rig, path, idx, expr, var_path=None, bone=None, ttype=None):
    fc = rig.driver_add(path, idx) if idx is not None else rig.driver_add(path)
    d = fc.driver
    d.type = 'SCRIPTED'
    d.expression = expr
    v = d.variables.new()
    v.name = "v"
    if var_path:
        v.type = 'SINGLE_PROP'
        v.targets[0].id = rig
        v.targets[0].data_path = var_path
    else:
        v.type = 'TRANSFORMS'
        v.targets[0].id = rig
        v.targets[0].bone_target = bone
        v.targets[0].transform_type = ttype
        v.targets[0].transform_space = 'LOCAL_SPACE'
    return fc


def finger():
    P0 = Vector((0, 0, 1.0)); P1 = P0 + Vector((0.040, 0, -0.004)); P2 = P1 + Vector((0.029, 0, -0.006)); P3 = P2 + Vector((0.019, 0, -0.007))
    sp = {"DEF-finger_01.L": (P0, P1, None, dict(deform=True, coll="DEF")), "DEF-finger_02.L": (P1, P2, "DEF-finger_01.L", dict(deform=True, coll="DEF", connect=True)),
          "DEF-finger_03.L": (P2, P3, "DEF-finger_02.L", dict(deform=True, coll="DEF", connect=True)),
          "finger_curl.L": (P0 + Vector((0, 0, 0.02)), P0 + Vector((0.025, 0, 0.02)), None, dict(coll="CTL"))}
    rig = make("rv_finger", (0, 0, 0), sp)
    pb = rig.pose.bones
    cr = pb["DEF-finger_01.L"].constraints.new('COPY_ROTATION')
    cr.target, cr.subtarget, cr.target_space, cr.owner_space, cr.mix_mode, cr.use_y, cr.use_z, cr.name = rig, "finger_curl.L", 'LOCAL', 'LOCAL', 'ADD', False, False, "curl_base"
    for n in ("DEF-finger_02.L", "DEF-finger_03.L"):
        pb[n].rotation_mode = 'XYZ'
        driver(rig, 'pose.bones["%s"].rotation_euler' % n, 0, "v * 1.2", bone="finger_curl.L", ttype='ROT_X')
    pb["finger_curl.L"]["reach"] = 0.0
    driver(rig, 'pose.bones["finger_curl.L"]["reach"]', None, "v / 0.0293", var_path='pose.bones["DEF-finger_02.L"].length')    # an artist's normalisation by a bone length (constant baked in)
    pb["finger_curl.L"].custom_shape = shape("WGT-rv-circle")
    pb["finger_curl.L"].use_custom_shape_bone_size = False
    pb["finger_curl.L"].custom_shape_scale_xyz = (0.03, 0.03, 0.03)
    pb["finger_curl.L"].color.palette = 'THEME09'
    return rig


def wing():
    S = Vector((0.1, 0, 1.5)); Wr = Vector((0.5, -0.03, 1.52)); T = Vector((1.0, -0.10, 1.48))
    sp = {"DEF-wing_inner.L": (S, Wr, None, dict(deform=True, coll="DEF")), "DEF-wing_outer.L": (Wr, T, "DEF-wing_inner.L", dict(deform=True, coll="DEF", connect=True))}
    for k, (f, L) in enumerate(((0.25, 0.18), (0.55, 0.20), (0.85, 0.22))):
        h = S.lerp(Wr, f)
        sp["DEF-feather_in_%d.L" % (k + 1)] = (h, h + Vector((0.0, -L, 0.0)), "DEF-wing_inner.L", dict(deform=True, coll="Feathers"))
    for k, (f, L) in enumerate(((0.2, 0.25), (0.5, 0.28), (0.8, 0.30))):
        h = Wr.lerp(T, f)
        sp["DEF-feather_out_%d.L" % (k + 1)] = (h, h + Vector((0.3 * L, -L, 0.0)).normalized() * L, "DEF-wing_outer.L", dict(deform=True, coll="Feathers"))
    sp["wing_tip_ctl.L"] = (T, T + Vector((0.08, 0, 0)), None, dict(coll="CTL"))
    sp["wing_fold.L"] = (Wr + Vector((0, 0, 0.10)), Wr + Vector((0, 0, 0.16)), "DEF-wing_inner.L", dict(coll="CTL"))
    rig = make("rv_wing", (0, 0, 0), sp)
    pb = rig.pose.bones
    dt = pb["DEF-wing_outer.L"].constraints.new('DAMPED_TRACK')
    dt.target, dt.subtarget, dt.name = rig, "wing_tip_ctl.L", "aim_tip"
    cr = pb["DEF-wing_outer.L"].constraints.new('COPY_ROTATION')
    cr.target, cr.subtarget, cr.target_space, cr.owner_space, cr.mix_mode, cr.name = rig, "wing_fold.L", 'LOCAL', 'LOCAL', 'ADD', "fold"
    pb["wing_tip_ctl.L"].custom_shape = shape("WGT-rv-box", "box")
    return rig


def hindleg():
    H = Vector((0.15, 0.30, 0.75)); K = Vector((0.15, 0.22, 0.48)); Hk = Vector((0.15, 0.36, 0.22)); F = Vector((0.15, 0.33, 0.05)); Tt = Vector((0.15, 0.27, 0.0))
    x = (1, 0, 0)
    sp = {}
    for pre, coll, deform in (("ik_", "MCH", False), ("DEF-", "DEF", True)):
        sp[pre + "thigh.L"] = (H, K, None, dict(deform=deform, coll=coll, z=(0, -1, 0)))
        sp[pre + "shin.L"] = (K, Hk, pre + "thigh.L", dict(deform=deform, coll=coll, connect=True, z=(0, -1, 0)))
        sp[pre + "meta.L"] = (Hk, F, pre + "shin.L", dict(deform=deform, coll=coll, connect=True, z=(0, -1, 0)))
    sp["DEF-toe.L"] = (F, Tt, "DEF-meta.L", dict(deform=True, coll="DEF", connect=True, z=(0, 0, 1)))
    sp["foot_ik.L"] = (F, F + Vector((0, -0.10, 0)), None, dict(coll="CTL", z=(0, 0, 1)))
    sp["knee_pole.L"] = (K + Vector((0, -0.30, 0)), K + Vector((0, -0.35, 0)), None, dict(coll="CTL"))
    rig = make("rv_hindleg", (0, 0, 0), sp)
    pb = rig.pose.bones
    ik = pb["ik_meta.L"].constraints.new('IK')
    ik.target, ik.subtarget, ik.pole_target, ik.pole_subtarget, ik.chain_count, ik.name = rig, "foot_ik.L", rig, "knee_pole.L", 3, "leg_ik"
    for n in ("thigh", "shin", "meta"):
        c = pb["DEF-%s.L" % n].constraints.new('COPY_TRANSFORMS')
        c.target, c.subtarget = rig, "ik_%s.L" % n
    pb["foot_ik.L"].custom_shape = shape("WGT-rv-foot", "box")
    pb["foot_ik.L"].color.palette = 'THEME01'
    return rig


def neck():
    N0 = Vector((0, 0, 1.50)); N1 = Vector((0, 0.01, 1.58)); N2 = Vector((0, 0.02, 1.65)); Hd = Vector((0, 0.02, 1.85))
    sp = {"DEF-neck_01": (N0, N1, None, dict(deform=True, coll="DEF", z=(0, -1, 0))), "DEF-neck_02": (N1, N2, "DEF-neck_01", dict(deform=True, coll="DEF", connect=True, z=(0, -1, 0))),
          "DEF-head": (N2, Hd, "DEF-neck_02", dict(deform=True, coll="DEF", connect=True, z=(0, -1, 0))),
          "head_ctl": (N2, N2 + Vector((0, 0, 0.12)), None, dict(coll="CTL", z=(0, -1, 0))),
          "look": (Vector((0, -0.6, 1.75)), Vector((0, -0.6, 1.80)), None, dict(coll="CTL")),
          "MCH-eyes": (Vector((0, -0.08, 1.75)), Vector((0, -0.12, 1.75)), "DEF-head", dict(coll="MCH"))}
    rig = make("rv_neck", (0, 0, 0), sp)
    pb = rig.pose.bones
    cr = pb["DEF-head"].constraints.new('COPY_ROTATION')
    cr.target, cr.subtarget, cr.target_space, cr.owner_space, cr.name = rig, "head_ctl", 'WORLD', 'WORLD', "head_follow"
    dt = pb["MCH-eyes"].constraints.new('DAMPED_TRACK')
    dt.target, dt.subtarget, dt.name = rig, "look", "look_at"
    return rig


bpy.ops.wm.read_factory_settings(use_empty=True)
rigs = [finger(), wing(), hindleg(), neck()]
for r, x in zip(rigs, (0.0, 1.0, 2.5, 3.5)):
    r.location.x += x * 0          # all at the origin of their own space; the files that use them move them
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(B, "rv_parts.blend"), compress=True)
print("MADE rv_parts", [r.name for r in rigs])

# live subject files: the subject mesh and one part beside it
for mesh_file, part, loc, out in (("mesh__quad_dog.blend", "rv_hindleg", (10.0, 0.0, 0.0), "rv_live_dog.blend"), ("mesh__wing_bird.blend", "rv_wing", (21.0, 1.2, 0.0), "rv_live_wing.blend"),
                                  ("mesh__biped_light.blend", "rv_neck", None, "rv_live_neck.blend")):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MESHES, mesh_file))
    with bpy.data.libraries.load(os.path.join(B, "rv_parts.blend"), link=False) as (src, dst):
        dst.objects = [part]
    o = dst.objects[0]
    bpy.context.scene.collection.objects.link(o)
    if loc is None:
        m = next(ob for ob in bpy.data.objects if ob.type == 'MESH')
        bb = [m.matrix_world @ Vector(c) for c in m.bound_box]
        loc = (max(p.x for p in bb) + 0.5, 0.0, 0.0)
    o.location = loc
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(B, out), compress=True)
    print("MADE", out, [ob.name for ob in bpy.data.objects])
