"""Motion View v4: the interface, placed where the native feature would live, drawn by ONE set of functions.
  Header "Animation" popover  THE settings place: draw_onion_settings + draw_paths_settings (its own button next to Overlays)
  Sidebar > Animation tab     one panel "Motion View": the same two functions, no operators; a closed Housekeeping sub-panel
  Properties editor           "Motion Paths" (ours: live toggle, Display, Handles, Spin Trails, and the fork's own panel re-parented below it
                              as "Legacy Motion Paths" with the bake button) and "Onion Skinning" (Object and Armature data tabs)
  Operators                   left tool shelf (Pose, Object and Animation tabs), Pose > Motion Paths, Object > Animation (also in the Pose menu),
                              the right-click menu of a path point: never in a settings place
Why: the aim of the prototype is that the controls sit where the native feature would, so the hands-on tells us if that placement is right.
Conventions of the fork: checkboxes sit left of their label, panel and section titles are plain text, sub-menu entries have no icon.
Settings stay on WindowManager.motion_view (nothing is saved in the .blend). Everything appended to an existing panel or menu is remembered
and removed again on unregister.

Native mapping: properties on View3DOverlay (RNA, saved in the screen), bAnimVizSettings and the armature (onion skinning properties with
versioning); ONE settings layout function pair (in properties_animviz.py) is used by a popover in space_view3d.py (a sub.popover line after the
Overlays popover), a panel in space_view3d_sidebar.py (Animation tab) and the Motion Paths / Onion Skinning panels of the Properties editor.
The fork's own Motion Paths panel simply becomes the "Legacy Motion Paths" sub-panel there (the prototype has to re-register it to do that).
"""
import bpy
from .mv_runtime import RT

HANDLE_ICONS = (('AUTO', 'HANDLE_AUTO'), ('AUTO_CLAMPED', 'HANDLE_AUTOCLAMPED'), ('VECTOR', 'HANDLE_VECTOR'), ('ALIGNED', 'HANDLE_ALIGNED'), ('FREE', 'HANDLE_FREE'))
_APPENDED = []          # (class name, function): everything we appended to existing panels and menus, removed again on unregister


def _pg(context):
    return context.window_manager.motion_view


def handle_type_row(layout):
    row = layout.row(align=True)
    for ident, icon in HANDLE_ICONS:
        row.operator("motion_view.handle_type", text="", icon=icon).type = ident
    return row


# ---------------------------------------------------------------------------------------------------------------------
# shared drawing helpers: the Bforartists "checkbox with children" pattern
def toggle_block(layout, pg, prop, text):
    """A checkbox with children, drawn the Bforartists way (copied from the "Custom Color" block of properties_animviz.py): a split row, the
    checkbox on the left, a disclosure triangle (DISCLOSURE_TRI_DOWN when on, DISCLOSURE_TRI_RIGHT when off) on the right. Returns True when
    the checkbox is on; the caller then draws the children indented with `child_row`, and draws NOTHING when it is off (they collapse)."""
    row = layout.row()
    row.use_property_split = False
    split = row.split(factor=0.5)
    r = split.row()
    r.prop(pg, prop, text=text)
    r = split.row()
    on = bool(getattr(pg, prop))
    r.label(icon='DISCLOSURE_TRI_DOWN' if on else 'DISCLOSURE_TRI_RIGHT')
    return on


def child_row(layout, split=False, depth=1):
    """a row indented `depth` steps (row.separator() each); split=True gives property-split value rows (the label shows).
    REVIEW4: `layout` must be a column: a child row made inside another child ROW is laid out beside its siblings, not below them
    (Path Handles put Handle Size / Edit Ghost and the five handle-type buttons side by side in one row)."""
    row = layout.row()
    for _ in range(depth):
        row.separator()
    if split:
        col = row.column()
        col.use_property_split = True
        col.use_property_decorate = False
        return col
    return row


def before_after_labels(pg):
    """'Keyframes Before / After', or 'Frames Before / After' in Frames mode: the labels say what the numbers drive"""
    if pg.ghost_mode == 'EVERY':
        return "Frames Before", "Frames After"
    return "Keyframes Before", "Keyframes After"


def _slider_row(col, pg, prop, text, slider_prop, indent=True):
    """a checkbox with a slider on the same row (like "Fade Layers  0.500" of the Grease Pencil popover): split row, the checkbox left (indented
    with row.separator()), the slider right while it is on, a disclosure triangle while it is off. Returns the checkbox state."""
    row = col.row()
    row.use_property_split = False
    split = row.split(factor=0.5)
    r = split.row()
    if indent:
        r.separator()
    r.prop(pg, prop, text=text)
    r = split.row()
    on = bool(getattr(pg, prop))
    if on and slider_prop:
        r.prop(pg, slider_prop, text="", slider=True)
    else:
        r.label(icon='DISCLOSURE_TRI_DOWN' if on else 'DISCLOSURE_TRI_RIGHT')
    return on


