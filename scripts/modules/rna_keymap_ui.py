# SPDX-FileCopyrightText: 2010-2023 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

__all__ = (
    "draw_entry",
    "draw_km",
    "draw_kmi",
    "draw_filtered",
    "draw_hierarchy",
    "draw_keymaps",
    # BFA - readable shortcut titles (#7149).
    "keymap_item_title",
    "keymap_item_titles",
    "keymap_item_search_text",
    # BFA - shortcut conflicts (#7152).
    "keymap_item_blockers",
    "keymap_item_conflict_title",
    # BFA - Quick Shortcuts and the dialog that sets one key for many shortcuts (#7154).
    "draw_set_key_dialog",
    "keymap_capture_event",
    "keymap_capture_item",
    "keymap_default_events",
    "keymap_event_apply",
    "keymap_event_changes",
    "keymap_event_clashes",
    "keymap_event_for",
    "keymap_event_copies",
    "keymap_event_blocked",
    "keymap_event_plan",
    "keymap_event_shared",
    "keymap_set_key_page",
    "keymap_set_key_page_set",
    "keymap_listed",
    "keymap_listed_ticked",
    "keymap_listed_held",
    "keymap_listed_partial",
    "keymap_listed_words",
    "keymap_set_key_own_titles",
    "keymap_set_key_targets",
    "keymap_set_key_targets_set",
    "keymap_shown_set",
)


import bpy
import collections  # BFA - events of the shortcuts for the conflicts (#7152).
import re  # BFA - whole words of a title, for the first ticks of Set Key for All Shown (#7155).
import operator  # BFA - reads the whole event of a shortcut in one call, for the conflicts (#7152).
from bpy.app.translations import (
    contexts as i18n_contexts,
    pgettext_iface as iface_,
    pgettext_rpt as rpt_,
)


def _is_operator_available(idname):
    module, _, operator = idname.partition(".")

    # Check if the module and operator exist.
    return (
        module and
        operator and
        getattr(getattr(bpy.ops, module, None), operator, None) is not None
    )


def _indented_layout(layout, level):
    indentpx = 16
    if level == 0:
        level = 0.0001   # Tweak so that a percentage of 0 won't split by half
    indent = level * indentpx / bpy.context.region.width

    split = layout.split(factor=indent)
    col = split.column()
    col = split.column()
    return col


# BFA - Icons on the key map groups (#7150). Blender draws the groups as plain text, which makes
# the tree hard to scan for an editor or a mode. The table is kept here, in one block, so the
# upstream drawing code below only gains an `icon=` argument.
# Groups without an entry use the icon of their editor, then the icon of their parent group.
_KEYMAP_ICONS = {
    "Window": 'WINDOW',
    "Screen": 'WORKSPACE',
    "Region Context Menu": 'MENU_PANEL',
    "View2D": 'VIEW_PAN',
    "View2D Buttons List": 'VIEW_PAN',
    "User Interface": 'WINDOW',
    "Toolbar Popup": 'TOOL_SETTINGS',
    # Modes.
    "Object Mode": 'OBJECT_DATAMODE',
    "Object Non-modal": 'OBJECT_DATAMODE',
    "Mesh": 'EDITMODE_HLT',
    "Curve": 'CURVE_DATA',
    "Curves": 'CURVES_DATA',
    "Armature": 'ARMATURE_DATA',
    "Metaball": 'META_DATA',
    "Lattice": 'LATTICE_DATA',
    "Font": 'FONT_DATA',
    "Point Cloud": 'POINTCLOUD_DATA',
    "Pose": 'POSE_HLT',
    "Vertex Paint": 'VPAINT_HLT',
    "Weight Paint": 'WPAINT_HLT',
    "Image Paint": 'TPAINT_HLT',
    "Sculpt": 'SCULPTMODE_HLT',
    "Sculpt Curves": 'SCULPTMODE_HLT',
    "Particle": 'PARTICLEMODE',
    "Paint Curve": 'CURVE_BEZCURVE',
    "Paint Vertex Selection (Weight, Vertex)": 'VERTEXSEL',
    "Paint Face Mask (Weight, Vertex, Texture)": 'FACESEL',
    "UV Editor": 'UV',
    "Mask Editing": 'MOD_MASK',
    # Tools and navigation.
    "Primitive Tool Modal Map": 'MESH_CUBE',
    "Pen Tool Modal Map": 'CURVE_BEZCURVE',
    "Curve Pen Modal Map": 'CURVE_BEZCURVE',
    "Knife Tool Modal Map": 'KNIFE',
    "Custom Normals Modal Map": 'NORMALS_VERTEX_FACE',
    "Bevel Modal Map": 'MOD_BEVEL',
    "Paint Stroke Modal": 'BRUSH_DATA',
    "Sculpt Expand Modal": 'SCULPTMODE_HLT',
    "Mesh Filter Modal Map": 'SCULPTMODE_HLT',
    "Fill Tool Modal Map": 'FLOODFILL',
    "Interpolate Tool Modal Map": 'INTERPOLATE',
    "View3D Walk Modal": 'WALK_NAVIGATION',
    "View3D Fly Modal": 'FLY_NAVIGATION',
    "View3D Rotate Modal": 'GESTURE_ROTATE',
    "View3D Move Modal": 'GESTURE_PAN',
    "View3D Zoom Modal": 'GESTURE_ZOOM',
    "View3D Dolly Modal": 'GESTURE_ZOOM',
    "Transform Modal Map": 'TRANSFORM_MOVE',
    "Eyedropper Modal Map": 'EYEDROPPER',
    "Eyedropper ColorRamp PointSampling Map": 'EYEDROPPER',
    # Selection gestures.
    "View3D Gesture Circle": 'CIRCLE_SELECT',
    "Gesture Box": 'BORDER_RECT',
    "Gesture Lasso": 'BORDER_LASSO',
    "Gesture Zoom Border": 'ZOOM_BORDER',
    # Animation.
    "Frames": 'TIME',
    "Time Scrub": 'TIME',
    "Markers": 'MARKER_HLT',
    "Animation": 'ANIM',
    "Animation Channels": 'ANIM_DATA',
}
# For groups that share the start of their name.
_KEYMAP_ICONS_PREFIX = (
    ("Grease Pencil", 'OUTLINER_DATA_GREASEPENCIL'),
    ("Generic Gizmo", 'GIZMO'),
)
# Shown when nothing fits, as the filtered list did before.
_KEYMAP_ICON_FALLBACK = 'DOT'

# (icon identifiers that exist, {space type: icon}, {key map name: parent key map name}).
_keymap_icon_data = None
# {(key map name, space type): icon}.
_keymap_icon_cache = {}


def _keymap_icon_from_name(name, space_type, icons_all, space_icons):
    """Icon from the table, the name prefixes or the editor of the key map, else None."""
    icon = _KEYMAP_ICONS.get(name)
    if icon is None:
        for prefix, icon_prefix in _KEYMAP_ICONS_PREFIX:
            if name.startswith(prefix):
                icon = icon_prefix
                break
    if icon is None and space_type != 'EMPTY':
        icon = space_icons.get(space_type)
    # An icon that was renamed or removed must not break drawing of the editor.
    if icon and icon != 'NONE' and icon in icons_all:
        return icon
    return None


def _keymap_icon(km):
    """Icon for the group row of a key map."""
    global _keymap_icon_data

    key = (km.name, km.space_type)
    icon = _keymap_icon_cache.get(key)
    if icon is not None:
        return icon

    if _keymap_icon_data is None:
        from bl_keymap_utils import keymap_hierarchy

        icons_all = {
            item.identifier
            for item in bpy.types.UILayout.bl_rna.functions["label"].parameters["icon"].enum_items
        }
        space_icons = {
            item.identifier: item.icon
            for item in bpy.types.KeyMap.bl_rna.properties["space_type"].enum_items
        }
        parents = {}
        spaces = {}

        def walk(entries, parent):
            for name, space_type, _region_type, children in entries:
                # A name can be listed twice ("Image Paint"), the first place wins.
                parents.setdefault(name, parent)
                spaces.setdefault(name, space_type)
                walk(children, name)

        walk(keymap_hierarchy.generate(), None)
        _keymap_icon_data = (icons_all, space_icons, parents, spaces)

    icons_all, space_icons, parents, spaces = _keymap_icon_data

    icon = _keymap_icon_from_name(km.name, km.space_type, icons_all, space_icons)
    # Nothing of its own: use what the nearest parent group shows.
    name = km.name
    while icon is None:
        name = parents.get(name)
        if name is None:
            icon = _KEYMAP_ICON_FALLBACK
            break
        icon = _keymap_icon_from_name(name, spaces.get(name, 'EMPTY'), icons_all, space_icons)

    _keymap_icon_cache[key] = icon
    return icon
# BFA - end of the key map group icons.
# ------------------------------------------------------------------------------
# BFA - Readable shortcut titles (#7149).
#
# Blender shows the operator name on every row, so the many `wm.call_menu_pie`, `wm.call_menu`,
# `wm.tool_set_by_id` and `wm.context_*` shortcuts all look the same until each one is expanded.
# The title built here adds the setting that makes a shortcut distinct ("Pie Menu: View",
# "Select All: Invert"). It is only text for the editor: nothing is stored in the keymap.

# Operators that open a menu or panel class, named by the class in their "name" property.
_KMI_TITLE_CLASS_OPERATORS = frozenset({
    "wm.call_menu",
    "wm.call_menu_pie",
    "wm.call_panel",
    "wm.call_asset_shelf_popover",
})

# Operators that change the setting named by their "data_path" property.
_KMI_TITLE_CONTEXT_OPERATORS = frozenset({
    "wm.context_toggle",
    "wm.context_toggle_enum",
    "wm.context_cycle_enum",
    "wm.context_cycle_int",
    "wm.context_cycle_array",
    "wm.context_menu_enum",
    "wm.context_pie_enum",
    "wm.context_scale_float",
    "wm.context_scale_int",
    "wm.context_modal_mouse",
})

# Operators that set the setting in "data_path" to "value".
_KMI_TITLE_CONTEXT_SETTERS = frozenset({
    "wm.context_set_enum",
    "wm.context_set_value",
    "wm.context_set_boolean",
    "wm.context_set_int",
    "wm.context_set_float",
    "wm.context_set_string",
    "wm.context_set_id",
})

# The most settings a title lists, so a row with many settings stays readable.
_KMI_TITLE_SUFFIX_MAX = 4

# Types that context members which are not RNA properties of `Context` point to.
_KMI_TITLE_CONTEXT_TYPES = {
    "object": "Object",
    "active_object": "Object",
    "edit_object": "Object",
    "active_bone": "Bone",
    "active_pose_bone": "PoseBone",
    "gpencil_data": "GreasePencil",
    "grease_pencil": "GreasePencil",
    "region_data": "RegionView3D",
}

_kmi_title_templates = {}
_kmi_title_cache = {}
_kmi_title_tool_labels = {}
_kmi_title_path_cache = {}
_kmi_title_language = None


def _kmi_title_tables_ensure():
    # The titles are built from translated text, start over when the language changes.
    global _kmi_title_language

    view = bpy.context.preferences.view
    language = (view.language, view.use_translate_interface)
    if _kmi_title_language == language:
        return
    _kmi_title_language = language

    _kmi_title_cache.clear()
    _kmi_title_path_cache.clear()
    _kmi_title_tool_labels.clear()

    _kmi_title_templates.clear()
    _kmi_title_templates.update({
        "wm.call_menu": iface_("Menu: {:s}"),
        "wm.call_menu_pie": iface_("Pie Menu: {:s}"),
        "wm.call_panel": iface_("Panel: {:s}"),
        "wm.call_asset_shelf_popover": iface_("Asset Shelf: {:s}"),
        "wm.tool_set_by_id": iface_("Tool: {:s}"),
        "wm.tool_set_by_index": iface_("Tool: {:s}"),
        "wm.context_toggle": iface_("Toggle: {:s}"),
        "wm.context_toggle_enum": iface_("Toggle: {:s}"),
        "wm.context_cycle_enum": iface_("Cycle: {:s}"),
        "wm.context_cycle_int": iface_("Cycle: {:s}"),
        "wm.context_cycle_array": iface_("Cycle: {:s}"),
        "wm.context_menu_enum": iface_("Menu: {:s}"),
        "wm.context_pie_enum": iface_("Pie Menu: {:s}"),
        "wm.context_scale_float": iface_("Scale: {:s}"),
        "wm.context_scale_int": iface_("Scale: {:s}"),
        "wm.context_modal_mouse": iface_("Adjust: {:s}"),
        "wm.radial_control": iface_("Adjust: {:s}"),
        "SET": iface_("Set: {:s} to {:s}"),
        "OFF": iface_("{:s} Off"),
    })


def _kmi_title_from_identifier(identifier):
    # `builtin.select_box` -> `Select Box`, for names that have no label to look up.
    return identifier.rpartition(".")[2].replace("_", " ").strip().title()


def _kmi_title_class_label(name):
    # Label of a menu, panel or asset shelf class.
    cls = getattr(bpy.types, name, None)
    label = getattr(cls, "bl_label", "")
    if label:
        return iface_(label, getattr(cls, "bl_translation_context", None) or None)
    # `VIEW3D_MT_edit_mesh_extrude` -> `Edit Mesh Extrude`.
    return _kmi_title_from_identifier(name.partition("_")[2].partition("_")[2] or name)


def _kmi_title_tool_label(tool_id):
    # Label of a tool of the tool system.
    if not _kmi_title_tool_labels:
        from bl_ui.space_toolsystem_common import ToolSelectPanelHelper
        for cls in ToolSelectPanelHelper.__subclasses__():
            try:
                for _mode, tools in cls.tools_all():
                    for item in ToolSelectPanelHelper._tools_flatten(tools):
                        if item is not None:
                            _kmi_title_tool_labels.setdefault(item.idname, item.label)
            except Exception:
                # A tool list an add-on broke must not break the editor.
                pass
        # Never empty, so the tools are only collected once.
        _kmi_title_tool_labels.setdefault("", "")

    label = _kmi_title_tool_labels.get(tool_id)
    if label:
        return iface_(label)
    return _kmi_title_from_identifier(tool_id)


def _kmi_title_path_property(space_type, data_path):
    # The property definition a context data path such as "space_data.overlay.show_overlays" names.
    # Resolved from the types, since the Preferences have no 3D Viewport, scene or object at hand.
    key = (space_type, data_path)
    try:
        return _kmi_title_path_cache[key]
    except KeyError:
        pass

    head, _, tail = data_path.partition(".")
    structs = []
    if head == "space_data":
        spaces = bpy.types.Space.__subclasses__()
        # The editor of the keymap first, then any editor that has the setting.
        spaces.sort(key=lambda cls: cls.bl_rna.properties["type"].default != space_type)
        if space_type == 'EMPTY':
            spaces.sort(key=lambda cls: cls is not bpy.types.SpaceView3D)
        structs.extend(cls.bl_rna for cls in spaces)
    elif head in _KMI_TITLE_CONTEXT_TYPES:
        cls = getattr(bpy.types, _KMI_TITLE_CONTEXT_TYPES[head], None)
        if cls is not None:
            structs.append(cls.bl_rna)
    else:
        prop = bpy.types.Context.bl_rna.properties.get(head)
        if prop is not None and prop.type in {'POINTER', 'COLLECTION'} and prop.fixed_type is not None:
            structs.append(prop.fixed_type)

    result = None
    for struct in structs:
        prop = None
        for part in tail.split("."):
            if struct is None:
                prop = None
                break
            prop = struct.properties.get(part.partition("[")[0])
            if prop is None:
                break
            struct = prop.fixed_type if prop.type in {'POINTER', 'COLLECTION'} else None
        if prop is not None:
            result = prop
            break

    _kmi_title_path_cache[key] = result
    return result


def _kmi_title_path_label(prop, data_path):
    if prop is not None and prop.name:
        return iface_(prop.name, prop.translation_context)
    return _kmi_title_from_identifier(data_path.partition("[")[0])


def _kmi_title_enum_label(prop, identifier):
    item = prop.enum_items.get(identifier) if (prop is not None and prop.type == 'ENUM') else None
    if item is not None and item.name:
        return iface_(item.name, prop.translation_context)
    return _kmi_title_from_identifier(identifier) if identifier.isupper() else identifier


def _kmi_title_property_label(prop):
    if prop.name:
        return iface_(prop.name, prop.translation_context)
    return _kmi_title_from_identifier(prop.identifier)


def _kmi_title_number(value):
    if isinstance(value, float):
        return "{:.4g}".format(value)
    return str(value)


