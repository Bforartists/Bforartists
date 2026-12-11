"""F1: Spin Trails geometry against DIRECT evaluation (frame_set + evaluated matrices, not the cache): bone head / tip paths (Automatic and Both),
the bone's own axes, axis length = Size x bone length (world), box corners; objects, a parented object with non-uniform and negative scale;
the armature object scaled uniformly and non-uniformly. -- walk <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
from mathutils import Matrix, Vector

kind, tag = args()[0], args()[1]
rows = Rows("f_correct %s [%s]" % (kind, tag))
sc, arm, pg, sp0 = launch_like(kind)
win = make_win((0, 0, 1))
pg.spin_mode = 'AXES'; pg.spin_range = 'WHOLE'; pg.spin_step = 1; pg.spin_size = 0.5; pg.spin_fade = False
cfg = RT.cfg


def rebuild():
    bpy.context.view_layer.update()
    RT.dirty_flag = True; RT.targets_flag = True
    fill_all(800)
    RT.drawer.paths.items.clear()
    win.redraw()


def direct_world_bone(f, bone):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    eo = arm.evaluated_get(dg)
    pb = eo.pose.bones[bone]
    W = eo.matrix_world
    return W @ pb.matrix, W @ pb.head, W @ pb.tail, (W.to_3x3() @ (pb.tail - pb.head)).length


def direct_world_obj(f, ob):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    eo = ob.evaluated_get(dg)
    return eo.matrix_world.copy(), [eo.matrix_world @ Vector(c) for c in eo.bound_box], max(eo.dimensions)


def check_bone_specs(label):
    cur = sc.frame_current
    errs = dict(P=0.0, dir=0.0, len=0.0, box=0.0)
    n = 0
    for sp in [s for s in RT.specs if s.kind == 'BONE']:
        it = RT.drawer.paths.items.get(sp.key)
        if it is None:
            continue
        pd = it["pd"]
        d = P.build_spin(RT.cache, sp, pd, cfg, arm, cur, [])
        if d is None:
            continue
        rest = arm.data.bones[sp.bone].length
        for j, f in enumerate(d["frames"][::7]):
            jj = j * 7
            Mw, head, tail, wlen = direct_world_bone(int(f), sp.bone)
            p_exp = head if sp.point == 'HEAD' else tail
            errs["P"] = max(errs["P"], (Vector(d["P"][jj]) - p_exp).length)
            for i in range(3):
                v = Vector(d["A"][i][jj]) - Vector(d["P"][jj])
                ax = Mw.to_3x3().col[i]
                errs["dir"] = max(errs["dir"], 1.0 - abs(v.normalized().dot(ax.normalized())))
                # tooltip: "Axis length as a factor of the bone length": world bone length x Size (the Y axis); X, Z follow the matrix
                if i == 1:
                    errs["len"] = max(errs["len"], abs(v.length - 0.5 * wlen))
            # box: the bone's local box under the world pose matrix
            box = P._spin_box_local(RT.cache, sp, arm, 0.5)
            for k in range(8):
                errs["box"] = max(errs["box"], (Vector(d["B"][k][jj]) - Mw @ Vector(box[k])).length)
            n += 1
    sc.frame_set(cur)
    rows("%s: %d bone samples (points %s); max |P - direct head/tail| %.2g m, axis direction error %.2g, |Y tip| - Size x world bone length %.2g m, box %.2g m"
         % (label, n, sorted({s.point for s in RT.specs if s.kind == 'BONE'}), errs["P"], errs["dir"], errs["len"], errs["box"]),
         n > 0 and errs["P"] < 1e-4 and errs["dir"] < 1e-5 and errs["len"] < 1e-4 and errs["box"] < 1e-4, errs)


# --- bones: Automatic, then Both, a few bones selected
names_ = [b.name for b in arm.pose.bones]
pick = [n for n in names_ if any(s in n for s in ("Hips", "LeftForeArm", "RightUpLeg", "Head", "LeftHand"))][:5]
for pb in arm.pose.bones:
    pb.select = pb.name in pick
pg.path_bone_point = 'AUTO'; rebuild()
check_bone_specs("Automatic bone point, bones %s" % pick)
pg.path_bone_point = 'BOTH'; rebuild()
check_bone_specs("Both (head and tip)")
# armature object scaled: uniform, then non-uniform
for s_ in ((1.5, 1.5, 1.5), (1.0, 1.8, 0.6)):
    arm.scale = s_; rebuild()
    check_bone_specs("armature object scale %s" % (s_,))
arm.scale = (1, 1, 1); rebuild()

# --- objects: the Ball, a parent with keyed rotation and non-uniform scale, a child with negative scale
bpy.ops.object.mode_set(mode='OBJECT')
par = bpy.data.objects.new("SpinParent", None); sc.collection.objects.link(par)
par.location = (2, 0, 1); par.scale = (1.0, 2.0, 0.5)
par.rotation_euler = (0, 0, 0); par.keyframe_insert("rotation_euler", frame=1)
par.rotation_euler = (0.4, 0.2, 3.0); par.keyframe_insert("rotation_euler", frame=40)
me = bpy.data.meshes.new("SpinChildMesh")
import bmesh
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.6); bm.to_mesh(me); bm.free()
ch = bpy.data.objects.new("SpinChild", me); sc.collection.objects.link(ch)
ch.parent = par; ch.location = (0.5, 0, 0); ch.scale = (1.5, -0.5, 1.0)
ch.rotation_euler = (0, 0, 0); ch.keyframe_insert("rotation_euler", frame=1)
ch.rotation_euler = (2.0, 0, 0.5); ch.keyframe_insert("rotation_euler", frame=40)
ball = bpy.data.objects["Ball"]
set_sel([ball, ch], ch, 'OBJECT')
D.ERR['text'] = None
rebuild()
rows('draw error after the object rebuild: %s; items %s specs %s; ERR count %s' % (D.ERR['text'], list(RT.drawer.paths.items), [x.key for x in RT.specs], D.ERR.get('count')), D.ERR['text'] is None)
for mode in ('AXES', 'BOX'):
    pg.spin_mode = mode
    win.redraw()
    for sp in [s for s in RT.specs if s.kind != 'BONE']:
        ob = bpy.data.objects[sp.owner]
        it = RT.drawer.paths.items.get(sp.key)
        if it is None:
            o_ = RT.cache.objs.get(sp.owner)
            rows("object %s has a path item (cache: %s valid %s, range %s)" % (sp.owner, o_ is not None, None if o_ is None else sum(o_.valid.values()), P.path_range_for(RT.cache, cfg, sc, sp, ob)), False); continue
        d = P.build_spin(RT.cache, sp, it["pd"], cfg, ob, sc.frame_current, [])
        eP = eA = eL = eB = 0.0
        for jj, f in list(enumerate(d["frames"]))[::5]:
            Mw, bbw, dims = direct_world_obj(int(f), ob)
            eP = max(eP, (Vector(d["P"][jj]) - Mw.translation).length)
            for i in range(3):
                v = Vector(d["A"][i][jj]) - Vector(d["P"][jj])
                eA = max(eA, 1.0 - v.normalized().dot(Mw.to_3x3().col[i].normalized()))
                eL = max(eL, abs(v.length - 0.5 * max(ob.dimensions)))
            # box: the 8 world corners of the (scaled about the centre) bound box
            c = sum(bbw, Vector()) / 8.0
            exp = sorted(tuple(round(x, 4) for x in (c + (q - c) * 0.5)) for q in bbw)
            got = sorted(tuple(round(float(x), 4) for x in d["B"][k][jj]) for k in range(8))
            eB = max(eB, max((Vector(a_) - Vector(b_)).length for a_, b_ in zip(exp, got)))
        sc.frame_set(25)
        world_size = max((Vector(bbw[k]) - Vector(bbw[0])).length for k in range(8))
        rows("%s %s: max |P - direct| %.2g, axis direction error %.2g, |axis| - 0.5 x max(dimensions) %.2g, box corners %.2g (dimensions %.3f; world box diagonal %.3f, parent scale %s)"
             % (mode, sp.owner, eP, eA, eL, eB, max(ob.dimensions), world_size, tuple(ob.parent.scale) if ob.parent else None),
             eP < 1e-4 and eA < 1e-5 and eB < 1e-3, dict(eP=eP, eA=eA, eL=eL, eB=eB))
rows.done("f_correct_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