def _group(layout, idname, label):
    """a collapsible group (layout.panel: closed by default, its state is kept per idname): -> body layout, or None while it is closed"""
    header, body = layout.panel(idname, default_closed=True)
    header.label(text=label)
    return body


def _two_checks(col, pg, a, ta, b, tb):
    """two checkboxes on one row, indented (the fork's Grease Pencil popover does the same)"""
    row = col.row(align=True)
    row.use_property_split = False
    row.separator()
    row.prop(pg, a, text=ta)
    row.prop(pg, b, text=tb)


def draw_onion_header(layout, pg):
    """the [x] Onion Skin checkbox with its Opacity slider on the same row (popover, sidebar) -> True when on"""
    return _slider_row(layout, pg, "ghost_on", "Onion Skin", "ghost_opacity", indent=False)


def draw_onion_body(layout, pg, operators=False, with_opacity=False):
    """The children of the Onion Skin checkbox, one drop-down per row, Before and After on their own labelled rows. `operators` adds the Pin
    This Frame button (only the header popover passes it: settings places carry no operators). with_opacity: the Properties editor puts the
    Opacity slider here because its header holds only the checkbox (the property sequence stays the same as in the popover)."""
    c = child_row(layout, True)
    if with_opacity:
        c.prop(pg, "ghost_opacity", text="Opacity", slider=True)
    c.prop(pg, "ghost_target", text="Show On")
    c.prop(pg, "ghost_mode", text="Mode")
    lb, la = before_after_labels(pg)
    if pg.ghost_mode != 'PINNED':
        c.prop(pg, "ghost_before", text=lb)
        c.prop(pg, "ghost_after", text=la)
    if pg.ghost_mode == 'EVERY':
        c.prop(pg, "ghost_step", text="Frame Step")
    c.prop(pg, "ghost_key_type", text="Filter by Type")
    if pg.ghost_mode == 'KEYS':
        c.prop(pg, "ghost_keys_of", text="Keys of")
        for an, n in RT.thin_note.items():
            c.label(text="Keys are close together: every %d. key" % n)
    if pg.ghost_mode == 'PINNED':
        pins = RT.cfg.ghost_pins if RT.cfg else ()
        if operators:
            r = child_row(layout)
            r.operator("motion_view.pin_ghost", text="Pin This Frame", icon='PINNED')
            r.operator("motion_view.pin_ghost", text="", icon='X').clear = True
        c.label(text="Pinned frames: %s" % (", ".join(str(f) for f in pins) if pins else "none"))
    body = _group(layout, "MV_onion_display", "Display")
    if body is not None:
        d = child_row(body, True)
        d.prop(pg, "ghost_style", text="Style")
        _two_checks(body, pg, "ghost_fade", "Fade", "ghost_follow_edit", "Follows Edit")
        r = child_row(body)
        r.use_property_split = False
        r.prop(pg, "selected_part", text="Selected Part Only")
        if toggle_block(body, pg, "ghost_custom_colors", "Custom Colors"):
            cc = child_row(body, True)
            cc.prop(pg, "col_before", text="Before")
            cc.prop(pg, "col_after", text="After")


def draw_paths_header(layout, pg):
    """the [x] Motion Paths (live) checkbox -> True when on"""
    row = layout.row()
    row.use_property_split = False
    row.prop(pg, "paths_on", text="Motion Paths")
    return bool(pg.paths_on)


def draw_paths_body(layout, pg):
    """Bone Point and the hint; the three groups follow (draw_display_group, draw_handles_group, draw_spin_group)"""
    child_row(layout, True).prop(pg, "path_bone_point", text="Bone Point")
    child_row(layout).label(text="Paths follow the selection. Pin Path keeps one.")
    n = len(RT.pins)
    if n:
        child_row(layout).label(text="Pinned: %d" % n)


def draw_display_group(layout, pg):
    """ALL the path display options and nothing else: Lines + Thickness, Frame Dots, Spacing Ticks, Keyframes, Frame Numbers, Color By, Opacity"""
    _slider_row(layout, pg, "show_lines", "Lines", "line_width")
    _two_checks(layout, pg, "show_frame_dots", "Frame Dots", "show_ticks", "Spacing Ticks")
    _two_checks(layout, pg, "show_keys", "Keyframes", "show_numbers", "Frame Numbers")
    c = child_row(layout, True)
    c.prop(pg, "color_mode", text="Color By")
    c.prop(pg, "path_opacity", text="Opacity", slider=True)


