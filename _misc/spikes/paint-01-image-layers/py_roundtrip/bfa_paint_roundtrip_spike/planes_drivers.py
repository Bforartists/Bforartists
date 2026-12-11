# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: research spike, not shippable. Camera planes, option (a): drivers.
"""One plane object per layer, parented to the camera, placed by drivers.

A controller Empty ("<flat> Planes") holds the camera frame numbers. Its frame
properties are driven from the camera data and the scene resolution, each plane reads them:

    camera data, scene.render  ->  controller["fw", "fh", "fcx", "fcy", "ortho"]  ->  plane location, scale
    painting depth settings (sync.py) -> plane ["bfa_paint_distance"] (plain value, not a driver)

All expressions are *simple expressions* (evaluated natively, no Python), so they also run when
"Auto Run Python Scripts" is off. The camera object scale is divided out in the plane's local
transform, so no parent inverse matrix is needed.

Connects to: __init__.build_planes() (build), sync.refresh() (set_depths writes the plain value).
Limits: planes are parented to the camera that was active when built (a camera switch does not follow);
one object, one controller and ~5 drivers per layer.
"""

import bpy

PLANE_PROP = "bfa_paint_plane"
PLANE_LAYER = "bfa_paint_plane_layer"
PLANE_METHOD = "bfa_paint_method"
CTRL_PROP = "bfa_paint_controller"
PLANE_FROZEN = "bfa_paint_frozen"      # 1 on a plane that was fixed in the scene (Follow Camera off)


def _var(drv, name, id_type, idb, path):
    v = drv.variables.new()
    v.name = name
    v.type = 'SINGLE_PROP'
    t = v.targets[0]
    t.id_type = id_type
    t.id = idb
    t.data_path = path


def _driver(idb, path, index, expr, variables):
    """Add a scripted driver. variables: [(name, id_type, id, data_path)]."""
    fc = idb.driver_add(path, index) if index is not None else idb.driver_add(path)
    d = fc.driver
    d.type = 'SCRIPTED'
    d.expression = expr
    for name, id_type, ib, p in variables:
        _var(d, name, id_type, ib, p)
    return fc


def _camera_only(ob):
    """Seen by the camera only: the planes must not light, shadow or reflect in the scene (Cycles)."""
    ob.visible_shadow = False
    ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False


def find_controller(flat_name):
    for o in bpy.data.objects:
        if o.get(CTRL_PROP) == flat_name:
            return o
    return None


def _make_controller(scene, flat_name, cam):
    ctrl = find_controller(flat_name)
    if ctrl is None:
        ctrl = bpy.data.objects.new("%s Planes" % flat_name, None)
        ctrl.empty_display_type = 'PLAIN_AXES'
        ctrl.empty_display_size = 0.2
        ctrl[CTRL_PROP] = flat_name
        scene.collection.objects.link(ctrl)
        ctrl.parent = cam
        ctrl.hide_select = False
        for k in ("fw", "fh", "fcx", "fcy", "ortho"):
            ctrl[k] = 0.0
        cd = cam.data
        sc = scene
        V = [("L", 'CAMERA', cd, "lens"), ("sw", 'CAMERA', cd, "sensor_width"),
             ("sh", 'CAMERA', cd, "sensor_height"), ("fit", 'CAMERA', cd, "sensor_fit"),
             ("shx", 'CAMERA', cd, "shift_x"), ("shy", 'CAMERA', cd, "shift_y"),
             ("typ", 'CAMERA', cd, "type"), ("os", 'CAMERA', cd, "ortho_scale"),
             ("rx", 'SCENE', sc, "render.resolution_x"), ("ry", 'SCENE', sc, "render.resolution_y"),
             ("pax", 'SCENE', sc, "render.pixel_aspect_x"), ("pay", 'SCENE', sc, "render.pixel_aspect_y")]
        # H: the larger render side is the fitted one (sensor_fit AUTO) or the fit is forced
        H = "(fit == 1 or (fit == 0 and rx * pax >= ry * pay))"
        # hf: half size of the fitted side at distance 1 (perspective) or the ortho half scale
        hf = "(os / 2 if typ == 1 else (sh if fit == 2 else sw) / (2 * L))"
        ex = {
            "fw": "%s if %s else %s * rx * pax / (ry * pay)" % (hf, H, hf),
            "fh": "%s * ry * pay / (rx * pax) if %s else %s" % (hf, H, hf),
            "fcx": "shx * 2 * %s" % hf,
            "fcy": "shy * 2 * %s" % hf,
            "ortho": "1 if typ == 1 else 0",
        }
        for k, e in ex.items():
            _driver(ctrl, '["%s"]' % k, None, e, V)
        # camera scale, so planes can undo it
        for i, k in enumerate(("csx", "csy", "csz")):
            ctrl[k] = 1.0
            _driver(ctrl, '["%s"]' % k, None, "s", [("s", 'OBJECT', cam, "scale[%d]" % i)])
    return ctrl


