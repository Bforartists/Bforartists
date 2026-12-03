# SPDX-FileCopyrightText: 2025 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - Undo and Redo for the keymap changes made in Preferences > Keymap (#7153).
#
# Why this lives in Python and not in C++: the user keymap is already readable and writable through RNA, and the
# history is session-only, so nothing is stored in preferences, keymap files or .blend files.
#
# How it works: the keymap editor calls `update` every time it draws. Only the keymaps the user has modified are
# looked at, and each one gets a cheap signature (item count plus the items that are user modified or user defined).
# When a signature differs from the last one, the state before the change is pushed on the undo stack. Undo and
# Redo restore a stored state: the keymap is restored to its defaults and then the stored differences are applied
# again, modified items in place (keeps their position) and added items at the end, like the C diff does.
# Item identifiers are never relied on, they change when a keymap is restored.

import bpy
from bpy.types import Operator

# Number of steps kept per direction.
HISTORY_LIMIT = 50

_ATTRS_SIMPLE = (
    "type", "value", "any", "shift", "ctrl", "alt", "oskey", "hyper",
    "key_modifier", "direction", "repeat",
)


class _History:
    __slots__ = ("keyconfig", "current", "undo", "redo", "busy")

    def __init__(self):
        self.clear()

    def clear(self):
        self.keyconfig = None
        # {keymap key: (signature, records)} for every user modified keymap, `None` until first captured.
        self.current = None
        self.undo = []
        self.redo = []
        self.busy = False


_history = _History()


# -----------------------------------------------------------------------------
# Capture

def _km_key(km):
    return (km.name, km.space_type, km.region_type)


def _properties_data(props):
    # Same layout as `bl_keymap_utils.io` uses for loading: `[(name, value or nested list)]`.
    from bpy.types import OperatorProperties
    data = []
    for pname in props.bl_rna.properties.keys():
        if pname == "rna_type":
            continue
        value = getattr(props, pname)
        if isinstance(value, OperatorProperties):
            nested = _properties_data(value)
            if nested:
                data.append((pname, nested))
        elif props.is_property_set(pname):
            if isinstance(value, (str, bool, int, float, set)):
                data.append((pname, value))
            else:
                data.append((pname, tuple(value)))
    return data


def _record(kmi, is_modal):
    props = kmi.properties
    return (
        kmi.propvalue if is_modal else kmi.idname,
        kmi.map_type,
        tuple(getattr(kmi, attr) for attr in _ATTRS_SIMPLE),
        kmi.active,
        None if props is None else _properties_data(props),
        kmi.is_user_defined,
    )


def _signature(km):
    is_modal = km.is_modal
    items = km.keymap_items
    return (
        len(items),
        tuple(_record(kmi, is_modal) for kmi in items if kmi.is_user_modified or kmi.is_user_defined),
    )


def _records(km):
    is_modal = km.is_modal
    return [_record(kmi, is_modal) for kmi in km.keymap_items]


def _capture(kc_user, previous=None):
    """Return `{key: (signature, records)}` for the modified keymaps. Records are only rebuilt when the signature changed."""
    state = {}
    for km in kc_user.keymaps:
        if not km.is_user_modified:
            continue
        key = _km_key(km)
        sig = _signature(km)
        if previous is not None:
            old = previous.get(key)
            if old is not None and old[0] == sig:
                state[key] = old
                continue
        state[key] = (sig, _records(km))
    return state


def _same(a, b):
    if a is None or b is None:
        return a is b
    if a.keys() != b.keys():
        return False
    return all(a[k][0] == b[k][0] for k in a)


# -----------------------------------------------------------------------------
# Restore

def _apply_record(kmi, rec, is_modal):
    from bl_keymap_utils.io import _init_properties_from_data
    idname, map_type, simple, active, props_data, _user_defined = rec
    if is_modal:
        if kmi.propvalue != idname:
            kmi.propvalue = idname
    elif kmi.idname != idname:
        kmi.idname = idname  # Resets the operator properties.
    if kmi.map_type != map_type:
        kmi.map_type = map_type
    for attr, value in zip(_ATTRS_SIMPLE, simple):
        try:
            if getattr(kmi, attr) != value:
                setattr(kmi, attr, value)
        except Exception:
            pass
    if kmi.active != active:
        kmi.active = active
    props = kmi.properties
    if props is not None and props_data is not None:
        for pname in props.bl_rna.properties.keys():
            if pname != "rna_type":
                props.property_unset(pname)
        _init_properties_from_data(props, props_data)


def _add_record(km, rec, is_modal):
    idname = rec[0]
    kmi = km.keymap_items.new_modal(idname, 'A', 'PRESS') if is_modal else km.keymap_items.new(idname, 'A', 'PRESS')
    _apply_record(kmi, rec, is_modal)


