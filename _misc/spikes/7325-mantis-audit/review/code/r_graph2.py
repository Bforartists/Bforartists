# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325, item 2: "no add-on needed afterwards", checked on the builder's arm graph AND on a graph of the reviewer's own that
# uses other node kinds: Stretch To, a Damped Track inside a node group, a scripted driver with two variables, an Average driver with two
# variables, Spline IK on an existing curve, and a schema loop with a count. Poses are compared over keyed frames.
#   run.sh <core> r_graph2.py -- make  <outdir>            add-on ON: build, key, record, save with_tree.blend and clean.blend
#   run.sh <core> r_graph2.py <blend> -- check <out.json>   add-on never loaded: open, record the same frames and poses
# Why incremental: each feature is added and the tree executed again, so a feature that does not run is named and left out,
# and the rest is still tested.
import os, sys, json, time, traceback
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
MODE = argv[0]
FRAMES = [1, 4, 7, 10, 13, 16, 20]


def capture(names):
    """evaluated pose matrices (armature space) of every bone of the named armatures at every frame of FRAMES, plus mesh vertex positions"""
    out = {}
    sc = bpy.context.scene
    for f in FRAMES:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        fr = {}
        for n in names:
            ob = bpy.data.objects.get(n)
            if ob is None:
                continue
            ev = ob.evaluated_get(dg)
            fr[n] = {pb.name: [list(r) for r in pb.matrix] for pb in ev.pose.bones}
        me = bpy.data.objects.get("SkinMesh")
        if me is not None:
            em = me.evaluated_get(dg).to_mesh()
            fr["__mesh__"] = [list(me.matrix_world @ v.co) for v in em.vertices]
            me.evaluated_get(dg).to_mesh_clear()
        out[str(f)] = fr
    sc.frame_set(1)
    return out


def drivers_of(ob):
    r = []
    for idb in (ob, ob.data):
        if idb.animation_data:
            for fc in idb.animation_data.drivers:
                d = fc.driver
                r.append(dict(owner=idb.name, path=fc.data_path, type=d.type, expr=d.expression, simple=d.is_simple_expression, valid=d.is_valid,
                              vars=[(v.name, v.type) for v in d.variables]))
    return r


def inspect(arm_names):
    return {"core": bpy.app.version_string, "autoexec_fail": bpy.app.autoexec_fail, "autoexec_fail_message": bpy.app.autoexec_fail_message,
            "texts": [t.name for t in bpy.data.texts],
            "node_groups": [(n.name, n.bl_idname, len(n.nodes), n.users, n.use_fake_user) for n in bpy.data.node_groups],
            "objects": [(o.name, o.type) for o in bpy.data.objects],
            "handlers": {n: [getattr(h, "__module__", "?") + "." + getattr(h, "__name__", "?") for h in getattr(bpy.app.handlers, n)]
                         for n in ("depsgraph_update_pre", "depsgraph_update_post", "load_post", "undo_post", "exit_pre", "frame_change_pre", "frame_change_post")},
            "addons": [a for a in bpy.context.preferences.addons.keys()],
            "mantis_modules": sorted(m for m in sys.modules if "mantis" in m.lower())[:5],
            "drivers": {n: drivers_of(bpy.data.objects[n]) for n in arm_names if n in bpy.data.objects},
            "constraints": {n: sorted({c.type for pb in bpy.data.objects[n].pose.bones for c in pb.constraints}) for n in arm_names if n in bpy.data.objects},
            "id_props": {n: {"object": list(bpy.data.objects[n].keys()), "data": list(bpy.data.objects[n].data.keys())} for n in arm_names if n in bpy.data.objects}}


# ------------------------------------------------------------------------------------------------ the reviewer's graph
def V(tree, name, v, loc):
    n = tree.nodes.new("InputVectorNode"); n.name = name; n.location = loc
    n.outputs[0].default_value = v
    return n


