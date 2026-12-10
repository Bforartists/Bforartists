# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# (copy of undo/test_layer_ops_undo.py for the prototype, a rename step added)
# Every state is read twice: first WITHOUT any refresh call (the test waits for the native lazy refresh and
# compares the stored flat with the independent numpy blend of the layers), then after an explicit refresh
# (compared with the state recorded when it was made).
# Acceptance test: native layer operations, undo / redo exactness (windowed, brush strokes).
#
#   bforartists --factory-startup --enable-event-simulate --python test_layer_ops_undo.py
#
# env: FLOAT=0|1  MODE=walk|save|history  SIZE=512  TAG=<name>  NEG=<operator name to break>
#      OUTDIR=D:\bfa_wt\paint-spike2\tmp
# Sequence: see STEPS. After EVERY step the pixels of every layer, the stack description and the
# numpy composite are recorded. Then: undo walk, redo walk, random walk (60 moves). MODE=save packs and
# saves in the middle (step 9) and continues; MODE=history replaces the walks by random jumps through
# ed.undo_history. At the end the final state is written (npz + .blend) for verify_reload.py.
import bpy, numpy as np, os, sys, time, random, json

FLT = os.environ.get("FLOAT", "0") == "1"
MODE = os.environ.get("MODE", "walk")
SIZE = int(os.environ.get("SIZE", "512"))
TAG = os.environ.get("TAG", "%s_%s" % (MODE, "float" if FLT else "byte"))
OUTDIR = os.environ.get("OUTDIR", r"D:\bfa_wt\paint-spike\tmp\proto")
OUT = os.path.join(OUTDIR, "undo_%s.txt" % TAG)
os.environ["BFA_LAYERS_LOG"] = os.path.join(OUTDIR, "oplog_%s.txt" % TAG)
FLAT = "flat"
TOL = 0.0 if FLT else (0.5 / 255.0 + 1e-6)
open(OUT, "w").close()
if os.path.exists(os.environ["BFA_LAYERS_LOG"]):
    os.remove(os.environ["BFA_LAYERS_LOG"])


def log(*a):
    s = " ".join(str(x) for x in a)
    print("RESULT", s, flush=True)
    with open(OUT, "a") as f:
        f.write(s + "\n")


S = {"i": 0}
FAILS = []


def ctx():
    return bpy.context.temp_override(window=S["win"], area=S["area"], region=S["region"])


def make_img(name, w, h, flt):
    return bpy.data.images.new(name, w, h, alpha=True, float_buffer=flt)


def pix(img):
    p = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(img.size[1], img.size[0], 4)


def ndiff(a, b, tol=None):
    t = TOL if tol is None else tol
    return int((np.abs(a - b).max(axis=2) > t).sum())


def stack_of(flat):
    p = flat.get("bfa_paint")
    if p is None:
        return None
    out = []
    for i in range(p["count"]):
        g = p["layers"]["L%03d" % i]
        im = g["image"]
        out.append((im.name if im else None, g["name"], int(g["visible"]), int(g["locked"]),
                    round(float(g["opacity"]), 6), int(g["blend"]), int(g["reference"])))
    return {"active": int(p["active"]), "layers": out}


def composite(layers):
    """layers: list of (px, visible, reference, opacity); float32 numpy, bottom first. Mix only."""
    h, w = layers[0][0].shape[:2] if layers else (SIZE, SIZE)
    acc = np.zeros((h, w, 4), np.float32)
    for px, vis, ref, op in layers:
        if not vis or ref or op <= 0:
            continue
        if FLT:
            pm = px
        else:
            pm = px.copy()
            pm[..., :3] *= pm[..., 3:4]
        a = pm[..., 3:4] * np.float32(op) if False else px[..., 3:4] * np.float32(op)
        acc = acc * (1 - a) + pm * np.float32(op)
    if not FLT:
        out = acc.copy()
        al = acc[..., 3:4]
        np.divide(acc[..., :3], al, out=out[..., :3], where=al > 0)
        out[..., :3][(al <= 0)[..., 0]] = 0
        return out
    return acc


def stale_now():
    with ctx():
        return 'FINISHED' in bpy.ops.image.bfa_layers_refresh(check_only=True)


