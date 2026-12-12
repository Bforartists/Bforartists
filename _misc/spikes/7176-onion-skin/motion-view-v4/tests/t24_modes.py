"""T24: mode rules (bone paths in Pose Mode only, object paths in Object Mode, pins shown everywhere but clickable only where editable) and
the Edit Ghost mode-switch regression (D1). -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
kind = args()[0]
chk = Check("T24 modes and the Edit Ghost switch regression: " + kind)
B = BONES[kind]; bone = B["free"]
sc, arm, pg, RT, a = boot(kind, [])
pg.path_bone_point = 'HEAD'
labels = lambda: sorted(s.label for s in RT.specs)
def refresh(mode=None):
    if mode: bpy.ops.object.mode_set(mode=mode)
    RT.refmemo.clear(); RT.refresh_targets(bpy.context); settle()
arm.pose.bones[bone].select = True
refresh()
chk("Pose Mode, bone selected: its path shows and is editable (mode %s)" % bpy.context.mode, len(RT.specs) == 1 and E.path_editable(RT, RT.specs[0]), labels())
refresh('OBJECT')
chk("Object Mode: the unpinned bone path is gone", [s for s in RT.specs if s.kind == 'BONE'] == [], labels())
refresh('POSE')
bpy.ops.motion_view.pin_bones()
chk("pin the bone path in Pose Mode", RT.pins == [(arm.name, bone, None)], RT.pins)
arm.pose.bones[bone].select = False
for mode, name in (('OBJECT', 'Object Mode'), ('EDIT', 'armature Edit Mode')):
    refresh(mode)
    specs = [s for s in RT.specs if s.kind == 'BONE']
    chk("%s: the PINNED bone path is still shown" % name, len(specs) == 1, labels())
    chk("%s: ... but it is display-only (not editable)" % name, specs and not E.path_editable(RT, specs[0]))
    build_items()
    region, rv3d, ctx, view, proj = stand_in_view((0, 0, 1), (3, -3, 1.5))
    pd = RT.drawer.paths.items[specs[0].key]["pd"]; xy, _f = E.project_to_region(rv3d, 1280, 720, np.nan_to_num(pd.pos))
    i = int(np.nonzero(pd.iskey & pd.have)[0][1])
    chk("%s: pick on a point of the pinned path finds nothing (it never swallows clicks)" % name, E.pick(RT, region, rv3d, xy[i]) is None)
    fs = types.SimpleNamespace(is_highlight=True)
    chk("%s: the gizmo's test_select says -1 there" % name, GZ.MV_GT_path.test_select(fs, ctx, xy[i]) == -1)
refresh('POSE')
specs = [s for s in RT.specs if s.kind == 'BONE']
chk("back in Pose Mode: the pinned path is editable again", specs and E.path_editable(RT, specs[0]))
bpy.ops.motion_view.pin_bones(clear=True)
# object paths
if kind == "biped":
    ball = bpy.data.objects["Ball"]
    refresh('OBJECT')
    for o in bpy.context.view_layer.objects: o.select_set(o == ball)
    bpy.context.view_layer.objects.active = ball
    refresh()
    chk("Object Mode: the selected Ball shows a path and is editable", [s.label for s in RT.specs] == ["Ball"] and E.path_editable(RT, RT.specs[0]), labels())
    bpy.ops.motion_view.pin_bones()
    for o in bpy.context.view_layer.objects: o.select_set(o == arm)
    bpy.context.view_layer.objects.active = arm
    refresh('POSE')
    sp_ball = [s for s in RT.specs if s.kind == 'OBJ']
    chk("Pose Mode: the PINNED Ball path is shown", len(sp_ball) == 1, labels())
    chk("Pose Mode: ... as display only (not a click target)", sp_ball and not E.path_editable(RT, sp_ball[0]))
    refresh('OBJECT')
    sp_ball = [s for s in RT.specs if s.kind == 'OBJ']
    chk("Object Mode: the pinned Ball path is editable", sp_ball and E.path_editable(RT, sp_ball[0]))
    bpy.ops.motion_view.pin_bones(clear=True)
    for o in bpy.context.view_layer.objects: o.select_set(False)
    refresh()
    chk("nothing selected, nothing pinned: no path", RT.specs == [], labels())
    bpy.context.view_layer.objects.active = arm; arm.select_set(True); refresh('POSE')
# ================================================ D1: the Edit Ghost mode switch, through the real property updates and the gizmo stand-ins
RT.pins = []; arm.pose.bones[bone].select = True
for pb in arm.pose.bones:
    if pb.name != bone: pb.select = False
RT.targets_flag = True; settle(); build_items()
sp = RT.specs[0]
ks = [f for f in spec_keys(sp)]
pd = RT.drawer.paths.items[sp.key]["pd"]
_k = [f for f in ks if f in set(pd.frames.tolist())]
_p = np.array([path_pos(sp, f) for f in range(_k[0], _k[min(4, len(_k) - 1)] + 1)]); tgt = tuple(_p.mean(0)); span = float(np.linalg.norm(_p.max(0) - _p.min(0)))
region, rv3d, ctx, view, proj = stand_in_view(tgt, (1.4, -1.6, 0.8), 2 * math.atan(max(0.12, span * 0.7) / 2.2))
xy_all, _fr = E.project_to_region(rv3d, 1280, 720, np.nan_to_num(pd.pos))
def _sep(f):
    i = int(np.nonzero(pd.frames == f)[0][0]); d = np.linalg.norm(xy_all - xy_all[i], axis=1); d[i] = 1e9; d[~pd.have] = 1e9; return d.min()
_ks = [f for f in _k if _sep(f) > 12][:4]
if len(_ks) >= 4: _k = _ks                                   # a pendulum path overlaps itself on the screen: use keys that are apart
def clickable(f):
    build_items(); p = key_px(rv3d, 1280, 720, sp, f)
    fs = types.SimpleNamespace(is_highlight=True)
    t = GZ.MV_GT_path.test_select(fs, ctx, p); r = GZ.MV_GT_path.invoke(fs, ctx, ev(p, type_='LEFTMOUSE', value='PRESS'))
    GZ.MV_GT_path.exit(fs, ctx, False)
    return t == 0 and r == {'RUNNING_MODAL'} and f in RT.sel.get(sp.key, ())
def let_time_pass(n=12):
    for _ in range(n): RT.tick(); time.sleep(0.03)
ok_all = True
for variant in ("fresh", "key preselected", "select all first", "hover resting"):
    RT.sel = {}; E.mirror_selection(RT)
    if variant == "key preselected": E.set_selection(RT, {sp.key: {_k[0]}})
    if variant == "select all first": E.select_all(RT, 'SELECT')
    pg.edit_ghost = 'ACTIVE'; let_time_pass(4)
    if variant == "hover resting":
        build_items(); RT.set_hover(E.Hit(sp, E.KEY, 0, _k[1])); time.sleep(0.2); RT.tick()
    pg.edit_ghost = 'SELECTED'; let_time_pass()
    c1 = clickable(_k[1])
    pg.edit_ghost = 'ACTIVE'; let_time_pass()
    c2 = clickable(_k[2]); c3 = clickable(_k[0]); pg.edit_ghost = 'OFF'; let_time_pass(); c4 = clickable(_k[1]); pg.edit_ghost = 'ACTIVE'; let_time_pass()
    ok = c1 and c2 and c3 and c4; ok_all &= ok
    chk("Edit Ghost On Selected Keys -> While Editing (%s): keys can still be selected through the gizmo (%s %s %s %s)" % (variant, c1, c2, c3, c4), ok)
    RT.set_hover(None); RT.eg.__init__(RT.fades)
res = {}
# the Overlays-popover situation: the property is changed while the mouse is over the popover (hover stale, no test_select calls)
RT.set_hover(E.Hit(sp, E.KEY, 0, _k[1])); pg.edit_ghost = 'SELECTED'; pg.edit_ghost = 'ACTIVE'
chk("a stale hover during a property switch does not block the next click", clickable(_k[2]))
chk("the pick cache and the path items survive the switch (pick works at once, before any redraw)", E.pick(RT, region, rv3d, key_px(rv3d, 1280, 720, sp, _k[1])) is not None)
chk("RT.edit is not left set by any of it", RT.edit is None)
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t24_checks_" + kind)
