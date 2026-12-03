# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - Bforartists only, there is no Blender counterpart.
# The table of the "Quick Shortcuts" panel of the Keymap editor (#7154).
#
# Common actions such as Move or Select All have one shortcut per editor and mode. This table lists them, and
# for each one the shortcuts of the key map that belong to it, so the panel can show one key and change it in
# every editor and mode at once.
#
# Why a table in a file of its own: it is Bforartists data, the upstream key map files stay untouched. And
# nothing of it is stored: a shortcut is found by its operator and the operator settings that tell variants
# apart (`object.select_all` with `action='SELECT'`), never by its key or by an identifier, so the table keeps
# working when the user changes keys or loads another preset. Changing a key writes ordinary key map item
# edits, a key map exported afterwards is a plain customised key map that Blender loads like any other.
#
# After a Blender merge run `tools/utils/bforartists_quick_shortcuts_check.py`: it reports the entries that
# match nothing any more (an operator that was renamed or removed upstream).

import collections
import fnmatch

import bpy

__all__ = (
    "GROUPS",
    "action_find",
    "actions",
    "event_of",
    "resolve",
    "stale_entries",
    "summarize",
)

# `keymaps`: names of the key maps to look in, None for every key map. `skip`: names of key maps to leave out.
# `value`: the event value of the shortcut, so the double click or the release of the same key is not matched.
# `settings`: ((name, value), ...), the operator settings the shortcut must have, as it reads them (a setting
# that is not set reads as its default). Only keyboard shortcuts are matched, the buttons of a 3D mouse and the
# gestures of the tools are not "the key" of an action.
Entry = collections.namedtuple("Entry", ("idname", "keymaps", "skip", "value", "settings"))
Action = collections.namedtuple("Action", ("id", "label", "icon", "entries"))
Summary = collections.namedtuple("Summary", ("text", "mixed", "count", "disabled"))


def _entry(idname, keymaps=None, skip=(), value='PRESS', **settings):
    """An entry of an action. `idname` may have `*` in it: `*.select_all` is every operator of that name."""
    return Entry(idname, keymaps, tuple(skip), value, tuple(sorted(settings.items())))


def _tool(name):
    """Pressing the key switches to a tool, in every mode that has one."""
    return _entry("wm.tool_set_by_id", name=name)


