# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Camera planes: drivers vs geometry nodes. Run: bforartists -b --factory-startup --python r1_planes_methods.py
# Optional env R1_ENGINE=CYCLES to repeat the render checks with Cycles.
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *      # noqa: E402,F401,F403

TOL = 1e-4
CASES = [("35mm 16:9", dict(w=480, h=270, lens=35), {}),
         ("50mm 4:3", dict(w=400, h=300, lens=50), {}),
         ("portrait AUTO", dict(w=270, h=480, lens=50), {}),
         ("ortho 16:9", dict(w=480, h=270, ortho=True), {}),
         ("shift + vertical fit", dict(w=480, h=270, lens=50), dict(shift_x=0.2, shift_y=-0.1, sensor_fit='VERTICAL')),
         ("camera scale 2", dict(w=480, h=270, lens=50), dict(scale=2)),
         ("portrait shift scale 2", dict(w=270, h=480, lens=35), dict(scale=2, shift_x=-0.15, shift_y=0.1))]
ENGINE = os.environ.get("R1_ENGINE", "BLENDER_EEVEE")
import rcommon                                         # noqa: E402
rcommon.ROBUST = ENGINE == 'CYCLES'


def setup(method, kw, mods, npaint=3, border=True, near=1.5, far=5.5, bias=0.0):
    reset()
    s = make_scene(**kw)
    s.render.engine = ENGINE
    if ENGINE == 'CYCLES':
        s.cycles.samples = 64
        s.cycles.use_denoising = False
    cd = s.camera.data
    for k, v in mods.items():
        if k == 'scale':
            s.camera.scale = (v, v, v)
        else:
            setattr(cd, k, v)
    bpy.data.objects["Plane"].location.z = -40
    flat = make_stack(s, npaint, border)
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=near, far=far, bias=bias, method=method)
    return s, flat


def live_changes(method):
    s, flat = setup(method, dict(w=480, h=270, lens=50), {})
    cd, cam = s.camera.data, s.camera

    def anim():
        cam.location = (0, -7, 0.5)
        cam.keyframe_insert("location", frame=1)
        cam.location = (2, -9, 1.5)
        cam.rotation_euler = (1.5, 0, 0.2)
        cam.keyframe_insert("location", frame=20)
        cam.keyframe_insert("rotation_euler", frame=20)
        s.frame_set(10)

    steps = [("lens 50 -> 85", lambda: setattr(cd, "lens", 85)),
             ("sensor width 36 -> 24", lambda: setattr(cd, "sensor_width", 24)),
             ("sensor fit -> VERTICAL", lambda: setattr(cd, "sensor_fit", 'VERTICAL')),
             ("shift x .2 y -.1", lambda: (setattr(cd, "shift_x", .2), setattr(cd, "shift_y", -.1))),
             ("resolution 480x270 -> 400x300", lambda: (setattr(s.render, "resolution_x", 400), setattr(s.render, "resolution_y", 300))),
             ("pixel aspect x 2", lambda: setattr(s.render, "pixel_aspect_x", 2.0)),
             ("-> orthographic, scale 6", lambda: (setattr(cd, "type", 'ORTHO'), setattr(cd, "ortho_scale", 6.0))),
             ("ortho scale 6 -> 3", lambda: setattr(cd, "ortho_scale", 3.0)),
             ("-> perspective again", lambda: setattr(cd, "type", 'PERSP')),
             ("camera scale 2", lambda: setattr(cam, "scale", (2, 2, 2))),
             ("camera animation, frame 10", anim)]
    for label, fn in steps:
        fn()
        dev, n = corner_dev(flat, s)
        check("%s live: %s" % (method, label), dev < TOL and n == 3, "dev %.2e, %d quads" % (dev, n))
    return s, flat