def draw_handles_group(layout, pg):
    """Path Handles (checkbox), Handle Size, Edit Ghost. The handle type buttons are operators: they live in the menus and the tool shelf."""
    if _slider_row(layout, pg, "path_edit", "Path Handles", None):
        c = child_row(layout, True)
        c.prop(pg, "handle_size", text="Handle Size")
        c.prop(pg, "edit_ghost", text="Edit Ghost")


def draw_spin_group(layout, pg):
    """Spin Trails (display only): mode, size, opacity, fade, range, step; the rest collapses while the mode is Off"""
    c = child_row(layout, True)
    c.prop(pg, "spin_mode", text="Mode")
    if pg.spin_mode != 'OFF':
        c.prop(pg, "spin_size", text="Size")
        c.prop(pg, "spin_opacity", text="Opacity", slider=True)
        c.prop(pg, "spin_range", text="Range")
        c.prop(pg, "spin_step", text="Step")
        r = child_row(layout)
        r.use_property_split = False
        r.prop(pg, "spin_fade", text="Fade")


def draw_onion_settings(layout, context, operators=False):
    """THE onion skin settings: [x] Onion Skin + Opacity on one row; children: Show On, Mode, Before, After, Frame Step, Filter by Type, pinned
    frames; a collapsible Display group (Style, Fade, Follows Edit, Selected Part Only, Custom Colors). Same everywhere."""
    pg = _pg(context)
    layout.use_property_split = False
    if draw_onion_header(layout, pg):
        draw_onion_body(layout, pg, operators)


def draw_paths_settings(layout, context):
    """THE motion path settings: [x] Motion Paths; Bone Point; collapsible Display, Handles and Spin Trails groups. Same everywhere."""
    pg = _pg(context)
    layout.use_property_split = False
    if draw_paths_header(layout, pg):
        draw_paths_body(layout, pg)
        body = _group(layout, "MV_paths_display", "Display")
        if body is not None:
            draw_display_group(body, pg)
        body = _group(layout, "MV_paths_handles", "Handles")
        if body is not None:
            draw_handles_group(body, pg)
        body = _group(layout, "MV_paths_spin", "Spin Trails")
        if body is not None:
            draw_spin_group(body, pg)


def draw_all_settings(layout, context, operators=False):
    """the whole block the header popover and the sidebar panel show"""
    draw_onion_settings(layout, context, operators)
    layout.separator()
    draw_paths_settings(layout, context)


def _gp_active(context):
    ob = context.object
    return bool(ob is not None and ob.type in {'GREASEPENCIL', 'GPENCIL'})


# ---------------------------------------------------------------------------------------------------------------------
# the header "Animation" popover: its own button next to Overlays, like the Grease Pencil, Sculpt and bones popovers of the fork
class MV_PT_overlay_animation(bpy.types.Panel):
    """THE settings place: draw_all_settings (with the Pin This Frame button). A popover of its own, NOT a child of the Overlays popover, so
    that one keeps its normal size. Shown in Object and Pose Mode, not for a Grease Pencil object (it has its own overlay options).
    Native mapping: one more `sub.popover(panel="VIEW3D_PT_overlay_motion", ...)` line in VIEW3D_HT_header's chain right after the Overlays
    popover (greyed with overlay.show_overlays like its neighbours), and these properties on View3DOverlay / bAnimVizSettings."""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = "Animation"
    bl_ui_units_x = 14

    @classmethod
    def poll(cls, context):
        return context.mode in {'OBJECT', 'POSE'} and not _gp_active(context)

    def draw(self, context):
        draw_all_settings(self.layout, context, operators=True)


def draw_header_animation(self, context):
    """PROTOTYPE ONLY: a Python add-on cannot insert into the middle of VIEW3D_HT_header.draw, so this is appended to it and the button lands at
    the right end of the header, after the shading buttons. Native: one `sub.popover(panel="VIEW3D_PT_overlay_motion", text="", icon=...)`
    line in the header's Overlays chain, right after the Overlays popover, inside `sub` so it is greyed with overlay.show_overlays."""
    if context.mode not in {'OBJECT', 'POSE'} or _gp_active(context):
        return
    sd = context.space_data
    row = self.layout.row(align=True)
    ov = getattr(sd, "overlay", None)
    row.active = True if ov is None else bool(ov.show_overlays)
    row.popover(panel="MV_PT_overlay_animation", text="", icon='ONIONSKIN_ON')


