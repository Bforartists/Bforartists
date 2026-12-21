"""c_panels.py - v6.11 slice C: the Puppet Options popover of the tool header, the mode-settings wrap (M12) and the Tool Shelf panel (M15).
  * (V611 M16: the Elastic popover is gone, one Elastic slider sits in the header and the Tool Shelf panel.)
  * "Puppet Options" (VIEW3D_PT_puppet_options): solver, free arm, bake, auto key and the other switches that sat in the sidebar. Same properties as the sidebar draws, no copy of any state.
Bforartists UI habits: checkboxes left of their label (plain layout.prop, use_property_split = False), plain text section labels without icons, children of an off checkbox are greyed.
Props another slice registers (wm.puppet_hands, wm.puppet_body_elastic, wm.puppet_mirror) are drawn only when they exist.
"""
import bpy
import puppet_window as PW


def _has(wm, name): return hasattr(bpy.types.WindowManager, name)


class VIEW3D_PT_puppet_options(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'; bl_region_type = 'HEADER'; bl_label = "Puppet Options"; bl_idname = "VIEW3D_PT_puppet_options"

    @classmethod
    def poll(cls, context): return PW.tool_active(context)

    def draw(self, context):
        wm = context.window_manager; P = wm.puppet_w5; C = PW.CORE; l = self.layout; l.use_property_split = False; l.use_property_decorate = False
        col = l.column(); col.enabled = C.drag is None
        # V611 (U1): Solver Puppet/Old, Soft limits, Free arm, Step budget and Release cap are not in the UI any more (the lead's decision 2026-12-19); the properties stay in puppet_w5 at their defaults so tests can set them
        col.label(text="Body")
        if _has(wm, "puppet_hands") or _has(wm, "puppet_mirror"):
            if _has(wm, "puppet_hands"): col.row().prop(wm, "puppet_hands", expand=True)
            if _has(wm, "puppet_mirror"): col.prop(wm, "puppet_mirror")
        ob_ = context.object
        if ob_ is not None and ob_.type == 'ARMATURE' and ob_.pose is not None:   # V611 (R-N4): the wrap of the header hides Blender's Pose Options (with its X-Mirror toggle); the toggle stays reachable here
            col.separator(); col.prop(ob_.pose, "use_mirror_x", text="Pose X-Mirror")
        col.separator(); col.label(text="Keys and bake")
        col.prop(context.scene.tool_settings, "use_keyframe_insert_auto", text="Auto key")
        r = col.row(); r.separator(); r.active = bool(context.scene.tool_settings.use_keyframe_insert_auto); r.prop(P, "select_keyed")   # a child greys under its off parent (house rule)
        col.prop(P, "bake_on_leave"); col.prop(P, "hold_tol_mm"); col.prop(P, "hold_blend")   # V611 (U1): these three belong to the keys and bake section, they stay (here only; the sidebar contacts box no longer repeats them)
        col.separator(); col.label(text="Skin drag")
        col.prop(P, "surface_drag")
        r = col.row(); r.separator(); r.active = bool(P.surface_drag); r.prop(P, "rotate_section")
        col.prop(P, "hide_bones", text="Hide rig bones")   # V611 (U1): Vertex budget and the Context / Pie menu choice are not in the UI (defaults 60 000 and Context Menu)


class VIEW3D_PT_puppet_shelf(bpy.types.Panel):
    """V611 (M15): the same controls as the tool header, in the Tool Shelf (category tab Puppet), for users who hide the Tool Settings region and for the tablet. Same properties and operators as the header (no state of its own).
    Responsive like the Bforartists tool shelf panels: toolsystem_column_count(region) says 4 = wide: one column of text buttons; otherwise icon-only buttons in 1..3 columns."""
    bl_space_type = 'VIEW_3D'; bl_region_type = 'TOOLS'; bl_category = "Tools"; bl_label = "Puppet"; bl_idname = "VIEW3D_PT_puppet_shelf"   # V611 (P4): the panel sits in the shelf's own Tools tab (the category VIEW3D_PT_tools_active uses), below the tool buttons, and only while the Puppet tool is active (poll); labelled Puppet so it is not taken for a transform tool setting

    @classmethod
    def poll(cls, context):
        import face_grab as fg
        return PW.tool_active(context) and fg.FACEGRAB_OT_run.S.get("running")

    def draw(self, context):
        from bl_ui.space_toolsystem_common import toolsystem_column_count
        wm = context.window_manager; l = self.layout; cc = toolsystem_column_count(context.region, l)
        mode = lambda row, m, txt: row.prop_enum(wm, "facegrab_mode", m, text=m.capitalize() if txt else "")
        if cc == 4:   # wide: text buttons, one column, double height like the other text buttons of the shelf
            col = l.column(align=True); col.scale_y = 2
            for m in ("MOVE", "ROTATE", "SCALE", "BEND", "TWIST", "SMOOTH"): mode(col, m, True)
            col.separator(factor=0.5); col.prop(wm, "facegrab_fine", text="Fine", icon='TRACKING_REFINE_FORWARDS', toggle=True)
            col.prop(wm, "facegrab_body", text="Full Body", icon='ARMATURE_DATA', toggle=True); col.operator("facegrab.auto", text="Auto Level", icon='AUTO'); col.operator("facegrab.reset", text="Reset", icon='LOOP_BACK')
        else:   # narrow: icon-only buttons in `cc` columns
            items = [lambda r, m=m: mode(r, m, False) for m in ("MOVE", "ROTATE", "SCALE", "BEND", "TWIST", "SMOOTH")] + [
                lambda r: r.prop(wm, "facegrab_fine", text="", icon='TRACKING_REFINE_FORWARDS', toggle=True), lambda r: r.prop(wm, "facegrab_body", text="", icon='ARMATURE_DATA', toggle=True),
                lambda r: r.operator("facegrab.auto", text="", icon='AUTO'), lambda r: r.operator("facegrab.reset", text="", icon='LOOP_BACK')]
            col = l.column(align=True)
            for i in range(0, len(items), max(1, cc)):
                row = col.row(align=True); row.scale_x = 2; row.scale_y = 2; row.alignment = 'LEFT'
                for f in items[i:i + max(1, cc)]: f(row)
        # V611 (M18): no sliders in the Tool Shelf (buttons only); Level and Elastic are at the top of the puppet right-click menu and in the header


classes = (VIEW3D_PT_puppet_options, VIEW3D_PT_puppet_shelf)   # V611 (M16): the Elastic popover is gone, one slider sits in the header and the shelf


_orig_mode_settings = [None]


def wrap_mode_settings():
    """V611 (M12): with the Puppet tool active the far right of the tool header belongs to Puppet Options: Blender's Pose Options popover (and the mirror toggle in the same draw) is for normal transform posing and does nothing for the
    puppet. A guarded wrap of the header's mode-settings draw: other tools and modes get the original untouched. unwrap_mode_settings() puts it back (the prototype has no unregister, tests may call it)."""
    cls = bpy.types.VIEW3D_HT_tool_header
    if _orig_mode_settings[0] is not None: return
    orig = cls.draw_mode_settings; _orig_mode_settings[0] = orig
    def draw_mode_settings(self, context):
        if context.mode == 'POSE' and PW.tool_active(context): self.layout.popover(panel="VIEW3D_PT_puppet_options", text="Puppet Options"); return
        orig(self, context)
    cls.draw_mode_settings = draw_mode_settings


def unwrap_mode_settings():
    if _orig_mode_settings[0] is not None: bpy.types.VIEW3D_HT_tool_header.draw_mode_settings = _orig_mode_settings[0]; _orig_mode_settings[0] = None


def register():
    for c in classes:
        try: bpy.utils.register_class(c)
        except ValueError: pass
    wrap_mode_settings()   # V611 (M12)
