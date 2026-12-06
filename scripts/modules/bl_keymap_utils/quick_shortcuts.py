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
# match nothing any more, the operators of the table that do not exist (renamed or removed upstream) and the
# actions that lost or gained shortcuts (the number of each action in the Bforartists key map is in the table).

import collections

import bpy

__all__ = (
    "GROUPS",
    "MOUSE_BUTTONS",
    "action_find",
    "actions",
    "event_of",
    "mouse_only_rejected",
    "resolve",
    "siblings",
    "count_mismatches",
    "stale_entries",
    "summarize",
    "unregistered_operators",
)

# `keymaps`: names of the key maps to look in, None for every key map. `skip`: names of key maps to leave out.
# `value`: the event value of the shortcut, so the double click or the release of the same key is not matched.
# `settings`: ((name, value), ...), the operator settings the shortcut must have, as it reads them (a setting
# that is not set reads as its default). Only keyboard shortcuts are matched, the buttons of a 3D mouse and the
# gestures of the tools are not "the key" of an action. The exception is an entry with `mouse` set (the drag
# navigation of the viewports): it matches the shortcuts that have a real mouse button (`MOUSE_BUTTONS`) and no
# keyboard key. Never the wheel, the trackpad, the 3D mouse (NDOF) or the mouse move, so they stay out of the
# action and are never touched. A shortcut is tested by the event it has in the key
# config the user key map is made from, not by the one it has now: when the user gives a shortcut a mouse
# button it stays in its action (and shows "Mixed" when the others keep their key).
# `count` of an action: the number of shortcuts it has in the Bforartists key map, see `stale_entries`.
# `types`: the event types (keys) the shortcut may have, None for any, and `plain`: it has no modifier key
# (Shift, Ctrl, Alt, OS key). For the operators that have a second shortcut that is not the action: the Numpad
# period next to the period, Ctrl Delete next to Delete.
# A mouse entry has "siblings": its shortcuts (the same operator and settings) in one key map, the Bforartists key
# map pans on the middle mouse and on Shift middle mouse. One sibling per key map is the action (`_choose`: of the
# active ones the one with the fewest modifier keys, the first of them on a tie), the others are alternatives that
# are not shown. To give the action a key that a sibling has already, the panel makes that sibling the active one
# and turns the other off (`siblings`), so no two shortcuts of a key map end up on the same key.
Entry = collections.namedtuple(
    "Entry", ("idname", "keymaps", "skip", "value", "settings", "types", "plain", "mouse"),
)
Action = collections.namedtuple("Action", ("id", "label", "icon", "entries", "count"), defaults=(None,))
Summary = collections.namedtuple("Summary", ("text", "mixed", "count", "disabled"))


# The real mouse buttons: what the drag navigation (orbit, pan, zoom) can have as "the key". Not the wheel, the
# trackpad, the 3D mouse and the mouse move.
MOUSE_BUTTONS = (
    'LEFTMOUSE', 'MIDDLEMOUSE', 'RIGHTMOUSE', 'BUTTON4MOUSE', 'BUTTON5MOUSE', 'BUTTON6MOUSE', 'BUTTON7MOUSE',
)


def _entry(
    idname, keymaps=None, skip=(), value='PRESS', types=None, plain=False, mouse=False, **settings,
):
    """An entry of an action: the operator `idname` (always the whole name, there are no wildcards)."""
    return Entry(idname, keymaps, tuple(skip), value, tuple(sorted(settings.items())), types, plain, mouse)


def _entries(idnames, **kwargs):
    """The entries of several operators that have the same settings."""
    return tuple(_entry(idname, **kwargs) for idname in idnames)


def _tool(name):
    """Pressing the key switches to a tool, in every mode that has one."""
    return _entry("wm.tool_set_by_id", name=name)