# ---------------------------------------------------------------------------------------------------------------------
# Properties editor: "Motion Paths" (ours) with Display / Handles / Spin Trails sub-panels, the fork's panel as "Legacy Motion Paths", and
# "Onion Skinning" on the Object and Armature data tabs. No operator of ours here except the bake button in the Legacy sub-panel.
def _props_panel_classes(ctx):
    """the Motion Paths panel family of one Properties tab ('object' or 'data'). Classes are made once per tab: the panels differ only in context."""
    tag = ctx.upper()
    base = dict(bl_space_type='PROPERTIES', bl_region_type='WINDOW', bl_context=ctx)

    def poll_fn(cls, context):
        ob = context.object
        return bool(ob is not None and (ob.type == 'ARMATURE' if ctx == 'data' else True) and not _gp_active(context))

    def poll_on(cls, context):
        return poll_fn(cls, context) and _pg(context).paths_on

    def mk(name, label, draw, parent=None, header=None, poll=poll_fn, opts=None, order=None):
        d = dict(base, bl_label=label, __doc__=draw.__doc__, draw=draw, poll=classmethod(poll))
        if parent:
            d["bl_parent_id"] = parent
        if header:
            d["draw_header"] = header
        if opts is not None:
            d["bl_options"] = opts
        return type(name, (bpy.types.Panel,), d)

    def d_main(self, context):
        """Bone Point and the hint (the header holds the live checkbox)"""
        pg = _pg(context)
        self.layout.use_property_split = False
        if pg.paths_on:
            draw_paths_body(self.layout, pg)

    def h_main(self, context):
        self.layout.prop(_pg(context), "paths_on", text="")

    def d_display(self, context):
        """Display group of the path settings"""
        self.layout.use_property_split = False
        draw_display_group(self.layout, _pg(context))

    def d_handles(self, context):
        """Handles group of the path settings"""
        self.layout.use_property_split = False
        draw_handles_group(self.layout, _pg(context))

    def d_spin(self, context):
        """Spin Trails group of the path settings"""
        self.layout.use_property_split = False
        draw_spin_group(self.layout, _pg(context))
    main = mk("MV_PT_props_motion_" + ctx, "Motion Paths", d_main, header=h_main)
    idn = main.__name__
    subs = [mk("MV_PT_props_display_" + ctx, "Display", d_display, idn, poll=poll_on, opts={'DEFAULT_CLOSED'}),
            mk("MV_PT_props_handles_" + ctx, "Handles", d_handles, idn, poll=poll_on, opts={'DEFAULT_CLOSED'}),
            mk("MV_PT_props_spin_" + ctx, "Spin Trails", d_spin, idn, poll=poll_on, opts={'DEFAULT_CLOSED'})]
    return main, subs


PROPS_PANELS = {c: _props_panel_classes(c) for c in ('object', 'data')}


class MV_OnionPanel:
    """Shared base of the Onion Skinning panels: Armature data tab (an armature) and Object tab (a mesh object)."""
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'


class MV_PT_onion_skinning(MV_OnionPanel, bpy.types.Panel):
    """Armature data tab: the same settings as every other place (draw_onion_body), the header checkbox is the on switch."""
    bl_label = "Onion Skinning"
    bl_context = "data"

    @classmethod
    def poll(cls, context):
        ob = context.object
        return bool(ob and ob.type == 'ARMATURE' and context.armature)

    def draw_header(self, context):
        self.layout.prop(_pg(context), "ghost_on", text="")

    def draw(self, context):
        pg = _pg(context)
        self.layout.use_property_split = False
        if pg.ghost_on:
            draw_onion_body(self.layout, pg, with_opacity=True)


class MV_PT_onion_skinning_object(MV_OnionPanel, bpy.types.Panel):
    """Object tab: the same panel for mesh objects (animated objects get onion skins since v3)."""
    bl_label = "Onion Skinning"
    bl_context = "object"

    @classmethod
    def poll(cls, context):
        ob = context.object
        return bool(ob and ob.type == 'MESH')

    def draw_header(self, context):
        self.layout.prop(_pg(context), "ghost_on", text="")

    def draw(self, context):
        pg = _pg(context)
        self.layout.use_property_split = False
        if pg.ghost_on:
            draw_onion_body(self.layout, pg, with_opacity=True)


# --- the fork's own Motion Paths panels become "Legacy Motion Paths"
_LEGACY = {"state": [], "path": None}       # state: [(class, {attr: original or MISSING}, was registered)]
_MISSING = object()
FORCE_LEGACY_FAIL = [False]                 # tests: pretend re-parenting failed


def _legacy_targets():
    out = []
    for ctx, our_main in (("OBJECT", "MV_PT_props_motion_object"), ("DATA", "MV_PT_props_motion_data")):
        main = getattr(bpy.types, ctx + "_PT_motion_paths", None)
        disp = getattr(bpy.types, ctx + "_PT_motion_paths_display", None)
        if main is not None and disp is not None:
            out.append((main, disp, our_main, ctx))
    return out