def snap():
    """Generator (use `yield from snap()`). The stored picture is refreshed lazily (out of date rule). First the
    lazy refresh is awaited without calling refresh, the stored flat is read as it is (`flat_lazy`); then an
    explicit refresh makes `flat` the comparison value of the recorded states."""
    waited = 0.0
    while stale_now() and waited < 3.0:
        yield 0.05
        waited += 0.05
    lazy_ok = not stale_now()
    flat = bpy.data.images.get(FLAT)
    flat_lazy = pix(flat).copy() if flat else None
    with ctx():
        bpy.ops.image.bfa_layers_refresh()
    st = {"stack": None, "layers": [], "flat": pix(flat).copy() if flat else None,
          "flat_lazy": flat_lazy, "lazy_ok": lazy_ok}
    s = stack_of(flat) if flat else None
    st["stack"] = s
    comp_in = []
    if s:
        p = flat["bfa_paint"]
        for i, (iname, nm, vis, lk, op, bl, ref) in enumerate(s["layers"]):
            px = pix(bpy.data.images[iname]).copy()
            st["layers"].append(px)
            comp_in.append((px, vis, ref, op))
        st["comp"] = composite(comp_in)
    st["images"] = sorted(im.name for im in bpy.data.images if im.name != "tmp_for_editor")
    st["obx"] = round(bpy.data.objects["Cube"].location.x, 4)
    return st


def compare(got, exp, label):
    errs = []
    if got["stack"] != exp["stack"]:
        errs.append("stack description differs: got %s expected %s" % (got["stack"], exp["stack"]))
    if got["images"] != exp["images"]:
        errs.append("image datablocks differ: got-only %s missing %s" % (
            sorted(set(got["images"]) - set(exp["images"])), sorted(set(exp["images"]) - set(got["images"]))))
    if got["obx"] != exp["obx"]:
        errs.append("object x %s != %s" % (got["obx"], exp["obx"]))
    if len(got["layers"]) == len(exp["layers"]):
        for i, (a, b) in enumerate(zip(got["layers"], exp["layers"])):
            n = ndiff(a, b) if a.shape == b.shape else -1
            if n:
                errs.append("layer %d: %d px differ" % (i, n))
        if "comp" in got and "comp" in exp:
            n = ndiff(got["comp"], exp["comp"])
            if n:
                errs.append("composite: %d px differ" % n)
    if got["flat"] is not None and exp["flat"] is not None:
        n = ndiff(got["flat"], exp["flat"])
        if n:
            errs.append("flat image: %d px differ" % n)
    # flat must also equal the numpy composite of its own layers (independent of the recorded flat)
    if got["stack"] and "comp" in got:
        ct = 1.5 / 255 if not FLT else 2e-4
        n = ndiff(got["flat"], got["comp"], ct)
        if n:
            errs.append("flat (after refresh) vs numpy composite of its layers: %d px differ (tol %g)" % (n, ct))
        # no refresh call: what the lazy refresh alone produced
        if not got["lazy_ok"]:
            errs.append("the stored flat was still out of date 3 s after the change (lazy refresh did not run)")
        elif got["flat_lazy"] is not None:
            n = ndiff(got["flat_lazy"], got["comp"], ct)
            if n:
                errs.append("flat (lazy refresh only, no refresh call) vs numpy composite: %d px differ (tol %g)" % (n, ct))
    return errs


def check(label, got, exp):
    errs = compare(got, exp, label)
    log("%-34s %s" % (label, "ok" if not errs else "MISMATCH"))
    for e in errs:
        log("      ", e)
        FAILS.append((label, e))
    return not errs


def region_pts(n, vc, amp=0.2, u0=0.15, u1=0.85, k=12.0):
    v2d = S["region"].view2d
    out = []
    for i in range(n):
        t = i / max(n - 1, 1)
        out.append(v2d.view_to_region(u0 + (u1 - u0) * t, vc + amp * np.sin(t * k), clip=False))
    return out


def stroke(vc, color):
    br = bpy.context.scene.tool_settings.image_paint.brush
    br.color = color
    elems = [{"name": "", "is_start": i == 0, "location": (0, 0, 0), "mouse": p, "mouse_event": p,
              "pressure": 1.0, "size": 24.0, "time": i * 0.01, "x_tilt": 0.0, "y_tilt": 0.0}
             for i, p in enumerate(region_pts(30, vc))]
    with ctx():
        return bpy.ops.paint.image_paint(stroke=elems)