def bone_mat(tree, key, head, tail, x):
    h = V(tree, key + "_h", head, (x, 0)); t = V(tree, key + "_t", tail, (x, -120))
    m1 = tree.nodes.new("UtilityMatrixSetLocation"); m1.name = key + "_M1"; m1.location = (x + 200, 0)
    tree.links.new(h.outputs[0], m1.inputs["Location"])
    m2 = tree.nodes.new("UtilitySetBoneMatrixTail"); m2.name = key + "_M2"; m2.location = (x + 400, 0)
    tree.links.new(m1.outputs[0], m2.inputs["Matrix"]); tree.links.new(t.outputs[0], m2.inputs["Tail Location"])
    return m2


def bone(tree, key, mat, parent, x, y, deform=False, coll="Ctl"):
    b = tree.nodes.new("xFormBoneNode"); b.name = "B_" + key; b.location = (x, y)
    b.inputs["Name"].default_value = key
    b.inputs["Deform"].default_value = deform
    b.inputs["Bone Collection"].default_value = coll
    tree.links.new(mat.outputs[0], b.inputs["Matrix"])
    inh = tree.nodes.new("linkInherit"); inh.name = "Inh_" + key; inh.location = (x - 200, y)
    tree.links.new(parent.outputs["xForm Out"], inh.inputs["Parent"])
    return b, inh


def chain(tree, b, inh, cons):
    """Inherit -> constraints... -> bone Relationship"""
    rel = (inh, "Inheritance")
    for c in cons:
        tree.links.new(rel[0].outputs[rel[1]], c.inputs["Input Relationship"])
        rel = (c, "Output Relationship")
    tree.links.new(rel[0].outputs[rel[1]], b.inputs["Relationship"])


def execute(tree):
    tree.do_live_update = False
    tree.update_tree(None, force=True)
    tree.execute_tree(bpy.context)


def make_group():
    """a Mantis node group that wraps a Damped Track constraint: relationship in/out, target and influence as group inputs"""
    g = bpy.data.node_groups.new("G_DampedTrack", "MantisTree")
    g.use_fake_user = True
    it = g.interface
    it.new_socket(name="Input Relationship", in_out='INPUT', socket_type='RelationshipSocket')
    it.new_socket(name="Target", in_out='INPUT', socket_type='xFormSocket')
    it.new_socket(name="Influence", in_out='INPUT', socket_type='FloatFactorSocket')
    it.new_socket(name="Output Relationship", in_out='OUTPUT', socket_type='RelationshipSocket')
    gi = g.nodes.new("NodeGroupInput"); go = g.nodes.new("NodeGroupOutput"); go.location = (600, 0)
    dt = g.nodes.new("LinkDampedTrack"); dt.location = (300, 0)
    g.links.new(gi.outputs["Input Relationship"], dt.inputs["Input Relationship"])
    g.links.new(gi.outputs["Target"], dt.inputs["Target"])
    g.links.new(gi.outputs["Influence"], dt.inputs["Influence"])
    g.links.new(dt.outputs["Output Relationship"], go.inputs["Output Relationship"])
    return g