def reparent_legacy():
    """PROTOTYPE ONLY: make the fork's Motion Paths panels children of ours, renamed "Legacy Motion Paths" / "Legacy Display". A panel's parent and label
    are class attributes read when the class is registered, so each class is unregistered, changed and registered again (children first when
    unregistering, parents first when registering). The original attributes are stored and restore_legacy() puts them back exactly.
    Native: the fork edits properties_animviz.py / properties_object.py / properties_data_armature.py directly. Returns "reparented" or raises."""
    if FORCE_LEGACY_FAIL[0]:
        raise RuntimeError("forced failure (test)")
    todo = _legacy_targets()
    for main, disp, our_main, ctx in todo:
        rec = []
        for cls, label, parent in ((disp, "Legacy Display", main.__name__), (main, "Legacy Motion Paths", our_main)):
            orig = {k: cls.__dict__.get(k, _MISSING) for k in ("bl_label", "bl_parent_id", "bl_options")}
            rec.append((cls, orig))
        _LEGACY["state"].extend([(c, o, True) for c, o in rec])
    for main, disp, our_main, ctx in todo:                # unregister children first
        bpy.utils.unregister_class(disp)
        bpy.utils.unregister_class(main)
    for main, disp, our_main, ctx in todo:
        main.bl_parent_id = our_main
        main.bl_label = "Legacy Motion Paths"
        disp.bl_label = "Legacy Display"
        bpy.utils.register_class(main)
        bpy.utils.register_class(disp)
        _relink_children(main, skip=(disp,))
    _LEGACY["path"] = "reparented"
    return "reparented"


def _relink_children(parent, skip=()):
    """REVIEW6: re-register every other registered panel class whose bl_parent_id names `parent`. Unregistering a panel type only sets its
    children's parent pointer to NULL (rna_ui.cc rna_Panel_unregister), registering it again does not look for them (rna_Panel_register sets
    the parent of the panel being registered only), and a child with no parent is drawn as a top-level panel (area.cc panel_add_check). So
    an add-on's sub-panel of the fork's Motion Paths panel became a stray top-level panel while Motion View was on, and stayed one after it
    was switched off. None of the bundled scripts has one (searched: only the two display panels), but any add-on can."""
    idn = getattr(parent, "bl_idname", parent.__name__)
    found = []

    def walk(c):
        for s in c.__subclasses__():
            walk(s)
            if s not in skip and s not in found and getattr(s, "is_registered", False) and getattr(s, "bl_parent_id", "") == idn:
                found.append(s)
    walk(bpy.types.Panel)
    for s in found:
        try:
            bpy.utils.unregister_class(s)
            bpy.utils.register_class(s)
        except Exception as e:   # a foreign class that refuses: report it, the panel stays as it was
            print("Motion View: could not re-link the sub-panel %s (%r)" % (s.__name__, e))
    return found


def restore_legacy():
    """put every re-parented fork panel back exactly (attributes and registration), also after a half-failed register"""
    state, _LEGACY["state"] = _LEGACY["state"], []
    classes = [c for c, o, r in state]
    for cls in classes:
        try:
            bpy.utils.unregister_class(cls)
        except Exception:   # it may be unregistered already (a failure half-way through reparent_legacy)
            pass
    for cls, orig, _r in state:
        for k, v in orig.items():
            if v is _MISSING:
                if k in cls.__dict__:
                    try:
                        delattr(cls, k)
                    except Exception:   # a slot that cannot be deleted: set it to the inherited value below
                        pass
            else:
                setattr(cls, k, v)
    for cls in sorted(classes, key=lambda c: 0 if getattr(c, "bl_parent_id", "") == "" else 1):   # parents first
        cur = getattr(bpy.types, cls.__name__, None)
        if cur is not None and cur is not cls:
            # REVIEW6: Reload Scripts re-created the fork's panel classes (bl_ui reloaded) while ours, started by the launcher, stayed: the
            # reloaded class is the registered one now. v4 registered the stale pre-reload class over it (measured: review a1_legacy).
            continue
        try:
            bpy.utils.register_class(cls)
        except Exception:   # already registered (a half-way failure)
            pass
    for cls in classes:
        if getattr(cls, "bl_parent_id", "") == "" and cls.is_registered:
            _relink_children(cls, skip=tuple(classes))           # REVIEW6: an add-on's sub-panel of it is a child again (see _relink_children)
    _LEGACY["path"] = None


def draw_legacy_extras(self, context):
    """appended to the Legacy Motion Paths panel: the checkbox that ties our live range to the legacy range fields, and the ONE operator of ours
    that stays in the Properties editor: Bake to Legacy Motion Paths"""
    pg = _pg(context)
    layout = self.layout
    layout.separator()
    layout.use_property_split = False
    layout.prop(pg, "use_blender_settings", text="Live Paths Use This Range")
    layout.operator("motion_view.bake_blender", text="Bake to Legacy Motion Paths", icon='MOTIONPATHS_UPDATE')