def _kmi_title_value_parts(properties, skip=(), skip_strings=False):
    # A short text for every setting of the shortcut that differs from the default of its operator,
    # and the same settings as plain values: the signature that tells two shortcuts apart.
    parts = []
    signature = []
    for prop in properties.bl_rna.properties:
        identifier = prop.identifier
        if identifier == "rna_type":
            continue
        if not properties.is_property_set(identifier):
            continue
        prop_type = prop.type

        if prop_type == 'POINTER':
            # The settings of the operators inside a macro, such as Duplicate + Move.
            value = getattr(properties, identifier, None)
            if value is not None:
                sub_parts, sub_signature = _kmi_title_value_parts(value)
                if sub_signature:
                    parts.extend(sub_parts)
                    signature.append((identifier, sub_signature))
            continue
        if prop_type == 'COLLECTION':
            continue

        value = getattr(properties, identifier)
        part = None

        if prop_type == 'ENUM':
            if prop.is_enum_flag:
                if value == prop.default_flag:
                    continue
                value = tuple(sorted(value))
                part = ", ".join(_kmi_title_enum_label(prop, v) for v in value)
            else:
                # An enum without items is filled in at run-time, its default is not known here.
                if value == prop.default and prop.enum_items:
                    continue
                part = _kmi_title_enum_label(prop, value)
        elif prop_type == 'BOOLEAN':
            if getattr(prop, "is_array", False):
                value = tuple(value)
                if value == tuple(prop.default_array):
                    continue
            elif value == prop.default:
                continue
            elif value is False:
                part = _kmi_title_templates["OFF"].format(_kmi_title_property_label(prop))
        elif prop_type in {'INT', 'FLOAT'}:
            if getattr(prop, "is_array", False):
                value = tuple(value)
                if value == tuple(prop.default_array):
                    continue
                part = "{:s} ({:s})".format(
                    _kmi_title_property_label(prop),
                    ", ".join(_kmi_title_number(v) for v in value),
                )
            else:
                if value == prop.default:
                    continue
                part = "{:s} {:s}".format(_kmi_title_property_label(prop), _kmi_title_number(value))
        elif prop_type == 'STRING':
            if value == prop.default:
                continue
            part = "" if skip_strings else value
        else:
            continue

        signature.append((identifier, value))
        if identifier in skip:
            continue
        if part is None:
            part = _kmi_title_property_label(prop)
        if part:
            parts.append(part)

    return parts, tuple(signature)


def _kmi_title_build(km, kmi, properties):
    idname = kmi.idname
    templates = _kmi_title_templates
    title = ""
    skip = ()
    skip_strings = False

    if properties is not None:
        if idname in _KMI_TITLE_CLASS_OPERATORS:
            name = properties.name
            if name:
                title = templates[idname].format(_kmi_title_class_label(name))
                skip = ("name",)
        elif idname == "wm.tool_set_by_id":
            name = properties.name
            if name:
                title = templates[idname].format(_kmi_title_tool_label(name))
                skip = ("name",)
        elif idname == "wm.tool_set_by_index":
            title = templates[idname].format(str(properties.index))
            skip = ("index",)
        elif idname in _KMI_TITLE_CONTEXT_OPERATORS:
            data_path = getattr(properties, "data_path", "") or getattr(properties, "data_path_iter", "")
            if data_path:
                prop = _kmi_title_path_property(km.space_type, data_path)
                title = templates[idname].format(_kmi_title_path_label(prop, data_path.rpartition(".")[2]))
                skip = ("data_path", "data_path_iter")
                if idname == "wm.context_toggle_enum":
                    title = "{:s} ({:s} / {:s})".format(
                        title,
                        _kmi_title_enum_label(prop, properties.value_1),
                        _kmi_title_enum_label(prop, properties.value_2),
                    )
                    skip = ("data_path", "value_1", "value_2")
        elif idname in _KMI_TITLE_CONTEXT_SETTERS:
            data_path = properties.data_path
            if data_path:
                prop = _kmi_title_path_property(km.space_type, data_path)
                value = properties.value
                if isinstance(value, str):
                    value = _kmi_title_enum_label(prop, value.strip("'\""))
                elif isinstance(value, bool):
                    value = iface_("On") if value else iface_("Off")
                else:
                    value = _kmi_title_number(value)
                title = templates["SET"].format(_kmi_title_path_label(prop, data_path.rpartition(".")[2]), value)
                skip = ("data_path", "value")
        elif idname == "wm.radial_control":
            # Named by the setting it changes, its other data paths only say how the circle is drawn.
            data_path = properties.data_path_primary
            if data_path:
                prop = _kmi_title_path_property(km.space_type, data_path)
                title = templates[idname].format(_kmi_title_path_label(prop, data_path.rpartition(".")[2]))
                skip = ("release_confirm",)
                skip_strings = True

    parts = []
    if properties is not None:
        parts = _kmi_title_value_parts(properties, skip, skip_strings)[0]

    name = title or kmi.name
    # Leave out what the name says already, as in "Select Extend: Extend".
    name_lower = name.lower()
    parts = [part for part in parts if part.lower() not in name_lower]
    if len(parts) > _KMI_TITLE_SUFFIX_MAX:
        parts[_KMI_TITLE_SUFFIX_MAX:] = ["..."]

    if not parts:
        return name
    return ("{:s}, {:s}" if title else "{:s}: {:s}").format(name, ", ".join(parts))


def _kmi_title_signature(kmi):
    properties = kmi.properties
    if properties is None:
        return ()
    try:
        return _kmi_title_value_parts(properties)[1]
    except Exception:
        return ()


def _kmi_title_from_signature(km, kmi, signature):
    # Reading the settings is cheap, the look-ups for the labels are not: keep the finished title.
    key = (kmi.idname, km.space_type, signature)
    title = _kmi_title_cache.get(key)
    if title is None:
        try:
            title = _kmi_title_build(km, kmi, kmi.properties)
        except Exception:
            # Never let an odd add-on operator break the editor, fall back to the operator name.
            title = kmi.name
        _kmi_title_cache[key] = title
    return title


def keymap_item_title(km, kmi):
    """
    Readable title of a shortcut: the operator name with the setting that makes it distinct.
    """
    _kmi_title_tables_ensure()
    return _kmi_title_from_signature(km, kmi, _kmi_title_signature(kmi))


def _kmi_title_signature_flat(signature, path=()):
    # {path of the setting: value}, with the settings of nested operators at the same level.
    result = {}
    for identifier, value in signature:
        if isinstance(value, tuple) and value and isinstance(value[0], tuple):
            result.update(_kmi_title_signature_flat(value, (*path, identifier)))
        else:
            result[(*path, identifier)] = value
    return result


def _kmi_title_hint_value(value):
    if not isinstance(value, str):
        return _kmi_title_number(value) if isinstance(value, (int, float)) else str(value)
    if " " in value:
        return value
    if "_MT_" in value or "_PT_" in value or "_AST_" in value:
        # `VIEW3D_MT_curve_add` -> `Curve Add`.
        return _kmi_title_from_identifier(value.partition("_")[2].partition("_")[2])
    if "." in value:
        # The end of a data path: `...brush.mask_texture_slot.angle` -> `Mask Texture Slot Angle`.
        return _kmi_title_from_identifier(" ".join(value.split(".")[-2:]))
    return _kmi_title_from_identifier(value)


def keymap_item_titles(km):
    """
    Readable titles of all shortcuts of a keymap, as ``{item id: title}``.

    Shortcuts that do different things never share a title here. Where the labels alone are the same,
    such as two menus both called "Curve", the part of the API name that differs is added in brackets.
    """
    _kmi_title_tables_ensure()

    titles = {}
    groups = {}
    for kmi in km.keymap_items:
        signature = _kmi_title_signature(kmi)
        title = _kmi_title_from_signature(km, kmi, signature)
        titles[kmi.id] = title
        groups.setdefault(title, []).append((kmi, signature))

    for title, items in groups.items():
        if len(items) == 1:
            continue
        behaviours = {(kmi.idname, signature) for kmi, signature in items}
        if len(behaviours) == 1:
            continue

        idnames = {idname for idname, _signature in behaviours}
        for kmi, signature in items:
            hints = []
            if len(idnames) > 1:
                # `paint.face_select_loop` -> `Paint Face Select Loop`.
                hints.append(kmi.idname.replace(".", " ").replace("_", " ").title())
            signatures = {s for idname, s in behaviours if idname == kmi.idname}
            if len(signatures) > 1:
                # The first setting that is not the same in all of them.
                flat = _kmi_title_signature_flat(signature)
                flat_all = [_kmi_title_signature_flat(s) for s in signatures]
                for path in sorted({path for f in flat_all for path in f}):
                    if len({f.get(path) for f in flat_all}) > 1:
                        if path in flat:
                            hints.append(_kmi_title_hint_value(flat[path]))
                        break
            if hints:
                titles[kmi.id] = "{:s} ({:s})".format(title, ", ".join(hints))

    return titles


def keymap_item_search_text(km, kmi, title=None):
    """
    Lower case text the search by name looks in: the title, the operator name, the API name and the keymap name.
    """
    return "\n".join((
        keymap_item_title(km, kmi) if title is None else title,
        kmi.name,
        kmi.idname,
        km.name,
        iface_(km.name, i18n_contexts.id_windowmanager),
    )).lower()

# BFA - end of the readable shortcut titles.


def draw_entry(display_keymaps, entry, col, level=0):
    idname, spaceid, regionid, children = entry

    for km, kc in display_keymaps:
        if km.name == idname and km.space_type == spaceid and km.region_type == regionid:
            draw_km(display_keymaps, kc, km, children, col, level)

    '''
    km = kc.keymaps.find(idname, space_type=spaceid, region_type=regionid)
    if not km:
        kc = defkc
        km = kc.keymaps.find(idname, space_type=spaceid, region_type=regionid)

    if km:
        draw_km(kc, km, children, col, level)
    '''


def draw_km(display_keymaps, kc, km, children, layout, level):
    km = km.active()

    layout.context_pointer_set("keymap", km)

    subcol = _indented_layout(layout, level)
    row = subcol.row(align=True)
    row.prop(km, "show_expanded_children", text="", emboss=False)
    # BFA - icon on the group, to find an editor or mode at a glance (#7150).
    row.label(text=km.name, text_ctxt=i18n_contexts.id_windowmanager, icon=_keymap_icon(km))

    if km.is_user_modified or km.is_modal:
        subrow = row.row()
        subrow.alignment = 'RIGHT'

        if km.is_user_modified:
            subrow.operator("preferences.keymap_restore", text="Restore")
            # Add margin to space the button from the scroll-bar.
            subrow.separator()
        if km.is_modal:
            subrow.label(text="", icon='LINKED')
        del subrow

    if km.show_expanded_children:
        col = layout.column()
        if children:
            # Put the Parent key map's entries in a 'global' sub-category
            # equal in hierarchy to the other children categories
            subcol = _indented_layout(col, level + 1)
            subrow = subcol.row(align=True)
            subrow.prop(km, "show_expanded_items", text="", emboss=False)
            subrow.label(
                text=iface_("{:s} (Global)").format(iface_(km.name, i18n_contexts.id_windowmanager)),
                translate=False,
                icon=_keymap_icon(km),  # BFA - same icon as its group (#7150).
            )
        else:
            km.show_expanded_items = True

        # Key Map items
        if km.show_expanded_items:
            kmi_level = level + 2 if children else level + 1
            titles = keymap_item_titles(km)  # BFA - readable titles (#7149).
            for kmi in km.keymap_items:
                draw_kmi(display_keymaps, kc, km, kmi, col, kmi_level, title=titles.get(kmi.id))

            # "Add New" at end of keymap item list
            subcol = _indented_layout(col, kmi_level)
            subcol = subcol.split(factor=0.2).column()
            subcol.operator(
                "preferences.keyitem_add",
                text="Add New",
                text_ctxt=i18n_contexts.id_windowmanager,
                icon='ADD',
            )
            col.separator()

        # Child key maps
        if children:
            for entry in children:
                draw_entry(display_keymaps, entry, col, level + 1)

        col.separator()


def draw_kmi(display_keymaps, kc, km, kmi, layout, level, *, title=None):  # BFA - title: see `keymap_item_titles`.
    map_type = kmi.map_type
    is_op_available = _is_operator_available(kmi.idname)

    col = _indented_layout(layout, level)

    if kmi.show_expanded:
        col = col.column(align=True)
        box = col.box()
    else:
        box = col.column()

    split = box.split()

    # header bar
    row = split.row(align=True)
    row.prop(kmi, "show_expanded", text="", emboss=False)
    row.prop(kmi, "active", text="", emboss=False)

    if km.is_modal:
        row.separator()
        row.alert = not kmi.propvalue
        row.prop(kmi, "propvalue", text="")
        if _in_keymap_editor:  # BFA - marker of a shortcut conflict, also for the actions of a modal key map (#7152).
            _draw_conflict_marker(row, display_keymaps, km, kmi)
    else:
        if is_op_available:
            # BFA - readable title in place of the plain operator name, to tell shortcuts of the same
            # operator apart without expanding them (#7149). The API name stays in the expanded row.
            row.label(text=title or keymap_item_title(km, kmi), translate=False)
            if _in_keymap_editor:  # BFA - only in the Keymap editor, add-ons call `draw_kmi` too (#7152).
                _draw_conflict_marker(row, display_keymaps, km, kmi)
            # BFA - show which add-on a shortcut comes from (#7151).
            # Only in the Keymap editor, add-ons also call `draw_kmi` from their own preferences.
            if _in_keymap_editor and keymap_item_is_from_addon(km, kmi):
                subrow = row.row(align=True)
                subrow.alignment = 'RIGHT'
                subrow.active = False
                subrow.label(text=keymap_item_addon_name(kmi), icon='PLUGIN', translate=False)
        # The default item when adding a new item is "none"
        # so consider this unassigned along with an empty string.
        elif kmi.idname in {"none", ""}:
            row.alert = True
            row.label(text="(Unassigned)")
        else:
            row.alert = True
            row.label(text=rpt_("{:s} (unavailable)").format(kmi.idname), icon='STATUS_WARNING', translate=False)

    row = split.row()
    row.prop(kmi, "map_type", text="")
    if map_type == 'KEYBOARD':
        row.prop(kmi, "type", text="", full_event=True)
    elif map_type == 'MOUSE':
        row.prop(kmi, "type", text="", full_event=True)
    elif map_type == 'NDOF':
        row.prop(kmi, "type", text="", full_event=True)
    elif map_type == 'TWEAK':
        subrow = row.row()
        subrow.prop(kmi, "type", text="")
        subrow.prop(kmi, "value", text="")
    elif map_type == 'TIMER':
        row.prop(kmi, "type", text="")
    else:
        row.label()

    if (not kmi.is_user_defined) and kmi.is_user_modified:
        row.operator("preferences.keyitem_restore", text="", icon='BACK').item_id = kmi.id
    else:
        row.operator(
            "preferences.keyitem_remove",
            text="",
            # Abusing the tracking icon, but it works pretty well here.
            icon=('TRACKING_CLEAR_BACKWARDS' if kmi.is_user_defined else 'X')
        ).item_id = kmi.id

    # Add margin to space the buttons from the scroll-bar.
    row.separator(factor=0.25 if kmi.show_expanded else 1.0)

    if _in_keymap_editor:  # BFA - line with the conflict and its fix, only in the Keymap editor (#7152).
        _draw_conflict_message(display_keymaps, km, kmi, col)

    # Expanded, additional event settings
    if kmi.show_expanded:
        from _bpy import _wm_capabilities
        capabilities = _wm_capabilities()

        box = col.box()

        split = box.split(factor=box.property_split_factor)
        sub = split.row()

        if km.is_modal:
            sub.alert = not kmi.propvalue
            sub.prop(kmi, "propvalue", text="")
        else:
            subrow = sub.row()
            subrow.alert = not is_op_available
            subrow.prop(kmi, "idname", text="", placeholder="Operator")

        if map_type not in {'TEXTINPUT', 'TIMER'}:
            from sys import platform

            sub = split.column()
            subrow = sub.row(align=True)

            if map_type == 'KEYBOARD':
                subrow.prop(kmi, "type", text="", event=True)
                subrow.prop(kmi, "value", text="")
                subrow_repeat = subrow.row(align=True)
                subrow_repeat.active = kmi.value in {'ANY', 'PRESS'}
                subrow_repeat.prop(kmi, "repeat", text="Repeat")
            elif map_type in {'MOUSE', 'NDOF'}:
                subrow.prop(kmi, "type", text="")
                subrow.prop(kmi, "value", text="")

            if map_type in {'KEYBOARD', 'MOUSE'} and kmi.value == 'CLICK_DRAG':
                subrow = sub.row()
                subrow.prop(kmi, "direction")

            subrow = sub.row()
            subrow.scale_x = 0.75
            subrow.prop(kmi, "any", toggle=True)

            # Match text in `WM_key_event_string`.
            match platform:
                case "darwin":
                    oskey_label = "Cmd"
                case "win32":
                    oskey_label = "Win"
                case _:
                    oskey_label = "OS"

            # Use `*_ui` properties as integers aren't practical.
            subrow.prop(kmi, "shift_ui", toggle=True)
            subrow.prop(kmi, "ctrl_ui", toggle=True)
            subrow.prop(kmi, "alt_ui", toggle=True)
            subrow.prop(kmi, "oskey_ui", text=oskey_label, toggle=True)

            # On systems that don't support Hyper, only show if it's enabled.
            # Otherwise the user may have a key binding that doesn't work and can't be changed.
            if capabilities['KEYBOARD_HYPER_KEY'] or kmi.hyper == 1:
                subrow.prop(kmi, "hyper_ui", text="Hyper", toggle=True)

            subrow.prop(kmi, "key_modifier", text="", event=True)

        # Operator properties
        box.template_keymap_item_properties(kmi)

        # Modal key maps attached to this operator
        if not km.is_modal:
            kmm = kc.keymaps.find_modal(kmi.idname)
            if kmm:
                draw_km(display_keymaps, kc, kmm, None, layout, level + 1)
                layout.context_pointer_set("keymap", km)