def build(scene, flat, planes, plane_mesh, plane_material, existing):
    """planes: [(layer_key, layer_dict, depth)] nearest first. Returns the plane objects."""
    cam = scene.camera
    ctrl = _make_controller(scene, flat.name, cam)
    result = []
    for key, L, depth in planes:
        ob = existing.pop(key, None)
        if ob is None:
            ob = bpy.data.objects.new("%s.%s Plane" % (flat.name, L["name"]), plane_mesh)
            ob[PLANE_PROP] = flat.name
            ob[PLANE_LAYER] = key
            ob[PLANE_METHOD] = 'DRIVERS'
            ob["bfa_paint_distance"] = float(depth)
            scene.collection.objects.link(ob)
            ob.parent = cam
            _camera_only(ob)
            for axis, (prop_c, prop_s) in enumerate((("fcx", "csx"), ("fcy", "csy"))):
                V = [("d", 'OBJECT', ob, '["bfa_paint_distance"]'), ("o", 'OBJECT', ctrl, '["ortho"]'),
                     ("c", 'OBJECT', ctrl, '["%s"]' % prop_c), ("s", 'OBJECT', ctrl, '["%s"]' % prop_s)]
                _driver(ob, "location", axis, "c * (1 if o > 0.5 else d) / s", V)
            _driver(ob, "location", 2, "-d / s",
                    [("d", 'OBJECT', ob, '["bfa_paint_distance"]'), ("s", 'OBJECT', ctrl, '["csz"]')])
            for axis, (prop_c, prop_s) in enumerate((("fw", "csx"), ("fh", "csy"))):
                V = [("d", 'OBJECT', ob, '["bfa_paint_distance"]'), ("o", 'OBJECT', ctrl, '["ortho"]'),
                     ("c", 'OBJECT', ctrl, '["%s"]' % prop_c), ("s", 'OBJECT', ctrl, '["%s"]' % prop_s)]
                _driver(ob, "scale", axis, "2 * c * (1 if o > 0.5 else d) / s", V)
            ob.scale[2] = 1.0
        ob["bfa_paint_distance"] = float(depth)      # depth lives on the painting, sync.py writes it here
        mat = plane_material("%s.Plane" % L["image"].name, L["image"])
        ob.material_slots[0].link = 'OBJECT'
        ob.material_slots[0].material = mat
        result.append(ob)
    return result


def freeze(flat_name, snap, depth_by_key, placement):
    """Follow Camera off: put each plane where it is for the frozen camera and cut it loose from the camera (no
    parent, no drivers). The planes are rebuilt (live) when Follow Camera goes on again (sync.refresh)."""
    from mathutils import Euler, Matrix, Vector
    for o in [o for o in bpy.data.objects if o.get(PLANE_PROP) == flat_name and o.get(PLANE_METHOD) == 'DRIVERS']:
        d = depth_by_key.get(o.get(PLANE_LAYER), o.get("bfa_paint_distance", 1.0))
        c, e, sz = placement(snap, d)
        if o.animation_data is not None:
            o.animation_data_clear()
        o.parent = None
        o.matrix_world = Matrix.LocRotScale(Vector(c), Euler(e).to_quaternion(), Vector((sz[0], sz[1], 1.0)))
        o[PLANE_FROZEN] = 1


def remove(flat_name):
    for o in [o for o in bpy.data.objects if o.get(PLANE_PROP) == flat_name
              and o.get(PLANE_METHOD) == 'DRIVERS']:
        bpy.data.objects.remove(o)
    c = find_controller(flat_name)
    if c is not None:
        bpy.data.objects.remove(c)


def set_depths(flat_name, depth_by_key):
    n = 0
    for o in bpy.data.objects:
        if o.get(PLANE_PROP) == flat_name and o.get(PLANE_METHOD) == 'DRIVERS':
            d = depth_by_key.get(o.get(PLANE_LAYER))
            if d is not None and abs(o["bfa_paint_distance"] - d) > 1e-9:
                o["bfa_paint_distance"] = float(d)
                o.update_tag()
                n += 1
    return n