class MV_MT_handle_type(bpy.types.Menu):
    """The five handle types of the selected path keys (the entry that opens this menu has no icon; the operators inside have)."""
    bl_idname = "MV_MT_handle_type"
    bl_label = "Set Handle Type"

    def draw(self, context):
        from .mv_ops import _HTYPES
        for ident, name, _d, icon, _n in _HTYPES:
            self.layout.operator("motion_view.handle_type", text=name, icon=icon).type = ident


def draw_motion_entries(layout, context):
    """All Motion View entries, in the order of the design: live toggle, pins, key operations, handle types, bake."""
    pg = _pg(context)
    layout.prop(pg, "paths_on", text="Live Motion Paths")
    layout.separator()
    layout.operator("motion_view.pin_bones", text="Pin Path", icon='PINNED')
    layout.operator("motion_view.pin_bones", text="Unpin Path", icon='UNPINNED').remove = True
    layout.operator("motion_view.pin_bones", text="Clear Pins", icon='X').clear = True
    layout.separator()
    layout.operator("motion_view.insert_key", icon='KEYFRAME_HLT').at_mouse = False      # REVIEW4: a menu has no point under the mouse
    layout.operator("motion_view.delete_key", icon='KEYFRAME')
    layout.operator("motion_view.select_all", text="Select All", icon='SELECT_ALL').action = 'SELECT'
    layout.operator("motion_view.select_all", text="Select None", icon='SELECT_NONE').action = 'DESELECT'
    layout.menu("MV_MT_handle_type", text="Set Handle Type")
    layout.separator()
    # REVIEW6: the onion skin pins (Mode "Selected") were only in the header popover since v4 moved every operator out of the sidebar and
    # the Properties editor (the REVIEW5 fix "Mode Selected had no control here" was lost with them): now with the other operators
    layout.operator("motion_view.pin_ghost", text="Pin Onion Skin Frame", icon='PINNED')
    layout.operator("motion_view.pin_ghost", text="Clear Onion Skin Pins", icon='X').clear = True
    layout.separator()
    layout.operator("motion_view.bake_blender", text="Bake to Legacy Motion Paths", icon='MOTIONPATHS_UPDATE')


class MV_MT_motion_paths(bpy.types.Menu):
    """"Live Motion Paths": the one menu with every Motion View operator. In Pose > Motion Paths its entries are drawn inline; in
    Object > Animation it is a sub-menu."""
    bl_idname = "MV_MT_motion_paths"
    bl_label = "Live Motion Paths"

    def draw(self, context):
        draw_motion_entries(self.layout, context)


def draw_pose_motion(self, context):
    """appended to Pose > Motion Paths (VIEW3D_MT_pose_motion): the entries inline after Blender's own"""
    self.layout.separator()
    draw_motion_entries(self.layout, context)


def draw_object_animation(self, context):
    """appended to Object > Animation (VIEW3D_MT_object_animation): a sub-menu entry (no icon, as for every sub-menu)"""
    self.layout.separator()
    self.layout.menu("MV_MT_motion_paths", text="Live Motion Paths")


# ---------------------------------------------------------------------------------------------------------------------
# the tool shelf (Bforartists tabs): the Pose tab's "Motion Paths" panel and an Object tab panel, built with the tab's own helpers
def _toolshelf_helpers():
    """OperatorEntry / draw_entries / Separator of the toolshelf tabs, or None when they cannot be imported (an older or different build)."""
    try:
        from bl_ui.space_toolsystem_common import OperatorEntry, draw_entries, Separator
        return OperatorEntry, draw_entries, Separator
    except Exception:   # the helpers are a fork feature: without them the entries are drawn as plain buttons
        return None


def motion_entries(OperatorEntry, Separator):
    """the toolshelf entries: icon/text follow the tab's column mode because they are OperatorEntry objects"""
    E = OperatorEntry
    out = [E("motion_view.toggle_live_paths", text="Live Motion Paths", icon='ONIONSKIN_ON'), Separator,
           E("motion_view.pin_bones", text="Pin Path", icon='PINNED'),
           E("motion_view.pin_bones", text="Unpin Path", icon='UNPINNED', props={"remove": True}),
           E("motion_view.pin_bones", text="Clear Pins", icon='X', props={"clear": True}), Separator,
           E("motion_view.insert_key", icon='KEYFRAME_HLT', props={"at_mouse": False}), E("motion_view.delete_key", icon='KEYFRAME'),   # REVIEW4
           E("motion_view.select_all", text="Select All", icon='SELECT_ALL', props={"action": 'SELECT'}),
           E("motion_view.select_all", text="Select None", icon='SELECT_NONE', props={"action": 'DESELECT'}), Separator]
    from .mv_ops import _HTYPES
    for ident, name, _d, icon, _n in _HTYPES:                  # REVIEW4: the same names as the menus ("Automatic", not "Auto")
        out.append(E("motion_view.handle_type", text=name, icon=icon, props={"type": ident}))
    out += [Separator, E("motion_view.pin_ghost", text="Pin Onion Skin Frame", icon='PINNED'),          # REVIEW6: see draw_motion_entries
            E("motion_view.pin_ghost", text="Clear Onion Skin Pins", icon='X', props={"clear": True}),
            Separator, E("motion_view.bake_blender", text="Bake to Legacy Motion Paths", icon='MOTIONPATHS_UPDATE')]
    return out