_EVENT_TYPES = set()
_EVENT_TYPE_MAP = {}
_EVENT_TYPE_MAP_EXTRA = {}
_EVENT_TYPE_MAP_I18N = {}

_MODIFIER_ALIASES = {}
_VALUE_ALIASES = {}

_search_tables_language_init = None


def _init_search_tables():
    # Build all search lookup tables once from bl_rna enums + translations.
    global _search_tables_language_init

    current_language = bpy.context.preferences.view.language
    if _search_tables_language_init == current_language:
        return

    _search_tables_language_init = current_language

    _EVENT_TYPES.clear()
    _EVENT_TYPE_MAP.clear()
    _EVENT_TYPE_MAP_EXTRA.clear()
    _EVENT_TYPE_MAP_I18N.clear()
    _MODIFIER_ALIASES.clear()
    _VALUE_ALIASES.clear()

    from sys import platform

    # Event type tables.
    enum = bpy.types.Event.bl_rna.properties["type"].enum_items
    _EVENT_TYPES.update(enum.keys())
    _EVENT_TYPE_MAP.update({
        item.name.replace(" ", "_").upper(): key
        for key, item in enum.items()
    })

    # Translated event type names (only entries that differ from English).
    # Match context used by WM_key_event_string.
    for key, item in enum.items():
        translated = iface_(item.name, i18n_contexts.ui_events_keymaps)
        if translated != item.name:
            _EVENT_TYPE_MAP_I18N[translated.replace(" ", "_").upper()] = key

    del enum

    _EVENT_TYPE_MAP_EXTRA.update({
        "`": 'ACCENT_GRAVE',
        "*": 'NUMPAD_ASTERIX',
        "/": 'NUMPAD_SLASH',
        '+': 'NUMPAD_PLUS',
        "-": 'NUMPAD_MINUS',
        ".": 'NUMPAD_PERIOD',
        "'": 'QUOTE',
        "RMB": 'RIGHTMOUSE',
        "LMB": 'LEFTMOUSE',
        "MMB": 'MIDDLEMOUSE',
    })
    _EVENT_TYPE_MAP_EXTRA.update({
        "{:d}".format(i): "NUMPAD_{:d}".format(i) for i in range(10)
    })

    #  Modifier {alias: kmi_attribute}
    _MODIFIER_ALIASES.update({
        "ctrl": "ctrl",
        "alt": "alt",
        "shift": "shift",
        "oskey": "oskey",
        "hyper": "hyper",
        "any": "any",

        # macOS specific modifiers names
        "control": "ctrl",
        "option": "alt",
        "cmd": "oskey",
        "command": "oskey",
    })

    match platform:
        case "darwin":
            pass  # "cmd" already mapped above
        case "win32":
            _MODIFIER_ALIASES["win"] = "oskey"
        case _:
            _MODIFIER_ALIASES["os"] = "oskey"

    # Translated modifier labels (e.g. "Maj" -> "shift" in French).
    # Match contexts used by WM_key_event_string.
    for english_label, attr, ctx in (
        ("Shift", "shift", i18n_contexts.id_windowmanager),
        ("Ctrl", "ctrl", None),
        ("Alt", "alt", None),
        ("Cmd", "oskey", None),
        ("Win", "oskey", None),
        ("OS", "oskey", None),
        ("Hyper", "hyper", None),
        ("Any", "any", None),
    ):
        translated = iface_(english_label, ctx).lower()
        if translated not in _MODIFIER_ALIASES:
            _MODIFIER_ALIASES[translated] = attr

    # Event value {alias: enum_identifier}
    _VALUE_ALIASES.update({
        "dbl": "DOUBLE_CLICK",
        "double": "DOUBLE_CLICK",
        "doubleclick": "DOUBLE_CLICK",
        "double_click": "DOUBLE_CLICK",
        "press": "PRESS",
        "release": "RELEASE",
        "click": "CLICK",
        "drag": "CLICK_DRAG",
        "clickdrag": "CLICK_DRAG",
        "click_drag": "CLICK_DRAG",
    })

    # Translated event value names from bl_rna.
    value_prop = bpy.types.Event.bl_rna.properties["value"]
    value_enum = value_prop.enum_items
    for key, item in value_enum.items():
        english_norm = item.name.replace(" ", "").replace("-", "").lower()
        if english_norm not in _VALUE_ALIASES:
            _VALUE_ALIASES[english_norm] = key
        translated = iface_(item.name, value_prop.translation_context)
        if translated != item.name:
            translated_norm = translated.replace(" ", "").replace("-", "").lower()
            if translated_norm not in _VALUE_ALIASES:
                _VALUE_ALIASES[translated_norm] = key
    del value_prop, value_enum


# BFA - `filter_addons` added, to list only the shortcuts of add-ons (#7151).
# `filter_conflicts` added, to list only the shortcuts that share a key with another one (#7152).
# `title_text` is the search as the user typed it, for the title of the dialog "Set Key for All Shown" (#7155).
def draw_filtered(
        display_keymaps, filter_type, filter_text, layout, filter_addons=False, filter_conflicts=False, title_text=None,
):
    _kmi_listed_set("", None)  # BFA - nothing is listed when the search is not valid (#7155).

    if filter_type == 'NAME':
        # BFA - search the readable title, the keymap name and the API name, and match every word on its own,
        # so "pie view" finds "Pie Menu: View" (#7149). Blender: the whole text in the operator or API name.
        filter_words = filter_text.split()

        def filter_func(km, kmi, titles):
            text = keymap_item_search_text(km, kmi, titles.get(kmi.id))
            for word in filter_words:
                if word not in text:
                    return False
            return True
    else:
        _init_search_tables()

        filter_text_split = filter_text.split()

        # KeyMapItem like dict, use for comparing against
        # attr: {states, ...}
        kmi_test_dict = {}
        # Special handling of 'type' using a list if sets,
        # keymap items must match against all.
        kmi_test_type = []

        # altname: attr
        remaining = []
        for token in filter_text_split:
            attr = _MODIFIER_ALIASES.get(token)
            if attr is not None:
                kmi_test_dict[attr] = {True}
            else:
                remaining.append(token)
        filter_text_split = remaining

        # Recognize event value prefixes (e.g. "dbl-a", "press a").
        normalized_tokens = []
        for token in filter_text_split:
            prefix, sep, rest = token.partition("-")

            if sep:
                # "dbl-a", "drag-left" -> check prefix as event value.
                val = _VALUE_ALIASES.get(prefix)
                if val is not None:
                    kmi_test_dict.setdefault("value", set()).add(val)
                    if rest:
                        normalized_tokens.append(rest)
                    continue

            # Try the whole token as an event value (e.g. "press", "release").
            val = _VALUE_ALIASES.get(token)
            if val is not None:
                kmi_test_dict.setdefault("value", set()).add(val)
                continue

            # Not a value -> keep as an event type token.
            normalized_tokens.append(token)

        filter_text_split = normalized_tokens

        # what's left should be the event type
        def kmi_type_set_from_string(kmi_type):
            kmi_type = kmi_type.upper()
            kmi_type_set = set()

            if kmi_type in _EVENT_TYPES:
                kmi_type_set.add(kmi_type)

            if not kmi_type_set or len(kmi_type) > 1:
                # replacement table
                for event_type_map in (_EVENT_TYPE_MAP, _EVENT_TYPE_MAP_I18N, _EVENT_TYPE_MAP_EXTRA):
                    kmi_type_test = event_type_map.get(kmi_type)
                    if kmi_type_test is not None:
                        kmi_type_set.add(kmi_type_test)
                    else:
                        # print("Unknown Type:", kmi_type)

                        # Partial match
                        for k, v in event_type_map.items():
                            if (kmi_type in k) or (kmi_type in v):
                                kmi_type_set.add(v)
            return kmi_type_set

        for kmi_type in filter_text_split:
            kmi_type_set = kmi_type_set_from_string(kmi_type)

            if not kmi_type_set:
                return False

            kmi_test_type.append(kmi_type_set)
        # tiny optimization, sort sets so the smallest is first
        # improve chances of failing early
        kmi_test_type.sort(key=lambda kmi_type_set: len(kmi_type_set))

        # main filter func, runs many times
        def filter_func(_km, kmi, _titles):  # BFA - same arguments as the search by name above.
            for kk, ki in kmi_test_dict.items():
                val = getattr(kmi, kk)
                if val not in ki:
                    return False

            # special handling of 'type'
            for ki in kmi_test_type:
                val = kmi.type
                if val == 'NONE' or val not in ki:
                    # exception for 'type'
                    # also inspect 'key_modifier' as a fallback
                    val = kmi.key_modifier
                    if not (val == 'NONE' or val not in ki):
                        continue
                    return False

            return True

    found_any = False  # BFA - tells an empty result from no result, for the message below (#7151).
    conflict_items = None  # BFA - the shortcuts that share a key, None when not listing them (#7152).
    # BFA - fills the line above the list of one action once the list is known, None for any other list (#7154).
    shown_fill = None
    # BFA - the row above the results that holds "Set Key for All N Shown..." on its right (#7155).
    status_row = None
    if filter_conflicts:
        conflict_items, conflicts_fill, status_row = _draw_conflicts_status(display_keymaps, layout)
    elif _kmi_shown is not None:
        # BFA - list exactly the shortcuts of one action, the same filter as the conflicts list (#7154).
        conflict_items = _kmi_shown[1]
        shown_fill = _draw_shown_status(layout, _kmi_shown)
    else:
        status_row = layout.row()  # BFA - stays empty, and adds no line, while the button is not shown (#7155).
    conflicts_shown = set()
    # BFA - the rows drawn that can take a key, handed to the dialog "Set Key for All Shown" (#7155).
    listed = []
    operators = {}
    for km, kc in display_keymaps:
        km = km.active()
        layout.context_pointer_set("keymap", km)

        # BFA - readable titles, shown on the rows and used by the search by name (#7149).
        titles = keymap_item_titles(km)
        filtered_items = [kmi for kmi in km.keymap_items if filter_func(km, kmi, titles)]
        if filter_addons:  # BFA - keep only the shortcuts added by add-ons (#7151).
            filtered_items = [kmi for kmi in filtered_items if keymap_item_is_from_addon(km, kmi)]
        if conflict_items is not None:  # BFA - keep only the shortcuts that share a key (#7152).
            km_key = _km_key(km)
            filtered_items = [kmi for kmi in filtered_items if (km_key, kmi.id) in conflict_items]
            conflicts_shown.update((km_key, kmi.id) for kmi in filtered_items)

        if filtered_items:
            col = layout.column()

            row = col.row(align=True)
            row.label(
                text=km.name,
                icon=_keymap_icon(km),  # BFA - group icon instead of a dot (#7150).
                text_ctxt=i18n_contexts.id_windowmanager,
            )
            if km.is_user_modified:
                subrow = row.row()
                subrow.alignment = 'RIGHT'
                subrow.operator("preferences.keymap_restore", text="Restore")
                # Add margin to space the button from the scroll-bar.
                subrow.separator()

            for kmi in filtered_items:
                draw_kmi(display_keymaps, kc, km, kmi, col, 1, title=titles.get(kmi.id))
                # BFA - not a modal item and not one whose operator is missing, those cannot take a key (#7155).
                # A 3D mouse, text input, timer, gesture or area corner is no key either: Set Key would turn it
                # into one (#7155).
                if not km.is_modal and kmi.idname not in {"", "none"} and _kmi_takes_key(kmi):
                    available = operators.get(kmi.idname)
                    if available is None:
                        available = operators[kmi.idname] = _operator_exists(kmi.idname)
                    if available:
                        listed.append((km, kmi))
            found_any = True  # BFA - at least one key map has a match (#7151).

    # BFA - say why the list is empty, the search field only turns red for an unknown key (#7151).
    if filter_conflicts:  # BFA - the status line is filled now that the list is known (#7152).
        conflicts_fill(conflicts_shown, bool(filter_text or filter_addons))
    elif shown_fill is not None:
        # BFA - the count of the shortcuts of one action that are listed, the status line of the list (#7154).
        shown_fill(len(conflicts_shown))
    elif filter_addons and not filter_conflicts and not found_any:
        layout.label(
            text=(
                "No shortcut of an add-on matches the search" if filter_text else
                "No add-on has added a shortcut"
            ),
            icon='INFO',
        )
    # BFA - the shortcuts listed that can take a key, and the button for them, on the right of the status row (#7155).
    _kmi_listed_set(_listed_title(filter_text if title_text is None else title_text, filter_addons, filter_conflicts),
                    listed, tuple(filter_text.lower().split()) if filter_type == 'NAME' else None)
    # Giving every shortcut of the conflicts one key can not resolve a conflict: only with a search on top of the
    # list, and not while one conflict is looked at (#7155).
    conflicts_only = filter_conflicts and (not filter_text or _kmi_conflict_focus is not None)
    if len(listed) >= 2 and status_row is not None and not conflicts_only:
        sub = status_row.row()
        sub.alignment = 'RIGHT'
        sub.operator(
            "preferences.keyitems_set_key_shown",
            text=iface_("Set Key for All {:d} Shown...").format(len(listed)),
            translate=False,
        )

    return True


# BFA - Filter for the shortcuts added by add-ons (#7151). Blender has no way to list them, so a
# shortcut of an add-on that gets in the way can only be found by guessing its name.
# The items are found by comparing against the add-on key configuration, nothing is stored in the
# key map items, so key maps and preferences stay as Blender expects them.

# {(key map name, space type, region type): ({idname: [(properties, key), ...]}, {(idname, properties): {key, ...}})}
# Per key map: the items of the add-on key configuration, and the items of the other key configurations.
# Cleared on every draw, see `draw_keymaps`.
_kmi_addon_index_cache = {}
# {(operator idname, name of the menu or panel it opens): add-on name}.
_kmi_addon_name_cache = {}
# True only while the Keymap editor draws its list, so `draw_kmi` called by add-ons shows neither the add-on
# label nor the conflict marker and message, and does not compute the conflicts (#7151, #7152).
_in_keymap_editor = False


def _kmi_properties_signature(kmi):
    """The operator properties set on the item, in a form that can be compared."""
    props = kmi.properties
    if props is None:
        return ()
    result = []
    try:
        for key, value in props.items():
            if hasattr(value, "to_dict"):
                value = value.to_dict()
            elif hasattr(value, "to_list"):
                value = value.to_list()
            result.append((key, repr(value)))
    except Exception:
        # Upstream marks the idprops access of operator properties as removable in a major release,
        # drawing the editor must not break when it is gone.
        return ()
    result.sort()
    return tuple(result)


def _kmi_addon_index(km):
    key = (km.name, km.space_type, km.region_type)
    index = _kmi_addon_index_cache.get(key)
    if index is not None:
        return index

    keyconfigs = bpy.context.window_manager.keyconfigs
    from_addons = {}
    from_others = {}

    def keymap_find(kc):
        if kc is None:
            return None
        return kc.keymaps.find(km.name, space_type=km.space_type, region_type=km.region_type)

    km_addon = keymap_find(keyconfigs.addon)
    if km_addon is not None:
        for kmi in km_addon.keymap_items:
            from_addons.setdefault(kmi.idname, []).append(
                (_kmi_properties_signature(kmi), kmi.to_string()))

    if from_addons:
        for kc in {keyconfigs.default.name: keyconfigs.default, keyconfigs.active.name: keyconfigs.active}.values():
            km_other = keymap_find(kc)
            if km_other is None:
                continue
            for kmi in km_other.keymap_items:
                # Only the operators that add-ons use need to be told apart.
                if kmi.idname in from_addons:
                    from_others.setdefault(
                        (kmi.idname, _kmi_properties_signature(kmi)), set()).add(kmi.to_string())

    index = _kmi_addon_index_cache[key] = (from_addons, from_others)
    return index


def keymap_item_is_from_addon(km, kmi):
    """Whether an add-on added this shortcut."""
    # BFA - a shortcut the user added with "Add New" is not from an add-on, even for an add-on operator (#7151).
    if kmi.is_user_defined:
        return False
    if km.is_modal:
        return False
    from_addons, from_others = _kmi_addon_index(km)
    entries = from_addons.get(kmi.idname)
    if not entries:
        return False

    signature = _kmi_properties_signature(kmi)
    # Unchanged since the add-on added it.
    if (signature, kmi.to_string()) in entries:
        return True
    # The key was changed by the user: the settings still match, and no other key configuration has
    # the operator with these settings in this key map.
    if any(signature == entry[0] for entry in entries):
        return (kmi.idname, signature) not in from_others
    # The settings were changed too: only add-ons use this operator in this key map.
    return not any(idname == kmi.idname for idname, _signature in from_others)


