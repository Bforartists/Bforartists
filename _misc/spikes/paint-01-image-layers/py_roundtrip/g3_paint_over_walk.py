# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""g3: the Paint Over buttons as the tool shelf calls them (INVOKE in the Image Editor), strokes by real events in
between, camera switch, removes; then an undo walk and a redo walk by Ctrl+Z / Ctrl+Shift+Z key events, every state
compared (datablocks of all kinds, camera backgrounds, compositor, stacks, layer pixels). Also checks that Send to
Camera follows a scene camera switch, and that the removes give back what the add-on changed (use_compositing, the
Z pass, the compositor tree, the plane materials).
Run: run_repro.sh g3_paint_over_walk"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvcommon import *
from mathutils import Vector

start("g3_paint_over_walk")


def flats():
    return sorted(i.name for i in bpy.data.images if "bfa_paint" in i)


def snap_all():
    st = snapshot(flats())
    sc = bpy.context.scene
    st["materials"] = sorted(m.name for m in bpy.data.materials)
    st["node_groups"] = sorted(n.name for n in bpy.data.node_groups)
    st["meshes"] = sorted(m.name for m in bpy.data.meshes)
    st["cam_bg"] = sorted((c.name, tuple(b.image.name if b.image else None for b in c.background_images)) for c in bpy.data.cameras)
    ng = sc.compositing_node_group
    st["comp"] = sorted(n.name for n in ng.nodes) if ng else None
    st["fx"] = [e.name for e in sc.compositor_effects]
    st["camera"] = sc.camera.name if sc.camera else None
    return st


def diff_all(a, b):
    e = diff(a, b)
    for k in ("materials", "node_groups", "meshes", "cam_bg", "comp", "fx", "camera"):
        if a[k] != b[k]:
            e.append("%s: %s != %s" % (k, a[k], b[k]))
    return e