def active_index():
    return int(bpy.data.images[FLAT]["bfa_paint"]["active"])


def count():
    return int(bpy.data.images[FLAT]["bfa_paint"]["count"])


def dump(tag):
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag=tag, filepath=os.environ["BFA_LAYERS_LOG"])


def undo():
    with ctx():
        return bpy.ops.ed.undo()


def redo():
    with ctx():
        return bpy.ops.ed.redo()


def op(_n, **kw):
    with ctx():
        return getattr(bpy.ops.image, _n)(image=FLAT, **kw)


# ---- the sequence ------------------------------------------------------------------------------
def s1(): return op("bfa_make_layered")
def s2(): return op("bfa_layer_new")
def s3(): return stroke(0.35, (1.0, 0.0, 0.0))
def s4(): return op("bfa_layer_new_from_image", source="src_img")
def s5(): return stroke(0.6, (0.0, 1.0, 0.0))
def s6(): return op("bfa_layer_duplicate")
def s7(): return op("bfa_layer_set", opacity=0.5)
def s8():
    bpy.data.objects["Cube"].location.x += 1.0
    with ctx():
        return bpy.ops.ed.undo_push(message="move cube")
def s9(): return op("bfa_layer_merge_down")
def s10(): return stroke(0.5, (0.0, 0.0, 1.0))
def s11(): return op("bfa_layer_move", direction=-1)
def s12(): return op("bfa_layer_delete", index=max(active_index() - 1, 0))
def s13():
    make_img("extra", 16, 16, False)
    with ctx():
        return bpy.ops.ed.undo_push(message="new image")
def s14(): return stroke(0.25, (1.0, 1.0, 0.0))
def s15(): return op("bfa_layer_set", index=0, visible=False)
def s15b(): return op("bfa_layer_set", index=0, name="Renamed by panel")
def s16(): return op("bfa_layer_delete")


STEPS = [s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s15b, s16]
if os.environ.get('NSTEPS'):
    STEPS = STEPS[:int(os.environ['NSTEPS'])]
STATES = []
LAST_IDX = []


def last_raw_index():
    path = os.environ["BFA_LAYERS_LOG"]
    dump("idx")
    n = -1
    with open(path) as f:
        lines = f.read().splitlines()
    # take the last dump
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return len([l for l in lines[start + 1:] if l.startswith("UNDOSTEP")]) - 1


def setup():
    ts = bpy.context.scene.tool_settings
    ts.image_paint.mode = 'IMAGE'
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    flat = make_img(FLAT, SIZE, SIZE, FLT)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32) / SIZE
    px = np.stack([xx, yy, 0.5 + 0 * xx, 1 + 0 * xx], -1).astype(np.float32)
    flat.pixels.foreach_set(px.ravel())
    src = make_img("src_img", SIZE, SIZE, FLT)
    rng = np.random.default_rng(3)
    a = (rng.random((SIZE, SIZE, 1)) < 0.5).astype(np.float32) * 0.8
    c = rng.random((SIZE, SIZE, 3)).astype(np.float32)
    spx = np.concatenate([c * a if FLT else c, a], -1).astype(np.float32)
    src.pixels.foreach_set(spx.ravel())
    sp.image = flat
    sp.mode = 'PAINT'
    S.update(win=win, area=area, space=sp, region=next(r for r in area.regions if r.type == 'WINDOW'))
    ob = bpy.data.objects.new("Cube", None)
    bpy.context.scene.collection.objects.link(ob)
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.brush")
        bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                     relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
        bpy.ops.image.view_all(fit_view=True)
    br = ts.image_paint.brush
    br.size = 40
    br.strength = 1.0
    log("setup: float=%s size=%d mode=%s tag=%s brush=%s" % (FLT, SIZE, MODE, TAG, br.name))


FILE_SAVE = os.path.join(OUTDIR, "layers_%s.blend" % TAG)


def save_with_pack(path):
    with ctx():
        if "bfa_paint" in bpy.data.images[FLAT]:
            bpy.ops.image.bfa_layers_pack(image=FLAT)
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=False)


