# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - Bforartists only, there is no Blender counterpart.
# Undo and Redo for the keymap changes made in Preferences > Keymap (#7153).
#
# Why this lives in Python and not in C++: the user keymap is already readable and writable through RNA, and the
# history is session-only, so nothing is stored in preferences, keymap files or .blend files.
#
# How it works: the keymap editor calls `update` every time it draws. Only the keymaps the user has modified are
# looked at. For each one the *difference to its base* is recorded, never the whole keymap:
#
# - `mods`:    the user modified default / add-on items, as `(id, data)`.
# - `removed`: the ids of the default items the user removed.
# - `added`:   the user defined items, in order.
#
# This relies on the identifiers of default and add-on items being stable and positive (`wm_keymap.cc`: a rebuilt
# keymap copies the default items with their ids, a modified item takes over the id of the item it replaces), while
# only user defined items get new negative ones. So a step is restored by `restore_to_default()` followed by matching
# the positive ids: modified items are changed in place (they keep their position, which is the event priority),
# removed items are removed again and the user defined items are re-added in order. Add-on shortcuts are never
# recorded as data, so an add-on registering a shortcut is no change of the user.
#
# The "base" (ids and operators of the preset items, plus the add-on items) is recorded with every step. When it
# differs when a step is restored, an add-on was enabled or disabled in between and the history is cleared.

import bpy

# Number of steps kept per direction.
HISTORY_LIMIT = 50

# Key of the keymap used to carry over user defined items of operators that are not registered.
_STASH_NAME = "BFA Keymap Undo Stash"

_ATTRS_SIMPLE = (
    "type", "value", "any", "shift", "ctrl", "alt", "oskey", "hyper",
    "key_modifier", "direction", "repeat",
)


class RestoreError(Exception):
    """A step could not be restored faithfully."""


class _History:
    __slots__ = ("identity", "current", "undo", "redo", "busy", "base_cache", "reported")

    def __init__(self):
        self.reported = set()
        self.clear()

    def clear(self):
        # Identity of the active key configuration (name and pointer), the history belongs to it.
        self.identity = None
        # `{keymap key: entry}` for every user modified keymap, `None` until first captured.
        self.current = None
        self.undo = []
        self.redo = []
        self.busy = False
        # `{keymap key: (item count, (ids))}` of the preset keymaps, they do not change while the preset stays.
        self.base_cache = {}


_history = _History()


def _report_once(key, ex):
    # Never raise from the draw path, but do not stay silent either.
    if key in _history.reported:
        return
    _history.reported.add(key)
    import traceback
    print("Keymap undo: skipped {!r}: {:s}".format(key, "".join(traceback.format_exception_only(type(ex), ex)).strip()))


# -----------------------------------------------------------------------------
# Capture

def _km_key(km):
    return (km.name, km.space_type, km.region_type)


def _find(kc, key):
    if kc is None:
        return None
    return kc.keymaps.find(key[0], space_type=key[1], region_type=key[2])


def _plain(value):
    if isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, (set, frozenset)):
        return frozenset(value)
    return tuple(_plain(v) for v in value)


def _struct_data(struct):
    """Plain data of the properties that are set: `{name: value, struct: {...}, collection: [{...}, ...]}`."""
    data = {}
    for prop in struct.bl_rna.properties:
        pname = prop.identifier
        if pname == "rna_type":
            continue
        if prop.type == 'POINTER':
            value = getattr(struct, pname)
            # Pointers to data-blocks have no plain representation.
            if value is None or isinstance(value, bpy.types.ID):
                continue
            nested = _struct_data(value)
            if nested:
                data[pname] = nested
        elif prop.type == 'COLLECTION':
            items = [_struct_data(item) for item in getattr(struct, pname)]
            if items:
                data[pname] = items
        elif struct.is_property_set(pname):
            data[pname] = _plain(getattr(struct, pname))
    return data


def _raw_data(props):
    """ID properties of an operator that is not registered: the RNA knows none of them, but they are kept."""
    data = {}
    for pname in props.keys():
        value = props[pname]
        if hasattr(value, "to_dict"):
            value = value.to_dict()
        elif hasattr(value, "to_list"):
            value = value.to_list()
        data[pname] = value
    return data


def _props_data(props):
    """
    `None` when the properties cannot be read at all (operator not registered and not converted yet),
    `("raw", {...})` for an operator that is not registered (add-on disabled), else the RNA data (see `_struct_data`).
    """
    if props is None:
        return None
    if len(props.bl_rna.properties) <= 1 and props.keys():
        return ("raw", _raw_data(props))
    return _struct_data(props)


def _item_data(kmi, is_modal):
    return (
        kmi.propvalue if is_modal else kmi.idname,
        kmi.map_type,
        tuple(getattr(kmi, attr) for attr in _ATTRS_SIMPLE),
        kmi.active,
        _props_data(kmi.properties),
    )


def _addon_keymaps(kcs):
    return {_km_key(km): km for km in kcs.addon.keymaps}