def keymap_item_addon_name(kmi):
    """Name of the add-on this shortcut belongs to."""
    idname = kmi.idname

    # A shortcut that opens a menu, pie menu or panel belongs to the add-on of what it opens.
    ui_name = ""
    if idname in {"wm.call_menu", "wm.call_menu_pie", "wm.call_panel"} and kmi.properties is not None:
        ui_name = kmi.properties.name

    cache_key = (idname, ui_name)
    name = _kmi_addon_name_cache.get(cache_key)
    if name is not None:
        return name

    if ui_name:
        cls = getattr(bpy.types, ui_name, None)
    else:
        module, _, operator = idname.partition(".")
        cls = bpy.types.Operator.bl_rna_get_subclass_py("{:s}_OT_{:s}".format(module.upper(), operator))

    # Shown when the add-on can not be found, a shortcut for a built-in operator for example.
    name = iface_("Add-on")
    if cls is not None:
        import sys
        import addon_utils

        cls_module = cls.__module__
        # The longest match, so an add-on inside a package of add-ons gets its own name.
        addon_best = ""
        for addon in bpy.context.preferences.addons.keys():
            if (cls_module == addon or cls_module.startswith(addon + ".")) and len(addon) > len(addon_best):
                addon_best = addon
        addon_module = sys.modules.get(addon_best) if addon_best else None
        if addon_module is not None:
            try:
                name = addon_utils.module_bl_info(addon_module).get("name") or name
            except Exception:
                # Broken add-on information must not break drawing of the editor.
                pass

    _kmi_addon_name_cache[cache_key] = name
    return name
# BFA - end of the add-on shortcuts filter.

# BFA - Shortcut conflicts (#7152). Blender never says when two shortcuts use the same key, so one of
# them silently does not run and the user finds out by trial and error.
# Found by comparing the events of the items, nothing is stored in the key map items or in the files.
#
# The default key map has many pairs of items on the same key that are told apart by what the operator
# allows at that moment (its poll). Those are not mistakes, so a pair only counts when at least one of
# the two was added by the user or by an add-on, or had its event changed by the user (the "seed").

# (conflicts, pairs), None until needed and cleared on every draw, see `draw_keymaps`.
# `conflicts` is {(key map key, item id): [(key map key of the other, id of the other, certain,
# other_wins, other_first), ...]}: `certain` is a pair in the same key map, `other_wins` that the other
# one runs when both can, `other_first` that it is listed before this one.
# `pairs` is [((key map key, item id), (key map key, item id)), ...].
_kmi_conflict_cache = None
# (key map key, item id) when the list shows one shortcut and the ones it clashes with.
_kmi_conflict_focus = None
# {"signature": ..., "maps": {key map key: {item id: (name, event)}}}, the events of the key config the
# user key map is made from. Cleared for every draw: a setting of the preset itself ("Select with") rebuilds
# its key maps in place, with the same name, pointer and number of key maps.
_kmi_default_events_cache = {"signature": None, "maps": {}}

# Key maps that are active in every editor.
# "Screen Editing" is left out, its drag shortcuts (action zones, moving areas) let the event through elsewhere.
_KM_WINDOW_LEVEL = {"Window", "Screen", "Frames"}
# Key maps that are added to the main region of the 3D viewport next to the key map of the mode, see
# `view3d_main_region_init` in space_view3d.cc. The ones for a mode are in the hierarchy under "3D View".
_KM_VIEW3D_ALWAYS = {"3D View Generic", "Object Non-modal"}
_KM_VIEW3D = ("3D View", 'VIEW_3D', 'WINDOW')

_CLICK_VALUES = {'CLICK', 'CLICK_DRAG'}
_PRESS_VALUES = {'PRESS', 'ANY'}

# What the matching of an item in `wm_eventmatch` looks at, see `_kmi_event`.
_KmiEvent = collections.namedtuple(
    "_KmiEvent", ("map_type", "type", "value", "mods", "key_modifier", "direction", "wild"),
)


# The whole event of an item in one call, to tell if the user changed it. "hyper" is not in every build.
_kmi_event_raw = operator.attrgetter(
    "map_type", "type", "value", "shift", "ctrl", "alt", "oskey", "any", "key_modifier", "direction",
    *(("hyper",) if "hyper" in bpy.types.KeyMapItem.bl_rna.properties else ()),
)


def _km_key(km):
    return (km.name, km.space_type, km.region_type)


def _km_conflict_ancestors():
    """{key map key: set of the key maps above it in the hierarchy}."""
    from bl_keymap_utils import keymap_hierarchy

    ancestors = {}

    def walk(entries, chain):
        for name, space_type, region_type, children in entries:
            key = (name, space_type, region_type)
            # BFA - a key map listed more than once adds to what it had, it must not lose the earlier chain.
            ancestors.setdefault(key, set()).update(chain)
            walk(children, chain | {key})

    walk(keymap_hierarchy.generate(), frozenset())
    return ancestors


def _km_conflict_kind(key_a, modal_a, key_b, modal_b, ancestors):
    """None, or whether two key maps can be active together: 'CERTAIN' (the same key map) or 'POSSIBLE'."""
    if key_a == key_b:
        return 'CERTAIN'
    # Modal key maps only work while their operator runs.
    if modal_a or modal_b:
        return None
    if key_a[0] in _KM_WINDOW_LEVEL or key_b[0] in _KM_WINDOW_LEVEL:
        return 'POSSIBLE'
    if key_a in ancestors.get(key_b, ()) or key_b in ancestors.get(key_a, ()):
        return 'POSSIBLE'
    # The key maps of the 3D viewport that are active in every mode, next to the key map of the mode.
    # The mode key maps have no space of their own, they are found by the hierarchy.
    if key_a[0] in _KM_VIEW3D_ALWAYS and key_b[0] in _KM_VIEW3D_ALWAYS:
        return 'POSSIBLE'
    for key, key_other in ((key_a, key_b), (key_b, key_a)):
        if key[0] in _KM_VIEW3D_ALWAYS and (key_other == _KM_VIEW3D or _KM_VIEW3D in ancestors.get(key_other, ())):
            return 'POSSIBLE'
    return None


def _kmi_event_type(kmi_type, invert_wheel):
    """The type that an item matches. Mirrors `WM_userdef_event_map`: the setting "invert zoom wheel" decides
    whether the wheel In and Out events are the Up and Down ones or the other way round."""
    if kmi_type == 'WHEELINMOUSE':
        return 'WHEELDOWNMOUSE' if invert_wheel else 'WHEELUPMOUSE'
    if kmi_type == 'WHEELOUTMOUSE':
        return 'WHEELUPMOUSE' if invert_wheel else 'WHEELDOWNMOUSE'
    return kmi_type


def _kmi_event(kmi, invert_wheel):
    """The parts of an item that `wm_eventmatch` looks at, with `wild`: the ones it takes whatever they are."""
    return _kmi_event_make(
        kmi.map_type, kmi.type, kmi.value, kmi.any, tuple(getattr(kmi, name, 0) for name in _KMI_MODIFIERS),
        kmi.key_modifier, kmi.direction, invert_wheel,
    )


_KMI_MODIFIERS = ("shift", "ctrl", "alt", "oskey", "hyper")


def _kmi_event_from_raw(raw, invert_wheel):
    """The same as `_kmi_event` for the event as `_kmi_event_raw` reads it (the default events of a key map)."""
    map_type, kmi_type, value, shift, ctrl, alt, oskey, anything, key_modifier, direction = raw[:10]
    hyper = raw[10] if len(raw) > 10 else 0
    return _kmi_event_make(
        map_type, kmi_type, value, anything, (shift, ctrl, alt, oskey, hyper), key_modifier, direction, invert_wheel,
    )


def _kmi_event_make(map_type, kmi_type, value, anything, modifier_values, key_modifier, direction, invert_wheel):
    modifiers = _KMI_MODIFIERS
    mods = tuple(-1 if anything else mod for mod in modifier_values)
    wild = {name for name, mod in zip(modifiers, mods) if mod == -1}
    if value == 'ANY':
        wild.add("value")
    # The direction only counts for a drag.
    if value == 'CLICK_DRAG' and direction == 'ANY':
        wild.add("direction")
    # An item without a key modifier also matches while a key modifier is held.
    if key_modifier == 'NONE':
        wild.add("key_modifier")
    return _KmiEvent(
        map_type, _kmi_event_type(kmi_type, invert_wheel), value, mods, key_modifier, direction,
        frozenset(wild),
    )


def _kmi_clash(first, second, ordered):
    """
    Whether two events can both match, so when both items can run one of them gets the event.
    Mirrors how Blender hands out an event: `wm_eventmatch` (the first item of a key map that matches and
    whose operator can run handles it) and `wm_handlers_do_keymap_with_keymap_handler` in
    wm_event_system.cc. `kmi.compare` is not used, it does not model that (`any` modifiers, key modifier,
    drag direction, the press that cancels a click).

    Returns None for no clash, else who runs: 'FIRST' or 'SECOND' (`ordered`, both in one key map and
    `first` is listed first) or 'EITHER' (key maps with no known order).
    Specific before catch-all ("any" modifier, value or direction) is the usual "specific first, general
    fallback" and no clash.
    """
    if first.type != second.type:
        return None
    for mod_a, mod_b in zip(first.mods, second.mods):
        if mod_a != mod_b and mod_a != -1 and mod_b != -1:
            return None
    # An item without a key modifier matches while one is held too, only two different ones exclude each other.
    if first.key_modifier != second.key_modifier and 'NONE' not in {first.key_modifier, second.key_modifier}:
        return None

    # A key press that an item handles never becomes a click or a drag, in whatever order the items are.
    # The same goes for a release, a handled one is not a click either.
    blocks_click = _PRESS_VALUES | {'RELEASE'}
    if first.value in blocks_click and second.value in _CLICK_VALUES:
        return 'FIRST' if ordered else 'EITHER'
    if second.value in blocks_click and first.value in _CLICK_VALUES:
        return 'SECOND' if ordered else 'EITHER'

    if 'value' not in first.wild and 'value' not in second.wild and first.value != second.value:
        return None
    if (
            first.value == second.value == 'CLICK_DRAG' and
            first.direction != second.direction and 'ANY' not in {first.direction, second.direction}
    ):
        return None

    if not ordered:
        return 'EITHER'
    # The first one matches fewer events than the second one only because of what the second takes whatever it is.
    if (second.wild - first.wild) and not (first.wild - second.wild):
        return None
    return 'FIRST'


def _kmi_default_events(km):
    """{item id: (name, event)} of the key map in the key config the user key map is made from."""
    keyconfigs = bpy.context.window_manager.keyconfigs
    kc_active = keyconfigs.active
    kc_default = keyconfigs.default
    signature = (
        kc_active.name, kc_active.as_pointer(), kc_default.as_pointer(),
        len(kc_active.keymaps), len(kc_default.keymaps),
    )
    cache = _kmi_default_events_cache
    if cache["signature"] != signature:
        cache["signature"] = signature
        cache["maps"] = {}

    key = _km_key(km)
    events = cache["maps"].get(key)
    if events is not None:
        return events

    # The ids of the items are the same in the user key map and in the key config it is made from. A key
    # config that has no such key map (the tools of the editors, for the Bforartists one) uses the default one.
    km_base = None
    for kc in (kc_active, kc_default):
        km_base = kc.keymaps.find(km.name, space_type=km.space_type, region_type=km.region_type)
        if km_base is not None:
            break

    events = {}
    if km_base is not None:
        modal = km_base.is_modal
        for kmi in km_base.keymap_items:
            events[kmi.id] = (kmi.propvalue if modal else kmi.idname, _kmi_event_raw(kmi))
    cache["maps"][key] = events
    return events


def keymap_default_events(km):
    """
    {item id: (idname, event)} of a user key map, as it is in the key config it is made from. `event` is
    (map_type, type, value, ...) as `_kmi_event_raw` reads it. Used by the Quick Shortcuts to tell what a
    shortcut is by its default event, a key the user changed does not make it another shortcut (#7154).
    """
    return _kmi_default_events(km)


def _kmi_event_changed(km, kmi, default_events):
    """Whether the user changed the event of a shortcut of the default key map."""
    entry = default_events.get(kmi.id)
    if entry is None or entry[0] != (kmi.propvalue if km.is_modal else kmi.idname):
        # Not found, it can not be shown to be unchanged.
        return True
    return entry[1] != _kmi_event_raw(kmi)


def _kmi_default_event(km, kmi, invert_wheel):
    """The event of a shortcut in the key config it is made from, None for a shortcut of the user or an add-on."""
    if kmi.is_user_defined:
        return None
    entry = _kmi_default_events(km).get(kmi.id)
    if entry is None or entry[0] != (kmi.propvalue if km.is_modal else kmi.idname):
        return None
    return _kmi_event_from_raw(entry[1], invert_wheel)


def _kmi_defaults_clashed(km, kmi, index, km_other, kmi_other, index_other, certain, invert_wheel):
    """
    Whether two shortcuts shared a key in the key config they are made from, as they do now. A key that was
    given to several shortcuts of the default key map at once (Quick Shortcuts) leaves such pairs as they were.
    """
    first = _kmi_default_event(km, kmi, invert_wheel)
    if first is None:
        return False
    second = _kmi_default_event(km_other, kmi_other, invert_wheel)
    if second is None:
        return False
    if certain:
        first, second = (first, second) if index < index_other else (second, first)
        return _kmi_clash(first, second, True) is not None
    return _kmi_clash(first, second, False) is not None


def _operator_exists(idname):
    """Whether the operator is registered, `_is_operator_available` accepts any "module.name"."""
    module, _sep, name = idname.partition(".")
    if not name:
        return False
    try:
        getattr(getattr(bpy.ops, module), name).get_rna_type()
    except Exception:
        # KeyError for an operator that is not registered.
        return False
    return True


def _kmi_can_run(modal, kmi, operators):
    """Whether a shortcut can handle an event. `operators` is a dict to remember which operators exist."""
    # An item that is inactive, or has no operator that exists, passes the event on to the next one.
    if not kmi.active or kmi.type in {'NONE', 'ANY'} or kmi.map_type in {'TIMER', 'TEXTINPUT'}:
        return False
    if modal:
        return bool(kmi.propvalue)
    idname = kmi.idname
    available = operators.get(idname)
    if available is None:
        available = operators[idname] = idname not in {"", "none"} and _operator_exists(idname)
    return available


def _kmi_pair_clash(
        key, modal, kmi, index, event, key_other, modal_other, kmi_other, index_other, event_other_get, ancestors,
):
    """
    None, or (certain, clash) for two shortcuts that can both match an event: `certain` when they are in the same
    key map and `clash` as returned by `_kmi_clash`. `event_other_get` is a function that returns the event of
    the second one, it is only called when the key maps can be active together.
    """
    kind = _km_conflict_kind(key, modal, key_other, modal_other, ancestors)
    if kind is None:
        return None
    certain = kind == 'CERTAIN'
    event_other = event_other_get()
    if certain:
        first, second = (event, event_other) if index < index_other else (event_other, event)
        clash = _kmi_clash(first, second, True)
    else:
        clash = _kmi_clash(event, event_other, False)
    if clash is None:
        return None
    # The same operator with the same settings on the same key is not a mistake.
    if modal:
        if kmi.propvalue == kmi_other.propvalue:
            return None
    elif (
            kmi.idname == kmi_other.idname and
            _kmi_properties_signature(kmi) == _kmi_properties_signature(kmi_other)
    ):
        return None
    return certain, clash