# Every operator is named, on purpose: a pattern would take in the operators of add-ons and the ones that
# Blender adds later, and a gap (an operator that is not in the list) is found by the check script.
# The operators of "select all" in the editors that select things. Left out: text editing (the text editor,
# the console, the text of a strip), what is not a selection of the user (the 3D text).
_SELECT_ALL = (
    "action.select_all", "anim.channels_select_all", "armature.select_all", "clip.select_all",
    "curve.select_all", "curves.select_all", "file.select_all", "graph.select_all",
    "grease_pencil.select_all", "info.select_all", "lattice.select_all", "marker.select_all",
    "mask.select_all", "mball.select_all", "mesh.select_all", "nla.select_all", "node.select_all",
    "object.select_all", "outliner.select_all", "paint.face_select_all", "paint.vert_select_all",
    "particle.select_all", "pointcloud.select_all", "pose.select_all", "sequencer.select_all",
    "uv.select_all", "clip.graph_select_all_markers",
)
# Not in "Deselect All": "anim.channels_select_all" (the shortcut of the Animation Channels has no action, it
# toggles).
_SELECT_NONE = tuple(idname for idname in _SELECT_ALL if idname != "anim.channels_select_all")
_SELECT_MORE = (
    "action.select_more", "armature.select_more", "curve.select_more", "graph.select_more",
    "grease_pencil.select_more", "lattice.select_more", "mask.select_more", "mesh.select_more",
    "paint.face_select_more", "paint.vert_select_more", "particle.select_more", "sequencer.select_more",
    "uv.select_more",
)
_SELECT_LESS = tuple(idname.replace("_more", "_less") for idname in _SELECT_MORE)
# The key of the action Delete, not the X key of the Blender key map nor the variants with a modifier key
# (Ctrl X and Ctrl Delete dissolve instead of deleting).
_DELETE_KEYS = ('DEL', 'BACK_SPACE')
_HIDE = (
    "armature.hide", "curve.hide", "graph.hide", "mesh.hide", "particle.hide", "pose.hide", "uv.hide",
    "object.hide_view_set", "mask.hide_view_set", "mball.hide_metaelems", "clip.hide_tracks",
    "paint.face_select_hide", "grease_pencil.layer_hide",
)