def _base(hist, key, is_modal, kcs, addon_keymaps):
    """
    Fingerprint of the keymap without the user changes: `(ids and operators of the preset items, add-on items)`.

    Read from the active key configuration (the preset the user keymap is built from, falling back to the default
    one for keymaps the preset does not define) and from the add-on key configuration, so the user keymap is not
    touched. The ids of the add-on items in the user keymap are assigned when it is rebuilt, so those are compared by
    operator and key instead. The preset part is looked up once per keymap and kept, it only changes with the active
    key configuration, which resets the history.
    """
    preset = hist.base_cache.get(key)
    if preset is None:
        km = _find(kcs.active, key) or _find(kcs.default, key)
        name_attr = "propvalue" if is_modal else "idname"
        preset = () if km is None else tuple((kmi.id, getattr(kmi, name_attr)) for kmi in km.keymap_items)
        hist.base_cache[key] = preset
    addon = addon_keymaps.get(key)
    addon_items = () if addon is None else tuple(
        (kmi.idname, kmi.type, kmi.value, kmi.any, kmi.shift, kmi.ctrl, kmi.alt, kmi.oskey, kmi.hyper)
        for kmi in addon.keymap_items
    )
    return (preset, addon_items)


def _entry(hist, km, kcs, addon_keymaps):
    """`(base, mods, removed, added)` of a user modified keymap."""
    key = _km_key(km)
    is_modal = km.is_modal
    base = _base(hist, key, is_modal, kcs, addon_keymaps)
    present = set()
    mods = []
    added = []
    for kmi in km.keymap_items:
        kmi_id = kmi.id
        if kmi_id > 0:
            present.add(kmi_id)
            if kmi.is_user_modified:
                mods.append((kmi_id, _item_data(kmi, is_modal)))
        elif kmi.is_user_modified or kmi.is_user_defined:
            added.append(_item_data(kmi, is_modal))
    removed = tuple(kmi_id for kmi_id, _name in base[0] if kmi_id not in present)
    return (base, tuple(mods), removed, tuple(added))


def _capture(hist, kcs, previous=None):
    """Return `{key: entry}` for the modified keymaps. A keymap that cannot be read keeps its previous entry."""
    state = {}
    addon_keymaps = _addon_keymaps(kcs)
    for km in kcs.user.keymaps:
        if not km.is_user_modified:
            continue
        key = _km_key(km)
        try:
            state[key] = _entry(hist, km, kcs, addon_keymaps)
        except Exception as ex:
            _report_once(key, ex)
            old = None if previous is None else previous.get(key)
            if old is not None:
                state[key] = old
    return state


def _changed(a, b):
    """The changes of the user differ, a different base alone (add-on enabled or disabled) is no change."""
    if a.keys() != b.keys():
        return True
    return any(a[k][1:] != b[k][1:] for k in a)


# -----------------------------------------------------------------------------
# Restore

def _unset_struct(struct):
    for prop in struct.bl_rna.properties:
        pname = prop.identifier
        if pname == "rna_type":
            continue
        if prop.type == 'POINTER':
            value = getattr(struct, pname)
            if value is not None and not isinstance(value, bpy.types.ID):
                _unset_struct(value)
        elif prop.type == 'COLLECTION':
            collection = getattr(struct, pname)
            if hasattr(collection, "clear"):
                collection.clear()
        else:
            struct.property_unset(pname)


def _write_struct(struct, data):
    for pname, value in data.items():
        if isinstance(value, dict):
            _write_struct(getattr(struct, pname), value)
        elif isinstance(value, list):
            collection = getattr(struct, pname)
            collection.clear()
            for item_data in value:
                _write_struct(collection.add(), item_data)
        elif isinstance(value, frozenset):
            setattr(struct, pname, set(value))
        else:
            setattr(struct, pname, value)


def _apply_data(kmi, data, is_modal):
    idname, map_type, simple, active, props_data = data
    try:
        if is_modal:
            if kmi.propvalue != idname:
                kmi.propvalue = idname
        elif kmi.idname != idname:
            kmi.idname = idname  # Resets the operator properties.
        if kmi.map_type != map_type:
            kmi.map_type = map_type
        for attr, value in zip(_ATTRS_SIMPLE, simple):
            if getattr(kmi, attr) != value:
                setattr(kmi, attr, value)
        props = kmi.properties
        if props is not None and props_data is not None:
            if isinstance(props_data, tuple):
                for pname in list(props.keys()):
                    del props[pname]
                for pname, value in props_data[1].items():
                    props[pname] = value
            else:
                _unset_struct(props)
                _write_struct(props, props_data)
        # Writing the operator properties does not tag the item as modified, only writing the item itself does.
        # This write is deliberately not skipped when the value is the same, without it an item that only differs
        # in its operator properties is not kept by the next keymap rebuild.
        kmi.active = active
    except Exception as ex:
        raise RestoreError("{:s} ({:s})".format(str(idname), str(ex))) from ex


def _is_opaque(data, is_modal):
    # Operator not registered and its properties could not be read, so they cannot be rebuilt from the record.
    return data[4] is None and not is_modal