def keymap_conflicts(display_keymaps=None, refresh=False):
    """
    The shortcuts that share a key: (conflicts, pairs), see `_kmi_conflict_cache`.
    Computed once per draw, and only when it is needed. A cache for the draw, not for other callers:
    they get it with `refresh`, or through `keymap_item_blockers`.
    """
    global _kmi_conflict_cache
    if refresh:
        _kmi_conflict_cache = None
        _kmi_addon_index_cache.clear()
        _kmi_default_events_cache["signature"] = None
    if _kmi_conflict_cache is not None:
        return _kmi_conflict_cache

    if display_keymaps is None:
        from bl_keymap_utils.io import keyconfig_merge
        kc_user = bpy.context.window_manager.keyconfigs.user
        display_keymaps = keyconfig_merge(kc_user, kc_user)

    invert_wheel = bpy.context.preferences.inputs.invert_zoom_wheel
    operators = {}

    def can_run(modal, kmi):
        return _kmi_can_run(modal, kmi, operators)

    # The seeds. Only the key maps that were changed or have shortcuts of add-ons are looked into.
    maps = []
    seeds = []
    for km, _kc in display_keymaps:
        km = km.active()
        key = _km_key(km)
        modal = km.is_modal
        maps.append((key, modal, km))
        user_modified = km.is_user_modified
        has_addons = not modal and bool(_kmi_addon_index(km)[0])
        if not (user_modified or has_addons):
            continue
        default_events = None
        for index, kmi in enumerate(km.keymap_items):
            if kmi.is_user_defined:
                seed = True
            elif has_addons and keymap_item_is_from_addon(km, kmi):
                seed = True
            elif user_modified and kmi.is_user_modified:
                # Only a changed event counts: the other settings (repeat, operator settings) do not change
                # which shortcuts share a key, and the default key map has many pairs on purpose.
                if default_events is None:
                    default_events = _kmi_default_events(km)
                seed = _kmi_event_changed(km, kmi, default_events)
            else:
                continue
            if seed and can_run(modal, kmi):
                seeds.append((key, modal, km, kmi, index))

    if not seeds:
        _kmi_conflict_cache = ({}, [])
        return _kmi_conflict_cache

    # Items bucketed by the event type they match, only for the types the seeds have.
    wanted = {_kmi_event_type(entry[3].type, invert_wheel) for entry in seeds}
    buckets = {}
    for key, modal, km in maps:
        for index, kmi in enumerate(km.keymap_items):
            kmi_type = _kmi_event_type(kmi.type, invert_wheel)
            if kmi_type in wanted and can_run(modal, kmi):
                buckets.setdefault(kmi_type, []).append((key, modal, km, kmi, index))

    ancestors = _km_conflict_ancestors()
    events = {}

    def event_of(key, kmi):
        item = (key, kmi.id)
        event = events.get(item)
        if event is None:
            event = events[item] = _kmi_event(kmi, invert_wheel)
        return event

    conflicts = {}
    pairs = []
    done = set()
    for key, modal, km, kmi, index in seeds:
        event = event_of(key, kmi)
        item = (key, kmi.id)
        for key_other, modal_other, km_other, kmi_other, index_other in buckets.get(event.type, ()):
            item_other = (key_other, kmi_other.id)
            # A pair of two seeds is looked at once.
            if item_other == item or item_other in done:
                continue
            pair = _kmi_pair_clash(
                key, modal, kmi, index, event, key_other, modal_other, kmi_other, index_other,
                lambda: event_of(key_other, kmi_other), ancestors,  # BFA - shared with `keymap_event_clashes` (#7154).
            )
            if pair is None:
                continue
            certain, clash = pair
            # Safety net: two shortcuts of the default key map that were not changed are on the same key on
            # purpose. By how the seeds are chosen one of the two is always changed, this keeps it so.
            if (
                    certain and
                    not (kmi.is_user_defined or kmi_other.is_user_defined) and
                    not (kmi.is_user_modified or kmi_other.is_user_modified) and
                    not (keymap_item_is_from_addon(km, kmi) or keymap_item_is_from_addon(km_other, kmi_other))
            ):
                continue
            # BFA - the same for two shortcuts that were changed (to the same key, with the Quick Shortcuts) and
            # that shared a key in the default key map already, of the same key map or of two (#7154).
            if _kmi_defaults_clashed(km, kmi, index, km_other, kmi_other, index_other, certain, invert_wheel):
                continue

            first_listed = index < index_other
            if certain:
                # "FIRST" is the one listed first.
                other_wins = (clash == 'FIRST') != first_listed
                other_first = not first_listed
            else:
                other_wins = other_first = False
            conflicts.setdefault(item, []).append((key_other, kmi_other.id, certain, other_wins, other_first))
            conflicts.setdefault(item_other, []).append(
                (key, kmi.id, certain, certain and not other_wins, first_listed),
            )
            pairs.append((item, item_other))
        done.add(item)

    _kmi_conflict_cache = (conflicts, pairs)
    return _kmi_conflict_cache


def keymap_item_blockers(km, kmi, refresh=False):
    """
    The shortcuts of this key map that are listed before this one and use its key, so they run instead of
    it: the ones to disable to make it run. Empty when there are none, or when one of them is a catch-all
    ("any" modifier or value): disabling it would turn off every key it takes.
    """
    entries = keymap_conflicts(refresh=refresh)[0].get((_km_key(km), kmi.id), ())
    blockers = []
    invert_wheel = bpy.context.preferences.inputs.invert_zoom_wheel
    for _key_other, item_id, certain, other_wins, other_first in entries:
        if not (certain and other_wins and other_first):
            continue
        kmi_other = km.keymap_items.from_id(item_id)
        if kmi_other is None:
            continue
        if _kmi_event(kmi_other, invert_wheel).wild - {"key_modifier"}:
            return []
        blockers.append(kmi_other)
    return blockers


def keymap_conflict_focus_set(km, kmi):
    """List only this shortcut and the ones it clashes with, None for all conflicts."""
    global _kmi_conflict_focus
    _kmi_conflict_focus = None if kmi is None else (_km_key(km), kmi.id)


def keymap_item_conflict_title(km, kmi):
    """Name of a shortcut for the messages of the conflicts: for a modal key map the action it does."""
    if km.is_modal:
        name = ""
        try:
            name = bpy.types.UILayout.enum_item_name(kmi, "propvalue", kmi.propvalue)
        except Exception:
            # An action the operator does not have any more, the identifier is all there is.
            pass
        return name or kmi.propvalue
    return keymap_item_title(km, kmi)


def _draw_conflict_marker(row, display_keymaps, km, kmi):
    conflicts = keymap_conflicts(display_keymaps)[0].get((_km_key(km), kmi.id))
    if not conflicts:
        return
    certain = any(entry[2] for entry in conflicts)
    op = row.operator(
        "preferences.keyitem_conflict_show",
        text="",
        icon='WARNING' if certain else 'INFO',
        emboss=False,
    )
    op.item_id = kmi.id
    op.same_keymap = certain


def _draw_conflict_message(display_keymaps, km, kmi, layout):
    """The line under a shortcut that has the same key as another one in its key map, and the fix."""
    conflicts = keymap_conflicts(display_keymaps)[0].get((_km_key(km), kmi.id))
    if not conflicts:
        return
    # (the other item, whether it runs instead of this one, whether it is listed first)
    others = []
    for _key_other, item_id, certain, other_wins, other_first in conflicts:
        kmi_other = km.keymap_items.from_id(item_id) if certain else None
        if kmi_other is not None:
            others.append((kmi_other, other_wins, other_first))
    if not others:
        return

    winners = [entry for entry in others if entry[1]]
    if winners:
        title = keymap_item_conflict_title(km, winners[0][0])
        if all(entry[2] for entry in winners):
            one = "Same key as \"{:s}\", which is listed first and runs instead"
            more = "Same key as \"{:s}\" and {:d} more, which are listed first and run instead"
        else:
            # A key press that another shortcut handles never becomes a click or a drag, listed first or not.
            one = "Same key as \"{:s}\", which runs instead"
            more = "Same key as \"{:s}\" and {:d} more, which run instead"
        count = len(winners)
    else:
        title = keymap_item_conflict_title(km, others[0][0])
        one = "Same key as \"{:s}\", which only runs when this one can't"
        more = "Same key as \"{:s}\" and {:d} more, which only run when this one can't"
        count = len(others)
    if count == 1:
        text = iface_(one).format(title)
    else:
        text = iface_(more).format(title, count - 1)

    row = layout.row()
    row.separator(factor=2.0)
    # The shortcut that wins gets a hint, the one that loses a warning.
    row.label(text=text, icon='WARNING' if winners else 'INFO', translate=False)

    blockers = keymap_item_blockers(km, kmi)
    if blockers:
        # Same columns as the row above, so the button sits under the key.
        split = layout.split()
        split.row()
        row = split.row()
        if len(blockers) == 1:
            label = iface_("Disable \"{:s}\"").format(keymap_item_conflict_title(km, blockers[0]))
        else:
            label = iface_("Disable {:d} Shortcuts").format(len(blockers))
        row.operator(
            "preferences.keyitem_conflict_disable", text=label, icon='DISABLE', translate=False,
        ).item_id = kmi.id
        row.separator(factor=1.0)


def _draw_conflicts_status(display_keymaps, layout):
    """
    The line above the list of conflicts, and the "show all" button while it shows one shortcut.
    Returns the set of (key map key, item id) to list, a function that fills the line once the list
    is known, with the number of pairs shown or with why there are none, and the row of the line.
    """
    global _kmi_conflict_focus
    conflicts, pairs = keymap_conflicts(display_keymaps)

    focus = _kmi_conflict_focus
    if focus is not None and focus not in conflicts:
        # Fixed in the meantime.
        focus = _kmi_conflict_focus = None
    if focus is None:
        items = set(conflicts)
    else:
        layout.operator("preferences.keyitem_conflict_show", text="Show All Conflicts").item_id = -1
        items = {focus}
        items.update((entry[0], entry[1]) for entry in conflicts[focus])
    row = layout.row()

    def fill(shown, narrowed):
        """`shown`: the (key map key, item id) that are listed, `narrowed`: a search or filter is on."""
        count = sum(1 for item_a, item_b in pairs if item_a in shown or item_b in shown)
        if count:
            row.label(text=iface_("Conflicts: {:d}").format(count), translate=False)
        elif narrowed or conflicts:
            row.label(text="No conflicting shortcut matches the filters", icon='INFO')
        else:
            row.label(text="None of your changed or add-on shortcuts share a key", icon='INFO')

    return items, fill, row
# BFA - end of the shortcut conflicts.


# BFA - Quick Shortcuts panel and the dialog that gives one key to many shortcuts (#7154), see
# `bl_keymap_utils.quick_shortcuts`. Everything here is session state and ordinary edits of the shortcuts,
# nothing is stored in the key map, the preferences or a .blend file.

# (title, frozenset of (key map key, item id)) while the list shows exactly these shortcuts, else None.
_kmi_shown = None
# (name, pointer) of the active key config when `_kmi_shown` was set: another key config has other shortcuts.
_kmi_shown_config = None
# (title, [(key map key, item id), ...]) the shortcuts the dialog "Set Key" is about, see `keymap_set_key_targets_set`.
_set_key_targets = None
# {pointer of the Preferences editor: (title, [(key map key, item id), ...])}: the shortcuts that were listed at the
# last draw of a search or a filter, and that "Set Key for All Shown" gives a key to (#7155). One list per editor,
# since two Preferences editors can show two searches. Filled by `draw_filtered`.
_kmi_listed = {}
# BFA - the action of the Quick Shortcuts the dialog is about, None for another list of shortcuts: the drag
# navigation takes a key or a mouse button, not the wheel (#7154).
_set_key_action = None
# Counts the sessions: a dialog that was opened for an older session must not change the shortcuts of a newer one.
_set_key_serial = 0
# The key config that holds the scratch shortcut the dialog captures the new key into.
_CAPTURE_KEYCONFIG = "BFA Key Capture"
_CAPTURE_KEYMAP = "Key Capture"


def keymap_shown_set(title, items):
    """List exactly these shortcuts ((key map, item) pairs) in the Keymap editor, None to list all again."""
    global _kmi_shown, _kmi_shown_config
    if not items:
        _kmi_shown = None
        return
    _kmi_shown = (title, frozenset((_km_key(km), kmi.id) for km, kmi in items))
    kc_active = bpy.context.window_manager.keyconfigs.active
    _kmi_shown_config = (kc_active.name, kc_active.as_pointer())


# BFA - the events that are no key: a gesture of the mouse or trackpad, an area corner or region edge, a timer,
# the window losing focus, text input, a VR action and the 3D mouse. They are listed in the editor, but a key
# would take their place (dragging an area corner would stop splitting the area) (#7155).
_KMI_NO_KEY_TYPES = frozenset({
    'MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'MOUSEROTATE', 'MOUSESMARTZOOM', 'TEXTINPUT', 'WINDOW_DEACTIVATE',
    'XR_ACTION',
})
_KMI_NO_KEY_PREFIXES = ('ACTIONZONE_', 'TRACKPAD', 'TIMER', 'NDOF_')
_KMI_NO_KEY_MAP_TYPES = frozenset({'NDOF', 'TEXTINPUT', 'TIMER'})


def _kmi_takes_key(kmi):
    """Whether Set Key can give this shortcut a keyboard key: its event is a key or a button, no gesture etc."""
    event_type = kmi.type
    return not (
        kmi.map_type in _KMI_NO_KEY_MAP_TYPES or event_type in _KMI_NO_KEY_TYPES or
        event_type.startswith(_KMI_NO_KEY_PREFIXES)
    )


# BFA - Han, Hiragana and Katakana: the languages that do not put spaces between words (#7155).
_UNSPACED_RE = re.compile("[぀-ヿㇰ-ㇿ㐀-䶿一-鿿ｦ-ﾟ𠀀-𪛟]")


def _title_has_words(title, words):
    """See `_kmi_title_has_words`, for a title as text."""
    # BFA - a translated title of such a language is one long "word" of the word split below, so a search that
    # holds these characters must be a part of the title as it is typed, else the row is listed but never ticked.
    text = " ".join(words).strip().lower()
    if _UNSPACED_RE.search(text):
        return text in title.lower()
    phrase = []
    for word in words:
        parts = re.findall(r"[^\W_]+", word.lower())
        if not parts:
            return False
        phrase.extend(parts)
    title_words = re.findall(r"[^\W_]+", title.lower())
    count = len(phrase)
    return any(title_words[start:start + count] == phrase for start in range(len(title_words) - count + 1))


def _kmi_title_has_words(km, kmi, words):
    """
    Whether the words of the search are whole words of the readable title of the shortcut, next to each other and
    in the same order of the search ("select all" is in "(De)select All" but not in "Walk Select: Left, Toggle
    All"), in any case. Punctuation splits words, so "(de)select" is found in "(De)select All". The title is
    `keymap_item_title`: the list adds a bracketed hint to the title of some rows, which is not looked at. Not
    the key map name and not the API name of the operator either: "move" is in "Remove Modifier" and in
    `text.move`, "all" in "Metaball". A search word that has no letter or digit ("-", ":") matches nothing. A
    search with Han, Hiragana or Katakana characters (no spaces between words) must be a part of the title.
    """
    # BFA - a phrase match, not "every word somewhere": a search of two words that sit apart in a long title is
    # not what the user typed, and ticking it by default would give that shortcut a key by chance (#7155).
    return _title_has_words(keymap_item_title(km, kmi), words)


def keymap_listed_ticked(km, kmi, words=None):
    """
    Whether a shortcut of "Set Key for All Shown" starts ticked: only a keyboard shortcut that is turned on. The
    rows of the mouse (buttons, wheel, pen, extra buttons, click and drag) are listed, but a search finds them by
    chance and a key in their place changes what a click does (tweak tools, moving an area edge), so they start
    unticked, like the ones that are turned off.
    `words`: the words of a search by name (None for a search by key binding or a filter). The search finds parts
    of words and API names, so a row also needs the words as whole words, next to each other and in the same
    order, in its title without the bracketed hint (#7155).
    """
    return (
        kmi.active and kmi.map_type == 'KEYBOARD' and
        (not words or _kmi_title_has_words(km, kmi, words))
    )


def keymap_listed_partial(km, kmi, words=None):
    """Whether the shortcut starts unticked only because its title lacks the searched words as whole words."""
    return bool(words) and kmi.active and kmi.map_type == 'KEYBOARD' and not _kmi_title_has_words(km, kmi, words)


def keymap_listed_held(km, kmi):
    """Whether the shortcut starts unticked because it uses the mouse or is turned off, see above."""
    return not (kmi.active and kmi.map_type == 'KEYBOARD')


def keymap_set_key_targets_set(title, items, own_titles=False, ticked=None, partial=None, held=None, action=None):
    """
    Remember the shortcuts ((key map, item) pairs) that the operator "Set Key" is about, `title` is the
    name of what they do together, `action` the action of the Quick Shortcuts they belong to (None for any
    other list). They are found again by key map and identifier when they are used,
    so a shortcut that was removed in the meantime is just left out.
    `own_titles`: the dialog lists each shortcut by its own title (a list of different actions, or of the
    variants of one), else a title that most of them share is replaced by `title` (#7155).
    `ticked`: a function of (key map, item) that tells whether the shortcut starts ticked in the dialog, all do
    when it is None.
    `partial`: the same for the shortcuts that start unticked because the title does not have the searched
    text, the dialog says how many (#7155).
    `held`: the same for the shortcuts that start unticked because they use the mouse or are turned off.
    """
    global _set_key_targets, _set_key_serial, _set_key_action
    ticks = [True if ticked is None else bool(ticked(km, kmi)) for km, kmi in items]
    partials = [False if partial is None else bool(partial(km, kmi)) for km, kmi in items]
    helds = [False if held is None else bool(held(km, kmi)) for km, kmi in items]
    _set_key_targets = (title, [(_km_key(km), kmi.id) for km, kmi in items], own_titles, ticks, partials, helds)
    _set_key_action = action
    # BFA - two Preferences windows can open the dialog, the first one must notice that the list is not its own.
    _set_key_serial += 1


def keymap_set_key_rejects(capture):
    """
    Whether the key captured by the dialog cannot be given to its shortcuts: the drag navigation (orbit, pan,
    zoom) starts on a key or a real mouse button, not on the wheel or a button of a 3D mouse (#7154).
    """
    if _set_key_action is None:
        return False
    from bl_keymap_utils import quick_shortcuts
    return quick_shortcuts.mouse_only_rejected(_set_key_action, capture)


def keymap_set_key_serial():
    """The number of the current session of the dialog, see `keymap_set_key_targets_set`."""
    return _set_key_serial


