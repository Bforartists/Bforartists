# Reviewer regression test (adapted: expectations after the second round of fixes)
# Review windowed test (quits itself). env REVIEW_OUT=<file>
import bpy, numpy as np, sys, os, time, statistics
sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\cpp")
from common import make_img, set_color, build_stack

OUT = os.environ.get("REVIEW_OUT", r"D:\bfa_wt\paint-spike\tmp\after\rev_memfile_out.txt")
def log(*a):
    s = "RESULT " + " ".join(str(x) for x in a)
    print(s, flush=True)
    with open(OUT, "a") as f:
        f.write(s + "\n")

def pix(img):
    p = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(img.size[1], img.size[0], 4)

def changed(a, b):
    return int((np.abs(a - b).max(axis=2) > 1e-4).sum())

S = {"step": 0}
def ctx():
    return bpy.context.temp_override(window=S["win"], area=S["area"], region=S["region"])

def pts_zigzag(n, u0=0.2, u1=0.8, vc=0.5, amp=0.25):
    v2d = S["region"].view2d
    out = []
    for i in range(n):
        t = i / max(n - 1, 1)
        out.append(v2d.view_to_region(u0 + (u1 - u0) * t, vc + amp * np.sin(t * 20.0), clip=False))
    return out

def pts_uv(uvs):
    v2d = S["region"].view2d
    return [v2d.view_to_region(u, v, clip=False) for u, v in uvs]

def stroke(pts):
    elems = [{"name": "", "is_start": i == 0, "location": (0, 0, 0), "mouse": p, "mouse_event": p,
              "pressure": 1.0, "size": 20.0, "time": i * 0.01, "x_tilt": 0.0, "y_tilt": 0.0}
             for i, p in enumerate(pts)]
    with ctx():
        t = time.perf_counter()
        r = bpy.ops.paint.image_paint(stroke=elems)
        return r, (time.perf_counter() - t) * 1000

def show(img):
    S["space"].image = img

def fit():
    with ctx():
        bpy.ops.image.view_all(fit_view=True)

def reflatten_copy(flat):
    """Full re-flatten result without disturbing the current flat: copy pixels, flatten, read, restore."""
    cur = pix(flat).copy()
    bpy.ops.image.bfa_layers_flatten(image=flat.name)
    full = pix(flat).copy()
    flat.pixels.foreach_set(cur.ravel()); flat.update()
    return full

def L(flat, i):
    return bpy.data.images[flat["bfa_paint"]["layers"]["L%03d" % i]["image"].name]

steps = []
def step(f):
    steps.append(f); return f

@step
def s_setup():
    ts = bpy.context.scene.tool_settings
    ts.image_paint.mode = 'IMAGE'
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    sp.image = make_img("tmp_for_editor", 8, 8, False)
    sp.mode = 'PAINT'
    S.update(win=win, area=area, space=sp, region=next(r for r in area.regions if r.type == 'WINDOW'))
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.brush")
        bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                     relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
    br = ts.image_paint.brush
    br.color = (1.0, 0.0, 0.0); br.size = 40; br.strength = 1.0
    log("brush", br.name)


def snap(flat_name, n_layers):
    f = bpy.data.images[flat_name]
    d = {"flat": pix(f).copy()}
    for i in range(n_layers):
        d[i] = pix(L(f, i)).copy()
    return d

def props(flat_name):
    f = bpy.data.images[flat_name]
    return (round(f["bfa_paint"]["layers"]["L002"]["opacity"], 2), ("extra_" + flat_name) in bpy.data.images, round(bpy.data.objects["Cube"].location.x, 2))

def compare(flat_name, n_layers, exp):
    f = bpy.data.images[flat_name]
    out = []
    got = snap(flat_name, n_layers)
    for k in [0, 1, 2][:n_layers]:
        out.append("L%d:%s" % (k, "ok" if changed(got[k], exp[k]) == 0 else "LOST(%d)" % changed(got[k], exp[k])))
    out.append("flat:%s" % ("ok" if changed(got["flat"], exp["flat"]) == 0 else "LOST(%d)" % changed(got["flat"], exp["flat"])))
    return " ".join(out), all("ok" in o for o in out)