def depth_sync(method):
    s, flat = setup(method, dict(w=480, h=270, lens=50), {}, npaint=3)
    near, far, bias = 1.5, 5.5, 0.0
    check("%s depths initial 1.5 3.5 5.5" % method, plane_depths(flat, s) == [1.5, 3.5, 5.5], str(plane_depths(flat, s)))
    # 1. painting settings, then refresh (script write does not tag)
    spike.sync.set_settings(flat, 2.0, 8.0, 0.0)
    spike.sync.refresh(flat, s)
    check("%s near/far from the painting: 2, 5, 8" % method, plane_depths(flat, s) == [2.0, 5.0, 8.0], str(plane_depths(flat, s)))
    # 2. same through the depsgraph handler only
    flat["bfa_far"] = 14.0
    flat.update_tag()
    bpy.context.view_layer.update()
    got = plane_depths(flat, s)
    check("%s handler: far 14 reaches planes without refresh()" % method, got == [2.0, 8.0, 14.0], str(got))
    # 3. layer depth override (stack key)
    P2 = stack_min.layer(flat, 2)
    spike.sync.set_layer_depth(flat, 2, 4.0)
    flat.update_tag()
    bpy.context.view_layer.update()
    got = plane_depths(flat, s)
    check("%s handler: layer depth override 4.0" % method, 4.0 in got and len(got) == 3, str(got))
    spike.sync.set_layer_depth(flat, 2, 0.0)
    # 4. hide a layer, add a layer, opacity
    stack_min.layer(flat, 1)["visible"] = 0
    flat.update_tag()
    bpy.context.view_layer.update()
    check("%s handler: hiding a layer removes its plane" % method, len(plane_depths(flat, s)) == 2, str(plane_depths(flat, s)))
    stack_min.layer(flat, 1)["visible"] = 1
    tl.add_layer(flat, "P9", np.zeros((270, 480, 4), np.float32))
    flat.update_tag()
    bpy.context.view_layer.update()
    check("%s handler: a new layer gets a plane" % method, len(plane_depths(flat, s)) == 4, str(plane_depths(flat, s)))
    spike.sync.set_settings(flat, 1.5, 5.5, 0.0)
    spike.sync.refresh(flat, s)
    stack_min.layer(flat, 2)["opacity"] = 0.5
    flat.update_tag()
    bpy.context.view_layer.update()
    err, mean, out, exp = render_both(s, flat, "opacity")
    check("%s handler: layer opacity 0.5 shows in the render" % method, err < (3e-3 if ENGINE != 'CYCLES' else 0.1), "max err %.4f" % err)
    return s, flat


def render_quality(method):
    for label, kw, mods in CASES[:2] + CASES[3:5]:
        s, flat = setup(method, kw, mods)
        dev, n = corner_dev(flat, s)
        err, mean, out, exp = render_both(s, flat, label)
        tol = 2.5e-3 if ENGINE != 'CYCLES' else 0.1
        check("%s %s %s: planes render == flat over scene" % (ENGINE[:5], method, label), dev < TOL and err < tol,
              "corner dev %.2e, max err %.4f, mean %.2e" % (dev, err, mean))
    # overlapping order with alpha: 3 opaque rectangles on the same spot + a translucent one on top
    s, flat = setup(method, dict(w=480, h=270, lens=50), {}, npaint=3, border=False)
    w, h = 480, 270
    top = np.zeros((h, w, 4), np.float32)
    top[h // 5 + 5:h // 2 - 5, w // 10 + 5:w // 3 - 5] = (0.2, 0.2, 0.0, 0.4)      # premultiplied, alpha .4
    tl.add_layer(flat, "T", top)
    tl.flatten(flat)
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0, method=method)
    err, mean, out, exp = render_both(s, flat, "order")
    check("%s %s layer order with alpha (4 stacked layers)" % (ENGINE[:5], method), err < (2.5e-3 if ENGINE != 'CYCLES' else 0.1), "max err %.4f" % err)


def cost(method):
    s, flat = setup(method, dict(w=480, h=270, lens=50), {}, npaint=1)
    for k in range(29):
        a = np.zeros((270, 480, 4), np.float32)
        a[10 + 5 * k:14 + 5 * k, 20:400] = COLS[k % 8]
        tl.add_layer(flat, "C%d" % k, a)
    t = time.perf_counter()
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=20, bias=0.0, method=method)
    t_build = time.perf_counter() - t
    n = len(plane_depths(flat, s))
    t = time.perf_counter()
    for i in range(10):
        s.camera.data.lens = 40 + i
        bpy.context.view_layer.update()
        bpy.context.evaluated_depsgraph_get()
    t_upd = (time.perf_counter() - t) / 10
    obs = len(spike.find_planes(flat.name))
    t = time.perf_counter()
    for o in spike.find_planes(flat.name):
        o.hide_render = True
    render_file_array(s, "c0")
    t0 = time.perf_counter() - t
    for o in spike.find_planes(flat.name):
        o.hide_render = False
    t = time.perf_counter()
    render_file_array(s, "c1")
    t1 = time.perf_counter() - t
    drv = sum(len(o.animation_data.drivers) for o in bpy.data.objects if o.animation_data)
    check("%s 30 layers: %d planes, %d objects, %d drivers" % (method, n, obs, drv), n == 30,
          "build %.3f s, camera-edit update %.4f s, EEVEE render %.2f s vs %.2f s without planes" % (t_build, t_upd, t1, t0))