def keymap_set_key_ticks(partial=False, held=False):
    """
    Which shortcuts of `keymap_set_key_targets` start ticked in the dialog (the same order and length), or with
    `partial` which ones start unticked only because their title lacks the searched text, with `held` which ones
    start unticked because they use the mouse or are turned off.
    """
    if _set_key_targets is None:
        return []
    keys, ticks = _set_key_targets[1], _set_key_targets[5 if held else 4 if partial else 3]
    kc_user = bpy.context.window_manager.keyconfigs.user
    result = []
    for (key, item_id), tick in zip(keys, ticks):
        km = kc_user.keymaps.find(key[0], space_type=key[1], region_type=key[2])
        if km is not None and km.keymap_items.from_id(item_id) is not None:
            result.append(tick)
    return result


def keymap_set_key_own_titles():
    """Whether the dialog lists each shortcut by its own title, see `keymap_set_key_targets_set`."""
    return _set_key_targets is not None and _set_key_targets[2]


def _listed_title(filter_text, filter_addons, filter_conflicts):
    """What the listed shortcuts are, for the dialog: the search text, else the names of the filters."""
    if filter_text:
        return filter_text
    names = []
    if filter_addons:
        names.append(iface_("Add-ons"))
    if filter_conflicts:
        names.append(iface_("Conflicts"))
    return ", ".join(names)


def _preferences_spaces():
    """The pointers of the Preferences editors that exist, in every window."""
    pointers = set()
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            for space in area.spaces:
                if space.type == 'PREFERENCES':
                    pointers.add(space.as_pointer())
    return pointers


def _kmi_listed_set(title, items, words=None):
    """
    Remember the shortcuts ((key map, item) pairs) the list of this Preferences editor shows, for `keymap_listed`;
    None for none. The lists of the editors that do not exist any more are dropped. `words`: the words of the search by
    name that made the list, for `keymap_listed_words`.
    """
    space = bpy.context.space_data
    if space is None:
        return
    existing = _preferences_spaces()
    for pointer in [pointer for pointer in _kmi_listed if pointer not in existing]:
        del _kmi_listed[pointer]
    if items is None:
        _kmi_listed.pop(space.as_pointer(), None)
    else:
        _kmi_listed[space.as_pointer()] = (title, [(_km_key(km), kmi.id) for km, kmi in items], words)


def keymap_listed(space=None):
    """
    (title, [(key map, item), ...]) of the shortcuts the Keymap editor `space` (default: the one of the context)
    listed at its last draw, or None.
    """
    if space is None:
        space = bpy.context.space_data
    entry = _kmi_listed.get(space.as_pointer()) if space is not None else None
    if entry is None:
        return None
    title, keys, _words = entry
    kc_user = bpy.context.window_manager.keyconfigs.user
    items = []
    for key, item_id in keys:
        km = kc_user.keymaps.find(key[0], space_type=key[1], region_type=key[2])
        kmi = km.keymap_items.from_id(item_id) if km is not None else None
        if kmi is not None:
            items.append((km, kmi))
    return title, items


def keymap_listed_words(space=None):
    """The words of the search by name that made the list of the Keymap editor `space`, None for no such search."""
    if space is None:
        space = bpy.context.space_data
    entry = _kmi_listed.get(space.as_pointer()) if space is not None else None
    return entry[2] if entry is not None else None


def keymap_set_key_targets(keep_missing=False):
    """
    (title, [(key map, item), ...]) of `keymap_set_key_targets_set`, None when there is nothing to change.
    A shortcut that is gone is left out, or with `keep_missing` listed as None, so the list keeps the order
    and the length of the one the dialog was opened with (the ticks of the dialog go with it).
    """
    if _set_key_targets is None:
        return None
    title, keys = _set_key_targets[:2]
    kc_user = bpy.context.window_manager.keyconfigs.user
    items = []
    for key, item_id in keys:
        km = kc_user.keymaps.find(key[0], space_type=key[1], region_type=key[2])
        kmi = km.keymap_items.from_id(item_id) if km is not None else None
        if kmi is not None:
            items.append((km, kmi))
        elif keep_missing:
            items.append(None)
    return (title, items) if any(item is not None for item in items) else None


# How the new key is captured: a scratch shortcut that is drawn like the key of every row of the editor
# (`full_event`: click, then press the key with its modifiers). It lives in a key map of a key config of its
# own, which is not the user, the add-on or the active key config: it is never listed in the editor, exported
# or saved in the preferences, and no event goes to it. It is made on first use and kept for the session, a
# dialog that is closed and another one opened right after it must not find it freed under its field.

def keymap_capture_item(create=True):
    """The scratch shortcut of the dialog, with no key when `create`, else None when there is none yet."""
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.get(_CAPTURE_KEYCONFIG)
    if kc is None:
        if not create:
            return None
        kc = wm.keyconfigs.new(_CAPTURE_KEYCONFIG)
    km = kc.keymaps.get(_CAPTURE_KEYMAP)
    if km is None:
        if not create:
            return None
        km = kc.keymaps.new(_CAPTURE_KEYMAP, space_type='EMPTY', region_type='WINDOW')
    if not len(km.keymap_items):
        if not create:
            return None
        kmi = km.keymap_items.new("none", 'NONE', 'PRESS')
    else:
        kmi = km.keymap_items[0]
    if create:
        # The same shortcut for every dialog, with no key.
        # The kind of event first: `NONE` is a keyboard type, a mouse button was captured before maybe.
        kmi.map_type = 'KEYBOARD'
        kmi.type = 'NONE'
        kmi.value = 'PRESS'
        kmi.any = False
        for name in _KMI_MODIFIERS:
            if hasattr(kmi, name):
                setattr(kmi, name, False)
        kmi.key_modifier = 'NONE'
        kmi.direction = 'ANY'
    return kmi


def keymap_capture_event(kmi):
    """The event of a shortcut as a dict, see `keymap_event_apply`."""
    event = {
        "map_type": kmi.map_type, "type": kmi.type, "value": kmi.value, "any": kmi.any,
        "shift": kmi.shift, "ctrl": kmi.ctrl, "alt": kmi.alt, "oskey": kmi.oskey, "hyper": getattr(kmi, "hyper", 0),
        "key_modifier": kmi.key_modifier, "direction": kmi.direction,
    }
    return event


def keymap_event_for(kmi, captured):
    """
    The event that the shortcut `kmi` gets when it is given the captured key: the key and its modifiers.
    A plain press of the key (the default) leaves the value and direction of the shortcut alone, a Release,
    Click, Double Click or Click Drag that was captured is kept, since that is what was asked for.
    """
    event = dict(captured)
    if captured["value"] == 'PRESS':
        event["value"] = kmi.value
        event["direction"] = kmi.direction
    return event


def keymap_event_changes(kmi, event):
    """Whether `keymap_event_apply` would change the shortcut `kmi`: its event is not the one given already."""
    after = (
        event["map_type"], event["type"], event["value"], event["shift"], event["ctrl"], event["alt"],
        event["oskey"], event["any"], event["key_modifier"],
        event["direction"] if event["value"] == 'CLICK_DRAG' else kmi.direction,
        *((event["hyper"],) if hasattr(kmi, "hyper") else ()),
    )
    return tuple(_kmi_event_raw(kmi)) != after


def keymap_event_apply(kmi, event):
    """Write an event (see `keymap_capture_event`) to a shortcut as ordinary edits. Returns whether it changed."""
    before = _kmi_event_raw(kmi)
    # The kind of event first (a shortcut that has a mouse button now takes no key type), then the type.
    if kmi.map_type != event["map_type"]:
        kmi.map_type = event["map_type"]
    kmi.type = event["type"]
    kmi.any = event["any"]
    for name in ("shift", "ctrl", "alt", "oskey", "hyper"):
        if hasattr(kmi, name):
            setattr(kmi, name, event[name])
    kmi.key_modifier = event["key_modifier"]
    if kmi.value != event["value"]:
        kmi.value = event["value"]
    if event["value"] == 'CLICK_DRAG' and kmi.direction != event["direction"]:
        kmi.direction = event["direction"]
    return before != _kmi_event_raw(kmi)


def _kmi_merge_signature(kmi, modal, event=None):
    """
    What Blender compares to tell that two shortcuts of a key map are the same (`wm_keymap_item_equals`):
    what it does, whether it is turned on, its event (the one given, as `keymap_capture_event` makes it,
    else its own) and for a key the repeat setting. The direction only counts for a drag.
    """
    if event is None:
        event = {
            "map_type": kmi.map_type, "type": kmi.type, "value": kmi.value, "shift": kmi.shift, "ctrl": kmi.ctrl,
            "alt": kmi.alt, "oskey": kmi.oskey, "hyper": getattr(kmi, "hyper", 0),
            "key_modifier": kmi.key_modifier, "direction": kmi.direction,
        }
    return (
        (
            kmi.idname, None if modal else _kmi_properties_signature(kmi), kmi.propvalue if modal else None,
            kmi.active,
        ),
        (
            event["map_type"], event["type"], event["value"], event["shift"], event["ctrl"], event["alt"],
            event["oskey"], event.get("hyper", 0), event["key_modifier"],
            event["direction"] if event["value"] == 'CLICK_DRAG' else None,
        ),
        kmi.repeat if event["map_type"] == 'KEYBOARD' else None,
    )


def _kmi_merge_lost(default_state, user_state, user_added):
    """
    How many shortcuts of a key map Blender drops when it makes the key map from its defaults and the changes
    of the user (`wm_keymap_diff` and `wm_keymap_patch`, the key config update does both): a changed shortcut
    is taken out of the list and put back in the same place, unless the list holds one of these already.
    `default_state` is [(id, signature), ...] of the defaults, `user_state` {id: signature} of what the user
    has, `user_added` the signatures of the shortcuts that the user made (these have no default). Gives the
    number of shortcuts of `user_state` that the new key map lacks.
    """
    # The changes, in the order of the defaults: (signature to take out, signature to put in).
    changes = []
    for item_id, default in default_state:
        user = user_state.get(item_id)
        if user != default:
            changes.append((default, user))
    changes.extend((None, user) for user in user_added)

    state = [list(item) for item in default_state]
    for take, put in changes:
        found = None
        if take is not None:
            found = next((item for item in state if item[1] == take), None)
            if found is None:
                # The same thing with another event: Blender takes this one out when it finds no exact match.
                found = next((item for item in state if item[1][0] == take[0]), None)
        if put is not None:
            same = next((item for item in state if item[1] == put), None)
            if same is not None and same is found:
                found = None
            elif same is None and (take is None or found is not None):
                new = [found[0] if found is not None else None, put]
                if found is not None:
                    state.insert(state.index(found), new)
                else:
                    state.append(new)
        if found is not None:
            state.remove(found)
    return len(user_state) - len(state)


def keymap_event_copies(targets):
    """
    The positions in `targets` ([(key map, item, event dict), ...]) of the shortcuts that would become a copy of
    another one of their key map if they were given their event. Blender merges these on the next update of the
    key configs and the changed shortcut is gone, so they are best left as they are. The key map is rebuilt from
    its defaults with the changes of the user, so what counts is what that does (see `_kmi_merge_lost`): the
    defaults are the ones of the active key config, the key maps it lacks are taken from the default key
    config (`wm_keymap_preset`), then come the shortcuts of add-ons (`wm_keymap_addon_add`); the changes are the
    shortcuts as they are now, with the earlier targets (in the order of the key map) given their new event,
    the later ones keep their own. A shortcut that is turned off is no copy of one that is on. Nothing is changed.
    """
    # BFA - the same defaults that Blender diffs against, a preset without a key map (Bforartists has no Screen
    # Editing, View2D or tool key maps) falls back to the default key config, else removals were missed (#7154).
    wm = bpy.context.window_manager
    kc_active = wm.keyconfigs.active
    kc_default = wm.keyconfigs.default
    kc_addon = wm.keyconfigs.addon
    by_keymap = {}
    for number, (km, _kmi, _event) in enumerate(targets):
        by_keymap.setdefault(_km_key(km), []).append(number)

    result = set()
    for key, numbers in by_keymap.items():
        km = targets[numbers[0]][0]
        modal = km.is_modal
        items = list(km.keymap_items)
        position = {kmi.id: index for index, kmi in enumerate(items)}
        now = {kmi.id: _kmi_merge_signature(kmi, modal) for kmi in items}
        find = {"space_type": key[1], "region_type": key[2]}
        km_default = kc_active.keymaps.find(key[0], **find) or kc_default.keymaps.find(key[0], **find)
        if km_default is None:
            default_state = [(kmi.id, now[kmi.id]) for kmi in items if kmi.id > 0]
        else:
            default_state = [(kmi.id, _kmi_merge_signature(kmi, modal)) for kmi in km_default.keymap_items]
            # The shortcuts of add-ons are put at the head of the key map in reverse order, with the identifiers
            # after the highest one of the defaults (`wm_keymap_addon_add` adds each one at the head).
            km_addon = kc_addon.keymaps.find(key[0], **find)
            if km_addon is not None:
                base = max((item_id for item_id, _signature in default_state), default=0)
                addon_state = [
                    (base + number_addon + 1, _kmi_merge_signature(kmi, modal))
                    for number_addon, kmi in enumerate(km_addon.keymap_items)
                ]
                default_state = addon_state[::-1] + default_state
        user_added = [kmi.id for kmi in items if kmi.id < 0]

        def lost(user_state):
            return _kmi_merge_lost(
                default_state, user_state, [user_state[item_id] for item_id in user_added],
            )

        every = {signature for _item_id, signature in default_state} | set(now.values())
        changed = dict(now)
        base_lost = None
        for number in sorted(numbers, key=lambda n: position.get(targets[n][1].id, 0)):
            kmi = targets[number][1]
            signature = _kmi_merge_signature(kmi, modal, targets[number][2])
            if signature == now[kmi.id]:
                continue
            if signature in every:
                if base_lost is None:
                    base_lost = lost(now)
                trial = dict(changed)
                trial[kmi.id] = signature
                if lost(trial) > base_lost:
                    result.add(number)
                    continue
            changed[kmi.id] = signature
            every.add(signature)
    return result


def keymap_event_clashes(targets, ignore=()):
    """
    The shortcuts that would share a key with the shortcuts in `targets` if these had the events given:
    [(key map, item, event dict), ...] gives [(number in targets, key map, item, certain, other_wins), ...].
    Nothing is changed. The rules are the ones of the conflict markers (`keymap_conflicts`): the shortcuts
    that are turned off or have no operator are no clash, the shortcuts that are changed are not compared to
    each other, and `certain`, `other_wins` mean the same as there.
    BFA - only the targets that change are looked at: one that has the event already shares it with the same
    shortcuts as before, that is no news (#7154). `ignore`: {(key map key, item id)} that are left out as well (the
    sibling that a navigation action takes over, see `keymap_event_resolve`).
    """
    from bl_keymap_utils.io import keyconfig_merge
    from types import SimpleNamespace

    kc_user = bpy.context.window_manager.keyconfigs.user
    display_keymaps = keyconfig_merge(kc_user, kc_user)
    invert_wheel = bpy.context.preferences.inputs.invert_zoom_wheel
    operators = {}

    changed = {(_km_key(km), kmi.id) for km, kmi, _event in targets} | set(ignore)
    wanted = {_kmi_event_type(event["type"], invert_wheel) for _km, _kmi, event in targets}
    buckets = {}
    for km, _kc in display_keymaps:
        km = km.active()
        key = _km_key(km)
        modal = km.is_modal
        for index, kmi in enumerate(km.keymap_items):
            kmi_type = _kmi_event_type(kmi.type, invert_wheel)
            if kmi_type in wanted and (key, kmi.id) not in changed and _kmi_can_run(modal, kmi, operators):
                buckets.setdefault(kmi_type, []).append((key, modal, km, kmi, index))

    ancestors = _km_conflict_ancestors()
    positions = {}
    result = []
    for number, (km, kmi, event_dict) in enumerate(targets):
        key = _km_key(km)
        modal = km.is_modal
        if not _kmi_can_run(modal, kmi, operators) or not keymap_event_changes(kmi, event_dict):
            continue
        event = _kmi_event(SimpleNamespace(**event_dict), invert_wheel)
        if key not in positions:
            positions[key] = {kmi_any.id: index for index, kmi_any in enumerate(km.keymap_items)}
        index = positions[key].get(kmi.id, 0)
        for key_other, modal_other, km_other, kmi_other, index_other in buckets.get(event.type, ()):
            pair = _kmi_pair_clash(
                key, modal, kmi, index, event, key_other, modal_other, kmi_other, index_other,
                lambda: _kmi_event(kmi_other, invert_wheel), ancestors,
            )
            if pair is None:
                continue
            certain, clash = pair
            # "FIRST" is the one listed first, which here is the changed one when it comes first.
            other_wins = certain and ((clash == 'FIRST') != (index < index_other))
            result.append((number, km_other, kmi_other, certain, other_wins))
    return result


