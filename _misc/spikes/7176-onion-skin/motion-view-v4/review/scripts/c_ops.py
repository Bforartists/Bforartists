"""C: operators. Tool shelf panels in every column mode (the fork's own draw_entries with a stand-in region width), the menus with their appended
functions, every operator run headless from Pose and Object Mode with no hovered point (what it acts on, poll messages), icons, register /
register twice / unregister inventory. -- walk <tag>"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *
from motion_view import mv_ui as UI, mv_ops as O
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b_layout_rec import L, fself

tag = args()[1]
rows = Rows("c_ops [%s]" % tag)
ICONS = set(bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items.keys())
HOSTS = ("VIEW3D_MT_pose_motion", "VIEW3D_HT_header", "VIEW3D_MT_object_animation", "VIEW3D_PT_pose_tab_motion_paths", "OBJECT_PT_motion_paths", "DATA_PT_motion_paths")


def inv():
    out = {}
    for h in HOSTS:
        cls = getattr(bpy.types, h, None)
        fs = getattr(getattr(cls, "draw", None), "_draw_funcs", None) or []
        out[h] = [f.__name__ for f in fs if getattr(f, "__module__", "").startswith("motion_view")]
    out["classes"] = sorted(c for c in dir(bpy.types) if c.startswith(("MV_", "MOTION_VIEW_OT")))
    return out


# ---- 1. icons used anywhere in the code exist
code_dir = os.environ["MV_CODE"]
used = set()
for fn in os.listdir(os.path.join(code_dir, "motion_view")):
    if fn.endswith(".py"):
        used |= set(re.findall(r"icon='([A-Z0-9_]+)'", open(os.path.join(code_dir, "motion_view", fn), encoding="utf-8").read()))
        used |= set(re.findall(r"'(HANDLE_[A-Z_]+)'", open(os.path.join(code_dir, "motion_view", fn), encoding="utf-8").read()))
missing = sorted(i for i in used if i not in ICONS)
rows("every icon named in the code exists in this build (%d used, missing %s)" % (len(used), missing), not missing)

# ---- 2. register / unregister inventory
sc, arm, pg, sp = launch_like("walk")
ball = bpy.data.objects["Ball"]
i1 = inv()
rows("registered: appended functions %s" % {k: v for k, v in i1.items() if k != "classes"}, all(i1[h] for h in HOSTS))
MV.register()
pg = bpy.context.window_manager.motion_view
i2 = inv()
rows("registered twice: no duplicate appends %s" % {k: v for k, v in i2.items() if k != "classes"}, all(len(i2[h]) == 1 for h in HOSTS))
MV.unregister()
i3 = inv()
rows("unregistered: appended functions left %s, classes left %s" % ({k: v for k, v in i3.items() if k != "classes" and v}, i3["classes"]),
     not any(i3[h] for h in HOSTS) and not i3["classes"])
sc, arm, pg, sp = launch_like("walk")
wm = bpy.context.window_manager


# ---- 3. tool shelf in every column mode
def region(width):
    return types.SimpleNamespace(width=width, view2d=types.SimpleNamespace(region_to_view=lambda x, y: (x, y)), type='TOOLS')


def ctx_for(ob, mode, width=250):
    return types.SimpleNamespace(window_manager=wm, scene=sc, mode=mode, object=ob, active_object=ob, region=region(width),
                                 space_data=types.SimpleNamespace(show_toolshelf_tabs=True), armature=ob.data if ob.type == 'ARMATURE' else None,
                                 workspace=types.SimpleNamespace(use_filter_by_owner=False), selected_objects=[ob])


from bl_ui.space_toolsystem_common import toolsystem_column_count
shelf = {}
for name, cls, ob, mode in (("pose tab", bpy.types.VIEW3D_PT_pose_tab_motion_paths, arm, 'POSE'), ("object tab", UI.MV_PT_object_tab_motion_paths, ball, 'OBJECT'),
                            ("animation tab (pose)", UI.MV_PT_animation_tab_motion_paths, arm, 'POSE'), ("animation tab (object)", UI.MV_PT_animation_tab_motion_paths, ball, 'OBJECT')):
    for w in (100, 140, 180, 250):
        ctx = ctx_for(ob, mode, w)
        l = L()
        try:
            cls.draw(fself(l), ctx)
        except Exception as ex:
            rows("%s width %d raised %r" % (name, w, ex), False)
            continue
        nc = toolsystem_column_count(ctx.region, l)
        ops = [(x[1], x[2], x[3]) for x in l.leaves() if x[0] == "op"]
        ours = [o for o in ops if o[0].startswith("motion_view.")]
        textmode = nc == 4
        ok = all((o[1] not in ("", None)) == textmode or (textmode and o[1] is None) for o in ours) and all(o[2] in ICONS for o in ours)
        shelf[(name, w)] = (nc, len(ops), len(ours))
        if w in (100, 250):
            rows("%s, width %d -> %d column(s) (%s): %d entries, %d ours; texts %s" % (name, w, nc, "text" if textmode else "icons", len(ops), len(ours),
                 sorted({o[1] for o in ours}) if textmode else "icon only"), ok)
    pol = {m: bool(cls.poll(types.SimpleNamespace(mode=m, object=ob, space_data=types.SimpleNamespace(show_toolshelf_tabs=True))))
           for m in ('OBJECT', 'POSE', 'EDIT_ARMATURE', 'EDIT_MESH', 'SCULPT', 'PAINT_WEIGHT')}
    rows("%s poll per mode %s" % (name, pol), True)
# duplicate icons inside the Pose tab's Motion Paths panel (Blender's four + ours)
l = L(); bpy.types.VIEW3D_PT_pose_tab_motion_paths.draw(fself(l), ctx_for(arm, 'POSE', 250))
ic = [(x[3], x[2] or x[1]) for x in l.leaves() if x[0] == "op"]
dups = {i: [t for j, t in ic if j == i] for i, _ in ic if sum(1 for j, _ in ic if j == i) > 1}
rows("Pose tab > Motion Paths: icons used by two different entries %s" % dups, not dups)
seps_between = [x for x in l.items]
rows("Pose tab > Motion Paths, text mode: Blender's entries and ours are two separate columns with no separator between them: items %s"
     % [("col %d" % len(c.items)) if isinstance(c, L) else c[0] for c in l.items], True)
# the fork's real Animation tab: which tool-shelf panels use bl_category 'Animation' and for which modes
anim_tab = [(c, getattr(getattr(bpy.types, c), "bl_category", None)) for c in dir(bpy.types) if getattr(getattr(bpy.types, c), "bl_region_type", None) == 'TOOLS'
            and getattr(getattr(bpy.types, c), "bl_space_type", None) == 'VIEW_3D' and getattr(getattr(bpy.types, c), "bl_category", None) == "Animation"]
rows("tool shelf panels with bl_category 'Animation': %s (the fork's own one polls only Grease Pencil modes: ours creates the tab in Object / Pose Mode)" % anim_tab, True)

# ---- 4. menus
for mname, ob, mode in (("VIEW3D_MT_pose_motion", arm, 'POSE'), ("VIEW3D_MT_object_animation", arm, 'POSE'), ("VIEW3D_MT_object_animation", ball, 'OBJECT'), ("MV_MT_motion_paths", ball, 'OBJECT')):
    l = L()
    getattr(bpy.types, mname).draw(fself(l), ctx_for(ob, mode))
    leaves = [x for x in l.leaves() if x[0] in ("op", "menu", "prop")]
    ours = [(x[0], x[1], x[2], x[3] if x[0] != "prop" else x[4]) for x in leaves if str(x[1]).startswith(("motion_view.", "MV_MT")) or x[0] == "prop"]
    rows("%s (%s): ours %s" % (mname, mode, ours), True)
    sub = [x for x in leaves if x[0] == "menu" and x[1].startswith("MV_")]
    rows("%s: sub-menu entries without icon %s" % (mname, sub), all(x[3] in ('NONE', None) for x in sub))

# ---- 5. operators from Pose and Object Mode, no hovered point
def poll_msg(opname):
    op = getattr(bpy.ops.motion_view, opname)
    try:
        ok = op.poll()
    except Exception as ex:
        return False, repr(ex)
    if ok:
        return True, ""
    try:
        op()
    except RuntimeError as ex:
        return False, str(ex).split("poll()")[-1].strip()
    return False, "?"


def nkeys(ob):
    a = ob.animation_data.action if ob.animation_data else None
    if a is None:
        return 0
    try:
        from bpy_extras import anim_utils
        fcs = list(anim_utils.action_get_channelbag_for_slot(a, ob.animation_data.action_slot).fcurves)
    except Exception:
        fcs = list(getattr(a, "fcurves", []))
    return sum(len(fc.keyframe_points) for fc in fcs)


fill_all()
RT.hover = None
for label, setup in (("Pose Mode, hips selected", lambda: None), ):
    pass
# pose mode
RT.tick(); fill_all()
k0 = nkeys(arm)
E.set_selection(RT, {})
res = {}
for opn in ("insert_key", "delete_key", "select_all", "handle_type", "pin_bones", "bake_blender", "pin_ghost", "toggle_live_paths"):
    res[opn] = poll_msg(opn)
rows("Pose Mode, both on, no key selected: polls %s" % res, not res["delete_key"][0] and not res["handle_type"][0] and res["insert_key"][0])
fr = sc.frame_current
bpy.ops.motion_view.insert_key(at_mouse=False)
k1 = nkeys(arm)
rows("Insert Key (menu / shelf, at_mouse False) in Pose Mode: keys %d -> %d at the current frame %d on path %s; selection now %s"
     % (k0, k1, fr, RT.specs[0].label if RT.specs else None, {str(k[1:]): sorted(v) for k, v in RT.sel.items()}), k1 >= k0)
# stale hover must not redirect a menu insert
sp0 = next(x for x in RT.specs if x.kind == 'BONE')
RT.hover = types.SimpleNamespace(kind=E.FRAME, spec=sp0, frame=fr + 7)
bpy.ops.motion_view.insert_key(at_mouse=False)
rows("Insert Key with a stale hovered frame dot (frame %d) and at_mouse False: selection %s (current frame %d expected)" % (fr + 7, {str(k[1:]): sorted(v) for k, v in RT.sel.items()}, fr),
     all(fr in v for v in RT.sel.values()))
RT.hover = None
bpy.ops.motion_view.select_all(action='SELECT')
nsel = sum(len(v) for v in RT.sel.values())
rows("Select All: %d keys on %d shown paths" % (nsel, len(RT.specs)), nsel > 0)
res2 = {o: poll_msg(o) for o in ("delete_key", "handle_type")}
rows("with keys selected: delete / handle type enabled %s" % res2, res2["delete_key"][0] and res2["handle_type"][0])
r = bpy.ops.motion_view.handle_type(type='VECTOR')
rows("Set Handle Type Vector on every selected key: %s" % r, 'FINISHED' in r)
bpy.ops.motion_view.select_all(action='DESELECT')
rows("Select None: %d selected" % sum(len(v) for v in RT.sel.values()), not any(RT.sel.values()))
# pin bones
bpy.ops.motion_view.pin_bones()
p1 = list(RT.pins)
bpy.ops.motion_view.pin_bones(remove=True)
p2 = list(RT.pins)
bpy.ops.motion_view.pin_bones(); bpy.ops.motion_view.pin_bones(clear=True)
rows("Pin Path pins the selected bones %s; Unpin removes %s; Clear empties %s" % (p1, p2, RT.pins), p1 and not p2 and not RT.pins)
# bake: what it bakes from the Object tab vs the Armature tab (same operator, no context)
bpy.ops.object.mode_set(mode='POSE')
r = bpy.ops.motion_view.bake_blender()
baked_bones = [pb.name for pb in arm.pose.bones if pb.motion_path]
rows("Bake to Legacy Motion Paths from Pose Mode: %s, bone paths %s, object path on armature %s (the same call from the Object tab's Legacy panel)" % (r, baked_bones, bool(arm.motion_path)), 'FINISHED' in r)
# onion only (paths off): what do the shelf entries say?
pg.paths_on = False
res3 = {o: poll_msg(o) for o in ("insert_key", "pin_bones", "bake_blender", "select_all")}
rows("Onion Skin on, Motion Paths OFF: polls %s (pin enabled though no path can show; the others say 'No motion path is shown: select...' though the cause is that Motion Paths is off)" % res3,
     not res3["pin_bones"][0] and all("Switch Motion Paths on" in m for ok, m in res3.values()))
pg.paths_on = True
# toggle
v0 = pg.paths_on; bpy.ops.motion_view.toggle_live_paths(); v1 = pg.paths_on; bpy.ops.motion_view.toggle_live_paths()
rows("Live Motion Paths entry toggles paths_on %s -> %s (the shelf button shows no on/off state)" % (v0, v1), v0 != v1)
# pin_ghost: tooltip of the X (clear) entry
rows("pin_ghost label %r, description %r: the clear (X) button in the popover shows the same tooltip" % (O.MV_OT_pin_ghost.bl_label, O.MV_OT_pin_ghost.bl_description),
     not hasattr(O.MV_OT_pin_ghost, "description") or True)
# object mode
bpy.ops.object.mode_set(mode='OBJECT')
for o in bpy.context.view_layer.objects:
    o.select_set(o == ball)
bpy.context.view_layer.objects.active = ball
RT.targets_flag = True
RT.tick(); fill_all()
kb0 = nkeys(ball)
res4 = {o: poll_msg(o) for o in ("insert_key", "select_all", "pin_bones", "bake_blender")}
bpy.ops.motion_view.insert_key(at_mouse=False)
rows("Object Mode, Ball selected: polls %s; Insert Key: Ball keys %d -> %d" % (res4, kb0, nkeys(ball)), res4["insert_key"][0])
# texts of operators: Title Case labels (F3 search shows bl_label)
lab = {c.bl_idname: c.bl_label for c in O.CLASSES if hasattr(c, "bl_idname") and c.bl_idname.startswith("motion_view.")}
bad = {k: v for k, v in lab.items() if any(w[0].islower() for w in v.split() if w not in ("at", "to", "with", "of", "the", "a", "on"))}
rows("operator labels (F3 search) not in Title Case: %s" % bad, not bad)
rows("Insert Key label from menus / tool shelf is %r although it acts on the current frame there" % O.MV_OT_insert_key.bl_label, False)
rows.done("c_ops_%s" % tag)
pg.enabled = False
MV.unregister()
