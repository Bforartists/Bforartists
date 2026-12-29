# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Helpers of the headless tests of the tools (#7201): the test body in a file with a window, drops made by script the way
the drag makes them, and what is there to compare. Checks and sections are kit_test's.
"""

import atexit
import os
import shutil
import tempfile

import kit_test
from kit_test import DATA, check, main, section

import bpy
import numpy as np
from mathutils import Vector

import bfa_rigging
from bfa_rigging import session as A, drop

PARTS = os.path.join(os.path.dirname(os.path.abspath(bfa_rigging.__file__)), "parts.blend")
PART = dict(arm="Arm", leg="Leg", spine="Spine")
# where a drop lands on the body: (distance from the middle, height), both as a fraction of the body's height; the arm's
# height is measured
SPOT = dict(arm=(0.27, None), leg=(0.06, 0.30), spine=(0.0, 0.65))
TMP = tempfile.mkdtemp(prefix="bfa_rig_test_")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)


# --------------------------------------------------------------------------------------------- files and scene
def forget():
    """what the add-on keeps between files"""
    A.end_session(quiet=True)
    for name in ("_caches", "_guess_memo", "_highlights", "_skin_memo", "LAST_BUILT", "_defs"):
        memo = getattr(drop, name, None)
        if memo is not None:
            memo.clear()


def open_file(path):
    bpy.ops.wm.open_mainfile(filepath=path)
    forget()
    bpy.context.view_layer.update()


def body():
    return max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))


def body_points():
    b = body()
    return np.array([tuple(b.matrix_world @ v.co) for v in b.data.vertices])


def bounds():
    V = body_points()
    return V.min(0), V.max(0)


def _body_file():
    """data/body3d.blend holds the mesh object only: the tools need a file with a window, so one is made from it,
    once"""
    path = os.path.join(TMP, "scene.blend")
    if not os.path.isfile(path):
        bpy.ops.wm.read_factory_settings()
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob)
        with bpy.data.libraries.load(os.path.join(DATA, "body3d.blend")) as (src, dst):
            dst.objects = src.objects
        bpy.context.scene.collection.objects.link(dst.objects[0])
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    return path


def open_body3d(centre=True):
    """the test body, facing -Y, in a file of its own; centre: it stands in the world's middle"""
    open_file(_body_file())
    bpy.context.scene.cursor.location = (0, 0, 0)
    if centre:
        body().location.x = 0.0
        bpy.context.view_layer.update()
    return body()


def tool():
    from bfa_rigging import tool as T
    return T


def new_armature(tooled=True):
    """Add > Armature > Rig from Assets -> the armature, in Edit Mode, the build tool active"""
    bpy.ops.bfa_rig.armature_assets_add()
    rig = bpy.context.edit_object
    if tooled:
        tool_on()
    return rig


def tool_on(idname=None):
    T = tool()
    if idname is None:
        T.activate(bpy.context)
    else:
        T.activate(bpy.context, idname)
    T.sync(force=True)


def back_to_edit():
    """after a Build the Tweak tool is active: go on with Build Rig from Assets"""
    if bpy.context.mode == 'EDIT_ARMATURE' and not tool().build_on(bpy.context):
        tool_on()


# --------------------------------------------------------------------------------------------- drops
def definition(kind):
    drop._defs.clear()
    return drop.read_definition_from_file(PARTS, PART[kind])


def state(defn, variant, origin, direction, **kw):
    dg = bpy.context.evaluated_depsgraph_get()
    return drop.make_state(dg, bpy.context.scene, defn, variant, origin, direction, **kw)


def sockets_of(rig, defn):
    rig.update_from_editmode()
    return [s for s in drop.find_sockets(bpy.context.scene, defn["plug"]) if s["armature"] == rig.name]


def drop_state(kind, side=None, sockets=None):
    """the drop state of a limb on the body, seen from the front; side "L" is +X. Tries spots around the usual one.
    -> (definition, state)"""
    d = definition(kind)
    lo, hi = bounds()
    H = hi[2] - lo[2]
    x, z = SPOT[kind]
    sign = -1.0 if side == "R" else 1.0
    if z is None:          # the middle of the mesh at that distance from the body's middle
        V = body_points()
        cut = V[np.abs(V[:, 0] - (lo[0] + hi[0]) / 2 - sign * x * H) < 0.03 * H]
        z = (float(cut[:, 2].min() + cut[:, 2].max()) / 2 - lo[2]) / H
    rig = bpy.context.edit_object
    st = None
    for dx in (0, 0.03, -0.03, 0.06, -0.06, 0.1):
        for dz in (0, 0.04, -0.04, 0.08):
            o = Vector(((lo[0] + hi[0]) / 2 + sign * (x + dx) * H, lo[1] - 20.0, lo[2] + (z + dz) * H))
            socks = sockets if sockets is not None else sockets_of(rig, d) if rig is not None else []
            st = state(d, kind, o, Vector((0, 1, 0)), sockets=socks)
            if st.get("kind") == "ok":
                return d, st
    return d, st