def _keymap_event_target_pairs(targets):
    """
    The pairs of `keymap_event_target_clashes` with who loses: [(number, number_other, certain, loser, rank), ...].
    `loser` is the number of the one that never gets the event (only for a pair of one key map, else None) and
    `rank` the place of the other one in its key map: Blender hands the event to the first shortcut of a key map
    that can run, `_kmi_clash` tells which of the two that is.
    """
    from types import SimpleNamespace

    invert_wheel = bpy.context.preferences.inputs.invert_zoom_wheel
    operators = {}
    ancestors = _km_conflict_ancestors()
    entries = []
    for number, (km, kmi, event_dict) in enumerate(targets):
        key = _km_key(km)
        modal = km.is_modal
        if not _kmi_can_run(modal, kmi, operators):
            continue
        index = next((i for i, other in enumerate(km.keymap_items) if other.id == kmi.id), 0)
        event = _kmi_event(SimpleNamespace(**event_dict), invert_wheel)
        # BFA - no special case for twins (the same operator, settings and event in one key map): Blender merges
        # them only when `keymap_event_copies` says so, else they are two shortcuts for one key and the later one
        # never runs, so the pair is held back together like any other (#7154).
        entries.append((number, key, modal, km, kmi, index, event))

    result = []
    for position, (number, key, modal, km, kmi, index, event) in enumerate(entries):
        for (
                number_other, key_other, modal_other, km_other, kmi_other, index_other, event_other,
        ) in entries[position + 1:]:
            if event_other.type != event.type:
                continue
            pair = _kmi_pair_clash(
                key, modal, kmi, index, event, key_other, modal_other, kmi_other, index_other,
                lambda: event_other, ancestors,
            )
            if pair is None:
                continue
            if _kmi_defaults_clashed(km, kmi, index, km_other, kmi_other, index_other, pair[0], invert_wheel):
                continue
            certain, clash = pair
            loser = rank = None
            if certain:
                # "FIRST" is the one listed first, "SECOND" the other one (a press that blocks a click).
                first_wins = (clash == 'FIRST') == (index < index_other)
                loser, rank = (number_other, index) if first_wins else (number, index_other)
            result.append((number, number_other, certain, loser, rank))
    return result


def keymap_event_shared(targets):
    """
    The shortcuts of `targets` that share a key with another one of them in one key map with the events given,
    where only one of them runs: the members of the certain pairs of `keymap_event_target_clashes`, as
    {(key map key, item id)}. The dialog and the report of Set Key both count these.
    """
    members = set()
    for number, number_other, certain in keymap_event_target_clashes(targets):
        if certain:
            for member in (number, number_other):
                members.add((_km_key(targets[member][0]), targets[member][1].id))
    return members


def keymap_event_target_clashes(targets):
    """
    The pairs of `targets` that would share a key with the events given and did not share one by their default
    events: [(number in targets, number in targets, certain), ...]. `keymap_event_clashes` leaves out the pairs
    among the targets, this is what it leaves out and the Conflicts list shows after the change (same rules,
    `_kmi_defaults_clashed`): the shortcuts that shared a key by default are meant to share it.
    """
    return [pair[:3] for pair in _keymap_event_target_pairs(targets)]


def keymap_event_blocked(targets):
    """
    The positions in `targets` of the shortcuts that would end up on the same key as another one of their key map
    with the events given, where only one of them runs: the one that is first in the key map (the certain pairs
    of `keymap_event_target_clashes`). Only shortcuts that change are in the result. It is the one that comes
    behind, unless that one has the new event already: then it is the one in front, else it would take the key
    from a shortcut that works now. A shortcut that is held back does not take the key from the ones behind it,
    so the winners are looked at in the order of their key map. Nothing is changed.
    """
    # BFA - lets Set Key leave these as they are by default: one key for a whole search would put shortcuts of
    # one editor on the same key, and only one of them runs (#7154).
    # A shortcut that has the new event already changes nothing and is no "kept" one, `keymap_event_copies` skips
    # it the same way, else the checkbox, the summary and the reports counted rows that do not change.
    changes = [
        _kmi_merge_signature(kmi, km.is_modal, event) != _kmi_merge_signature(kmi, km.is_modal)
        for km, kmi, event in targets
    ]
    pairs = sorted(
        (pair for pair in _keymap_event_target_pairs(targets) if pair[3] is not None),
        # The pairs whose loser has the key already first: they hold back a winner that the others count on.
        key=lambda pair: (pair[4], changes[pair[3]]),
    )
    held = set()
    for number, number_other, _certain, loser, _rank in pairs:
        winner = number if loser == number_other else number_other
        if winner in held:
            continue
        if changes[loser]:
            held.add(loser)
        elif changes[winner]:
            # The loser works now and would stop, the winner is the one that changes.
            held.add(winner)
    return held


def keymap_event_plan(targets, give_blocked=False):
    """
    What Set Key does with `targets`: (copies, blocked, kept), sets of positions in `targets`. `copies` are the
    shortcuts that would be removed as duplicates (`keymap_event_copies`), `blocked` the ones that would end up
    on the same key as another shortcut of the list in the same editor (`keymap_event_blocked`, found among the
    others), `kept` the ones that keep their key: the copies and, unless `give_blocked`, the blocked ones.
    """
    copies = keymap_event_copies(targets)
    rest = [number for number in range(len(targets)) if number not in copies]
    blocked = {rest[position] for position in keymap_event_blocked([targets[number] for number in rest])}
    return copies, blocked, copies | (set() if give_blocked else blocked)


_KMI_EVENT_NAMES = (
    "map_type", "type", "value", "shift", "ctrl", "alt", "oskey", "any", "key_modifier", "direction", "hyper",
)


def _keymap_default_event_dict(km, kmi):
    """The default event of a shortcut as a dict (see `keymap_event_apply`), None for a shortcut of the user."""
    entry = keymap_default_events(km).get(kmi.id)
    if kmi.is_user_defined or entry is None or entry[0] != kmi.idname:
        return None
    return dict(zip(_KMI_EVENT_NAMES, entry[1]))


def _keymap_swap_is_copy(km, kmi, off_ids, event=None):
    """
    Whether turning `kmi` on (with the event given, else its own) would make it a copy of another active
    shortcut of its key map that Blender merges (`keymap_event_copies` does the same for a changed key). The
    shortcuts that go off in the same swap (`off_ids`) are not counted.
    """
    modal = km.is_modal
    signature = _kmi_merge_signature(kmi, modal, event)
    signature = ((*signature[0][:3], True), *signature[1:])
    return any(
        other.id != kmi.id and other.id not in off_ids and other.active
        and _kmi_merge_signature(other, modal) == signature
        for other in km.keymap_items
    )


def _keymap_event_swap_plan(targets):
    """
    ({position in `targets`: swap}, {positions held back}) for the shortcuts of a navigation action (orbit, pan,
    zoom) that get the key by a swap: a sibling in their key map has the wanted event already (see
    `quick_shortcuts.siblings`), so no key changes and no second shortcut gets the same key. A swap has the
    sibling `sibling`, `on` whether it changes (it is turned on, or it gets its default key back), `restore` the
    event it gets back (a sibling that has the wanted event by default but was given another key since: Blender
    would merge the chosen shortcut with it if that one were given the key, so the sibling is the one that
    takes it), `off` the other active siblings that go off too (they would outrank the sibling, and the row would
    show one of them and not the new key: the Industry Compatible Buttons List has three pans) and `acts`. The
    swap hands over the state of the chosen item:
    when that one is off nothing is turned on (`acts` is False and nothing changes). A sibling that would be
    turned on and become a copy of an active shortcut is held back, the target keeps its key. Empty for the
    other actions. Nothing is changed.
    """
    from types import SimpleNamespace

    if _set_key_action is None or not any(entry.mouse for entry in _set_key_action.entries):
        return {}, set()
    from bl_keymap_utils import quick_shortcuts
    siblings = quick_shortcuts.siblings(bpy.context.window_manager.keyconfigs.user, _set_key_action)
    result = {}
    held = set()
    for number, (km, kmi, event) in enumerate(targets):
        if not keymap_event_changes(kmi, event):
            continue
        others = siblings.get((_km_key(km), kmi.id), ())
        has = [(other, rank, None) for other, rank in others if not keymap_event_changes(other, event)]
        if not has:
            for other, rank in others:
                default = _keymap_default_event_dict(km, other)
                # Only a sibling that is off: a key that the user gave to a shortcut that is on is never taken back.
                if default is not None and not other.active and all(
                        default.get(name) == event.get(name)
                        for name in ("map_type", "type", "shift", "ctrl", "alt", "oskey", "any", "key_modifier")
                ):
                    has.append((other, rank, default))
        if not has:
            continue
        new, new_rank, restore = max(
            has, key=lambda item: (item[2] is None, item[0].active, tuple(-value for value in item[1])),
        )
        if not kmi.active:
            result[number] = SimpleNamespace(sibling=new, on=False, restore=None, off=[], acts=False)
            continue
        off = [other for other, rank in others if other.active and rank < new_rank]
        if (not new.active or restore) and _keymap_swap_is_copy(
                km, new, {kmi.id, *(other.id for other in off)}, restore,
        ):
            held.add(number)
            continue
        result[number] = SimpleNamespace(
            sibling=new, on=not new.active or restore is not None, restore=restore, off=off, acts=True,
        )
    return result, held


def keymap_event_resolve(targets, give_blocked=False):
    """
    What Set Key does with `targets` ([(key map, item, event dict), ...]): a namespace with `swaps` (see
    `_keymap_event_swap_plan`), `copies`, `blocked`, `kept` (as `keymap_event_plan`, for the shortcuts that are not
    swapped, a swap that is held back is a copy), all as positions in `targets`, `switched` the number of other
    shortcuts that a swap turns on or off (not the targets), `clash_targets` the targets whose new key is looked
    at for other shortcuts that use it and `ignore` what is left out of those (the siblings that were on the key
    already). The dialog and the operator both ask this, so the preview and the result agree.
    """
    from types import SimpleNamespace

    swaps, held = _keymap_event_swap_plan(targets)
    rest = [number for number in range(len(targets)) if number not in swaps and number not in held]
    copies, blocked, kept = keymap_event_plan([targets[number] for number in rest], give_blocked)
    copies, blocked, kept = ({rest[position] for position in found} for found in (copies, blocked, kept))
    copies |= held
    kept |= held
    # A sibling that is turned on gets a key that other shortcuts may use, one that was on already adds nothing.
    clash_targets = [
        target for number, target in enumerate(targets)
        if (number not in kept and number not in swaps) or (number in swaps and swaps[number].on)
    ]
    ignore = {(_km_key(targets[number][0]), swap.sibling.id) for number, swap in swaps.items()}
    switched = sum(int(swap.on) + len(swap.off) for swap in swaps.values() if swap.acts)
    return SimpleNamespace(
        swaps=swaps, copies=copies, blocked=blocked, kept=kept, clash_targets=clash_targets, ignore=ignore,
        switched=switched,
    )


def keymap_event_apply_all(targets, plan):
    """
    Make the changes of `keymap_event_resolve`: the shortcuts that are not kept get their event, the swapped ones
    swap with their sibling (the target goes off and keeps the key it has). Returns how many targets changed.
    """
    changed = 0
    for number, (_km, kmi, event) in enumerate(targets):
        if number in plan.swaps:
            swap = plan.swaps[number]
            if swap.acts:
                changed += 1
                if swap.restore:
                    keymap_event_apply(swap.sibling, swap.restore)
                swap.sibling.active = True
                kmi.active = False
                for other in swap.off:
                    other.active = False
        elif number not in plan.kept and keymap_event_apply(kmi, event):
            changed += 1
    return changed


# Rows of the preview of the dialog that are listed before the rest is folded into a "and N more" line.
_SET_KEY_CLASHES_SHOWN = 6
# The list of the shortcuts: two columns of this many rows, more shortcuts than that are on pages.
_SET_KEY_ROWS_PER_COLUMN = 7
# The page of the list of the dialog (from 1), session state like the targets.
_set_key_page = 1