def make_schema():
    """a schema (loop) that makes a chain of bones seg_0..seg_{n-1}, each parented to the one before, 0.1 m apart along Z from a base point"""
    s = bpy.data.node_groups.new("S_Chain", "SchemaTree")
    s.use_fake_user = True
    it = s.interface
    c_in = it.new_socket(name="Parent", in_out='INPUT', socket_type='xFormSocket')
    c_out = it.new_socket(name="Parent", in_out='OUTPUT', socket_type='xFormSocket')
    for c in (c_in, c_out):
        if hasattr(c, "is_connection"):
            c.is_connection = True
    it.new_socket(name="Base", in_out='INPUT', socket_type='VectorSocket')
    idx = s.nodes.new("SchemaIndex")
    inc = s.nodes.new("SchemaIncomingConnection"); out = s.nodes.new("SchemaOutgoingConnection"); cin = s.nodes.new("SchemaConstInput")
    for n in (inc, out, cin):
        n.update()
    i2s = s.nodes.new("UtilityIntToString"); s.links.new(idx.outputs["Index"], i2s.inputs["Number"])
    cat = s.nodes.new("UtilityCatStrings"); cat.inputs["String_1"].default_value = "seg_"; s.links.new(i2s.outputs[0], cat.inputs["String_2"])
    f = s.nodes.new("MathStaticFloat"); f.inputs["Operation"].default_value = "MULTIPLY"; f.inputs["Float B"].default_value = 0.1
    s.links.new(idx.outputs["Index"], f.inputs["Float A"])
    cv = s.nodes.new("UtilityCombineVector"); s.links.new(f.outputs[0], cv.inputs[2])
    add = s.nodes.new("MathStaticVector"); add.inputs["Operation"].default_value = "ADD"
    s.links.new(cin.outputs["Base"], add.inputs["Vector A"]); s.links.new(cv.outputs[0], add.inputs["Vector B"])
    tl = s.nodes.new("MathStaticVector"); tl.inputs["Operation"].default_value = "ADD"; tl.inputs["Vector B"].default_value = (0, 0, 0.1)
    s.links.new(add.outputs[0], tl.inputs["Vector A"])
    m1 = s.nodes.new("UtilityMatrixSetLocation"); s.links.new(add.outputs[0], m1.inputs["Location"])
    m2 = s.nodes.new("UtilitySetBoneMatrixTail"); s.links.new(m1.outputs[0], m2.inputs["Matrix"]); s.links.new(tl.outputs[0], m2.inputs["Tail Location"])
    b = s.nodes.new("xFormBoneNode"); b.inputs["Deform"].default_value = True; b.inputs["Bone Collection"].default_value = "Chain"
    s.links.new(cat.outputs[0], b.inputs["Name"]); s.links.new(m2.outputs[0], b.inputs["Matrix"])
    inh = s.nodes.new("linkInherit"); s.links.new(inc.outputs["Parent"], inh.inputs["Parent"]); s.links.new(inh.outputs["Inheritance"], b.inputs["Relationship"])
    s.links.new(b.outputs["xForm Out"], out.inputs["Parent"])
    return s