def v3d():
    a = max((a for a in S["win"].screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    return a


def call(name, **kw):
    """A tool shelf / popover button: INVOKE_DEFAULT in the Image Editor."""
    mod, fn = name.split(".")
    with ctx():
        try:
            r = getattr(getattr(bpy.ops, mod), fn)('INVOKE_DEFAULT', True, **kw)   # True = push undo like a UI button
        except RuntimeError as e:
            r = "refused: " + str(e).strip().splitlines()[-1][:120]
    log("button", name, kw, "->", r)
    return r


def planes_in_front(flat_name):
    """Centre of the evaluated planes object, in the space of the scene camera."""
    import bfa_paint_roundtrip_spike as rt
    ob = rt.planes_gn.find_object(flat_name)
    if ob is None:
        return None
    dg = bpy.context.evaluated_depsgraph_get()
    oe = ob.evaluated_get(dg)
    me = oe.to_mesh()
    if not len(me.vertices):
        oe.to_mesh_clear()
        return "empty"
    c = sum((oe.matrix_world @ v.co for v in me.vertices), Vector()) / len(me.vertices)
    oe.to_mesh_clear()
    cam = bpy.context.scene.camera
    loc = cam.matrix_world.inverted() @ c
    return tuple(round(x, 3) for x in loc)


def gen():
    yield 1.0
    bpy.context.preferences.edit.undo_steps = 256      # the walk needs every step: the default of 32 drops the oldest ones
    sp = S["space"]
    setup_brush(40, (0, 1, 0))
    hist = {}

    def rec(label):
        act, lines = undo_steps()
        hist[act] = (label, snap_all())
        log("rec", act, label, "|", lines[act].split(" name=")[-1] if act >= 0 else "")

    with ctx():
        bpy.ops.ed.undo_push(message="demo scene")      # try_it builds the scene outside undo
    yield 0.3
    sc0 = bpy.context.scene
    init = {"use_compositing": bool(sc0.render.use_compositing), "use_pass_z": bool(sc0.view_layers[0].use_pass_z),
            "tree": sc0.compositing_node_group is not None, "materials": sorted(m.name for m in bpy.data.materials),
            "node_groups": sorted(n.name for n in bpy.data.node_groups)}
    log("initial compositor state", init)
    rec("start")
    r = call("bfa_paint.paint_over_render", source='COMBINED')
    yield 1.0
    po = sp.image.name if sp.image else None
    log("painting shown:", po, describe(sp.image) if sp.image else None)
    rec("paint over render")
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    yield 0.3
    yield from stroke_gen(0.2, 0.5)
    yield 0.8
    rec("stroke on paint over")
    call("bfa_paint.show_in_camera")
    yield 0.6
    rec("send to camera")
    call("bfa_paint.layers_to_camera_planes")
    yield 1.0
    rec("layers to planes")
    log("planes centre in camera space:", planes_in_front(po))
    yield from stroke_gen(0.3, 0.6)
    yield 0.8
    rec("stroke with planes")
    call("bfa_paint.toggle_target", target='DEPTH')
    yield 1.0
    rec("by depth")
    # move the cube, render again, Refresh Render
    cube = bpy.data.objects.get("Cube")
    if cube:
        cube.location.z += 1.0
        with ctx():
            bpy.ops.ed.undo_push(message="move cube")
    bpy.ops.render.render()
    yield 0.5
    rec("moved cube + render")
    paint_img = describe(bpy.data.images[po])["layers"][1][0]
    ph = h(bpy.data.images[paint_img])
    call("bfa_paint.refresh_render_layer")
    yield 1.0
    check("Refresh Render keeps the paint layer pixels", h(bpy.data.images[paint_img]) == ph)
    rec("refresh render")
    # camera switch: new camera, made active through the 3D View (Ctrl+Numpad 0)
    a3 = v3d()
    old_cam = bpy.context.scene.camera
    with bpy.context.temp_override(window=S["win"], area=a3, region=next(r for r in a3.regions if r.type == 'WINDOW')):
        bpy.ops.object.camera_add('EXEC_DEFAULT', True, location=(6, -4, 2), rotation=(1.3, 0, 0.9))
        bpy.ops.view3d.object_as_camera('EXEC_DEFAULT', True)
    yield 1.0
    new_cam = bpy.context.scene.camera
    log("camera now", new_cam.name, "was", old_cam.name)
    log("planes centre in new camera space:", planes_in_front(po))
    pc = planes_in_front(po)
    check("GN planes follow the camera switch (centre on the new camera's axis, in front)",
          isinstance(pc, tuple) and pc[2] < 0 and abs(pc[0]) < 0.05 * abs(pc[2]) + 0.01 and abs(pc[1]) < 0.05 * abs(pc[2]) + 0.01, pc)
    import bfa_paint_roundtrip_spike as rt
    flat_po = bpy.data.images[po]
    holders = [c.name for c in rt.camera_holders(flat_po)]
    check("Send to Camera follows the scene camera: the entry is on the new camera only", holders == [new_cam.data.name], holders)
    check("camera toggle state after camera switch is on", rt.in_camera(flat_po))
    rec("camera switch")
    # pressing the toggle now must remove, not add a second entry
    call("bfa_paint.toggle_target", target='CAMERA')
    yield 0.6
    check("toggle after the camera switch removes the entry (no second entry, nothing left on the old camera)",
          not rt.camera_holders(flat_po), [c.name for c in rt.camera_holders(flat_po)])
    call("bfa_paint.show_in_camera")
    yield 0.6
    check("Send to Camera again: exactly one entry, on the new camera",
          [c.name for c in rt.camera_holders(flat_po)] == [new_cam.data.name]
          and sum(1 for b in new_cam.data.background_images if b.image == flat_po) == 1)
    rec("camera back on")
    # removes through the toggles
    for t in ('PLANES', 'DEPTH', 'CAMERA'):
        # By Depth is a mode of the compositor entry (the Compositor checkbox takes the painting out of it)
        call("bfa_paint.toggle_target", target='COMPOSITOR' if t == 'DEPTH' else t)
        yield 0.8
        rec("toggle off " + t)
    log("old camera backgrounds after Remove:", [b.image.name if b.image else None for b in old_cam.data.background_images])
    leftovers = [o.name for o in bpy.data.objects if o.get("bfa_paint_planes") or o.name.startswith("BFA")]
    log("objects after removes:", sorted(o.name for o in bpy.data.objects))
    log("node groups after removes:", sorted(n.name for n in bpy.data.node_groups))
    log("materials after removes:", sorted((m.name, m.users) for m in bpy.data.materials))
    sc1 = bpy.context.scene
    check("after the removes: use_compositing is back to what it was", bool(sc1.render.use_compositing) == init["use_compositing"],
          "%s (was %s)" % (sc1.render.use_compositing, init["use_compositing"]))
    check("after the removes: the view layer Z pass is back to what it was", bool(sc1.view_layers[0].use_pass_z) == init["use_pass_z"],
          "%s (was %s)" % (sc1.view_layers[0].use_pass_z, init["use_pass_z"]))
    check("after the removes: no compositor tree was left behind", (sc1.compositing_node_group is not None) == init["tree"],
          sc1.compositing_node_group.name if sc1.compositing_node_group else None)
    check("after the removes: no unused plane material is left", not [m.name for m in bpy.data.materials if m.users == 0 and m.name.endswith(".Plane")],
          [(m.name, m.users) for m in bpy.data.materials if m.name.endswith(".Plane")])
    check("after the removes: no node group of the add-on is left", sorted(n.name for n in bpy.data.node_groups) == init["node_groups"],
          sorted(n.name for n in bpy.data.node_groups))
    check("after the removes: no plane object is left", not [o.name for o in bpy.data.objects if o.get("bfa_paint_plane") or o.get("bfa_paint_controller")])
    call("bfa_paint.paint_over_viewport")
    yield 1.0
    rec("paint over viewport")
    ref_check(sp.image, "after paint over viewport")
    # undo walk
    top, lines = undo_steps()
    lo = min(hist)
    while True:
        a, lines = undo_steps()
        if a <= lo:
            break
        key('Z', ctrl=True)
        yield 1.0
        a2, lines = undo_steps()
        if a2 == a:
            log("undo did not move at", a, lines[a])
            break
        if a2 in hist:
            e = diff_all(snap_all(), hist[a2][1])
            check("undo walk: %d '%s'" % (a2, hist[a2][0]), not e, e)
    while True:
        a, lines = undo_steps()
        if a >= top:
            break
        key('Z', ctrl=True, shift=True)
        yield 1.0
        a2, lines = undo_steps()
        if a2 == a:
            log("redo did not move at", a)
            break
        if a2 in hist:
            e = diff_all(snap_all(), hist[a2][1])
            check("redo walk: %d '%s'" % (a2, hist[a2][0]), not e, e)
            for f in flats():
                if bpy.data.images[f].is_float or True:
                    pass
    yield 2.0
    for f in flats():
        ref_check(bpy.data.images[f], "end, +2 s")


run(gen)