def draw_toolshelf_entries(layout, context):
    h = _toolshelf_helpers()
    if h is None:                                              # fall back to plain buttons (said in the report)
        draw_motion_entries(layout, context)
        return
    OperatorEntry, draw_entries, Separator = h
    draw_entries(layout, context, motion_entries(OperatorEntry, Separator))


def draw_pose_tab_motion(self, context):
    """appended to VIEW3D_PT_pose_tab_motion_paths: our entries below Blender's four, in the same icon / text column modes"""
    draw_toolshelf_entries(self.layout, context)


def _toolshelf_panel_base():
    try:
        from bl_ui.space_toolsystem_toolbar_tabs import ToolsystemPanel
        return ToolsystemPanel
    except Exception:   # not in this build: a plain panel that shows when the tool region exists
        return bpy.types.Panel


class MV_PT_animation_tab_motion_paths(_toolshelf_panel_base()):
    """The tool shelf's Animation tab (the fork has a panel there only for Grease Pencil modes): a "Motion Paths" panel for Object and Pose Mode with
    the same entries. PROTOTYPE ONLY: natively these entries go into the Animation tab's panel for these modes."""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'TOOLS'
    bl_label = "Motion Paths"
    bl_category = "Animation"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        sd = context.space_data
        return bool(sd is not None and getattr(sd, "show_toolshelf_tabs", True) and context.mode in {'OBJECT', 'POSE'} and not _gp_active(context))

    def draw(self, context):
        draw_toolshelf_entries(self.layout, context)