def build_mix(report):
    """the reviewer's graph, feature by feature; each feature is kept only if the tree still executes with it"""
    curve = bpy.data.curves.new("PathCurve", 'CURVE'); curve.dimensions = '3D'
    sp = curve.splines.new('POLY'); sp.points.add(3)
    for i, p in enumerate([(1.0, 0, 0.0), (1.05, 0, 0.3), (1.0, 0, 0.6), (1.1, 0, 0.9)]):
        sp.points[i].co = (*p, 1.0)
    path = bpy.data.objects.new("Path", curve); bpy.context.scene.collection.objects.link(path)
    tree = bpy.data.node_groups.new("Review_Mix", "MantisTree"); tree.use_fake_user = True
    arm = tree.nodes.new("xFormArmatureNode"); arm.name = "Armature"; arm.inputs["Name"].default_value = "MixRig"
    # control bone with a custom property 'amt'
    mc = bone_mat(tree, "ctrl", (0.5, 0, 1.0), (0.5, 0, 1.1), 0)
    ctrl, inh_c = bone(tree, "ctrl", mc, arm, 800, 0)
    prop = tree.nodes.new("UtilityCustomProperty"); prop.name = "Prop_amt"
    prop.inputs["Name"].default_value = "amt"; prop.inputs["Type"].default_value = "FLOAT"
    for k, v in (("Default (Float)", 0.5), ("Min (Float)", 0.0), ("Max (Float)", 1.0), ("Soft Min (Float)", 0.0), ("Soft Max (Float)", 1.0)):
        prop.inputs[k].default_value = v
    tree.links.new(prop.outputs[0], ctrl.inputs["Custom Properties"])
    ctrl.outputs.new("ParameterFloatSocket", "amt")       # what the editor's display_update would add (see the builder's arm_graph.py)
    chain(tree, ctrl, inh_c, [])
    execute(tree)
    report["base"] = "ok"

    def attempt(name, fn):
        try:
            fn()
            execute(tree)
            report[name] = "ok"
        except Exception:
            report[name] = "FAILED: " + traceback.format_exc()[-600:]
            print("FEATURE FAILED", name, report[name])

    # 1. Stretch To a control
    def f_stretch():
        m = bone_mat(tree, "stretch", (0.0, 0, 1.0), (0.0, 0, 1.2), 0)
        b, inh = bone(tree, "stretch", m, arm, 800, -600, deform=True, coll="Def")
        st = tree.nodes.new("LinkStretchTo"); st.name = "StretchTo"
        tree.links.new(ctrl.outputs["xForm Out"], st.inputs["Target"])
        chain(tree, b, inh, [st])
    attempt("stretch_to", f_stretch)

    # 2. Damped Track inside a node group, influence from a SCRIPTED driver with two variables
    def f_group_driver():
        g = make_group()
        m = bone_mat(tree, "track", (0.2, 0, 1.0), (0.2, 0, 1.2), 0)
        b, inh = bone(tree, "track", m, arm, 800, -1200, deform=True, coll="Def")
        gn = tree.nodes.new("MantisNodeGroup"); gn.name = "Grp_Track"; gn.node_tree = g
        tree.links.new(ctrl.outputs["xForm Out"], gn.inputs["Target"])
        va = tree.nodes.new("UtilityDriverVariable"); va.name = "Var_a"
        tree.links.new(ctrl.outputs["xForm Out"], va.inputs["xForm 1"]); tree.links.new(ctrl.outputs["amt"], va.inputs["Property"])
        vb = tree.nodes.new("UtilityDriverVariable"); vb.name = "Var_b"
        vb.inputs["Property"].default_value = "location"; vb.inputs["Property Index"].default_value = 2
        vb.inputs["Evaluation Space"].default_value = "LOCAL_SPACE"
        tree.links.new(ctrl.outputs["xForm Out"], vb.inputs["xForm 1"])
        d = tree.nodes.new("UtilityDriver"); d.name = "Drv_scripted"
        d.inputs["Driver Type"].default_value = "SCRIPTED"; d.inputs["Expression"].default_value = "min(max(a * 0.5 + b * 2.0, 0.0), 1.0)"
        d.inputs.new("DriverVariableSocket", "a"); d.inputs.new("DriverVariableSocket", "b")
        tree.links.new(va.outputs[0], d.inputs["a"]); tree.links.new(vb.outputs[0], d.inputs["b"])
        tree.links.new(d.outputs["Driver"], gn.inputs["Influence"])
        chain(tree, b, inh, [gn])
    attempt("group_damped_track_scripted_driver_2vars", f_group_driver)

    # 3. an AVERAGE driver with two variables on a Copy Rotation influence
    def f_avg_driver():
        m = bone_mat(tree, "avg", (0.35, 0, 1.0), (0.35, 0, 1.2), 0)
        b, inh = bone(tree, "avg", m, arm, 800, -1800, deform=True, coll="Def")
        cr = tree.nodes.new("LinkCopyRotation"); cr.name = "CopyRot"
        tree.links.new(ctrl.outputs["xForm Out"], cr.inputs["Target"])
        va = tree.nodes.new("UtilityDriverVariable"); va.name = "Var_avg_a"
        tree.links.new(ctrl.outputs["xForm Out"], va.inputs["xForm 1"]); tree.links.new(ctrl.outputs["amt"], va.inputs["Property"])
        vb = tree.nodes.new("UtilityDriverVariable"); vb.name = "Var_avg_b"
        vb.inputs["Property"].default_value = "location"; vb.inputs["Property Index"].default_value = 0
        vb.inputs["Evaluation Space"].default_value = "LOCAL_SPACE"
        tree.links.new(ctrl.outputs["xForm Out"], vb.inputs["xForm 1"])
        d = tree.nodes.new("UtilityDriver"); d.name = "Drv_avg"
        d.inputs["Driver Type"].default_value = "AVERAGE"
        d.inputs.new("DriverVariableSocket", "a"); d.inputs.new("DriverVariableSocket", "b")
        tree.links.new(va.outputs[0], d.inputs["a"]); tree.links.new(vb.outputs[0], d.inputs["b"])
        tree.links.new(d.outputs["Driver"], cr.inputs["Influence"])
        chain(tree, b, inh, [cr])
    attempt("average_driver_2vars", f_avg_driver)

    # 4. Spline IK on an existing curve object
    def f_spline():
        prev = arm
        bs = []
        for i in range(3):
            m = bone_mat(tree, "sp%d" % i, (1.0, 0, 0.3 * i), (1.0, 0, 0.3 * (i + 1)), 0)
            b, inh = bone(tree, "sp%d" % i, m, prev, 800, -2400 - 600 * i, deform=True, coll="Spline")
            bs.append((b, inh))
            prev = b
        for b, inh in bs[:2]:
            chain(tree, b, inh, [])
        cur = tree.nodes.new("InputExistingGeometryObject"); cur.name = "CurveIn"; cur.inputs["Name"].default_value = "Path"
        sik = tree.nodes.new("LinkSplineIK"); sik.name = "SplineIK"; sik.inputs["Chain Length"].default_value = 3
        tree.links.new(cur.outputs[0], sik.inputs["Target"])
        chain(tree, bs[2][0], bs[2][1], [sik])
    attempt("spline_ik_existing_curve", f_spline)

    # 5. a schema loop with a count of 4
    def f_schema():
        s = make_schema()
        sn = tree.nodes.new("MantisSchemaGroup"); sn.name = "Schema_Chain"; sn.node_tree = s
        sn.inputs["Schema Length"].default_value = 4
        tree.links.new(arm.outputs["xForm Out"], sn.inputs["Parent"])
        base = V(tree, "chain_base", (-0.5, 0, 1.0), (0, -4000))
        tree.links.new(base.outputs[0], sn.inputs["Base"])
    attempt("schema_loop_count_4", f_schema)
    return tree