def run():
    # state 0
    with ctx():
        bpy.ops.ed.undo_push(message="state0")
    STATES.append((yield from snap()))
    LAST_IDX.append(last_raw_index())
    t_ops = []
    for k, f in enumerate(STEPS, 1):
        t = time.perf_counter()
        r = f()
        t_ops.append((time.perf_counter() - t) * 1000)
        if "FINISHED" not in r and "RUNNING_MODAL" not in r:
            log("step %d (%s) returned %s" % (k, f.__name__, r))
            FAILS.append(("step %d" % k, "returned %s" % r))
        STATES.append((yield from snap()))
        LAST_IDX.append(last_raw_index())
        if MODE == "save" and k == 9:
            save_with_pack(FILE_SAVE)
            log("-- saved (packed) after step 9, continuing")
            STATES[-1] = (yield from snap())  # packing may change nothing visible; compare against the post-save state
    n = len(STEPS)
    log("recorded %d states; op times ms: %s" % (len(STATES), ", ".join("%.0f" % x for x in t_ops)))
    dump("after_record")
    flat = bpy.data.images[FLAT]
    if MODE in ("walk", "save"):
        log("== undo walk")
        for k in range(n, 0, -1):
            undo()
            check("undo -> state %d (before %s)" % (k - 1, STEPS[k - 1].__name__), (yield from snap()), STATES[k - 1])
        log("== redo walk")
        for k in range(1, n + 1):
            redo()
            check("redo -> state %d (after %s)" % (k, STEPS[k - 1].__name__), (yield from snap()), STATES[k])
        log("== random walk (60 moves, seed 7)")
        rnd = random.Random(7)
        pos = n
        for m in range(60):
            if pos == 0:
                d = 1
            elif pos == n:
                d = -1
            else:
                d = rnd.choice((-1, 1))
            (redo if d > 0 else undo)()
            pos += d
            check("random %02d %s -> state %d" % (m, "redo" if d > 0 else "undo", pos), (yield from snap()), STATES[pos])
        # go to the end
        while pos < n:
            redo(); pos += 1
        check("end of random walk at state %d" % n, (yield from snap()), STATES[n])
    elif MODE == "history":
        log("== undo history jumps (40 random, seed 11); raw indices %s" % LAST_IDX)
        rnd = random.Random(11)
        pos = n
        for m in range(40):
            tgt = rnd.randrange(0, n + 1)
            with ctx():
                bpy.ops.ed.undo_history(item=LAST_IDX[tgt])
            check("history jump %02d state %d -> %d" % (m, pos, tgt), (yield from snap()), STATES[tgt])
            pos = tgt
        while pos < n:
            with ctx():
                bpy.ops.ed.undo_history(item=LAST_IDX[n])
            pos = n
        check("history back to end state %d" % n, (yield from snap()), STATES[n])
    # final state to disk
    final = STATES[n]
    save_with_pack(os.path.join(OUTDIR, "final_%s.blend" % TAG))
    np.savez(os.path.join(OUTDIR, "final_%s.npz" % TAG),
             flat=final["flat"], **{"L%d" % i: a for i, a in enumerate(final["layers"])})
    with open(os.path.join(OUTDIR, "final_%s.json" % TAG), "w") as f:
        json.dump({"stack": final["stack"], "images": final["images"]}, f)
    log("SUMMARY %s: %d mismatching checks" % (TAG, len(FAILS)))
    log("%s undo walk, strokes mixed with layer operations (%s): %d mismatching checks" % ("PASS" if not FAILS else "FAIL", TAG, len(FAILS)))
    for l, e in FAILS[:30]:
        log("   FAIL", l, "|", e)


def gen():
    try:
        setup()
        yield 0.5
        yield from run()
    except Exception as e:
        import traceback
        log("EXCEPTION", repr(e), traceback.format_exc().replace("\n", " | "))
        FAILS.append(("exception", repr(e)))


def drive():
    if "g" not in S:
        S["g"] = gen()
        S["splash"] = False
    if not S["splash"]:
        S["splash"] = True
        w = bpy.context.window_manager.windows[0]
        w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=5, y=5)
        w.event_simulate(type='ESC', value='PRESS', x=5, y=5)
        w.event_simulate(type='ESC', value='RELEASE', x=5, y=5)
        return 1.0
    try:
        return max(float(next(S["g"])), 0.02)
    except StopIteration:
        pass
    bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(drive, first_interval=1.0)