def _set_key_pages():
    """The number of pages of the list of the dialog."""
    # BFA - only the shortcuts that are still there are listed, a removed one must not leave an empty last page.
    session = keymap_set_key_targets(keep_missing=True)
    count = sum(1 for item in session[1] if item is not None) if session is not None else 0
    return max(1, -(-count // (2 * _SET_KEY_ROWS_PER_COLUMN)))


def keymap_set_key_page():
    """The page of the list of the dialog (from 1)."""
    return min(_set_key_page, _set_key_pages())


def keymap_set_key_page_set(page):
    """Set the page of the list of the dialog, it stays between the first page and the last one."""
    global _set_key_page
    _set_key_page = max(1, min(int(page), _set_key_pages()))


def _set_key_row_titles(rows, action_title):
    """
    The titles of the rows of the list. The title of a shortcut leaves out the setting that the name says
    already, so "(De)select All" is the title of Select All, Deselect All and Invert Selection alike. A title
    that most of the rows have is no help to tell them from each other: the name of the action is shown then.
    A list of shortcuts that were found by a search or a filter keeps the own title of each (#7155).
    """
    titles = [keymap_item_title(km, kmi) for _tick, km, kmi in rows]
    if keymap_set_key_own_titles():
        return titles
    counts = collections.Counter(titles)
    return [
        iface_(action_title) if counts[title] * 2 > len(titles) > 1 else title
        for title in titles
    ]


def draw_set_key_dialog(layout, op):
    """
    The body of the dialog of `preferences.keyitems_set_key`: the key to capture, the shortcuts that use the
    new key already, how many shortcuts change, and behind a toggle the list of them (`op.targets`: one
    item with a `use` setting each, in the order of `keymap_set_key_targets`).
    """
    ticks = op.targets
    session = keymap_set_key_targets(keep_missing=True)
    capture = keymap_capture_item(create=False)
    if op.session != _set_key_serial:
        layout.label(text="The shortcuts changed in the meantime, nothing was changed", icon='INFO')
        return
    if session is None or capture is None or len(session[1]) != len(ticks):
        layout.label(text="No shortcut to change", icon='INFO')
        return
    title, items = session
    # A shortcut that was removed since the dialog was opened is not listed.
    rows = [(tick, item[0], item[1]) for tick, item in zip(ticks, items) if item is not None]

    split = layout.split(factor=0.25)
    split.label(text="New Key")
    split.prop(capture, "type", text="", full_event=True)
    kept = ()
    changes = None
    already = 0
    if capture.type == 'NONE':
        sub = layout.row()
        sub.active = False
        if _set_key_action is not None and any(entry.mouse for entry in _set_key_action.entries):
            # BFA - the drag navigation is on mouse buttons (#7154).
            sub.label(text="Click the field, then press the new key or mouse button with its modifier keys "
                      "(for example Alt Middle Mouse)")
        else:
            sub.label(text="Click the field, then press the new key or key combination (for example Ctrl K)")
    elif keymap_set_key_rejects(capture):
        # BFA - the wheel and the buttons of a 3D mouse cannot be held down for a drag (#7154).
        layout.label(
            text=(
                "Orbit, Pan and Zoom need a key or mouse button that can be held down. "
                "The wheel and 3D mouse buttons cannot be used"
            ),
            icon='WARNING',
        )
        changes = 0
    else:
        captured = keymap_capture_event(capture)
        targets = [(km, kmi, keymap_event_for(kmi, captured)) for tick, km, kmi in rows if tick.use]
        # BFA - the shortcuts that would be removed as duplicates keep their key, and so do the ones that another
        # shortcut of the list would put on the same key in one editor unless asked, as `execute` does it (#7154).
        plan = keymap_event_resolve(targets, op.give_blocked)
        copies, blocked, kept = plan.copies, plan.blocked, plan.kept
        # BFA - only the shortcuts whose event really changes are counted, not the ones that have the key already.
        # A swap with a sibling of the navigation actions is a change.
        changes = sum(1 for swap in plan.swaps.values() if swap.acts) + sum(
            1 for number, (_km, kmi, event) in enumerate(targets)
            if number not in kept and number not in plan.swaps and keymap_event_changes(kmi, event)
        )
        already = sum(
            1 for number, (_km, kmi, event) in enumerate(targets)
            if number not in plan.swaps and not keymap_event_changes(kmi, event)
        )
        _draw_set_key_clashes(
            layout, plan.clash_targets, op, len(blocked),
            # BFA - "no other shortcut uses this key" is only said when it is true: something is ticked and the
            # key is not taken by a shortcut that would be removed as a duplicate (#7154).
            # BFA - nothing is judged when no shortcut changes: the key is the one they have (#7154).
            changes > 0 and not copies,
            plan.ignore,
        )
        if copies:
            layout.label(
                text=iface_(
                    "{:d} shortcuts keep their key: with the new key they would be removed as duplicates",
                ).format(len(copies)) if len(copies) > 1 else iface_(
                    "1 shortcut keeps its key: with the new key it would be removed as a duplicate",
                ),
                translate=False,
            )
        if plan.switched:
            # BFA - the shortcuts that a swap of a navigation action turns on or off besides the ones of the list.
            layout.label(
                text=iface_("{:d} other shortcuts of these editors will be turned on or off").format(plan.switched)
                if plan.switched > 1 else iface_("1 other shortcut of these editors will be turned on or off"),
                translate=False,
            )

    layout.separator()
    used = sum(1 for tick, _km, _kmi in rows if tick.use) if changes is None else changes
    layout.label(
        text=iface_("{:s}: {:d} of {:d} shortcuts will change").format(iface_(title), used, len(rows)),
        translate=False,
    )
    # BFA - the ticked shortcuts that have the new key already, they are not counted above (#7154).
    if already:
        layout.label(
            text=iface_("{:d} already have this key").format(already) if already > 1 else
            iface_("1 already has this key"),
            translate=False,
        )
    # BFA - the shortcuts that start unticked say why, else they look forgotten: the search found them but their
    # name lacks the searched text, or they use the mouse or are turned off. With the ticked ones and the ones
    # above that already have the key the numbers add up to the listed shortcuts (#7155).
    partial = sum(1 for tick, _km, _kmi in rows if tick.partial and not tick.use)
    if partial:
        if partial > 1:
            text = iface_(
                "{:d} shortcuts do not have the searched words as whole words in their name and are unticked"
            ).format(partial)
        else:
            text = iface_(
                "1 shortcut does not have the searched words as whole words in its name and is unticked"
            )
        layout.label(text=text, translate=False)
    held = sum(1 for tick, _km, _kmi in rows if tick.held and not tick.use)
    if held:
        layout.label(
            text=iface_("{:d} mouse or turned off shortcuts are unticked").format(held) if held > 1 else
            iface_("1 mouse or turned off shortcut is unticked"),
            translate=False,
        )
    is_open = op.show_shortcuts
    # An icon-only switch and a plain label, a switch with a text turns green while it is on.
    row = layout.row()
    row.prop(
        op,
        "show_shortcuts",
        text="",
        icon='DISCLOSURE_TRI_DOWN' if is_open else 'DISCLOSURE_TRI_RIGHT',
        emboss=False,
    )
    # BFA - singular form for an action with one shortcut.
    row.label(
        text=iface_("Show the {:d} shortcuts").format(len(rows)) if len(rows) != 1 else iface_("Show the shortcut"),
        translate=False,
    )
    if not is_open:
        return

    per_page = 2 * _SET_KEY_ROWS_PER_COLUMN
    first = 0
    if len(rows) > per_page:
        pages = _set_key_pages()
        page = keymap_set_key_page()
        first = (page - 1) * per_page
        row = layout.row()
        row.label(text=iface_("Shortcuts {:d} to {:d} of {:d}").format(
            first + 1, min(first + per_page, len(rows)), len(rows),
        ), translate=False)
        # The label stands in front of the field: inside it, it reads as the value.
        sub = row.row()
        sub.alignment = 'RIGHT'
        sub.label(text=iface_("Page {:d} of {:d}").format(page, pages), translate=False)
        field = sub.row()
        field.ui_units_x = 4
        field.prop(op, "page", text="")
    titles = _set_key_row_titles(rows, title)
    # Two columns for a long list, the dialog must fit in a small window.
    columns = 2 if len(rows) > _SET_KEY_ROWS_PER_COLUMN else 1
    grid = layout.grid_flow(row_major=True, columns=columns, even_columns=True, even_rows=False, align=True)
    for index in range(first, min(first + per_page, len(rows))):
        tick, km, kmi = rows[index]
        # A shortcut that is turned off does not work whatever its key is: dimmed, and it says so.
        active = tick.use and kmi.active
        split = grid.split(factor=0.42)
        row = split.row()
        row.prop(tick, "use", text="")
        sub = row.row()
        sub.active = active
        sub.label(text=km.name, icon=_keymap_icon(km), text_ctxt=i18n_contexts.id_windowmanager)
        split = split.split(factor=0.68)
        split.active = active
        split.label(text=titles[index], translate=False)
        sub = split.row()
        sub.alignment = 'RIGHT'
        key = kmi.to_string()
        sub.label(text=key if kmi.active else iface_("{:s} (off)").format(key), translate=False)


def _draw_set_key_clashes(layout, changing, op, blocked, say_none=True, ignore=()):
    """
    The shortcuts that already use the new key (the preview of the dialog), the safety part. `changing` are the
    shortcuts that really get the key (the same editor warning is made of these only), `blocked` how many
    shortcuts of the list would end up on the same key as another one in the same editor, `say_none` whether the
    line that says that nothing else uses the key may be drawn, `ignore` see `keymap_event_clashes`.
    """
    clashes = keymap_event_clashes(changing, ignore)
    others = {}
    for _number, km_other, kmi_other, certain, _other_wins in clashes:
        entry = others.setdefault((_km_key(km_other), kmi_other.id), [km_other, kmi_other, False])
        entry[2] = entry[2] or certain
    # BFA - the shortcuts that get the key and would then share it in one key map (#7154). Only these
    # count: a shortcut that keeps its key shares nothing, and a pair of different key maps is only a maybe (it
    # stays under the Conflicts filter), the header says that only one of them runs.
    inner = {}
    shared = keymap_event_shared(changing)
    for km_member, kmi_member, _event in changing:
        if (_km_key(km_member), kmi_member.id) in shared:
            inner[(_km_key(km_member), kmi_member.id)] = [km_member, kmi_member, True]
    # The line that says that nothing else uses the key is no help right above a line that offers to change more.
    if say_none and not others and not inner and not blocked:
        layout.label(text="No other shortcut uses this key", icon='CHECKMARK')
    if others:
        _draw_set_key_clash_block(layout, others, (
            iface_("Also used by {:d} other shortcuts").format(len(others)) if len(others) > 1 else
            iface_("Also used by 1 other shortcut")
        ))
    if blocked:
        # BFA - left-aligned checkbox, above the block below so that it does not move when ticked: the shortcuts
        # that would end up on the same key as another one keep their key unless this is ticked (#7154).
        row = layout.row()
        row.use_property_split = False
        row.prop(op, "give_blocked", text=(
            iface_("Also change the {:d} shortcuts that would end up on the same key in one editor").format(blocked)
            if blocked > 1 else
            iface_("Also change the 1 shortcut that would end up on the same key as another in one editor")
        ), translate=False)
    if inner:
        _draw_set_key_clash_block(layout, inner, (
            iface_(
                # BFA - the same words as the report: "of the list" and "in one editor", not "these" (#7154).
                "{:d} shortcuts of the list share this key in one editor: in each editor only one of them runs",
            ).format(len(inner))
        ))


def _draw_set_key_clash_block(layout, others, text):
    """A line of text and the first of the shortcuts under it, `others` is {key: [key map, item, certain]}."""
    layout.label(text=text, translate=False)
    grid = layout.grid_flow(row_major=True, columns=2, even_columns=True, even_rows=False, align=True)
    for km_other, kmi_other, certain in list(others.values())[:_SET_KEY_CLASHES_SHOWN]:
        split = grid.split(factor=0.5)
        split.label(text=km_other.name, icon='WARNING' if certain else 'INFO', text_ctxt=i18n_contexts.id_windowmanager)
        split.label(text=keymap_item_title(km_other, kmi_other), translate=False)
    if len(others) > _SET_KEY_CLASHES_SHOWN:
        layout.label(text=iface_("and {:d} more").format(len(others) - _SET_KEY_CLASHES_SHOWN), translate=False)


def _draw_shown_status(layout, shown):
    """The line above a list of exactly the shortcuts of one action. Returns the function that fills it."""
    layout.operator("preferences.keyitems_show", text="Show All Shortcuts").action_id = ""
    row = layout.row()

    def fill(count):
        row.label(text=iface_("Shortcuts of \"{:s}\": {:d}").format(iface_(shown[0]), count), translate=False)

    return fill


_quick_shortcuts_failed = False


def _draw_quick_shortcuts(context, layout):
    """The section "Quick Shortcuts": the common actions with their key, see `bl_keymap_utils.quick_shortcuts`."""
    from bl_keymap_utils import quick_shortcuts

    wm = context.window_manager
    is_open = wm.keymap_quick_shortcuts_open
    box = layout.box()
    row = box.row(align=True)
    # An icon-only switch and a plain label, like the box "Preferences" of the key config below: a switch with
    # a text turns green while it is on.
    row.prop(
        wm,
        "keymap_quick_shortcuts_open",
        text="",
        icon='DISCLOSURE_TRI_DOWN' if is_open else 'DISCLOSURE_TRI_RIGHT',
        emboss=False,
    )
    row.label(text="Quick Shortcuts")
    if not is_open:
        return

    resolved = quick_shortcuts.resolve(wm.keyconfigs.user)
    # Two columns in a narrow editor, three in a wide one.
    width = context.region.width / max(context.preferences.system.ui_scale, 0.1)
    columns = 3 if width >= 1000 else 2 if width >= 560 else 1
    for group_label, group in quick_shortcuts.GROUPS:
        col = box.column()
        col.label(text=group_label)
        grid = col.grid_flow(row_major=True, columns=columns, even_columns=True, even_rows=False, align=False)
        for action in group:
            summary = quick_shortcuts.summarize(resolved[action.id])
            split = grid.split(factor=0.55)
            split.label(text=action.label, icon=action.icon)
            row = split.row(align=True)
            if summary.text is None:
                row.enabled = False
                row.operator("preferences.quick_shortcut_change", text="None").action_id = action.id
                continue
            if summary.disabled:
                row.active = False
            op = row.operator(
                "preferences.quick_shortcut_change",
                text=iface_("Mixed") if summary.mixed else summary.text,
                translate=False,
            )
            op.action_id = action.id
            if summary.mixed:
                row.operator("preferences.keyitems_show", text="", icon='LONGDISPLAY').action_id = action.id
        # Empty cells fill the last row: a group of two or four would else get columns of its own width, and
        # the keys of the groups would not stand under each other.
        for _index in range(-len(group) % columns):
            grid.label(text="")
# BFA - end of Quick Shortcuts.


def draw_hierarchy(display_keymaps, layout):
    from bl_keymap_utils import keymap_hierarchy
    for entry in keymap_hierarchy.generate():
        draw_entry(display_keymaps, entry, layout)


def _draw_keymap_undo_redo(context, row):
    # BFA - Undo and Redo buttons in the top row of the Keymap editor (#7153), see `bl_keymap_utils.keymap_undo`.
    # `update` records the edits made since the last draw and never raises.
    from bl_keymap_utils import keymap_undo
    keymap_undo.update(context)
    rowsub = row.row(align=True)
    # Greyed out instead of left to the poll, the operators must stay available to catch Ctrl+Z (they report).
    sub = rowsub.row(align=True)
    sub.enabled = keymap_undo.can_undo()
    sub.operator("preferences.keymap_undo", text="", icon='UNDO')
    sub = rowsub.row(align=True)
    sub.enabled = keymap_undo.can_redo()
    sub.operator("preferences.keymap_redo", text="", icon='REDO')


def draw_keymaps(context, layout):
    from bl_keymap_utils.io import keyconfig_merge

    wm = context.window_manager
    kc_user = wm.keyconfigs.user
    kc_active = wm.keyconfigs.active
    spref = context.space_data

    # row.prop_search(wm.keyconfigs, "active", wm, "keyconfigs", text="Key Config")
    text = bpy.path.display_name(kc_active.name, has_ext=False)
    if not text:
        text = "Blender (default)"

    split = layout.split(factor=0.6)

    row = split.row()

    rowsub = row.row(align=True)

    rowsub.menu("USERPREF_MT_keyconfigs", text=text)
    rowsub.operator("wm.keyconfig_preset_add", text="", icon='ADD')
    rowsub.operator("wm.keyconfig_preset_remove", text="", icon='REMOVE')

    # BFA - Undo and Redo for the shortcut changes of this session (#7153), see `bl_keymap_utils.keymap_undo`.
    _draw_keymap_undo_redo(context, row)

    rowsub = split.row(align=True)
    rowsub.operator("preferences.keyconfig_import", text="Import...", icon='IMPORT')
    rowsub.operator("preferences.keyconfig_export", text="Export...", icon='EXPORT')

    row = layout.row()
    col = layout.column()
    col_quick = layout.column()  # BFA - the Quick Shortcuts section, below the preferences of the key config (#7154).

    # layout.context_pointer_set("keyconfig", wm.keyconfigs.active)
    # row.operator("preferences.keyconfig_remove", text="", icon='X')
    # rowsub = row.split(factor=row.property_split_factor, align=True) # bfa - turned off, puts the filter_type buttons underneath
    rowsub = layout.row(align=True)  # bfa - put the buttons for the filter_type prop in row

    # postpone drawing into rowsub, so we can set alert!

    layout.separator()
    display_keymaps = keyconfig_merge(kc_user, kc_user)
    filter_type = spref.filter_type
    filter_text = spref.filter_text.strip()
    # BFA - the add-on shortcuts filter lists the shortcuts like a search does (#7151).
    # Names are cleared too, they go stale after a language change or an add-on reload.
    global _in_keymap_editor
    _kmi_addon_index_cache.clear()
    _kmi_addon_name_cache.clear()
    filter_addons = wm.keymap_filter_addons
    # BFA - the conflicts are found again for every draw, since keys can change at any time (#7152).
    global _kmi_conflict_cache, _kmi_conflict_focus
    _kmi_conflict_cache = None
    _kmi_default_events_cache["signature"] = None
    filter_conflicts = wm.keymap_filter_conflicts
    if not filter_conflicts:
        _kmi_conflict_focus = None
    global _kmi_shown
    if filter_text or filter_addons or filter_conflicts:
        _kmi_shown = None  # BFA - a search or filter replaces the list of one action (#7154).
    elif _kmi_shown is not None and _kmi_shown_config != (kc_active.name, kc_active.as_pointer()):
        _kmi_shown = None  # BFA - the shortcuts of another key config are other ones (#7154).
    _in_keymap_editor = True
    try:
        if filter_text or filter_addons or filter_conflicts or _kmi_shown is not None:
            title_text = filter_text  # BFA - as typed, for the title of the dialog "Set Key for All Shown" (#7155).
            filter_text = filter_text.lower()
            ok = draw_filtered(
                display_keymaps, filter_type, filter_text, layout,
                filter_addons=filter_addons, filter_conflicts=filter_conflicts, title_text=title_text,
            )
        else:
            _kmi_listed_set("", None)  # BFA - nothing is listed here (#7155).
            draw_hierarchy(display_keymaps, layout)
            ok = True
    finally:
        _in_keymap_editor = False

    # go back and fill in rowsub
    # BFA - half of the row for the radio buttons, half for the search field and the Filters dropdown (#7151).
    rowsub = rowsub.split(factor=0.5, align=False)
    rowsubsub = rowsub.row(align=True)
    # bfa - radio buttons instead of dropdown, with an icon each like the Extensions type row (#7151). The enum has no
    # icons in RNA, so they are given here and the labels and their translations stay as they are.
    rowsubsub.prop_enum(spref, "filter_type", 'NAME', icon='SORTALPHA')
    rowsubsub.prop_enum(spref, "filter_type", 'KEY', icon='EVENT_SPACEKEY')
    rowsubsub = rowsub.row(align=True)
    # BFA - own row so the red alert colors only the search field, not the Filters button (#7151).
    searchrow = rowsubsub.row(align=True)
    if not ok:
        searchrow.alert = True
    search_placeholder = ""
    if spref.filter_type == 'NAME':
        search_placeholder = iface_("Search by Name")
    elif spref.filter_type == 'KEY':
        search_placeholder = iface_("Search by Key-Binding")
    searchrow.prop(spref, "filter_text", text="", icon='VIEWZOOM', placeholder=search_placeholder)
    # BFA - dropdown with the filters, only the icon while none is on, the names of the filters that are on
    # (#7151). To add a filter: add its property to `USERPREF_PT_keymap_filters` and a line to `active_filters`.
    active_filters = []
    if filter_addons:
        active_filters.append(iface_("Add-ons"))
    if filter_conflicts:  # BFA - name of the conflicts filter in the dropdown button (#7152).
        active_filters.append(iface_("Conflicts"))
    filterrow = rowsubsub.row(align=True)
    if active_filters:
        # Room for the names, else the button takes most of the search field.
        filterrow.ui_units_x = 5.0 if len(active_filters) == 1 else 9.0
    filterrow.popover(
        panel="USERPREF_PT_keymap_filters",
        text=", ".join(active_filters),
        translate=False,  # The names are translated above already.
        icon='FILTER',
    )

    if not (filter_text or filter_addons or filter_conflicts):  # BFA - also hidden by the shortcut filters.
        # BFA - the common actions with one key each (#7154). A failure here must not take the editor down.
        try:
            _draw_quick_shortcuts(context, col_quick)
        except Exception:
            global _quick_shortcuts_failed
            if not _quick_shortcuts_failed:
                _quick_shortcuts_failed = True
                import traceback
                traceback.print_exc()
        # When the keyconfig defines its own preferences.
        kc_prefs = kc_active.preferences
        if kc_prefs is not None:
            box = col.box()
            row = box.row(align=True)

            pref = context.preferences
            keymappref = pref.keymap
            show_ui_keyconfig = keymappref.show_ui_keyconfig
            row.prop(
                keymappref,
                "show_ui_keyconfig",
                text="",
                icon='DISCLOSURE_TRI_DOWN' if show_ui_keyconfig else 'DISCLOSURE_TRI_RIGHT',
                emboss=False,
            )
            row.label(text="Preferences")

            if show_ui_keyconfig:
                # Defined by user preset, may contain mistakes out of our control.
                try:
                    kc_prefs.draw(box)
                except Exception:
                    import traceback
                    traceback.print_exc()
            del box
        del kc_prefs
