"""Option 1 baseline: "our own light recipe" for a leg and an arm.

Plain bones and constraints only. No drivers, no custom properties, no script, no widgets.
Run with the Rigify split file of the subject loaded (it supplies the landmarks and the mesh):

  bforartists -b --factory-startup rigify__leg_single.blend --python build_own.py -- leg  <out.blend>
  bforartists -b --factory-startup rigify__biped_light.blend --python build_own.py -- arm <out.blend>

Recipe (one table of bones, one table of constraints, one small builder):

  result chain (animated directly = the FK chain): thigh/upper_arm, shin/forearm, foot/hand, [toe]
  IK: ONE Inverse Kinematics constraint on the last chain bone (chain of 3, use_tail, rotation on) whose
      influence is the IK/FK switch (0 = FK, 1 = IK). Target control + pole control. No second chain.
  foot roll (leg): 3 pivot bones, each one Transformation constraint from one roll control (clamped ranges)
  twist: one extra deform bone per segment (lower half), one constraint each
"""
import bpy
import sys
import math
import bmesh
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:]
KIND, OUT = args[0], args[1]

FLEX = 0.5  # twist share on the lower half bone


def V(v):
    return Vector(v)


def build():
    src_rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith('RIG ')][0]
    src_mesh = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith('RGF')][0]
    meta = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith('META')]
    sb = src_rig.data.bones
    if KIND == 'leg':
        hip, knee = V(sb['DEF-thigh.L'].head_local), V(sb['DEF-shin.L'].head_local)
        ankle, ball, tip = V(sb['DEF-foot.L'].head_local), V(sb['DEF-toe.L'].head_local), V(sb['DEF-toe.L'].tail_local)
        heel = None
        for m in meta:
            hb = m.data.bones.get('heel.02.L')
            if hb:
                heel = (V(hb.head_local) + V(hb.tail_local)) / 2
        if heel is None:
            heel = Vector((ankle.x, ankle.y + 0.05, 0.0))
        seg_names = ("thigh", "shin", "foot")
    else:
        hip, knee = V(sb['DEF-upper_arm.L'].head_local), V(sb['DEF-forearm.L'].head_local)
        ankle, ball = V(sb['DEF-hand.L'].head_local), V(sb['DEF-hand.L'].tail_local)
        tip = heel = None
        seg_names = ("upper_arm", "forearm", "hand")
    mw = src_rig.matrix_world.copy()

    # --- geometry derived from the landmarks -----------------------------------------------
    axis = (ankle - hip).normalized()
    knee_on_line = hip + axis * (knee - hip).dot(axis)
    bend = (knee - knee_on_line)
    if bend.length < 1e-6:
        raise RuntimeError("limb is exactly straight: no bend direction")
    bend_dir = bend.normalized()
    hinge = bend_dir.cross(axis).normalized()   # positive rotation about hinge flexes the joint
    print("hinge", hinge, "bend_dir", bend_dir, "bend offset mm", bend.length * 1000)

    # --- scene objects ------------------------------------------------------------------------
    name = "own " + KIND
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    coll = bpy.data.collections.new("OWN " + KIND.upper())
    bpy.context.scene.collection.children.link(coll)
    coll.objects.link(rig)
    rig.matrix_world = mw
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones

    def bone(n, head, tail, parent=None, connect=False, xaxis=None, deform=False):
        b = eb.new(n)
        b.head, b.tail = Vector(head), Vector(tail)
        y = (b.tail - b.head).normalized()
        x = xaxis if xaxis is not None else hinge
        # keep x perpendicular to y: local X = hinge projected
        z = x.cross(y)
        if z.length > 1e-6:
            b.align_roll(z.normalized())
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        b.use_deform = deform
        return b

    def mid(a, b):
        return (a + b) / 2

    groundpt = Vector((ankle.x, ankle.y, 0.0)) if KIND == 'leg' else hip.copy()
    n0, n1, n2 = seg_names
    root_tail = groundpt + Vector((0, 0.1, 0)) if KIND == 'leg' else groundpt + Vector((0, 0.1, 0))
    bone("root", groundpt, root_tail, xaxis=Vector((1, 0, 0)))
    # result chain
    bone(n0, hip, knee, "root")
    bone(n1, knee, ankle, n0, True)
    bone(n2, ankle, ball, n1, True)
    if KIND == 'leg':
        bone("toe", ball, tip, n2, True, deform=True)
    # deform bones: upper/lower half per segment (the lower half is the twist bone)
    bone("DEF-" + n0, hip, mid(hip, knee), n0, deform=True)
    bone("DEF-" + n0 + ".twist", mid(hip, knee), knee, n0, deform=True)
    bone("DEF-" + n1, knee, mid(knee, ankle), n1, deform=True)
    bone("DEF-" + n1 + ".twist", mid(knee, ankle), ankle, n1, deform=True)
    eb[n2].use_deform = True
    # IK controls
    pole = knee + bend_dir * 0.5 * ((knee - hip).length + (ankle - knee).length) * 0.6
    bone("ik_pole", pole, pole + Vector((0, 0, 0.05)) if KIND == 'leg' else pole + Vector((0, 0, 0.05)),
         "root", xaxis=Vector((1, 0, 0)))
    foot_dir = (ball - ankle).normalized()
    if KIND == 'leg':
        bone("ik_foot", Vector((heel.x, heel.y, 0)), Vector((ball.x, ball.y, 0)), "root", xaxis=hinge)
        bone("foot_roll", Vector((heel.x, heel.y + 0.06, 0.06)), Vector((heel.x, heel.y + 0.06, 0.11)),
             "ik_foot", xaxis=hinge)
        pv = hinge
        bone("mch_tip", Vector((tip.x, tip.y, 0)), Vector((tip.x, tip.y - 0.03, 0)), "ik_foot", xaxis=pv)
        bone("mch_heel", Vector((heel.x, heel.y, 0)), Vector((heel.x, heel.y - 0.03, 0)), "mch_tip", xaxis=pv)
        bone("mch_ball", Vector((ball.x, ball.y, 0)), Vector((ball.x, ball.y - 0.03, 0)), "mch_heel", xaxis=pv)
        tgt_parent = "mch_ball"
    else:
        tgt_parent = "root"
    # IK target: head at the tip of the last chain bone, same orientation as that bone
    last = eb[n2]
    tgt_len = last.length
    t = eb.new("ik_target")
    t.head = Vector(ball)
    t.tail = Vector(ball) + foot_dir * (0.08 if KIND == 'leg' else tgt_len)
    t.roll = last.roll
    t.parent = eb[tgt_parent]
    t.use_deform = False
    # bone collections
    bpy.ops.object.mode_set(mode='OBJECT')
    ctrl_names = ["root", n0, n1, n2, "ik_target", "ik_pole"] + (["toe", "ik_foot", "foot_roll"] if KIND == 'leg' else [])
    mch_names = ["mch_tip", "mch_heel", "mch_ball"] if KIND == 'leg' else []
    c_ctrl = arm.collections.new("Controls")
    c_mch = arm.collections.new("Mechanism")
    c_def = arm.collections.new("Deform")
    for b in arm.bones:
        if b.name.startswith("DEF-"):
            c_def.assign(b)
        elif b.name in mch_names:
            c_mch.assign(b)
        else:
            c_ctrl.assign(b)
    c_def.is_visible = False
    c_mch.is_visible = False

    # --- constraints ------------------------------------------------------------------------
    pb = rig.pose.bones
    for p in pb:
        p.rotation_mode = 'XYZ'
    ik = pb[n2].constraints.new('IK')
    ik.name = "IK"
    ik.target, ik.subtarget = rig, "ik_target"
    ik.pole_target, ik.pole_subtarget = rig, "ik_pole"
    ik.chain_count = 3
    ik.use_tail = True
    ik.use_stretch = False
    ik.use_rotation = True
    ik.orient_weight = 1.0
    ik.influence = 1.0
    # twist: upper segment's lower half follows half of the next bone's twist about the limb axis
    c = pb["DEF-" + n0 + ".twist"].constraints.new('COPY_ROTATION')
    c.name = "twist"
    c.target, c.subtarget = rig, n1
    c.use_x = c.use_z = False
    c.use_y = True
    c.target_space = c.owner_space = 'LOCAL'
    c.mix_mode = 'ADD'
    c.influence = FLEX
    if KIND == 'arm':
        c2 = pb["DEF-" + n1 + ".twist"].constraints.new('COPY_ROTATION')
        c2.name = "twist"
        c2.target, c2.subtarget = rig, n2
        c2.use_x = c2.use_z = False
        c2.use_y = True
        c2.target_space = c2.owner_space = 'LOCAL'
        c2.mix_mode = 'ADD'
        c2.influence = FLEX
    if KIND == 'leg':
        # the foot bone points forward, so the shin's axial twist is the foot's rotation about its own Z
        tr = pb["DEF-shin.twist"].constraints.new('TRANSFORM')
        tr.name = "twist"
        tr.target, tr.subtarget = rig, "foot"
        tr.target_space = tr.owner_space = 'LOCAL'
        tr.map_from = 'ROTATION'
        tr.map_to = 'ROTATION'
        tr.map_to_y_from = 'Z'
        tr.from_min_z_rot, tr.from_max_z_rot = -math.pi, math.pi
        tr.to_min_y_rot, tr.to_max_y_rot = -math.pi * FLEX, math.pi * FLEX
        tr.mix_mode_rot = 'ADD'
        # foot roll: three pivots, each one Transformation constraint from the roll control
        for (nm, lo, hi, tlo, thi) in (("mch_tip", 60, 180, 0, 120), ("mch_heel", -90, 0, -90, 0),
                                       ("mch_ball", 0, 60, 0, 60)):
            t_ = pb[nm].constraints.new('TRANSFORM')
            t_.name = "roll"
            t_.target, t_.subtarget = rig, "foot_roll"
            t_.target_space = t_.owner_space = 'LOCAL'
            t_.map_from = 'ROTATION'
            t_.map_to = 'ROTATION'
            t_.map_to_x_from = 'X'
            t_.from_min_x_rot, t_.from_max_x_rot = math.radians(lo), math.radians(hi)
            t_.to_min_x_rot, t_.to_max_x_rot = math.radians(tlo), math.radians(thi)
            t_.mix_mode_rot = 'ADD'

    # --- pole angle: the value that leaves the rest pose unchanged --------------------------------
    bpy.context.view_layer.update()

    def err():
        bpy.context.view_layer.update()
        e = 0.0
        for nm, pt in ((n1, knee), (n2, ankle)):
            e += (pb[nm].head - pt).length
        return e
    best = (1e9, 0.0)
    for deg in range(-180, 180, 2):
        ik.pole_angle = math.radians(deg)
        e = err()
        if e < best[0]:
            best = (e, deg)
    for step in (1.0, 0.25, 0.05):
        base = best[1]
        for k in range(-20, 21):
            deg = base + k * step * 0.1 * 10 / 10
            ik.pole_angle = math.radians(deg)
            e = err()
            if e < best[0]:
                best = (e, deg)
    ik.pole_angle = math.radians(best[1])
    print("pole angle deg", best[1], "rest error mm", err() * 1000)
    ik_err_mm = err() * 1000

    # --- mesh ---------------------------------------------------------------------------------
    me_src = src_mesh.data
    bm = bmesh.new()
    mwm = src_mesh.matrix_world
    if KIND == 'leg':
        bm.from_mesh(me_src)
        bmesh.ops.transform(bm, matrix=mwm, verts=bm.verts)
    else:
        names = ["DEF-upper_arm.L", "DEF-upper_arm.L.001", "DEF-forearm.L", "DEF-forearm.L.001", "DEF-hand.L"]
        gidx = {src_mesh.vertex_groups[n].index for n in names if n in src_mesh.vertex_groups}
        keep = set()
        for v in me_src.vertices:
            w = sum(g.weight for g in v.groups if g.group in gidx)
            if w >= 0.5:
                keep.add(v.index)
        bm.from_mesh(me_src)
        bmesh.ops.transform(bm, matrix=mwm, verts=bm.verts)
        bm.verts.ensure_lookup_table()
        kill = [v for v in bm.verts if v.index not in keep]
        bmesh.ops.delete(bm, geom=kill, context='VERTS')
        # drop faces that kept less than all their vertices is done by delete(VERTS); remove stray loose verts
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
    me = bpy.data.meshes.new("own " + KIND + " mesh")
    bm.to_mesh(me)
    nverts = len(me.vertices)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    mo = bpy.data.objects.new("own " + KIND + " mesh", me)
    coll.objects.link(mo)
    sub = [m for m in src_mesh.modifiers if m.type == 'SUBSURF']
    # bind with automatic weights (deform bones only)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    mo.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[mo, rig],
                                   selected_editable_objects=[mo, rig]):
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    for m in sub:
        n = mo.modifiers.new(m.name, 'SUBSURF')
        n.levels, n.render_levels = m.levels, m.render_levels
    # --- remove everything that came from the source file ----------------------------------------
    keepobj = {rig, mo}
    for o in list(bpy.data.objects):
        if o not in keepobj:
            bpy.data.objects.remove(o, do_unlink=True)
    for t in list(bpy.data.texts):
        bpy.data.texts.remove(t)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    for c_ in list(bpy.data.collections):
        if c_ is not coll:
            bpy.data.collections.remove(c_)
    for _ in range(3):
        bpy.ops.outliner.orphans_purge(do_recursive=True)
    # default state: leg in IK, arm in FK
    ik.influence = 1.0 if KIND == 'leg' else 0.0
    bpy.context.view_layer.update()
    vgroups = len(mo.vertex_groups)
    # --- checks ----------------------------------------------------------------------------
    report = {"kind": KIND, "mesh_vertices": nverts, "vertex_groups": vgroups, "ik_rest_error_mm": ik_err_mm}
    exp = {"DEF-" + n0: (hip, mid(hip, knee)), "DEF-" + n0 + ".twist": (mid(hip, knee), knee),
           "DEF-" + n1: (knee, mid(knee, ankle)), "DEF-" + n1 + ".twist": (mid(knee, ankle), ankle),
           n2: (ankle, ball)}
    for infl in (0.0, 1.0):
        ik.influence = infl
        bpy.context.view_layer.update()
        mx = 0.0
        for nm, (h, t_) in exp.items():
            mx = max(mx, (pb[nm].head - h).length, (pb[nm].tail - t_).length)
        report["rest_error_mm_ik_influence_%d" % int(infl)] = round(mx * 1000, 4)
    ik.influence = 1.0 if KIND == 'leg' else 0.0
    # twist check: rotate the foot/hand about the limb axis and read the twist bone
    ik.influence = 0.0
    p2 = pb[n2]
    p2.rotation_mode = 'XYZ'
    bpy.context.view_layer.update()
    if KIND == 'leg':
        p2.rotation_euler = (0, 0, math.radians(30))
    else:
        p2.rotation_euler = (0, math.radians(30), 0)
    bpy.context.view_layer.update()
    def rel_euler(child, parent):
        rest = arm.bones[parent].matrix_local.inverted() @ arm.bones[child].matrix_local
        cur = pb[parent].matrix.inverted() @ pb[child].matrix
        return [round(math.degrees(a), 2) for a in (rest.inverted() @ cur).to_3x3().to_euler('XYZ')]
    report["twist_check_30deg_rotation_of_last_bone_about_limb_axis__euler_deg_of_lower_half_relative_to_its_parent"] =         rel_euler("DEF-" + n1 + ".twist", n1)
    p2.rotation_euler = (0, 0, 0)
    ik.influence = 1.0 if KIND == 'leg' else 0.0
    bpy.context.view_layer.update()
    if KIND == 'leg':
        # foot roll signs: ankle height with roll +30 (heel up) and -30 (toe up)
        for deg in (30, 80, -30):
            pb["foot_roll"].rotation_euler = (math.radians(deg), 0, 0)
            bpy.context.view_layer.update()
            report["roll_%d_ankle_z_mm_ball_z_mm" % deg] = [round(pb[n1].tail.z * 1000, 1),
                                                           round(pb["toe"].head.z * 1000, 1)]
        pb["foot_roll"].rotation_euler = (0, 0, 0)
    else:
        pass
    bpy.context.view_layer.update()
    # IK reach test
    pb["ik_target"].location = (0, 0, 0.05) if KIND == 'leg' else (0, -0.08, 0)
    bpy.context.view_layer.update()
    ik.influence = 1.0
    bpy.context.view_layer.update()
    report["ik_move_test_end_head_mm"] = [round(x * 1000, 1) for x in (pb[n2].tail - Vector(ball))]
    pb["ik_target"].location = (0, 0, 0)
    ik.influence = 1.0 if KIND == 'leg' else 0.0
    bpy.context.view_layer.update()
    import json
    report["bones"] = len(arm.bones)
    report["deform_bones"] = sum(1 for b in arm.bones if b.use_deform)
    report["constraints"] = sum(len(p.constraints) for p in pb)
    print("BUILD_REPORT", json.dumps(report))
    bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)


build()