def _restore_keymap(kc_user, key, entry):
    km = _find(kc_user, key)
    if km is None:
        return
    is_modal = km.is_modal

    stash = None
    carried = []
    if entry is not None:
        # User defined items of an unregistered operator (add-on disabled) whose properties are not readable keep them
        # only when they are copied as items, so they are carried over from the current keymap, not rebuilt.
        wanted = [data for data in entry[3] if _is_opaque(data, is_modal)]
        if wanted:
            try:
                stash = kc_user.keymaps.new(_STASH_NAME, space_type='EMPTY', region_type='WINDOW')
            except Exception:
                stash = None
            if stash is not None:
                available = [kmi for kmi in km.keymap_items if kmi.id < 0]
                for data in wanted:
                    match = next((kmi for kmi in available if kmi.idname == data[0]), None)
                    if match is not None:
                        available.remove(match)
                        carried.append((data, stash.keymap_items.new_from_item(match)))

    try:
        km.restore_to_default()
        km = _find(kc_user, key)
        if entry is None:
            return

        _base_unused, mods, removed, added = entry
        by_id = {kmi.id: kmi for kmi in km.keymap_items if kmi.id > 0}
        for kmi_id, data in mods:
            kmi = by_id.get(kmi_id)
            if kmi is None:
                raise RestoreError("item {:d} of {:s} is missing".format(kmi_id, key[0]))
            _apply_data(kmi, data, is_modal)
        for kmi_id in removed:
            kmi = by_id.get(kmi_id)
            if kmi is not None:
                km.keymap_items.remove(kmi)
        for data in added:
            source = next((kmi for d, kmi in carried if d is data), None)
            if source is not None:
                kmi = km.keymap_items.new_from_item(source)
            elif is_modal:
                kmi = km.keymap_items.new_modal(data[0], 'A', 'PRESS')
            else:
                kmi = km.keymap_items.new(data[0], 'A', 'PRESS')
            _apply_data(kmi, data, is_modal)
    finally:
        if stash is not None:
            kc_user.keymaps.remove(stash)


def _stale(kcs, current, target):
    """Name of the first keymap that is to be restored from a step recorded with a different base, if any."""
    kc_user = kcs.user
    hist = _history
    addon_keymaps = _addon_keymaps(kcs)
    for key in set(current) | set(target):
        tgt = target.get(key)
        cur = current.get(key)
        if tgt is None or (cur is not None and cur[1:] == tgt[1:]):
            continue
        km = _find(kc_user, key)
        if km is None:
            continue
        if _base(hist, key, km.is_modal, kcs, addon_keymaps) != tgt[0]:
            return key[0]
    return None


def _restore_state(kcs, target):
    current = _history.current or {}
    for key in set(current) | set(target):
        cur = current.get(key)
        tgt = target.get(key)
        if cur is not None and tgt is not None and cur[1:] == tgt[1:]:
            continue
        _restore_keymap(kcs.user, key, tgt)


# -----------------------------------------------------------------------------
# Public API

def update(context):
    """Called on every draw of the keymap editor: records a new history step when a keymap changed. Never raises."""
    hist = _history
    if hist.busy:
        return
    try:
        kcs = context.window_manager.keyconfigs
        active = kcs.active
        # A keyconfig that is imported again has the same name but is a new one.
        identity = (active.name, active.as_pointer())
        if hist.current is None or hist.identity != identity:
            hist.clear()
            hist.identity = identity
            hist.current = _capture(hist, kcs)
            return
        state = _capture(hist, kcs, hist.current)
        if _changed(state, hist.current):
            hist.undo.append(hist.current)
            del hist.undo[:-HISTORY_LIMIT]
            hist.redo.clear()
        hist.current = state
    except Exception as ex:
        _report_once("update", ex)


def can_undo():
    return bool(_history.undo)


def can_redo():
    return bool(_history.redo)


def clear():
    _history.clear()


def step(context, undo):
    """
    Undo or redo one step. Returns `(status, message)`, status is one of
    `'DONE'`, `'EMPTY'` (nothing to step), `'STALE'` (history cleared, add-ons changed) or `'ERROR'`.
    """
    hist = _history
    kcs = context.window_manager.keyconfigs
    # Record edits that happened since the last redraw first. Edits are only flagged as user modified once the
    # key configuration has been updated.
    kcs.update()
    update(context)
    source, destination = (hist.undo, hist.redo) if undo else (hist.redo, hist.undo)
    if not source:
        return 'EMPTY', ""
    target = source[-1]
    stale = _stale(kcs, hist.current, target)
    if stale is not None:
        hist.clear()
        return 'STALE', stale
    source.pop()
    destination.append(hist.current)
    hist.busy = True
    try:
        _restore_state(kcs, target)
        # Flags such as "user modified" are only up to date after the update, capture the result after it.
        kcs.update()
        hist.current = _capture(hist, kcs)
    except Exception as ex:
        # The keymaps may be half restored, so the history is of no use anymore.
        hist.clear()
        try:
            kcs.update()
        except Exception:
            pass
        return 'ERROR', str(ex)
    finally:
        hist.busy = False
    context.preferences.is_dirty = True
    return 'DONE', ""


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