if MODE == "make":
    import rboot
    outdir = argv[1]
    os.makedirs(outdir, exist_ok=True)
    R = {"enable_s": rboot.enable()}
    sys.path.insert(0, os.path.join(rboot.AUDIT, "code"))
    import arm_graph            # the builder's graph script, read and imported (no bytecode written)
    tA = time.perf_counter()
    atree, _g, _b = arm_graph.build_arm_tree()
    arm_graph.execute(atree)
    R["arm_build_s"] = round(time.perf_counter() - tA, 3)
    feats = {}
    mix = build_mix(feats)
    R["features"] = feats
    mr = bpy.data.objects.get("MixRig")
    R["mix_bones"] = [b.name for b in mr.data.bones] if mr else None
    R["mix_constraints"] = {pb.name: [c.type for c in pb.constraints] for pb in mr.pose.bones} if mr else None
    # a skinned mesh on the arm, so deformation is compared too
    ob = bpy.data.objects["Arm"]
    import bmesh
    mesh = bpy.data.meshes.new("SkinMesh"); mo = bpy.data.objects.new("SkinMesh", mesh); bpy.context.scene.collection.objects.link(mo)
    bm = bmesh.new()
    for b in ob.data.bones:
        if b.use_deform:
            bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.04, radius2=0.03, depth=b.length,
                                  matrix=Matrix.Translation(b.head_local) @ b.matrix_local.to_3x3().to_4x4() @ Matrix.Translation((0, b.length / 2, 0)) @ Matrix.Rotation(-1.5707963, 4, 'X'))
    bm.to_mesh(mesh); bm.free()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    mo.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    # animation: keys on controls AND on the custom properties that feed drivers, over frames 1..20
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, 20
    pbs = ob.pose.bones
    for f, loc, ik, fkr in ((1, (0, 0, 0), 1.0, 0.0), (10, (0.04, 0.05, 0.10), 0.3, 0.8), (20, (-0.03, 0.0, 0.2), 0.0, 0.4)):
        pbs["ik_hand.L"].location = loc; pbs["ik_hand.L"].keyframe_insert("location", frame=f)
        pbs["ik_hand.L"]["ik"] = ik; pbs["ik_hand.L"].keyframe_insert('["ik"]', frame=f)
        pbs["fk_forearm.L"].rotation_mode = 'XYZ'; pbs["fk_forearm.L"].rotation_euler = (fkr, 0, 0.1 * fkr); pbs["fk_forearm.L"].keyframe_insert("rotation_euler", frame=f)
        pbs["ik_arm_pole.L"].location = (0.05 * fkr, 0, 0); pbs["ik_arm_pole.L"].keyframe_insert("location", frame=f)
    if mr:
        c = mr.pose.bones["ctrl"]
        for f, loc, amt in ((1, (0, 0, 0), 0.5), (10, (0.3, 0.1, -0.2), 0.9), (20, (-0.2, 0.2, 0.15), 0.1)):
            c.location = loc; c.keyframe_insert("location", frame=f)
            c["amt"] = amt; c.keyframe_insert('["amt"]', frame=f)
    names = ["Arm", "MixRig"]
    R["poses_on"] = capture(names)
    R["inspect_on"] = inspect(names)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, "rv_with_tree.blend"), compress=False)
    for ng in list(bpy.data.node_groups):
        bpy.data.node_groups.remove(ng)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, "rv_clean.blend"), compress=False)
    core = "bfa" if "bforartists" in bpy.app.binary_path.lower() else "blender"
    json.dump(R, open(os.path.join(rboot.REVIEW, "results", "g2_make_%s.json" % core), "w"), default=str)
    print("MADE", feats)
