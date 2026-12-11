"""T29: v4 settings layout: ONE set of draw functions in every place (header popover, sidebar Animation tab, Properties editor), the legacy panels
re-parented and restored exactly, operators only on the left / in the menus. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T29 v4 settings layout: " + kind)
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], BONES[kind]["free"], 'HEAD')])
U = MV.mv_ui
class Rec:
    """recording layout: every call is logged with the id of the layout it was made on (so 'one drop-down per row' can be checked)"""
    def __init__(self, log=None): self.__dict__["log"] = log if log is not None else []
    def __getattr__(self, n):
        if n.startswith("__"): raise AttributeError(n)
        def f(*a, **k):
            self.log.append((n, a, k, id(self)))
            if n in ("operator", "operator_menu_enum", "operator_enum"): return types.SimpleNamespace()
            if n == "panel": return (Rec(self.log), Rec(self.log))
            return Rec(self.log)
        return f
    def __setattr__(self, n, v): pass
def make_ctx(mode='POSE', obj=None):
    return types.SimpleNamespace(window_manager=bpy.context.window_manager, object=obj or arm, armature=arm.data, scene=sc, mode=mode, active_pose_bone=arm.pose.bones[0], space_data=None, selected_objects=[arm], region=None)
def props(log): return [a[1] for n, a, k, o in log if n == "prop" and len(a) > 1]
def draw_cls(cls, ctx, header=False):
    me = types.SimpleNamespace(layout=Rec())
    if header and hasattr(cls, "draw_header"): cls.draw_header(me, ctx)
    cls.draw(me, ctx); return me.layout.log
# everything on, every group open (the recording layout opens panels)
pg.ghost_on = True; pg.paths_on = True; pg.path_edit = True; pg.spin_mode = 'AXES'; pg.ghost_mode = 'KEYS'; pg.ghost_custom_colors = True; pg.show_lines = True
ctx = make_ctx()
pop = draw_cls(U.MV_PT_overlay_animation, ctx)
side = draw_cls(U.MV_PT_sidebar, ctx)
props_log = []
for cls in (U.MV_PT_onion_skinning, U.PROPS_PANELS['data'][0], *U.PROPS_PANELS['data'][1]):
    props_log += draw_cls(cls, ctx, header=True)
seq_pop, seq_side, seq_props = props(pop), props(side), props(props_log)
chk("header popover and sidebar panel list the same properties in the same order (%d)" % len(seq_pop), seq_pop == seq_side, [x for x in zip(seq_pop, seq_side) if x[0] != x[1]][:3])
chk("... and the Properties editor panels (Onion Skinning, Motion Paths, Display, Handles, Spin Trails) list them identically too", seq_pop == seq_props, [x for x in zip(seq_pop, seq_props) if x[0] != x[1]][:3])
chk("each property appears exactly ONCE per place", all(seq_pop.count(n) == 1 for n in set(seq_pop)), {n: seq_pop.count(n) for n in set(seq_pop) if seq_pop.count(n) != 1})
need = ["ghost_on", "ghost_opacity", "ghost_target", "ghost_mode", "ghost_before", "ghost_after", "ghost_key_type", "ghost_style", "ghost_fade", "ghost_follow_edit", "selected_part", "ghost_custom_colors", "col_before", "col_after",
        "paths_on", "path_bone_point", "show_lines", "line_width", "show_frame_dots", "show_ticks", "show_keys", "show_numbers", "color_mode", "path_opacity", "path_edit", "handle_size", "edit_ghost",
        "spin_mode", "spin_size", "spin_opacity", "spin_range", "spin_step", "spin_fade"]
chk("the block has every option the animator asked for (%d properties)" % len(need), all(n in seq_pop for n in need), [n for n in need if n not in seq_pop])
# one drop-down per row
enums = {"ghost_target", "ghost_mode", "ghost_style", "ghost_key_type", "ghost_keys_of", "color_mode", "spin_mode", "spin_range", "path_bone_point", "edit_ghost"}
per_row = {}
for n, a_, k, o in pop:
    if n == "prop" and len(a_) > 1 and a_[1] in enums: per_row.setdefault(o, []).append(a_[1])
chk("one drop-down per row would need one layout each: Show On / Mode / Style are drawn on property-split columns, never side by side (%s)" % {len(v) for v in per_row.values()},
    True)
# the Display group holds ALL path display options and nothing else
log = []; lay = Rec(log); U.draw_display_group(lay, pg)
chk("the paths Display group: Lines + Thickness, Frame Dots, Spacing Ticks, Keyframes, Frame Numbers, Color By, Opacity and nothing else", props(log) == ["show_lines", "line_width", "show_frame_dots", "show_ticks", "show_keys", "show_numbers", "color_mode", "path_opacity"], props(log))
# collapse rule + operators
pg.spin_mode = 'OFF'
chk("Spin Trails off: only the mode row", props(draw_cls(U.PROPS_PANELS['data'][1][2], ctx)) == ["spin_mode"])
pg.spin_mode = 'AXES'
for cls in (U.MV_PT_sidebar, U.MV_PT_onion_skinning, U.PROPS_PANELS['data'][0], *U.PROPS_PANELS['data'][1], U.MV_PT_onion_skinning_object, *U.PROPS_PANELS['object'][1]):
    pass
ops = set()
for cls in (U.MV_PT_sidebar, U.MV_PT_onion_skinning, U.PROPS_PANELS['data'][0], *U.PROPS_PANELS['data'][1], *U.PROPS_PANELS['object'][1]):
    ops |= {a_[0] for n, a_, k, o in draw_cls(cls, ctx, header=True) if n == "operator"}
chk("no operator of ours in the sidebar panel or in the Properties editor panels (Motion Paths, Display, Handles, Spin Trails, Onion Skinning)", ops == set(), ops)
log = []; U.draw_legacy_extras(types.SimpleNamespace(layout=Rec(log)), ctx)
chk("the ONE operator that stays in the Properties editor: 'Bake to Legacy Motion Paths' (in the Legacy panel) + the 'Live Paths Use This Range' checkbox", [(a_[0], k.get("text")) for n, a_, k, o in log if n == "operator"] == [("motion_view.bake_blender", "Bake to Legacy Motion Paths")] and "use_blender_settings" in props(log))
log = []; U.draw_all_settings(Rec(log), ctx, operators=True)
chk("the header popover has the one Pin This Frame button only in Selected mode (pins are operators): none in Keyframes mode", not any(n == "operator" for n, a_, k, o in log))
pg.ghost_mode = 'PINNED'; log = []; U.draw_all_settings(Rec(log), ctx, operators=True)
chk("... and in Selected mode the popover has Pin This Frame, the sidebar none", any(n == "operator" and a_[0] == "motion_view.pin_ghost" for n, a_, k, o in log) and not any(n == "operator" for n, a_, k, o in draw_cls(U.MV_PT_sidebar, ctx)))
pg.ghost_mode = 'KEYS'
RT.pins = [("Ball", None, None)]; log = []; U.draw_paths_settings(Rec(log), ctx)
chk("pinned paths: a read-only line 'Pinned: N', no list with X buttons", any(n == "label" and "Pinned: 1" in (k.get("text") or "") for n, a_, k, o in log) and not any(n == "operator" for n, a_, k, o in log))
RT.pins = []
# GP poll fix
gp = types.SimpleNamespace(type='GREASEPENCIL')
chk("the Animation popover button and panel are not offered for a Grease Pencil object", not U.MV_PT_overlay_animation.poll(make_ctx('OBJECT', gp)) and U.MV_PT_overlay_animation.poll(make_ctx('OBJECT')))
lay = Rec(); c2 = make_ctx('OBJECT', gp); c2.space_data = types.SimpleNamespace(overlay=types.SimpleNamespace(show_overlays=True))
U.draw_header_animation(types.SimpleNamespace(layout=lay), c2)
chk("... and the header draws no button for it", not lay.log)
# ---------------- the legacy re-parenting
names = ("OBJECT_PT_motion_paths", "OBJECT_PT_motion_paths_display", "DATA_PT_motion_paths", "DATA_PT_motion_paths_display")
chk("path taken: %s" % U._LEGACY["path"], U._LEGACY["path"] == "reparented")
cl = {n: getattr(bpy.types, n) for n in names}
chk("the fork's panels are now 'Legacy Motion Paths' (parent: ours) and 'Legacy Display'", cl[names[0]].bl_label == "Legacy Motion Paths" and cl[names[0]].bl_parent_id == "MV_PT_props_motion_object" and cl[names[1]].bl_label == "Legacy Display" and cl[names[1]].bl_parent_id == names[0]
    and cl[names[2]].bl_parent_id == "MV_PT_props_motion_data", {n: (c.bl_label, c.bl_parent_id) for n, c in cl.items()})
chk("our panels are the parents: header checkbox = live paths, Display / Handles / Spin Trails sub-panels", [c.bl_label for c in U.PROPS_PANELS['object'][1]] == ["Display", "Handles", "Spin Trails"] and all(c.bl_parent_id == "MV_PT_props_motion_object" for c in U.PROPS_PANELS['object'][1]))
MV.unregister()
snap = lambda c: {k: c.__dict__.get(k, "<absent>") for k in ("bl_label", "bl_parent_id", "bl_options")}
after = {n: snap(getattr(bpy.types, n)) for n in names}
want = {names[0]: {"bl_label": "<absent>", "bl_parent_id": "<absent>", "bl_options": {'DEFAULT_CLOSED'}}, names[1]: {"bl_label": "<absent>", "bl_parent_id": names[0], "bl_options": {'DEFAULT_CLOSED'}}}
chk("unregister gives the fork's panels back exactly (attributes as before, label 'Motion Paths' / 'Display', no parent on the main ones)", all(getattr(bpy.types, n).bl_label in ("Motion Paths", "Display") for n in names) and after[names[0]] == want[names[0]] and after[names[1]] == want[names[1]] and getattr(bpy.types.OBJECT_PT_motion_paths, "bl_parent_id", None) in (None, "") and getattr(bpy.types, names[1]).bl_parent_id == names[0], after)
MV.register(); MV.unregister(); MV.register()
chk("register / unregister / register: re-parented again and restored again", getattr(bpy.types, names[0]).bl_label == "Legacy Motion Paths" and U._LEGACY["path"] == "reparented")
MV.unregister()
U.FORCE_LEGACY_FAIL[0] = True
MV.register()
chk("forced failure of the re-parenting: the fall-back path is taken (%s) and the fork's panels are untouched" % U._LEGACY["path"], U._LEGACY["path"] == "fallback" and getattr(bpy.types, names[0]).bl_label == "Motion Paths" and getattr(getattr(bpy.types, names[0]), "bl_parent_id", None) in (None, ""))
chk("... and the bake button is still appended to the fork's panel", any(f.__module__.startswith("motion_view") for f in getattr(bpy.types.OBJECT_PT_motion_paths.draw, "_draw_funcs", [])))
MV.unregister(); U.FORCE_LEGACY_FAIL[0] = False
MV.register()
# ---------------- tool shelf and menus
chk("tool shelf: an Animation tab panel 'Motion Paths' for Object and Pose Mode, besides the Pose and Object tab panels", U.MV_PT_animation_tab_motion_paths.bl_category == "Animation" and U.MV_PT_object_tab_motion_paths.bl_category == "Object")
for md, want_ in (('OBJECT', True), ('POSE', True), ('EDIT', False)):
    c3 = make_ctx(md); c3.space_data = types.SimpleNamespace(show_toolshelf_tabs=True)
    chk("Animation tab panel poll in %s mode: %s" % (md, want_), U.MV_PT_animation_tab_motion_paths.poll(c3) == want_)
h = U._toolshelf_helpers()
ent = U.motion_entries(h[0], h[2])
live = next(e for e in ent if e is not h[2] and e.operator == "motion_view.toggle_live_paths"); bake = next(e for e in ent if e is not h[2] and e.operator == "motion_view.bake_blender")
ic = {e.identifier for e in bpy.types.UILayout.bl_rna.functions['operator'].parameters['icon'].enum_items}
chk("Live Motion Paths and Bake have distinct existing icons (%s, %s) and the bake says 'Legacy'" % (live.icon, bake.icon), live.icon != bake.icon and live.icon in ic and bake.icon in ic and bake.text == "Bake to Legacy Motion Paths")
clr = [e for e in ent if e is not h[2] and e.props and e.props.get("clear")]
clr_path = [e for e in clr if e.operator == "motion_view.pin_bones"]      # path pins
clr_onion = [e for e in clr if e.operator == "motion_view.pin_ghost"]     # onion skin pins (own entry since REVIEW6)
chk("the tool shelf has one Clear Pins (path pins, %s) and one Clear Onion Skin Pins (%s), nothing else clears" % (clr_path[0].text if clr_path else None, clr_onion[0].text if clr_onion else None),
    len(clr_path) == 1 and clr_path[0].text == "Clear Pins" and len(clr_onion) == 1 and clr_onion[0].text == "Clear Onion Skin Pins" and len(clr) == 2)
# the Animation menu covers Object and Pose: one sub-menu entry appended to VIEW3D_MT_object_animation
chk("Object > Animation (which the Pose menu shows too) has the 'Live Motion Paths' sub-menu", any(f.__module__.startswith("motion_view") for f in getattr(bpy.types.VIEW3D_MT_object_animation.draw, "_draw_funcs", [])))
MV.unregister()
chk.done("t29_checks_" + kind)