def _restore_keymap(kc_user, key, target_records):
    from difflib import SequenceMatcher
    km = kc_user.keymaps.find(key[0], space_type=key[1], region_type=key[2])
    if km is None:
        return
    km.restore_to_default()
    km = kc_user.keymaps.find(key[0], space_type=key[1], region_type=key[2])
    if target_records is None:
        return
    is_modal = km.is_modal

    default_items = list(km.keymap_items)
    default_recs = [_record(kmi, is_modal) for kmi in default_items]
    wanted = [rec for rec in target_records if not rec[5]]
    added = [rec for rec in target_records if rec[5]]

    def sig(rec):
        return repr(rec[:5])

    matcher = SequenceMatcher(None, [sig(r) for r in default_recs], [sig(r) for r in wanted], autojunk=False)
    leftovers = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            continue
        free = list(range(i1, i2))
        for j in range(j1, j2):
            # Prefer the default item with the same operator, so a removed item next to a modified one is not mixed up.
            pick = next((i for i in free if default_recs[i][0] == wanted[j][0]), None)
            if pick is None and free and (j2 - j1) >= (i2 - i1):
                pick = free[0]
            if pick is None:
                leftovers.append(wanted[j])
                continue
            free.remove(pick)
            _apply_record(default_items[pick], wanted[j], is_modal)
        for i in free:
            km.keymap_items.remove(default_items[i])
    for rec in leftovers + added:
        _add_record(km, rec, is_modal)


def _restore_state(kc_user, target):
    current = _history.current or {}
    for key in set(current) | set(target):
        cur = current.get(key)
        tgt = target.get(key)
        if cur is not None and tgt is not None and cur[0] == tgt[0]:
            continue
        _restore_keymap(kc_user, key, None if tgt is None else tgt[1])


# -----------------------------------------------------------------------------
# Public API

def _kc_user(context):
    return context.window_manager.keyconfigs.user


def update(context):
    """Called on every draw of the keymap editor: records a new history step when a keymap changed."""
    hist = _history
    if hist.busy:
        return
    # Edits are only flagged as user modified once the key configuration has been updated, which would otherwise
    # happen after this draw. It does nothing when no update is pending.
    context.window_manager.keyconfigs.update()
    kc_user = _kc_user(context)
    kc_name = context.window_manager.keyconfigs.active.name
    if hist.current is None or hist.keyconfig != kc_name:
        hist.clear()
        hist.keyconfig = kc_name
        hist.current = _capture(kc_user)
        return
    # Cheap check first, the records are only rebuilt for keymaps that changed.
    state = _capture(kc_user, hist.current)
    if _same(state, hist.current):
        return
    hist.undo.append(hist.current)
    del hist.undo[:-HISTORY_LIMIT]
    hist.redo.clear()
    hist.current = state


def can_undo():
    return bool(_history.undo)


def can_redo():
    return bool(_history.redo)


def clear():
    _history.clear()


def _step(context, source, destination):
    hist = _history
    # Record edits that happened since the last redraw first.
    update(context)
    if not source:
        return False
    target = source.pop()
    destination.append(hist.current)
    kc_user = _kc_user(context)
    hist.busy = True
    try:
        _restore_state(kc_user, target)
        # Flags such as "user modified" are only up to date after the update, capture the result after it.
        context.window_manager.keyconfigs.update()
        hist.current = _capture(kc_user)
    finally:
        hist.busy = False
    context.preferences.is_dirty = True
    return True


class PREFERENCES_OT_keymap_undo(Operator):
    """Undo the last change to the shortcuts, such as a changed or removed key, a restored or a new shortcut"""
    bl_idname = "preferences.keymap_undo"
    bl_label = "Undo Shortcut Change"

    @classmethod
    def poll(cls, context):
        return context.preferences.active_section == 'KEYMAP' and bool(_history.undo)

    def execute(self, context):
        if not _step(context, _history.undo, _history.redo):
            return {'CANCELLED'}
        return {'FINISHED'}


class PREFERENCES_OT_keymap_redo(Operator):
    """Redo the shortcut change that was undone last"""
    bl_idname = "preferences.keymap_redo"
    bl_label = "Redo Shortcut Change"

    @classmethod
    def poll(cls, context):
        return context.preferences.active_section == 'KEYMAP' and bool(_history.redo)

    def execute(self, context):
        if not _step(context, _history.redo, _history.undo):
            return {'CANCELLED'}
        return {'FINISHED'}


_keymap_items = []


def keymap_ensure(context):
    """Ctrl+Z and Ctrl+Shift+Z in the Keymap editor, added to the add-on key configuration so they work for any preset."""
    if _keymap_items:
        return
    kc = context.window_manager.keyconfigs.addon
    if kc is None:
        return
    km = kc.keymaps.new("Preferences", space_type='PREFERENCES', region_type='WINDOW')
    _keymap_items.append((km, km.keymap_items.new("preferences.keymap_undo", 'Z', 'PRESS', ctrl=True)))
    _keymap_items.append((km, km.keymap_items.new("preferences.keymap_redo", 'Z', 'PRESS', ctrl=True, shift=True)))


@bpy.app.handlers.persistent
def _on_preferences_loaded(_dummy=None):
    clear()


def _handlers_ensure():
    # Loading or resetting the preferences replaces the user keymaps. Both run the extension repositories
    # update callback after the keymaps are replaced; the factory one is listed too, so a reset is always covered.
    # Loading the preferences has no handler of its own.
    for handlers in (
            bpy.app.handlers.load_factory_preferences_post,
            # Internal handler list, also used by `addon_utils`; the fallback keeps this working if it is renamed.
            getattr(bpy.app.handlers, "_extension_repos_update_post", []),
    ):
        if _on_preferences_loaded not in handlers:
            handlers.append(_on_preferences_loaded)


_handlers_ensure()

classes = (
    PREFERENCES_OT_keymap_undo,
    PREFERENCES_OT_keymap_redo,
)
