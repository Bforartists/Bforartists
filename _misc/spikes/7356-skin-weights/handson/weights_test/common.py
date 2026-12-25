# Weights Test (issue #7356): paths, the method list, isolated loading of methods, and small helpers.
# Must never: let two method folders share modules of the same name, or write bytecode next to them.
import contextlib
import importlib.util
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH_DIR = os.path.normpath(os.path.join(HERE, "..", "bench"))
CUT, PROTECT = "weights_cut", "weights_protect"

_cache = {}          # method path -> (module, its private sibling modules)
last = {}            # remembered for the panel: results, times


def methods():
    """The list file, read on every call so a new method only needs a new line there."""
    path = os.path.join(HERE, "methods.json")
    stamp = os.path.getmtime(path)
    if last.get("methods_stamp") != stamp:
        with open(path, encoding="utf-8") as fh:
            entries = json.load(fh)
        for e in entries:
            e.setdefault("short", e["name"])
            e.setdefault("options", {})
            e.setdefault("controls", [])
            e.setdefault("times", {})
            e.setdefault("note", "")
            e["file"] = os.path.normpath(os.path.join(HERE, e["path"]))
        last["methods"], last["methods_stamp"] = entries, stamp
    return last["methods"]


def method(name):
    return next((e for e in methods() if e["name"] == name), methods()[0])


def reference():
    return next((e for e in methods() if e.get("reference")), methods()[0])


@contextlib.contextmanager
def loaded(entry):
    """The method's module, with its own folder first on the path and its own helper modules.

    Several research folders hold a `vh_core.py` or `volume_heat.py` that differ; a normal import would
    hand the first one found to all of them. So each method's helpers are swapped in only while it runs.
    """
    path = entry["file"]
    folder = os.path.dirname(path)
    names = {f[:-3] for f in os.listdir(folder) if f.endswith(".py")}
    outside = {n: sys.modules.pop(n) for n in list(sys.modules) if n in names}
    module, private = _cache.get(path, (None, {}))
    sys.modules.update(private)
    old_path = list(sys.path)
    sys.path.insert(0, folder)
    try:
        if module is None:
            spec = importlib.util.spec_from_file_location("wtest_method_%d" % len(_cache), path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        yield module
    finally:
        private = {n: sys.modules.pop(n) for n in list(sys.modules) if n in names}
        if module is not None:
            _cache[path] = (module, private)
        sys.path[:] = old_path
        sys.modules.update(outside)


def bench():
    """The test bench library (poses, cases, body part labels)."""
    if BENCH_DIR not in sys.path:
        sys.path.append(BENCH_DIR)
    from benchlib import cases, extra, parts, poses, skeleton
    return dict(cases=cases, extra=extra, parts=parts, poses=poses, skeleton=skeleton)


# ---- what the tool works on ----

def deform_names(arm):
    return [b.name for b in arm.data.bones if b.use_deform]


def arm_of(mesh):
    return next((m.object for m in mesh.modifiers if m.type == 'ARMATURE' and m.object), None)


def target_arm(context):
    scene = context.scene
    arm = scene.wtest_arm
    if arm and arm.name in context.view_layer.objects:
        return arm
    active = context.view_layer.objects.active
    if active and active.type == 'ARMATURE':
        return active
    if active and active.type == 'MESH' and arm_of(active):
        return arm_of(active)
    arms = [o for o in context.view_layer.objects if o.type == 'ARMATURE']
    return arms[0] if len(arms) == 1 else None


def target_meshes(context):
    """Selected meshes; with none selected, the meshes bound to the armature. Compare copies never count."""
    visible = [o for o in context.view_layer.objects if o.type == 'MESH' and "wtest_copy" not in o]
    picked = [o for o in visible if o.select_get()]
    if picked:
        return picked
    arm = target_arm(context)
    return [o for o in visible if arm and arm_of(o) == arm]


def size_class(meshes, arm):
    points = sum(len(o.data.vertices) for o in meshes)
    if len(deform_names(arm)) < 30:
        return "hand"
    return "light biped" if points < 3000 else "detailed body"


def time_key(entry, meshes):
    return entry["name"], tuple(sorted((o.name, len(o.data.vertices)) for o in meshes))


def estimate(entry, meshes, arm):
    """(seconds or None, words) for the panel: this session's own time first, else the recorded one."""
    key = time_key(entry, meshes)
    if key in last.get("times", {}):
        t = last["times"][key]
        return t, "Last run here took %s" % nice_time(t)
    kind = size_class(meshes, arm)
    t = entry["times"].get(kind)
    if t is None:
        return None, "No recorded time for this method"
    return t, "Recorded on a %s: about %s" % (kind, nice_time(t))


def nice_time(t):
    return "%.1f s" % t if t < 10 else "%d s" % round(t)


# ---- weights as data ----

def snapshot(obj):
    """All vertex groups of an object, to put back after a failure or to compare in tests."""
    out = [(g.name, {}) for g in obj.vertex_groups]
    for v in obj.data.vertices:
        for g in v.groups:
            out[g.group][1][v.index] = g.weight
    return out


def restore(obj, snap):
    obj.vertex_groups.clear()
    for name, weights in snap:
        group = obj.vertex_groups.new(name=name)
        for i, w in weights.items():
            group.add((i,), w, 'REPLACE')


def select_only(context, objects, active):
    for o in context.view_layer.objects:
        o.select_set(o in objects)
    context.view_layer.objects.active = active


@contextlib.contextmanager
def object_mode(context):
    """Object Mode for the work inside, then the artist's mode, selection and active object again."""
    view = context.view_layer
    active = view.objects.active
    mode = active.mode if active else 'OBJECT'
    selected = [o for o in view.objects if o.select_get()]
    if mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    try:
        yield
    finally:
        now = view.objects.active
        if now and now.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        alive = [o for o in selected if _alive(o)]
        select_only(context, alive, active if active is not None and _alive(active) else None)
        if mode != 'OBJECT' and view.objects.active:
            bpy.ops.object.mode_set(mode=mode)


def _alive(obj):
    try:
        return obj.name in bpy.context.view_layer.objects
    except ReferenceError:
        return False
