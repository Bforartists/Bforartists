# Windowed run: blender --factory-startup --python test_stroke.py   (quits itself)
import bpy, numpy as np, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

OUT = os.environ.get("STROKE_OUT", "stroke_results.txt")
def log(*a):
    s = "RESULT " + " ".join(str(x) for x in a)
    print(s, flush=True)
    with open(OUT, "a") as f:
        f.write(s + "\n")

def pix(img):
    p = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(img.size[1], img.size[0], 4)

state = {"step": 0}

def setup_editor(img):
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area.type = 'IMAGE_EDITOR'
    space = area.spaces.active
    space.image = img
    space.mode = 'PAINT'
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return win, area, region, space

def stroke_points(region, n, size_frac=0.6):
    # zigzag across the middle of the image, region coordinates
    v2d = region.view2d
    pts = []
    for i in range(n):
        t = i / max(n - 1, 1)
        u = 0.2 + 0.6 * t
        v = 0.5 + 0.25 * np.sin(t * 20.0)
        x, y = v2d.view_to_region(u, v, clip=False)
        pts.append((x, y))
    return pts

def run_stroke(win, area, region, pts):
    elems = []
    for i, (x, y) in enumerate(pts):
        elems.append({"name": "", "is_start": i == 0, "location": (0, 0, 0), "mouse": (x, y),
                      "mouse_event": (x, y), "pressure": 1.0, "size": 20.0,
                      "time": i * 0.01, "x_tilt": 0.0, "y_tilt": 0.0})
    with bpy.context.temp_override(window=win, area=area, region=region):
        t = time.perf_counter()
        r = bpy.ops.paint.image_paint(stroke=elems)
        return r, (time.perf_counter() - t) * 1000

