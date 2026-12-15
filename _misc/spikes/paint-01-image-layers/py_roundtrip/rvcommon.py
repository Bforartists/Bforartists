# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Helpers of the end-to-end tests g1..g5: real events (event_simulate), real Ctrl+Z / Ctrl+Shift+Z key events,
snapshots of everything an undo must restore, undo stack index.

The g* tests run on the demo of try_it.py (a painting "Matte_01" with six layers, a 3D scene and a camera):

    bforartists.exe --enable-event-simulate --python try_it.py --python g1_layer_chaos.py

(run_repro.sh does that). Always run with BLENDER_USER_RESOURCES under D:/bfa_wt/paint-spike/tmp_join, never
with the folder of try_it.bat. Every check prints "RESULT PASS|FAIL <label> | <detail>", the run ends with
"RESULT SUMMARY <test>: <n> pass, <m> fail"."""
import bpy, numpy as np, os, sys, time, hashlib, traceback, ctypes

OUT = r"D:\bfa_wt\paint-spike\tmp_join\g"
os.makedirs(OUT, exist_ok=True)
PL = r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers"
# BFA_LAYERS_DIR: another copy of the Layers add-on folder (e.g. a git archive of HEAD while it is being rewritten)
for p in (os.environ.get("BFA_LAYERS_DIR", PL + r"\py_layers"), PL + r"\py_roundtrip", PL + r"\proto", PL + r"\py_roundtrip"):
    if p not in sys.path:
        sys.path.insert(0, p)

S = {}
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print("RESULT", s, flush=True)
    LOG.append(s)
    with open(S["out"], "a", encoding="utf-8") as f:
        f.write(s + "\n")


def start(name):
    S["name"] = name
    S["out"] = os.path.join(OUT, name + ".txt")
    open(S["out"], "w").close()
    S["fails"] = 0
    S["passes"] = 0


def check(label, ok, detail=""):
    ok = bool(ok)
    S["fails" if not ok else "passes"] += 1
    log(("PASS " if ok else "FAIL ") + label + (" | " + str(detail) if detail != "" else ""))
    return ok


# ---- editor ----------------------------------------------------------------------------------------
def find_editor():
    for win in bpy.context.window_manager.windows:
        for a in win.screen.areas:
            if a.type == 'IMAGE_EDITOR':
                S.update(win=win, area=a, space=a.spaces.active,
                         region=next(r for r in a.regions if r.type == 'WINDOW'))
                return True
    return False


def ctx(area=None):
    area = area or S["area"]
    return bpy.context.temp_override(window=S["win"], area=area,
                                     region=next(r for r in area.regions if r.type == 'WINDOW'))


def win_xy(u, v):
    r = S["region"]
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + x, r.y + y


def ev(t, val, x=None, y=None, **kw):
    if x is None:
        r = S["region"]
        x, y = r.x + r.width // 2, r.y + r.height // 2
    S["win"].event_simulate(type=t, value=val, x=int(x), y=int(y), **kw)


def key(k, **mods):
    """Press + release of a key over the editor (ctrl=True, shift=True ...)."""
    ev(k, 'PRESS', **mods)
    ev(k, 'RELEASE', **mods)


def stroke_gen(u0=0.2, v0=0.5, n=20, du=0.03, dv=0.0, wait=0.03, amp=0.05):
    """Real mouse stroke: generator, yield it from a test generator (yield from)."""
    x, y = win_xy(u0, v0)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    for i in range(1, n + 1):
        x, y = win_xy(u0 + du * i, v0 + dv * i + amp * np.sin(i / 2.0))
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield wait
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield wait


def setup_brush(size=40, color=(1, 0, 0)):
    ts = bpy.context.scene.tool_settings
    ts.image_paint.mode = 'IMAGE'
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.brush")
        try:
            bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                         relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
        except Exception as e:
            log("brush asset activate failed", e)
    br = ts.image_paint.brush
    br.size = size
    br.strength = 1.0
    br.color = color


# ---- data ------------------------------------------------------------------------------------------
def pix(img):
    p = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(img.size[1], img.size[0], 4)


def h(img):
    if img is None:
        return None
    return hashlib.md5(pix(img).tobytes()).hexdigest()[:10]


def describe(flat):
    if flat is None:
        return None
    p = flat.get("bfa_paint")
    if p is None:
        return None
    out = []
    for i in range(p["count"]):
        g = p["layers"]["L%03d" % i]
        im = g["image"]
        out.append((im.name if im else None, g["name"], int(g["visible"]), int(g["locked"]),
                    round(float(g["opacity"]), 5), int(g["blend"]), int(g.get("reference", 0)),
                    round(float(g.get("depth", 0)), 4)))
    return {"active": int(p["active"]), "layers": out}


def snapshot(flat_names):
    """State that undo must restore exactly: stack descriptions, layer pixel hashes, datablock names."""
    st = {"images": sorted(i.name for i in bpy.data.images if i.name not in ("Render Result", "Viewer Node")),
          "objects": sorted(o.name for o in bpy.data.objects),
          "flats": {}}
    for n in flat_names:
        f = bpy.data.images.get(n)
        d = describe(f)
        lh = []
        if d:
            for t in d["layers"]:
                lh.append(h(bpy.data.images.get(t[0])) if t[0] else None)
        st["flats"][n] = (d, lh)
    return st


def diff(a, b):
    errs = []
    for k in ("images", "objects"):
        if a[k] != b[k]:
            errs.append("%s: only-now %s missing %s" % (k, sorted(set(a[k]) - set(b[k])), sorted(set(b[k]) - set(a[k]))))
    for n in set(a["flats"]) | set(b["flats"]):
        x, y = a["flats"].get(n), b["flats"].get(n)
        if x != y:
            if x and y and x[0] != y[0]:
                errs.append("%s stack %s != %s" % (n, x[0], y[0]))
            elif x and y:
                errs.append("%s layer pixels %s != %s" % (n, x[1], y[1]))
            else:
                errs.append("%s %s != %s" % (n, x, y))
    return errs


def ref_check(flat, label):
    """Flat pixels (no refresh call) vs independent numpy blend of the stack (no transforms)."""
    import pcommon
    if flat is None or "bfa_paint" not in flat:
        return
    is_float = flat.is_float
    try:
        ref = pcommon.reference_flat(flat, is_float=is_float)
    except Exception as e:
        log("ref failed", label, e)
        return
    got = pix(flat).astype(np.float64)
    d = np.abs(got - ref).max(axis=2)
    tol = 1.5 / 255 if not is_float else 2e-4
    n = int((d > tol).sum())
    check("%s: stored flat '%s' matches numpy blend of its stack (no refresh call)" % (label, flat.name), n == 0,
          "%d px off, max %.4f" % (n, float(d.max())))


def stale():
    with ctx():
        return 'FINISHED' in bpy.ops.image.bfa_layers_refresh(check_only=True)


def wait_fresh(timeout=3.0):
    """Generator: wait for the native lazy refresh (no refresh call). Returns True when no flat is out of date."""
    t = 0.0
    while stale() and t < timeout:
        yield 0.05
        t += 0.05
    return not stale()


def undo_steps():
    path = os.path.join(OUT, "undodump.txt")
    if os.path.exists(path):
        os.remove(path)
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="x", filepath=path)
    lines = [l for l in open(path).read().splitlines() if l.startswith("UNDOSTEP")]
    act = next((i for i, l in enumerate(lines) if " active=1 " in l), -1)
    return act, lines


# ---- memory ----------------------------------------------------------------------------------------
class PMC(ctypes.Structure):
    _fields_ = [('cb', ctypes.c_ulong), ('PageFaultCount', ctypes.c_ulong), ('PeakWorkingSetSize', ctypes.c_size_t),
                ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t),
                ('PeakPagefileUsage', ctypes.c_size_t), ('PrivateUsage', ctypes.c_size_t)]


def mem_mb():
    c = PMC()
    c.cb = ctypes.sizeof(PMC)
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    gpmi = ctypes.windll.psapi.GetProcessMemoryInfo
    gpmi.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC), ctypes.c_ulong]
    gpmi(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.PrivateUsage / 1e6


# ---- runner ----------------------------------------------------------------------------------------
def run(gen_fn, wait_editor=True, quit=True):
    st = {"n": 0, "g": None}

    def tick():
        st["n"] += 1
        if st["g"] is None:
            if st["n"] == 1:
                w = bpy.context.window_manager.windows[0]
                S["win"] = w
                w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=5, y=5)
                w.event_simulate(type='ESC', value='PRESS', x=5, y=5)
                w.event_simulate(type='ESC', value='RELEASE', x=5, y=5)
                return 1.0
            if wait_editor and not find_editor():
                if st["n"] > 120:
                    log("no image editor appeared")
                    bpy.ops.wm.quit_blender()
                    return None
                return 0.5
            st["g"] = gen_fn()
        try:
            return max(float(next(st["g"])), 0.01)
        except StopIteration:
            pass
        except Exception:
            check("script exception", False, traceback.format_exc().replace("\n", " | "))
        log("SUMMARY %s: %d pass, %d fail" % (S["name"], S["passes"], S["fails"]))
        if quit:
            bpy.ops.wm.quit_blender()
        return None

    bpy.app.timers.register(tick, first_interval=2.0, persistent=True)


# ---- native layer access (the Layers panel has no mirror any more: its widgets edit Image.bfa_layers.layers[i]) ----
def layer_rna(stack_index, image="Matte_01"):
    """The RNA layer the panel's widgets edit: a property write here is what dragging the drawn slider does."""
    return bpy.data.images[image].bfa_layers.layers[stack_index]


def stack_index_of(name, image="Matte_01"):
    return next(i for i, L in enumerate(bpy.data.images[image].bfa_layers.layers) if L.name == name)


def select_layer(stack_index, image="Matte_01"):
    bpy.data.images[image].bfa_layers.active_index = stack_index