# Groups of actions, a short list on purpose: the actions that are the same shortcut in every editor and mode.
# Not in it on purpose: what differs by editor on purpose (Move on the keys of the old transforms in the 3D
# viewport: Ctrl W, Ctrl E, Ctrl R), text editing (Copy and Paste in the text editors), the keys with a few
# keys per action (the 3D mouse), and everything that has one shortcut only (add it when it is wanted).
# The id of an action is its name in the code, keep it when the label is changed.
GROUPS = (
    ("Selection", (
        Action("select_all", "Select All", 'SELECT_ALL', (
            _entry("*select_all", action='SELECT'),
            _entry("clip.graph_select_all_markers", action='SELECT'),
        )),
        Action("select_none", "Deselect All", 'SELECT_NONE', (
            _entry("*select_all", action='DESELECT'),
            _entry("clip.graph_select_all_markers", action='DESELECT'),
        )),
        Action("select_invert", "Invert Selection", 'INVERSE', (
            _entry("*select_all", action='INVERT'),
            _entry("clip.graph_select_all_markers", action='INVERT'),
        )),
        Action("select_box", "Box Select", 'BORDER_RECT', (
            _entry("wm.tool_set_by_id", skip=("3D View",), name="builtin.select_box"),
            _entry("*.select_box", skip=("Sequencer",)),
            _entry("anim.channels_select_box"),
            _entry("clip.graph_select_box"),
        )),
        Action("select_circle", "Circle Select", 'CIRCLE_SELECT', (
            _tool("builtin.select_circle"),
            _entry("*.select_circle"),
        )),
        Action("select_more", "Select More", 'SELECTMORE', (
            _entry("*select_more"),
        )),
        Action("select_less", "Select Less", 'SELECTLESS', (
            _entry("*select_less"),
        )),
    )),
    ("Transform", (
        Action("move", "Move", 'TRANSFORM_MOVE', (
            _tool("builtin.move"),
            _entry("transform.translate", skip=("3D View",)),
            _entry("transform.transform", mode='TIME_TRANSLATE'),
            _entry("transform.transform", mode='TRANSLATION'),
            _entry("transform.seq_slide"),
            _entry("marker.move"),
            _entry("node.translate_attach"),
        )),
        Action("rotate", "Rotate", 'TRANSFORM_ROTATE', (
            _tool("builtin.rotate"),
            _entry("transform.rotate", skip=("3D View",)),
        )),
        Action("scale", "Scale", 'TRANSFORM_SCALE', (
            _tool("builtin.scale"),
            _entry("transform.resize", skip=("3D View",)),
            _entry("transform.transform", mode='TIME_SCALE'),
        )),
    )),
    ("Edit", (
        Action("delete", "Delete", 'DELETE', (
            _entry("object.delete"),
            _entry("mesh.dissolve_contextual_bfa"),
            _entry("grease_pencil.dissolve"),
            _entry("wm.call_menu", keymaps=("Curve",), name="VIEW3D_MT_edit_curve_delete"),
            _entry("armature.delete"),
            _entry("mball.delete_metaelems"),
            _entry("particle.delete"),
            _entry("pointcloud.delete"),
            _entry("action.delete"),
            _entry("graph.delete"),
            _entry("nla.delete"),
            _entry("node.delete"),
            _entry("sequencer.delete"),
            _entry("outliner.delete"),
            _entry("mask.delete"),
            _entry("marker.delete"),
            _entry("clip.delete_track"),
            _entry("paintcurve.delete_point"),
            _entry("file.delete"),
            _entry("anim.channels_delete"),
            _entry("nla.tracks_delete"),
            _entry("clip.graph_delete_curve"),
            _entry("info.report_delete"),
        )),
        Action("duplicate", "Duplicate", 'DUPLICATE', (
            _entry("*.duplicate_move"),
            _entry("sequencer.preview_duplicate_move"),
            _entry("object.duplicate", keymaps=("Outliner",), linked=False),
            _entry("nla.duplicate", linked=False),
            _entry("marker.duplicate"),
        )),
        Action("copy", "Copy", 'COPYDOWN', (
            _entry("*.copy", skip=("Text", "Console")),
            _entry("view3d.copybuffer"),
            _entry("node.clipboard_copy"),
            _entry("outliner.id_copy"),
            _entry("mask.copy_splines"),
            _entry("clip.copy_tracks"),
        )),
        Action("paste", "Paste", 'PASTEDOWN', (
            _entry("*.paste", flipped=False),
            _entry("grease_pencil.paste", paste_back=False),
            _entry("sequencer.paste"),
            _entry("view3d.pastebuffer"),
            _entry("node.clipboard_paste"),
            _entry("outliner.id_paste"),
            _entry("mask.paste_splines"),
            _entry("clip.paste_tracks"),
        )),
    )),
    ("Visibility", (
        Action("hide", "Hide", 'HIDE_ON', (
            _entry("*.hide", unselected=False),
            _entry("object.hide_view_set", unselected=False),
            _entry("mask.hide_view_set", unselected=False),
            _entry("mball.hide_metaelems", unselected=False),
            _entry("clip.hide_tracks", unselected=False),
            _entry("paint.face_select_hide", unselected=False),
            _entry("grease_pencil.layer_hide", unselected=False),
            _entry("outliner.hide"),
            _entry("node.hide_toggle"),
            _entry("sequencer.mute", unselected=False),
        )),
        Action("hide_unselected", "Hide Unselected", 'HIDE_UNSELECTED', (
            _entry("*.hide", unselected=True),
            _entry("object.hide_view_set", unselected=True),
            _entry("mask.hide_view_set", unselected=True),
            _entry("mball.hide_metaelems", unselected=True),
            _entry("clip.hide_tracks", unselected=True),
            _entry("paint.face_select_hide", unselected=True),
            _entry("grease_pencil.layer_hide", unselected=True),
            _entry("sequencer.mute", unselected=True),
        )),
        Action("reveal", "Reveal Hidden", 'HIDE_OFF', (
            _entry("*.reveal"),
            _entry("object.hide_view_clear"),
            _entry("mask.hide_view_clear"),
            _entry("mball.reveal_metaelems"),
            _entry("clip.hide_tracks_clear"),
            _entry("paint.face_select_reveal"),
            _entry("grease_pencil.layer_reveal"),
            _entry("outliner.unhide_all"),
            _entry("sequencer.unmute", unselected=False),
        )),
    )),
    ("View", (
        Action("frame_selected", "Frame Selected", 'VIEW_SELECTED', (
            _entry("*.view_selected", use_all_regions=False),
            _entry("*.view_selected", skip=("3D View",)),
            _entry("anim.channels_view_selected"),
        )),
        Action("frame_all", "Frame All", 'VIEWALL', (
            _entry("*.view_all", fit_view=False),
            _entry("view3d.view_all", center=False, use_all_regions=False),
            _entry("clip.dopesheet_view_all"),
            _entry("clip.graph_view_all"),
            _entry("sequencer.view_all_preview"),
        )),
    )),
    ("General", (
        Action("undo", "Undo", 'UNDO', (
            _entry("ed.undo"),
            _entry("preferences.keymap_undo"),
        )),
        Action("redo", "Redo", 'REDO', (
            _entry("ed.redo"),
            _entry("preferences.keymap_redo"),
        )),
        Action("search", "Search", 'SEARCH_MENU', (
            _entry("wm.search_menu"),
        )),
    )),
)