else:
    out = argv[1]
    names = ["Arm", "MixRig"]
    R = {"inspect": inspect(names), "poses": capture(names)}
    # the expressions Mantis can write (read from its source): the switch ("a", "1 - a") and the hook deformer's expression.
    # Each is put on a scratch driver here, in a process that never loaded Mantis, to read Blender's own simple-expression flag.
    exprs = {"switch": "a", "switch_inverted": "1 - a", "hook_deformer": "(((1/b)*a)+((1/b_001)*a_001)+((1/b_002)*a_002))/3",
             "review_scripted": "min(max(a * 0.5 + b * 2.0, 0.0), 1.0)", "clamp_form": "clamp(a * 0.5 + b * 2.0, 0.0, 1.0)",
             "python_only_example": "a if b > 0.5 else 0.0 + len('x')"}
    tmp = bpy.data.objects.new("expr_probe", None); bpy.context.scene.collection.objects.link(tmp)
    res = {}
    for k, e in exprs.items():
        fc = tmp.driver_add("location", 0)
        d = fc.driver; d.type = 'SCRIPTED'
        while d.variables:
            d.variables.remove(d.variables[0])
        for vn in ("a", "b", "a_001", "b_001", "a_002", "b_002"):
            v = d.variables.new(); v.name = vn; v.type = 'SINGLE_PROP'; v.targets[0].id = tmp; v.targets[0].data_path = "location[1]"
        d.expression = e
        bpy.context.view_layer.update()
        res[k] = dict(expr=e, simple=d.is_simple_expression, valid=d.is_valid)
        tmp.driver_remove("location", 0)
    R["expression_flags"] = res
    json.dump(R, open(out, "w"), default=str)
    print("CHECKED", out)