def add(kind, side=None, sockets=None):
    """a limb dropped on the body, made the way the operator makes it: it waits for Build. -> (part, message)"""
    d, st = drop_state(kind, side, sockets)
    if st.get("kind") != "ok":
        raise RuntimeError("no drop for %s %s: %s" % (kind, side, st.get("reason")))
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    return A.add_new(bpy.context, st, d)


def labels():
    return sorted(p["label"] for p in A.parts())


def build_op():
    """the Build button"""
    return bpy.ops.bfa_rig.build_apply(parents='REPLACE')


def build_all():
    """Build without the operator -> what it says"""
    A.ADJ["replace_parents"] = True
    return A.apply(bpy.context)


# --------------------------------------------------------------------------------------------- what is there
def points():
    """{mesh object: Nx3 world points as shown}"""
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH':
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            out[ob.name] = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices])
            ev.to_mesh_clear()
    return out


def moved(before, after):
    """the largest distance a vertex moved, in metres"""
    return max(float(np.linalg.norm(before[n] - after[n], axis=1).max())
               for n in before if len(before[n]) == len(after[n]))


def step(redo=False):
    """Ctrl Z / Ctrl Shift Z without a window"""
    T = tool()
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
        op = bpy.ops.ed.redo if redo else bpy.ops.ed.undo
        if op.poll():
            op()
    T._resume()
    T.sync(force=True)


def shot():
    """everything the kit can touch, by name"""
    from bfa_rigging import keep
    if bpy.context.edit_object is not None:
        bpy.context.edit_object.update_from_editmode()
    out = dict(objects=sorted(o.name for o in bpy.data.objects),
               armatures=sorted(a.name for a in bpy.data.armatures), meshes=sorted(m.name for m in bpy.data.meshes))
    for o in bpy.data.objects:
        props = sorted(k for k in o.keys() if k not in (keep.KEY, "bfa_rig_resume_edit"))
        d = dict(parent=o.parent.name if o.parent else None, ptype=o.parent_type, pbone=o.parent_bone,
                 mods=[m.name for m in o.modifiers],
                 world=[round(x, 4) for r in o.matrix_world for x in r], props=props)
        if o.type == 'MESH':
            d["groups"] = sorted(g.name for g in o.vertex_groups)
            names = [g.name for g in o.vertex_groups]
            d["weights"] = sorted((v.index, names[g.group], round(g.weight, 3))
                                  for v in o.data.vertices for g in v.groups)
        if o.type == 'ARMATURE':
            a = o.data
            d["bones"] = sorted(a.bones.keys())
            d["colls"] = sorted(c.name for c in a.collections_all)
            d["data_props"] = sorted(a.keys())
            d["drivers"] = len(a.animation_data.drivers) if a.animation_data else 0
            d["odrivers"] = len(o.animation_data.drivers) if o.animation_data else 0
        out[o.name] = d
    return out


def diff(a, b):
    out = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if x != y:
            if isinstance(x, dict) and isinstance(y, dict):
                out += ["%s.%s %s -> %s" % (k, j, str(x.get(j))[:80], str(y.get(j))[:80])
                        for j in set(x) | set(y) if x.get(j) != y.get(j)]
            else:
                out.append("%s %s -> %s" % (k, str(x)[:80], str(y)[:80]))
    return out


def waiting():
    """the assets that wait for Build, with their handles"""
    def at(p):
        return tuple(sorted((n, tuple(round(c, 4) for c in v)) for n, v in p["pos"].items()))

    return sorted((p["label"], at(p), tuple(sorted(p["moved"]))) for p in A.pending())


def collections():
    """{bone collection: (bones, children)} of the armature being edited"""
    bpy.ops.object.mode_set(mode='OBJECT')
    out = {c.name: (len(c.bones), len(c.children)) for c in bpy.context.object.data.collections_all}
    bpy.ops.object.mode_set(mode='EDIT')
    return out