def actions():
    """Every action, in the order of the groups."""
    return [action for _label, group in GROUPS for action in group]


def action_find(action_id):
    """The action with this id, None when there is none."""
    for action in actions():
        if action.id == action_id:
            return action
    return None


def event_of(kmi):
    """The whole event of a shortcut as one value, to tell if two shortcuts have the same key."""
    return (
        kmi.type, kmi.value, kmi.shift, kmi.ctrl, kmi.alt, kmi.oskey, getattr(kmi, "hyper", 0), kmi.any,
        kmi.key_modifier, kmi.direction if kmi.value == 'CLICK_DRAG' else 'ANY',
    )


def _index(kc):
    """{operator idname: [(key map, item), ...]} of the keyboard shortcuts of a key config."""
    index = {}
    for km in kc.keymaps:
        if km.is_modal:
            continue
        for kmi in km.keymap_items:
            if kmi.map_type == 'KEYBOARD':
                index.setdefault(kmi.idname, []).append((km, kmi))
    return index


def _entry_matches(entry, index, names_cache):
    """The (key map, item) of the index that belong to the entry, in key map order."""
    if "*" in entry.idname:
        names = names_cache.get(entry.idname)
        if names is None:
            names = names_cache[entry.idname] = fnmatch.filter(index, entry.idname)
    else:
        names = (entry.idname,)

    found = []
    for name in names:
        for km, kmi in index.get(name, ()):
            if entry.keymaps is not None and km.name not in entry.keymaps:
                continue
            if km.name in entry.skip or kmi.value != entry.value:
                continue
            if entry.settings:
                properties = kmi.properties
                if properties is None:
                    continue
                for setting, expected in entry.settings:
                    try:
                        if getattr(properties, setting) != expected:
                            break
                    except AttributeError:
                        # The operator has no such setting: it is not this variant.
                        break
                else:
                    found.append((km, kmi))
                continue
            found.append((km, kmi))
    return found


def resolve(kc, which=None):
    """
    {action id: [(key map, item), ...]} of the shortcuts of the key config `kc` (the user key config of the
    Keymap editor) that belong to each action, `which` is a list of actions, None for all. The same shortcut
    is listed once, inactive ones too.
    """
    index = _index(kc)
    names_cache = {}
    result = {}
    for action in (actions() if which is None else which):
        seen = set()
        items = []
        for entry in action.entries:
            for km, kmi in _entry_matches(entry, index, names_cache):
                key = (km.name, km.space_type, km.region_type, kmi.id)
                if key not in seen:
                    seen.add(key)
                    items.append((km, kmi))
        result[action.id] = items
    return result


def summarize(items):
    """
    What the panel shows for the shortcuts of an action: `text` is the key, "Mixed" when the active shortcuts
    do not all have the same key, None when there is no shortcut to show. `count` is the number of shortcuts
    and `disabled` that all of them are turned off.
    """
    active = [kmi for _km, kmi in items if kmi.active]
    if not items:
        return Summary(None, False, 0, False)
    if not active:
        return Summary(items[0][1].to_string(), False, len(items), True)
    first = event_of(active[0])
    if any(event_of(kmi) != first for kmi in active[1:]):
        return Summary("Mixed", True, len(items), False)
    return Summary(active[0].to_string(), False, len(items), False)


def stale_entries(kc):
    """[(action, entry), ...]: the entries that match no shortcut of the key config `kc`."""
    index = _index(kc)
    names_cache = {}
    stale = []
    for action in actions():
        for entry in action.entries:
            if not _entry_matches(entry, index, names_cache):
                stale.append((action, entry))
    return stale
