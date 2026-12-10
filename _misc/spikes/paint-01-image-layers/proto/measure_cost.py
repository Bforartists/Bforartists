# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Cost of a layer parameter change and of an ordinary (non-layer) undo with a big layered painting in the file.
#   bforartists.exe --factory-startup --python measure_cost.py        (windowed, quits by itself)
# env: OUT=<result file>  SIZE=4096  NLAYERS=30  FLOAT=0|1
# Works on the pre-prototype build and on the new one: it only uses image.bfa_layer_set and ed.undo/redo.
import bpy, numpy as np, os, time, statistics

OUT = os.environ.get("OUT", r"D:\bfa_wt\paint-spike\tmp\proto\measure_cost.txt")
SIZE = int(os.environ.get("SIZE", "4096"))
NL = int(os.environ.get("NLAYERS", "30"))
FLT = os.environ.get("FLOAT", "0") == "1"
open(OUT, "w").close()
S = {"i": 0}


def log(*a):
    s = " ".join(str(x) for x in a)
    print("RESULT", s, flush=True)
    with open(OUT, "a") as f:
        f.write(s + "\n")


def ctx():
    return bpy.context.temp_override(window=S["win"], area=S["area"], region=S["region"])


def med(v):
    return statistics.median(v)


def run():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area.type = 'IMAGE_EDITOR'
    S.update(win=win, area=area, region=next(r for r in area.regions if r.type == 'WINDOW'))
    bpy.context.preferences.edit.undo_steps = 64
    flat = bpy.data.images.new("flat", SIZE, SIZE, alpha=True, float_buffer=FLT)
    rng = np.random.default_rng(1)
    grp = {}
    for i in range(NL):
        im = bpy.data.images.new("flat.L%02d" % i, SIZE, SIZE, alpha=True, float_buffer=FLT)
        a = np.full((SIZE, SIZE, 1), 0.5, np.float32)
        px = np.concatenate([rng.random((SIZE, SIZE, 3), dtype=np.float32) * (a if FLT else 1), a], -1)
        im.pixels.foreach_set(px.ravel())
        grp["L%03d" % i] = {"image": im, "name": "L%d" % i, "visible": 1, "locked": 0, "opacity": 1.0,
                            "blend": 0, "reference": 0, "offset_x": 0, "offset_y": 0}
    flat["bfa_paint"] = {"version": 1, "active": NL - 1, "count": NL, "layers": grp}
    flat.use_fake_user = True
    area.spaces.active.image = flat
    ob = bpy.data.objects.new("Cube", None)
    bpy.context.scene.collection.objects.link(ob)
    with ctx():
        bpy.ops.image.bfa_layers_flatten(image="flat")
        bpy.ops.ed.undo_push(message="state0")
    log("setup: %d layers %dx%d %s" % (NL, SIZE, SIZE, "float" if FLT else "byte"))
    # 1. parameter change (opacity) through the native operator
    t = []
    for i in range(8):
        t0 = time.perf_counter()
        with ctx():
            bpy.ops.image.bfa_layer_set(image="flat", index=10, opacity=0.9 - 0.05 * i)
        t.append((time.perf_counter() - t0) * 1000)
    log("opacity change (image.bfa_layer_set) ms: median %.1f  min %.1f  max %.1f  all %s" % (
        med(t), min(t), max(t), " ".join("%.0f" % x for x in t)))
    # 2. ordinary undo / redo: the steps do not touch any image
    tu, tr = [], []
    for i in range(8):
        ob.location.x += 1.0
        with ctx():
            bpy.ops.ed.undo_push(message="move cube %d" % i)
    for i in range(8):
        t0 = time.perf_counter()
        with ctx():
            bpy.ops.ed.undo()
        tu.append((time.perf_counter() - t0) * 1000)
    for i in range(8):
        t0 = time.perf_counter()
        with ctx():
            bpy.ops.ed.redo()
        tr.append((time.perf_counter() - t0) * 1000)
    log("ordinary undo ms: median %.1f  min %.1f  max %.1f  all %s" % (med(tu), min(tu), max(tu), " ".join("%.0f" % x for x in tu)))
    log("ordinary redo ms: median %.1f  min %.1f  max %.1f  all %s" % (med(tr), min(tr), max(tr), " ".join("%.0f" % x for x in tr)))


def phase():
    try:
        run()
    except Exception as e:
        import traceback
        log("EXCEPTION", repr(e), traceback.format_exc().replace("\n", " | "))
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(phase, first_interval=1.0)