def camera_switch(method):
    """The scene camera changes (directly, and through camera markers on the timeline): the planes stay on the
    frame of whichever camera is active. A second camera with another lens, sensor, shift and position."""
    # Drivers are parented to the camera they were made for: after a switch they are NOT fitted (known limit,
    # printed as INFO). That is why Geometry Nodes is the default; only NODES is asserted.
    check = globals()["check"] if method == 'NODES' else (lambda label, ok, extra="": print("INFO (known limit of drivers) fitted=%s: %s %s" % (bool(ok), label, extra), flush=True))
    s, flat = setup(method, dict(w=480, h=270, lens=50), {})
    cam1 = s.camera
    cd2 = bpy.data.cameras.new("Cam2")
    cd2.lens, cd2.sensor_width, cd2.shift_x, cd2.shift_y = 85.0, 24.0, 0.1, -0.05
    cam2 = bpy.data.objects.new("Cam2", cd2)
    s.collection.objects.link(cam2)
    cam2.location = (1.5, -9, 2.0)
    cam2.rotation_euler = (1.4, 0, 0.15)
    s.camera = cam2
    bpy.context.view_layer.update()
    dev, n = corner_dev(flat, s)
    check("%s camera switch: planes fitted to the new camera (corner dev %.1e)" % (method, dev), dev < TOL and n == 3, "%d quads" % n)
    depths2 = plane_depths(flat, s)
    # expected: the depths the painting asks for (sync.depths: Near / Far / Bias and the layers' own depth),
    # measured along the new camera's axis; never a comparison of the measurement with itself
    expected = sorted(round(d, 4) for d in spike.sync.depths(flat))
    check("%s camera switch: depths measured from the new camera equal the painting's depths" % method,
          len(depths2) == 3 and np.allclose(depths2, expected, atol=2e-3), "measured %s expected %s" % (depths2, expected))
    s.camera = cam1
    bpy.context.view_layer.update()
    dev, n = corner_dev(flat, s)
    check("%s camera switch back: fitted again (corner dev %.1e)" % (method, dev), dev < TOL and n == 3)
    # camera markers: cam1 at frame 1, cam2 at frame 10, cam1 again at frame 20
    for frame, cam in ((1, cam1), (10, cam2), (20, cam1)):
        m = s.timeline_markers.new("M%d" % frame, frame=frame)
        m.camera = cam
    for frame, cam in ((1, cam1), (5, cam1), (10, cam2), (15, cam2), (20, cam1), (12, cam2), (3, cam1)):
        s.frame_set(frame)
        bpy.context.view_layer.update()
        dev, n = corner_dev(flat, s)
        check("%s camera marker, frame %d: active camera %s, planes fitted (corner dev %.1e)" % (method, frame, s.camera.name, dev),
              s.camera == cam and dev < TOL and n == 3, "%d quads" % n)
    # and the picture follows too: a render at frame 15 (Cam2) equals the painting over the scene seen by Cam2
    s.frame_set(15)
    s.render.filter_size = 0.01
    err, mean, out, exp = render_both(s, flat, "camswitch")
    check("%s camera marker, frame 15: render equals flat over the scene" % method, err < 2.5e-3, "max err %.4f" % err)


def save_reload(method):
    s, flat = setup(method, dict(w=480, h=270, lens=50), {})
    path = os.path.join(TMP, "r1_%s.blend" % method)
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    bpy.ops.wm.open_mainfile(filepath=path)
    s = bpy.context.scene
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    s.camera.data.lens = 24
    dev, n = corner_dev(flat, s)
    check("%s after save + reload: planes follow a lens change" % method, dev < TOL and n == 3, "dev %.2e, %d quads" % (dev, n))
    s.camera.data.lens = 24
    err, mean, out, exp = render_both(s, flat, "reload")
    check("%s after save + reload: render still equals flat" % method, err < 2.5e-3, "max err %.4f" % err)
    # removing works after reload (handler state is gone, objects remain)
    bpy.ops.bfa_paint.camera_planes_remove(image_name=flat.name)
    check("%s after reload: Remove Planes works" % method, len(spike.find_planes(flat.name)) == 0)


if __name__ == "__main__":
    only = os.environ.get("R1_ONLY", "")
    for method in ('DRIVERS', 'NODES'):
        if only and only != method:
            continue
        if ENGINE != 'CYCLES':
            for label, kw, mods in CASES:
                s, flat = setup(method, kw, mods)
                dev, n = corner_dev(flat, s)
                check("%s %s: corners on the frame, depths %s" % (method, label, plane_depths(flat, s)),
                      dev < TOL and n == 3, "dev %.2e" % dev)
            live_changes(method)
            depth_sync(method)
            camera_switch(method)
            cost(method)
            save_reload(method)
        render_quality(method)
    finish("r1")