# Groups of actions, a short list on purpose: the actions that are the same shortcut in every editor and mode.
# Not in it on purpose: what differs by editor on purpose (Move on the keys of the old transforms in the 3D
# viewport: Ctrl W, Ctrl E, Ctrl R), text editing (Copy and Paste in the text editors), the keys with a few
# keys per action (the 3D mouse), and everything that has one shortcut only (add it when it is wanted).
# A shortcut belongs to an action only when a user would call it that action: the delete of a file is not
# "Delete" of the editors.
# The id of an action is its name in the code, keep it when the label is changed.
GROUPS = (
    ("Selection", (
        Action("select_all", "Select All", 'SELECT_ALL', (
            *_entries(_SELECT_ALL, action='SELECT'),
        ), count=29),
        Action("select_none", "Deselect All", 'SELECT_NONE', (
            *_entries(_SELECT_NONE, action='DESELECT'),
        ), count=28),
        Action("select_invert", "Invert Selection", 'INVERSE', (
            *_entries(_SELECT_ALL, action='INVERT'),
        ), count=29),
        Action("select_box", "Box Select", 'BORDER_RECT', (
            _entry("wm.tool_set_by_id", skip=("3D View",), name="builtin.select_box"),
            *_entries((
                "clip.select_box", "file.select_box", "info.select_box", "marker.select_box",
                "mask.select_box", "outliner.select_box", "view3d.select_box", "anim.channels_select_box",
                "clip.graph_select_box",
            )),
            # BFA - the variant on Alt B (`axis_range`) is Box Select (Axis Range), another action (#7154).
            *_entries(("action.select_box", "graph.select_box", "nla.select_box"), axis_range=False),
        ), count=28),
        Action("select_circle", "Circle Select", 'CIRCLE_SELECT', (
            _tool("builtin.select_circle"),
            *_entries((
                "action.select_circle", "clip.select_circle", "graph.select_circle", "mask.select_circle",
                "view3d.select_circle",
            )),
        ), count=21),
        Action("select_more", "Select More", 'SELECTMORE', (
            *_entries(_SELECT_MORE),
        ), count=14),
        Action("select_less", "Select Less", 'SELECTLESS', (
            *_entries(_SELECT_LESS),
        ), count=14),
    )),
    ("Transform", (
        Action("move", "Move", 'TRANSFORM_MOVE', (
            _tool("builtin.move"),
            # BFA - the Preview has Move with `translate_origin` on Ctrl Period, another action (#7154).
            _entry("transform.translate", skip=("3D View",), translate_origin=False),
            _entry("transform.transform", mode='TIME_TRANSLATE'),
            _entry("transform.transform", mode='TRANSLATION'),
            _entry("transform.seq_slide"),
            _entry("marker.move"),
            _entry("node.translate_attach"),
        ), count=24),
        Action("rotate", "Rotate", 'TRANSFORM_ROTATE', (
            _tool("builtin.rotate"),
            _entry("transform.rotate", skip=("3D View",)),
        ), count=19),
        Action("scale", "Scale", 'TRANSFORM_SCALE', (
            _tool("builtin.scale"),
            _entry("transform.resize", skip=("3D View",)),
            _entry("transform.transform", mode='TIME_SCALE'),
        ), count=21),
    )),
    ("Edit", (
        # The delete of the shortcut "Delete" (the key menu of the curve and the dissolve of the mesh included).
        # Not in it: the delete of files, reports, NLA tracks and clip curves, and the variants of other keys.
        Action("delete", "Delete", 'DELETE', (
            *_entries((
                "mesh.dissolve_contextual_bfa", "grease_pencil.dissolve", "armature.delete",
                "mball.delete_metaelems", "particle.delete", "pointcloud.delete", "action.delete",
                "graph.delete", "nla.delete", "node.delete", "sequencer.delete", "sequencer.retiming_key_delete",
                "outliner.delete", "mask.delete", "marker.delete", "clip.delete_track", "paintcurve.delete_point",
                "anim.channels_delete",
            ), types=_DELETE_KEYS, plain=True),
            _entry("object.delete", types=_DELETE_KEYS, plain=True, use_global=False),
            _entry(
                "wm.call_menu", keymaps=("Curve",), types=_DELETE_KEYS, plain=True, name="VIEW3D_MT_edit_curve_delete",
            ),
        ), count=22),
        Action("duplicate", "Duplicate", 'DUPLICATE', (
            *_entries((
                "action.duplicate_move", "armature.duplicate_move", "curve.duplicate_move",
                "graph.duplicate_move", "grease_pencil.duplicate_move", "mask.duplicate_move",
                "mball.duplicate_move", "mesh.duplicate_move", "node.duplicate_move",
                "object.duplicate_move", "pointcloud.duplicate_move", "sequencer.duplicate_move",
                "sequencer.preview_duplicate_move", "marker.duplicate",
            )),
            _entry("object.duplicate", keymaps=("Outliner",), linked=False),
            _entry("nla.duplicate", linked=False),
        ), count=16),
        Action("copy", "Copy", 'COPYDOWN', (
            *_entries((
                "action.copy", "graph.copy", "grease_pencil.copy", "pose.copy", "sequencer.copy",
                "view3d.copybuffer", "node.clipboard_copy", "outliner.id_copy", "mask.copy_splines",
                "clip.copy_tracks",
            )),
        ), count=10),
        Action("paste", "Paste", 'PASTEDOWN', (
            *_entries(("action.paste", "graph.paste", "pose.paste"), flipped=False),
            _entry("grease_pencil.paste", paste_back=False),
            # BFA - `keep_offset` (Shift Ctrl V) pastes at the original place, another action (#7154).
            _entry("sequencer.paste", keep_offset=False),
            *_entries((
                "view3d.pastebuffer", "node.clipboard_paste", "outliner.id_paste",
                "mask.paste_splines", "clip.paste_tracks",
            )),
        ), count=10),
    )),
    ("Visibility", (
        Action("hide", "Hide", 'HIDE_ON', (
            *_entries(_HIDE, unselected=False),
            _entry("outliner.hide", plain=True),
            _entry("sculpt.face_set_change_visibility", mode='HIDE_ACTIVE'),
        ), count=17),
        Action("hide_unselected", "Hide Unselected", 'HIDE_UNSELECTED', (
            *_entries(_HIDE, unselected=True),
            # Shift H of the Sculpt mode: show only the active face set.
            _entry("sculpt.face_set_change_visibility", mode='TOGGLE'),
        ), count=16),
        Action("reveal", "Reveal Hidden", 'HIDE_OFF', (
            *_entries((
                "armature.reveal", "curve.reveal", "graph.reveal", "mesh.reveal", "particle.reveal",
                "pose.reveal", "uv.reveal", "object.hide_view_clear", "mask.hide_view_clear",
                "mball.reveal_metaelems", "clip.hide_tracks_clear", "grease_pencil.layer_reveal", "outliner.unhide_all",
            )),
            _entry("paint.hide_show_all", keymaps=("Sculpt",), action='SHOW'),
        ), count=16),
    )),
    ("View", (
        Action("frame_selected", "Frame Selected", 'VIEW_SELECTED', (
            _entry("view3d.view_selected", use_all_regions=False),
            *_entries((
                "action.view_selected", "clip.view_selected", "file.view_selected", "graph.view_selected",
                "image.view_selected", "nla.view_selected", "node.view_selected", "sequencer.view_selected",
                "anim.channels_view_selected",
            )),
            # Not the Numpad period (and the mouse button) of the Outliner, a second shortcut of the same action.
            _entry("outliner.show_active", types=('F', 'PERIOD')),
        ), count=13),
        Action("frame_all", "Frame All", 'VIEWALL', (
            *_entries(("image.view_all", "clip.view_all"), fit_view=False),
            _entry("view3d.view_all", center=False, use_all_regions=False),
            *_entries((
                "graph.view_all", "node.view_all", "action.view_all", "nla.view_all", "sequencer.view_all",
                "clip.dopesheet_view_all", "clip.graph_view_all", "sequencer.view_all_preview",
            )),
        ), count=11),
    )),
    # The drag navigation of the viewports, the same mouse button and modifier keys in every editor that has it.
    # Not in it on purpose: the wheel and the trackpad (zoom, pan), the 3D mouse, the keys that step the view
    # (numpad), Dolly, and the second shortcut of an editor that does the same (Shift middle mouse pans too).
    ("Navigation", (
        # Only the 3D viewport has an orbit. The Bforartists key map has a second one on a right mouse drag,
        # it is a drag and not a press, so it stays as it is.
        Action("orbit", "Orbit View", 'ORBIT_RIGHT', (
            _entry("view3d.rotate", mouse=True, types=MOUSE_BUTTONS),
        ), count=1),
        # The Shift middle mouse of the Bforartists key map (the same in every editor) is a second pan: the
        # shortcut with the fewest modifier keys is the action, see the siblings above.
        Action("pan", "Pan View", 'VIEW_PAN', (
            *_entries((
                "view3d.move", "view2d.pan", "image.view_pan", "clip.view_pan",
            ), mouse=True, types=MOUSE_BUTTONS),
        ), count=5),
        Action("zoom", "Zoom View", 'VIEW_ZOOM', (
            *_entries((
                "view3d.zoom", "view2d.zoom", "image.view_zoom", "clip.view_zoom",
            ), mouse=True, types=MOUSE_BUTTONS),
        ), count=5),
    )),
    ("General", (
        Action("undo", "Undo", 'UNDO', (
            _entry("ed.undo"),
            _entry("preferences.keymap_undo"),
            _entry("asset.catalog_undo"),
        ), count=4),
        Action("redo", "Redo", 'REDO', (
            _entry("ed.redo"),
            _entry("preferences.keymap_redo"),
            _entry("asset.catalog_redo"),
        ), count=4),
        Action("search", "Search", 'SEARCH_MENU', (
            _entry("wm.search_menu"),
        ), count=1),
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
    """
    {operator idname: [(key map, item, type, value, modifiers, is_mouse), ...]} of the keyboard and mouse shortcuts
    of a key config. A shortcut is a keyboard or a mouse shortcut and has its value by the event it has in the
    key config the user key map is made from, so one that the user gave a mouse button or another value stays
    with its action. `type`, `value`, `modifiers` (the number of modifier keys) and `is_mouse` are the ones of that
    event.
    """
    from rna_keymap_ui import keymap_default_events

    index = {}
    for km in kc.keymaps:
        if km.is_modal:
            continue
        defaults = None
        for kmi in km.keymap_items:
            map_type = kmi.map_type
            kmi_type = kmi.type
            value = kmi.value
            modifiers = sum(1 for flag in (kmi.shift, kmi.ctrl, kmi.alt, kmi.oskey, getattr(kmi, "hyper", 0)) if flag)
            if not kmi.is_user_defined:
                if defaults is None:
                    defaults = keymap_default_events(km)
                entry = defaults.get(kmi.id)
                # An item that is not there (or is another operator there) is judged by what it is now.
                if entry is not None and entry[0] == kmi.idname:
                    map_type, kmi_type, value = entry[1][:3]
                    modifiers = sum(1 for flag in entry[1][3:7] if flag)
            # The wheel, the trackpad and the 3D mouse are in the index too, `_entry_matches` leaves them out.
            if map_type in {'KEYBOARD', 'MOUSE'}:
                index.setdefault(kmi.idname, []).append((km, kmi, kmi_type, value, modifiers, map_type == 'MOUSE'))
    return index


def _entry_candidates(entry, index):
    """[(key map, item, modifiers), ...] of the index that fit the entry, in key map order."""
    found = []
    for km, kmi, kmi_type, value, modifiers, is_mouse in index.get(entry.idname, ()):
        # A keyboard entry takes keys only, a mouse entry the real mouse buttons only.
        if entry.mouse != is_mouse or (is_mouse and kmi_type not in MOUSE_BUTTONS):
            continue
        # A mouse shortcut that the user added is never part of an action: it is not swapped, chosen or turned off.
        if entry.mouse and kmi.is_user_defined:
            continue
        if entry.keymaps is not None and km.name not in entry.keymaps:
            continue
        if km.name in entry.skip or value != entry.value:
            continue
        if entry.types is not None and kmi_type not in entry.types:
            continue
        if entry.plain and modifiers:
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
                found.append((km, kmi, modifiers))
            continue
        found.append((km, kmi, modifiers))
    return found


def _km_id(km):
    return (km.name, km.space_type, km.region_type)


def _rank(group):
    """[(item, rank), ...]: the order of `_choose`, lower is better. The rank is (modifiers, place in the key map)."""
    return [(item, (item[2], place)) for place, item in enumerate(group)]


def _choose(group):
    """
    The sibling that is the action of a key map: of the active ones the one with the fewest modifier keys, the
    first in the key map on a tie, so there is always exactly one. When none is active the first of all by the
    same order (the row then shows as turned off).
    """
    ranked = _rank(group)
    pool = [pair for pair in ranked if pair[0][1].active] or ranked
    return min(pool, key=lambda pair: pair[1])[0]


def _entry_groups(entry, index):
    """{key map id: [(key map, item, modifiers), ...]} of the candidates of a mouse entry."""
    groups = {}
    for item in _entry_candidates(entry, index):
        groups.setdefault(_km_id(item[0]), []).append(item)
    return groups


def _entry_matches(entry, index):
    """The (key map, item) of the index that belong to the entry, in key map order."""
    if not entry.mouse:
        return [(km, kmi) for km, kmi, _modifiers in _entry_candidates(entry, index)]
    return [(km, kmi) for km, kmi, _modifiers in (_choose(group) for group in _entry_groups(entry, index).values())]


def siblings(kc, action):
    """
    {(key map id, item id of the action's shortcut): [(other item, rank), ...]} for the mouse entries of the
    action, the other items of its key map and entry. Key map id is (name, space type, region type), the rank
    orders the siblings as `_choose` does (lower first).
    """
    index = _index(kc)
    result = {}
    for entry in action.entries:
        if not entry.mouse:
            continue
        for group in _entry_groups(entry, index).values():
            km, chosen, _modifiers = _choose(group)
            result[(_km_id(km), chosen.id)] = [
                (item[1], rank) for item, rank in _rank(group) if item[1].id != chosen.id
            ]
    return result


def resolve(kc, which=None):
    """
    {action id: [(key map, item), ...]} of the shortcuts of the key config `kc` (the user key config of the
    Keymap editor) that belong to each action, `which` is a list of actions, None for all. The same shortcut
    is listed once, inactive ones too.
    """
    index = _index(kc)
    result = {}
    for action in (actions() if which is None else which):
        seen = set()
        items = []
        for entry in action.entries:
            for km, kmi in _entry_matches(entry, index):
                key = (km.name, km.space_type, km.region_type, kmi.id)
                if key not in seen:
                    seen.add(key)
                    items.append((km, kmi))
        result[action.id] = items
    return result


def mouse_only_rejected(action, capture):
    """
    Whether the key captured for the action cannot be its key: a drag navigation starts on a key or a real mouse
    button, the wheel and the buttons of a 3D mouse do not drag. Always False for the other actions.
    """
    if not any(entry.mouse for entry in action.entries):
        return False
    return capture.map_type == 'NDOF' or (capture.map_type == 'MOUSE' and capture.type not in MOUSE_BUTTONS)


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
    stale = []
    for action in actions():
        for entry in action.entries:
            if not _entry_matches(entry, index):
                stale.append((action, entry))
    return stale


def unregistered_operators(also_known=()):
    """
    [(action, entry), ...]: the entries named in the table whose operator is not registered. `also_known`:
    idnames to accept anyway (the check script gives the Python operators of the repository, a build that is
    older than the source does not have them yet).
    """
    result = []
    known = {idname: True for idname in also_known}
    for action in actions():
        for entry in action.entries:
            registered = known.get(entry.idname)
            if registered is None:
                module, _sep, name = entry.idname.partition(".")
                try:
                    getattr(getattr(bpy.ops, module), name).get_rna_type()
                    registered = True
                except Exception:
                    # KeyError or AttributeError for an operator that is not registered.
                    registered = False
                known[entry.idname] = registered
            if not registered:
                result.append((action, entry))
    return result


def count_mismatches(kc):
    """
    [(action, expected, found), ...]: the actions whose number of shortcuts in the key config `kc` is not the
    number stored in the table (`Action.count`, the one of the Bforartists key map). Actions without a number
    are left out.
    """
    resolved = resolve(kc)
    return [
        (action, action.count, len(resolved[action.id]))
        for action in actions()
        if action.count is not None and action.count != len(resolved[action.id])
    ]