def make_variant(name, packed):
    if "Cube" not in bpy.data.objects:
        ob = bpy.data.objects.new("Cube", None); bpy.context.scene.collection.objects.link(ob)
    f = make_img(name, 256, 256, False)
    build_stack(f, [dict(name="base", color=[0.2, 0.4, 0.6, 1]), dict(name="paint", color=[0, 0, 0, 0]),
                    dict(name="top", color=[0, 1, 0, 1], opacity=0.5)])
    f["bfa_paint"]["active"] = 1
    bpy.ops.image.bfa_layers_flatten(image=name)
    if packed:
        for i in range(3):
            L(f, i).pack()
    return f

VARIANTS = [(k, p) for k in ("opacity", "move", "newimage", "move+update_all_layers", "move+update_paint_layer_only", "touch_layer_idprop", "touch_layer_idprop+update") for p in (False, True)]
for vi, (kind, packed) in enumerate(VARIANTS):
    name = "v%d" % vi
    def mk(name=name, packed=packed):
        f = make_variant(name, packed); show(f); S["f"] = f
    mk.__name__ = "mk%d" % vi
    step(mk)
    def fitv():
        fit()
    fitv.__name__ = "fit%d" % vi
    step(fitv)
    def run(name=name, kind=kind, packed=packed):
        tag = "%s change, %s layers" % (kind, "PACKED" if packed else "unpacked generated")
        with ctx():
            bpy.ops.ed.undo_push(message="s0")
        pr = [props(name)]
        st = [snap(name, 3)]                       # state0
        stroke(pts_zigzag(25, vc=0.35))             # image step 1
        st.append(snap(name, 3)); pr.append(props(name))   # state1
        f = bpy.data.images[name]
        if kind == "opacity":
            f["bfa_paint"]["layers"]["L002"]["opacity"] = 0.8
            bpy.ops.image.bfa_layers_flatten(image=name)
        elif kind.startswith("move"):
            bpy.data.objects["Cube"].location.x += 1.0
            if kind.endswith("update_all_layers"):
                for i in range(3): L(f, i).update()      # tags ID_RECALC_SOURCE on every layer
            elif kind.endswith("paint_layer_only"):
                L(f, 1).update()
        elif kind.startswith("touch_layer_idprop"):
            bpy.data.objects["Cube"].location.x += 1.0
            L(f, 1)["marker"] = len(kind)             # changes the layer Image ID chunk
            if kind.endswith("update"):
                L(f, 1).update()                      # + ID_RECALC_SOURCE
        elif kind == "rename_layer":
            bpy.data.objects["Cube"].location.x += 1.0
            L(f, 1).colorspace_settings.name = "Linear Rec.709"  # changes the Image ID chunk
        elif kind == "newimage":
            make_img("extra_" + name, 16, 16, False)
        with ctx():
            bpy.ops.ed.undo_push(message="memfile change")
        st.append(snap(name, 3)); pr.append(props(name))   # state2
        stroke(pts_zigzag(25, vc=0.7))              # image step 2
        st.append(snap(name, 3)); pr.append(props(name))   # state3
        seq = [("undo", 2), ("undo", 1), ("undo", 0), ("redo", 1), ("redo", 2), ("redo", 3)]
        res = []
        for op, idx in seq:
            with ctx():
                getattr(bpy.ops.ed, op)()
            txt, ok = compare(name, 3, st[idx])
            res.append("%s->state%d: %s | non-pixel state (opacity, extra image, cube x) %s %s" % (
                op, idx, txt, props(name), "memfile-decoded" if props(name) == pr[idx] and len(set(pr)) > 1 else "MISMATCH"))
        log("MEMFILE", tag, "| sanity: px changed s0->s1 paint layer=%d, s2->s3 paint layer=%d, flat s0->s3=%d" % (
            changed(st[0][1], st[1][1]), changed(st[2][1], st[3][1]), changed(st[0]["flat"], st[3]["flat"])))
        for r in res:
            log("   ", r)
    run.__name__ = "run%d" % vi
    step(run)

def phase():
    i = S["step"]; S["step"] += 1
    if i >= len(steps):
        bpy.ops.wm.quit_blender(); return None
    try:
        steps[i]()
    except Exception as e:
        import traceback
        log("EXCEPTION in", steps[i].__name__, repr(e), traceback.format_exc().replace("\n", " | "))
    return 0.4

bpy.app.timers.register(phase, first_interval=1.0)
