"""T17: interface: register / unregister / register, panels poll and draw (recording stand-in layout), appended draw functions, overlay switches. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T17 interface: " + kind)
sc = bpy.context.scene
arm = bpy.data.objects[ARM[kind]]
bpy.context.view_layer.objects.active = arm
for o in bpy.context.view_layer.objects: o.select_set(o == arm)
if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')

def draw_funcs(cls):
    d = getattr(cls, "draw", None)
    return [f for f in getattr(d, "_draw_funcs", []) if getattr(f, "__module__", "").startswith("motion_view")]
targets = ("OBJECT_PT_motion_paths", "DATA_PT_motion_paths", "VIEW3D_MT_pose_motion", "VIEW3D_HT_header")
base_funcs = {n: draw_funcs(getattr(bpy.types, n)) for n in targets}
# ---------------- register / unregister / register
try:
    MV.register(); MV.unregister(); MV.register(); MV.register()
    chk("register, unregister, register (and register again) without an error", True)
except Exception as e:
    chk("register twice", False, repr(e))
mine = {n: [f for f in draw_funcs(getattr(bpy.types, n)) if f not in base_funcs[n]] for n in targets}
chk("our draw functions are appended to the Motion Paths panels and the Pose menu (once each)", all(len(v) == 1 for v in mine.values()), {k: len(v) for k, v in mine.items()})
chk("the Animation popover is a panel of its own (v3.1), NOT a child of the Overlays popover", hasattr(bpy.types, "MV_PT_overlay_animation") and not getattr(bpy.types.MV_PT_overlay_animation, "bl_parent_id", ""), None)
chk("the Onion Skinning panels are registered for the Armature data and Object tabs, ours Motion Paths panels for both", bpy.types.MV_PT_onion_skinning.bl_context == "data" and bpy.types.MV_PT_onion_skinning_object.bl_context == "object" and hasattr(bpy.types, "MV_PT_props_motion_object") and hasattr(bpy.types, "MV_PT_props_motion_data"))
chk("gizmo group and gizmo are registered", bpy.types.GizmoGroup.bl_rna_get_subclass_py("MV_GGT_path") is not None and bpy.types.Gizmo.bl_rna_get_subclass_py("MV_GT_path") is not None)
pg = bpy.context.window_manager.motion_view
# defaults of a fresh group
rna = pg.bl_rna.properties
chk("defaults: Onion Skin and Motion Paths off, Path Handles on, Edit Ghost While Editing, handles via the gizmo", (rna['ghost_on'].default, rna['paths_on'].default, rna['path_edit'].default, rna['edit_ghost'].default, rna['handles_mode'].default) == (False, False, True, 'ACTIVE', 'GIZMO'))
chk("onion modes are named as in Grease Pencil (Frames / Keyframes / Selected)", [i.name for i in rna['ghost_mode'].enum_items] == ["Keyframes", "Frames", "Selected"], [i.name for i in rna['ghost_mode'].enum_items])
chk("Filter by Type has All, Keyframe, Breakdown, Moving Hold, Extreme, Jitter", [i.name for i in rna['ghost_key_type'].enum_items] == ["All", "Keyframe", "Breakdown", "Moving Hold", "Extreme", "Jitter"])
# ---------------- recording layout: catches name errors in the draw code
class Rec:
    def __init__(self, log=None): self.__dict__["log"] = log if log is not None else []; self.__dict__["_set"] = {}
    def __getattr__(self, n):
        if n.startswith("__"): raise AttributeError(n)
        def f(*a, **k):
            self.log.append((n, a, k))
            if n in ("operator", "operator_menu_enum", "operator_enum"): return types.SimpleNamespace()
            if n == "panel": return (Rec(self.log), Rec(self.log))                  # layout.panel -> (header, body); the body is always "open" here
            return Rec(self.log)
        return f
    def __setattr__(self, n, v): self.__dict__["_set"][n] = v
def make_ctx(**kw):
    d = dict(window_manager=bpy.context.window_manager, object=arm, armature=arm.data, scene=sc, mode='POSE', active_pose_bone=arm.pose.bones[0], space_data=None, selected_objects=[arm])
    d.update(kw); return types.SimpleNamespace(**d)
def call_draw(cls, ctx):
    me = types.SimpleNamespace(layout=Rec()); cls.draw(me, ctx); return me.layout.log
pg.ghost_custom_colors = True                            # v3: the colours collapse when the checkbox is off
class _Hdr: pass
for cls in (MV.mv_ui.MV_PT_overlay_animation, MV.mv_ui.MV_PT_onion_skinning, MV.mv_ui.MV_PT_onion_skinning_object, MV.mv_ui.MV_PT_sidebar, MV.mv_ui.MV_PT_housekeeping,
            MV.mv_ui.MV_PT_experimental, MV.mv_ui.MV_PT_numbers, *MV.mv_ui.PROPS_PANELS['object'][1], *MV.mv_ui.PROPS_PANELS['data'][1]):
    for state in ("off", "on"):
        if state == "on" and not pg.enabled:
            pg.enabled = True
        try:
            if hasattr(cls, "poll"): ok_poll = cls.poll(make_ctx())
            log = call_draw(cls, make_ctx())
            if hasattr(cls, "draw_header"):
                me = types.SimpleNamespace(layout=Rec()); cls.draw_header(me, make_ctx())
            chk("%s draws (%s, %d layout calls)" % (cls.__name__, state, len(log)), True)
        except Exception as e:
            chk("%s draws (%s)" % (cls.__name__, state), False, repr(e))
for mode in ('KEYS', 'EVERY', 'PINNED'):
    pg.ghost_mode = mode
    try:
        log = call_draw(MV.mv_ui.MV_PT_onion_skinning, make_ctx())
        labels = [k.get("text") for n, a, k in log if n == "prop"]
        chk("Onion Skinning (%s): labels follow Grease Pencil" % mode, "Mode" in labels and "Opacity" in labels and "Filter by Type" in labels and (("Frames Before" in labels) if mode == 'EVERY' else (("Keyframes Before" in labels) if mode == 'KEYS' else True)), labels)
    except Exception as e:
        chk("Onion Skinning draws in mode %s" % mode, False, repr(e))
pg.ghost_mode = 'KEYS'
for menu in (O.MV_MT_path,):
    try:
        log = call_draw(menu, make_ctx()); chk("MV_MT_path draws (%d entries)" % len(log), len(log) > 8)
    except Exception as e: chk("menu draws", False, repr(e))
# tool header
try:
    log = []; lay = Rec(log); O.draw_tool_settings(make_ctx(), lay, None)
    txt = [k.get("text") for n, a, k in log if n in ("label", "prop")]
    chk("tool header: five handle type buttons and the Auto Key note", sum(1 for n, a, k in log if n == "operator") == 5 and "Keys are written even with Auto Key off" in txt, txt)
except Exception as e:
    chk("tool header draws", False, repr(e))
# ---------------- thin note
pg.ghost_mode = 'KEYS'
# ---------------- every operator: poll and execute where it makes sense
ops = ["refresh", "pin_ghost", "pin_bones", "sync_settings", "bake_blender", "clear_blender", "path_drag", "path_hover", "path_edit", "path_set", "handle_type", "insert_key", "delete_key", "select_all", "path_menu", "stats"]
for n in ops:
    chk("operator motion_view.%s exists and its poll runs" % n, hasattr(bpy.ops.motion_view, n))
    try:
        r = getattr(bpy.ops.motion_view, n).poll()
    except Exception as e:
        chk("poll of %s" % n, False, repr(e))
for n, kw in (("refresh", {}), ("pin_ghost", {}), ("pin_bones", {}), ("pin_bones", {"clear": True}), ("sync_settings", {"to_blender": False}), ("stats", {})):
    try:
        r = getattr(bpy.ops.motion_view, n)(**kw)
        chk("execute motion_view.%s %s -> %s" % (n, kw, r), 'FINISHED' in r or 'CANCELLED' in r)
    except Exception as e:
        chk("execute motion_view.%s" % n, False, repr(e))
pg.enabled = False
try:
    r = bpy.ops.motion_view.bake_blender()
    chk("bake_blender with the runtime off warns and cancels cleanly", 'CANCELLED' in r, r)
except Exception as e:
    chk("bake_blender with the runtime off: the operator is disabled with a reason (poll message), not an error in the UI", "poll()" in repr(e), repr(e))
# ---------------- overlay checkboxes start / stop the runtime
inv = R.handler_inventory()
chk("both checkboxes off: only the file handlers (save / load), nothing running", all(n in ("save_pre", "save_post", "load_pre", "load_post") for n, _ in inv), inv)
pg.ghost_on = True
inv = R.handler_inventory()
chk("Onion Skin on: the runtime starts (depsgraph, frame, undo handlers, timer, draw handles)", RT.active and pg.enabled and any(n == "timer" for n, _ in inv) and any(n == "depsgraph_update_post" for n, _ in inv), inv)
pg.paths_on = True
chk("Motion Paths on as well: still on", RT.active and pg.enabled)
pg.ghost_on = False
chk("Onion Skin off, Motion Paths still on: the runtime keeps running", RT.active)
pg.paths_on = False
inv = R.handler_inventory()
chk("both off: handler inventory empty again (no handler, timer, or draw handle of ours)", (not RT.active) and all(n in ("save_pre", "save_post", "load_pre", "load_post") for n, _ in inv), inv)
pg.enabled = True
chk("setting enabled directly (sidebar / launcher) brings both checkboxes along", pg.ghost_on and pg.paths_on)
pg.enabled = False
chk("... and off again", not pg.ghost_on and not pg.paths_on and not RT.active)
# ---------------- unregister removes everything we appended
MV.unregister()
after = {n: [f for f in draw_funcs(getattr(bpy.types, n)) if f not in base_funcs[n]] for n in targets}
chk("unregister: every appended draw function is gone", all(len(v) == 0 for v in after.values()), {k: len(v) for k, v in after.items()})
chk("unregister: the property group, panels, operators and gizmo classes are gone", not hasattr(bpy.types.WindowManager, "motion_view") and not hasattr(bpy.types, "MV_PT_onion_skinning") and bpy.types.GizmoGroup.bl_rna_get_subclass_py("MV_GGT_path") is None)
inv = R.handler_inventory()
chk("unregister: no handler, timer or draw handle left", inv == [], inv)
MV.register(); MV.unregister()
chk("a second register / unregister cycle after all of it is clean", R.handler_inventory() == [])
chk.done("t17_checks_" + kind)