class MV_PT_object_tab_motion_paths(_toolshelf_panel_base()):
    """The Object tab's small "Motion Paths" panel (no object-mode tab panel holds animation operators): the same entries as the Pose tab."""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'TOOLS'
    bl_label = "Motion Paths"
    bl_category = "Object"
    bl_options = {'HIDE_BG', 'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        sd = context.space_data
        return bool(sd is not None and getattr(sd, "show_toolshelf_tabs", True) and context.mode == 'OBJECT')

    def draw(self, context):
        draw_toolshelf_entries(self.layout, context)



# ---------------------------------------------------------------------------------------------------------------------
# sidebar > Animation tab (the fork's own tab): ONE panel "Motion View" with the same two settings functions, no operators
class MV_PT_sidebar(bpy.types.Panel):
    """The settings, drawn by draw_all_settings like the popover (without the Pin This Frame button). Declared like the fork's own Animation-tab
    panels (space_view3d_sidebar.py): VIEW_3D / UI, bl_category "Animation". Native mapping: a panel in space_view3d_sidebar.py calling the shared
    function of properties_animviz.py."""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Animation"
    bl_label = "Motion View"

    @classmethod
    def poll(cls, context):
        return context.mode in {'OBJECT', 'POSE'} and not _gp_active(context)

    def draw(self, context):
        draw_all_settings(self.layout, context, operators=False)


class MVPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Animation"


class MV_PT_housekeeping(MVPanel, bpy.types.Panel):
    """Prototype housekeeping (closed): cache numbers, Refresh, the handles route, range, memory budget. Operators of the prototype only."""
    bl_label = "Housekeeping"
    bl_parent_id = "MV_PT_sidebar"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        l = self.layout
        pg = _pg(context)
        c = RT.cache
        if c is not None:
            pend = len(c.pending())
            mb = c.bytes() / 1048576.0
            l.label(text="Cache %.1f MB, %s" % (mb, "filling %d frames" % pend if pend else "up to date"))
        if RT.gizmo_failed:
            l.alert = True
            l.label(text="The gizmo failed: use the Motion Path tool")
            l.alert = False
        from . import mv_draw
        if mv_draw.ERR["text"]:
            l.alert = True
            l.label(text="Drawing error: see the system console")
            l.alert = False
        row = l.row(align=True)
        row.prop(pg, "range_mode", text="")
        if pg.range_mode == 'AROUND':
            row.prop(pg, "around", text="")
        l.prop(pg, "budget_mb", text="Memory Budget (MB)")
        l.prop(pg, "handles_mode", text="Handles")
        l.operator("motion_view.refresh", icon='FILE_REFRESH')


class MV_PT_experimental(MVPanel, bpy.types.Panel):
    """Things not tried in a real window yet (Take Over); closed by default."""
    bl_label = "Experimental"
    bl_parent_id = "MV_PT_housekeeping"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return _pg(context).enabled

    def draw(self, context):
        pg = _pg(context)
        l = self.layout
        l.use_property_split = False
        box = l.box()
        box.label(text="Not tried in a real window yet")
        box.prop(pg, "take_over", text="Take Over Blender's Drawing")
        l.operator("motion_view.clear_blender", text="Clear Legacy Motion Paths", icon='TRASH')   # REVIEW6: the v4 name
        r = l.row(align=True)
        o = r.operator("motion_view.sync_settings", text="Live to Legacy")     # REVIEW6: the v4 names
        o.to_blender = True
        o = r.operator("motion_view.sync_settings", text="Legacy to Live")
        o.to_blender = False


class MV_PT_numbers(MVPanel, bpy.types.Panel):
    """Cache and drawing numbers for the hands-on log."""
    bl_label = "Numbers"
    bl_parent_id = "MV_PT_housekeeping"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return _pg(context).enabled

    def draw(self, context):
        from . import mv_ops
        l = self.layout
        s = mv_ops.memory_summary()
        if not s:
            return
        l.label(text="Cache: %.2f MB   window %s" % (s["total_mb"], s["window"]))
        if s.get("fill_ms_per_frame"):
            l.label(text="Fill: %.2f ms per frame" % s["fill_ms_per_frame"])
        d = s["draw"]
        l.label(text="Ghosts: %d batches, %dk verts, draw %.2f ms" % (d["ghost_batches"], d["ghost_verts"] // 1000, d["ghost_draw_ms"]))
        l.label(text="Paths: %d points, draw %.2f ms" % (d["path_points"], d["path_draw_ms"]))
        if s.get("drag_ms") is not None:
            l.label(text="Last drag: %.1f ms per move" % s["drag_ms"])



_PM = PROPS_PANELS
CLASSES = (MV_PT_overlay_animation, MV_PT_onion_skinning, MV_PT_onion_skinning_object, _PM['object'][0], *_PM['object'][1], _PM['data'][0], *_PM['data'][1],
           MV_MT_handle_type, MV_MT_motion_paths, MV_PT_object_tab_motion_paths, MV_PT_animation_tab_motion_paths,
           MV_PT_sidebar, MV_PT_housekeeping, MV_PT_experimental, MV_PT_numbers)


def register_appends():
    """Append our draw functions to the existing panels and menus (and remember them: unregister removes exactly these), then re-parent the
    fork's Motion Paths panels. A failure of the re-parenting is undone and reported through _LEGACY["path"] = "fallback": then the bake button is
    appended to the fork's panel as it stands. REVIEW6: v4 said "our Motion Paths panel stays above it": it does not. A Python panel registered
    after startup goes to the end of the tab (rna_ui.cc rna_Panel_register inserts after the last type of the same bl_order), so in the
    fall-back the tab shows the fork's "Motion Paths" at its usual place and ours, also titled "Motion Paths", near the bottom.
    The same rule is the one thing an unregister cannot give back exactly: the fork's panel, registered again, is now last in the region's
    type list, so a Properties editor that never showed it before (a new editor or workspace in the same session) lists it near the bottom
    until Bforartists restarts. Editors that already showed it keep their stored order (their Panel instances are found by name)."""
    unregister_appends()
    for cname, fn in (("VIEW3D_MT_pose_motion", draw_pose_motion), ("VIEW3D_HT_header", draw_header_animation), ("VIEW3D_MT_object_animation", draw_object_animation),
                      ("VIEW3D_PT_pose_tab_motion_paths", draw_pose_tab_motion)):
        cls = getattr(bpy.types, cname, None)
        if cls is None:
            continue
        cls.append(fn)
        _APPENDED.append((cname, fn))
    try:
        reparent_legacy()
    except Exception as e:   # PROTOTYPE ONLY: re-parenting a built-in panel failed in this build: put everything back and fall back
        print("Motion View: could not re-parent the Motion Paths panels (%r): falling back" % (e,))
        restore_legacy()
        _LEGACY["path"] = "fallback"
    for cname in ("OBJECT_PT_motion_paths", "DATA_PT_motion_paths"):
        cls = getattr(bpy.types, cname, None)
        if cls is not None:
            cls.append(draw_legacy_extras)
            _APPENDED.append((cname, draw_legacy_extras))


def unregister_appends():
    """Remove exactly what register_appends appended (and nothing else) and give the fork's panels back, so unregistering leaves the host
    panels and menus as they were."""
    for cname, fn in _APPENDED:
        cls = getattr(bpy.types, cname, None)
        try:
            if cls is not None:
                cls.remove(fn)
        except Exception:   # the host panel may not exist in this build
            pass
    _APPENDED.clear()
    restore_legacy()