def phase():
    s = state["step"]
    state["step"] += 1
    try:
        if s == 0:
            ts = bpy.context.scene.tool_settings
            ts.image_paint.mode = 'IMAGE'
            tmp = make_img("tmp_for_editor", 8, 8, False)
            state["win"], state["area"], state["region"], state["space"] = setup_editor(tmp)
            with bpy.context.temp_override(window=state["win"], area=state["area"], region=state["region"]):
                log("ctx", bpy.context.space_data, bpy.context.mode, bpy.context.scene, bpy.context.view_layer, bpy.context.object)
                log("tool", bpy.ops.wm.tool_set_by_id(name="builtin.brush"), ts.image_paint.brush)
                r = bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                                 relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
            br = ts.image_paint.brush
            log("brush activate", r, br.name if br else None)
            br.color = (1.0, 0.0, 0.0)
            br.size = 40
            br.strength = 1.0
            flat = make_img("flat", 512, 512, False)
            build_stack(flat, [
                dict(name="base", color=[0.2, 0.4, 0.6, 1.0]),
                dict(name="paint", color=[0.0, 0.0, 0.0, 0.0]),
                dict(name="top", color=[0.0, 1.0, 0.0, 1.0], opacity=0.5),
            ])
            # active = paint layer (index 1) so the top layer lies over the stroke
            flat["bfa_paint"]["active"] = 1
            bpy.ops.image.bfa_layers_flatten(image="flat")
            state["flat"] = flat
            state["space"].image = flat
            return 0.5
        if s == 1:
            with bpy.context.temp_override(window=state["win"], area=state["area"], region=state["region"]):
                bpy.ops.image.view_all(fit_view=True)
            return 0.5
        if s == 2:
            with bpy.context.temp_override(window=state["win"], area=state["area"], region=state["region"]):
                bpy.ops.ed.undo_push(message="spike base")
            flat = state["flat"]
            layer = {n: bpy.data.images["flat." + n] for n in ("base", "paint", "top")}
            before = {k: pix(v).copy() for k, v in layer.items()}
            flat_before = pix(flat).copy()
            layer["paint"]["marker"] = 1  # set after the memfile base step: survives only an image-undo-step undo
            pts = stroke_points(state["region"], 40)
            r, ms = run_stroke(state["win"], state["area"], state["region"], pts)
            log("stroke operator returned", r, "%.1f ms" % ms)
            after = {k: pix(v) for k, v in layer.items()}
            for k in layer:
                log("layer", k, "changed pixels:", int((np.abs(after[k] - before[k]).max(axis=2) > 1e-4).sum()))
            fa = pix(flat)
            log("flat changed pixels:", int((np.abs(fa - flat_before).max(axis=2) > 1e-4).sum()))
            # expected flat = flatten from layers, recomputed by operator onto a copy
            exp_flat = fa.copy()
            bpy.ops.image.bfa_layers_flatten(image="flat")
            full = pix(flat)
            log("flat after stroke equals a full re-flatten: maxdiff=%.5f" % np.abs(full - exp_flat).max())
            state.update(before=before, flat_before=flat_before, after_flat=exp_flat.copy(), after_layers={k: v.copy() for k, v in after.items()})
            # undo
            with bpy.context.temp_override(window=state["win"], area=state["area"], region=state["region"]):
                bpy.ops.ed.undo()
            flat = bpy.data.images["flat"]; layer = {n: bpy.data.images["flat." + n] for n in ("base", "paint", "top")}
            ul = pix(layer["paint"]); uf = pix(flat)
            log("undo kept marker set after base memfile step (=> image undo step, not memfile):", "marker" in bpy.data.images["flat.paint"].keys())
            log("undo: paint layer back to original: maxdiff=%.5f" % np.abs(ul - before["paint"]).max())
            log("undo: flat back to original: maxdiff=%.5f" % np.abs(uf - flat_before).max())
            with bpy.context.temp_override(window=state["win"], area=state["area"], region=state["region"]):
                bpy.ops.ed.redo()
            flat = bpy.data.images["flat"]; layer = {n: bpy.data.images["flat." + n] for n in ("base", "paint", "top")}
            rl = pix(layer["paint"]); rf = pix(flat)
            log("redo: paint layer equals stroked: maxdiff=%.5f" % np.abs(rl - state["after_layers"]["paint"]).max())
            log("redo: flat equals stroked flat: maxdiff=%.5f" % np.abs(rf - state["after_flat"]).max())
            return 0.5
        if s == 3:
            # plain image still behaves as before
            plain = make_img("plain", 512, 512, False)
            set_color(plain, [1, 1, 1, 1])
            state["space"].image = plain
            state["plain"] = plain
            return 0.5
        if s == 4:
            with bpy.context.temp_override(window=state["win"], area=state["area"], region=state["region"]):
                bpy.ops.image.view_all(fit_view=True)
            return 0.5
        if s == 5:
            plain = state["plain"]
            b = pix(plain).copy()
            r, ms = run_stroke(state["win"], state["area"], state["region"], stroke_points(state["region"], 40))
            a = pix(plain)
            log("plain image stroke:", r, "changed pixels", int((np.abs(a - b).max(axis=2) > 1e-4).sum()), "%.1f ms" % ms)
            # timing: 4K plain vs 4K layered (layer 3 of 10) , long stroke
            big = make_img("big_plain", 4096, 4096, False); set_color(big, [1, 1, 1, 1])
            state["space"].image = big
            return 0.5
        if s == 6:
            with bpy.context.temp_override(window=state["win"], area=state["area"], region=state["region"]):
                bpy.ops.image.view_all(fit_view=True)
            return 0.5
        if s == 7:
            ts = []
            for _ in range(3):
                r, ms = run_stroke(state["win"], state["area"], state["region"], stroke_points(state["region"], 300)); ts.append(ms)
            log("4K plain stroke 300 points ms:", [round(t) for t in ts])
            state["t_plain"] = ts
            flat = make_img("big_flat", 4096, 4096, False)
            build_stack(flat, [dict(name="L%d" % i, color=[0.1 * i, 0.5, 0.5, 1.0 if i == 0 else 0.0]) for i in range(10)])
            flat["bfa_paint"]["active"] = 2
            bpy.ops.image.bfa_layers_flatten(image="big_flat")
            state["space"].image = flat
            return 0.5
        if s == 8:
            with bpy.context.temp_override(window=state["win"], area=state["area"], region=state["region"]):
                bpy.ops.image.view_all(fit_view=True)
            return 0.5
        if s == 9:
            ts = []
            for _ in range(3):
                r, ms = run_stroke(state["win"], state["area"], state["region"], stroke_points(state["region"], 300)); ts.append(ms)
            log("4K layered (active layer 3 of 10) stroke 300 points ms:", [round(t) for t in ts])
            bpy.ops.wm.quit_blender()
            return None
    except Exception as e:
        import traceback
        log("EXCEPTION in step", s, repr(e), traceback.format_exc().replace("\n", " | "))
        bpy.ops.wm.quit_blender()
        return None

bpy.app.timers.register(phase, first_interval=1.0)
