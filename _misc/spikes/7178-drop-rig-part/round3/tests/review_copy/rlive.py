# SPDX-License-Identifier: GPL-2.0-or-later
"""Review helpers for the live windows (runs INSIDE a window started by rwin.ps1; never headless).
Own step machine on timers, own result/screenshot paths in the review folder. The shelf tile position formula
(region x + 40, region centre - 2) is taken from the builder's tests/live_lib.py (allowed by the task description); everything else is new."""
import sys as _s; _s.dont_write_bytecode = True  # Blender ignores PYTHONDONTWRITEBYTECODE: never write caches into the add-on folder
import bpy, os, sys, json, time, traceback, math
W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the builder's work folder (round 3 re-run: the reviewer's scripts, copied, run against the final add-on)
R = os.path.join(W, "results", "review_rerun")
ADDON_ROOT = os.environ.get("REVIEW_ADDON_ROOT") or W                # the folder holding bfa_rigging (the review's patched copy when set)
if ADDON_ROOT not in sys.path:
    sys.path.insert(0, ADDON_ROOT)
SCREENS = os.path.join(R, "screens"); RESULTS = R; LOGS = os.path.join(R, "logs")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BACKEND = ARGS[0] if ARGS else "opengl"
TAG = ARGS[1] if len(ARGS) > 1 else "t"
OUT = dict(tag=TAG, backend=BACKEND, checks=[], notes={})
_log = open(os.path.join(LOGS, "%s_%s.log" % (TAG, BACKEND)), "w")
perf = time.perf_counter


def log(*a):
    s = " ".join(str(x) for x in a)
    _log.write(s + "\n"); _log.flush(); print("REVIEW", s, flush=True)


def check(name, ok, **kw):
    OUT["checks"].append(dict(name=name, ok=bool(ok), **kw))
    log("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:600])


def note(key, val):
    OUT["notes"][key] = val
    log("NOTE", key, json.dumps(val, default=str)[:600])


def sleep(s): return ("sleep", s)


def win():
    return bpy.context.window_manager.windows[0]


def areas3d():
    return [a for a in win().screen.areas if a.type == 'VIEW_3D']


def area3d(i=0):
    return areas3d()[i]


def region(area, typ):
    for r in area.regions:
        if r.type == typ:
            return r
    return None


def override(area=None, typ='WINDOW'):
    a = area or area3d()
    return bpy.context.temp_override(window=win(), area=a, region=region(a, typ), screen=win().screen)


def send(type_, value, x, y, **kw):
    win().event_simulate(type=type_, value=value, x=int(x), y=int(y), **kw)


def shot(name):
    p = os.path.join(SCREENS, "%s_%s_%s.png" % (TAG, BACKEND, name))
    try:
        with override():
            bpy.ops.screen.screenshot(filepath=p)
    except Exception as e:
        log("screenshot failed", name, repr(e))
    return os.path.basename(p)


def active_shelf(area=None):
    a = area or area3d()
    r = region(a, 'ASSET_SHELF')
    if r is None or r.width <= 1 or r.height <= 1:
        return None
    with bpy.context.temp_override(window=win(), area=a, region=r):
        sh = getattr(bpy.context, "asset_shelf", None)
        return sh.bl_idname if sh else None


def to_px(p3, area=None):
    from bpy_extras import view3d_utils
    a = area or area3d(); r = region(a, 'WINDOW')
    p = view3d_utils.location_3d_to_region_2d(r, r.data, p3)
    return None if p is None else (r.x + p.x, r.y + p.y)


def tile(area=None):
    a = area or area3d()
    r = region(a, 'ASSET_SHELF')
    return (r.x + 40, r.y + r.height / 2.0 - 2)


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()
        for r in a.regions:
            r.tag_redraw()


def view(axis='FRONT', objs=(), persp=False, rot=None, area=None, dist_scale=1.25, centre=None):
    """sets a view on the objects' bounding box; rot (quaternion) overrides the axis"""
    from mathutils import Vector
    a = area or area3d(); r = region(a, 'WINDOW'); rv = r.data
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    if rot is None:
        with override(a):
            bpy.ops.view3d.view_axis(type=axis)
    else:
        rv.view_rotation = rot
    rv.view_perspective = 'PERSP' if persp else 'ORTHO'
    rv.view_location = centre if centre is not None else (lo + hi) / 2
    rv.view_distance = max((hi - lo).length, 0.3) * dist_scale
    redraw()


def drop_mod():
    from bfa_rigging import drop
    return drop


def n_invokes():
    return len(drop_mod().INVOKES)


def press_drag(p0, path, dt=0.05, burst=False):
    """hover the tile, press, then the moves of `path` (window px). burst: all moves queued in one tick (a fast hand).
    Does not release."""
    send('MOUSEMOVE', 'NOTHING', p0[0] + 2, p0[1] + 2)
    yield sleep(0.25)
    send('MOUSEMOVE', 'NOTHING', *p0)
    yield sleep(0.35)
    send('LEFTMOUSE', 'PRESS', *p0)
    yield sleep(0.15)
    if burst:
        for q in path:
            send('MOUSEMOVE', 'NOTHING', *q)
        yield sleep(0.4)
    else:
        for q in path:
            send('MOUSEMOVE', 'NOTHING', *q)
            yield sleep(dt)
        yield sleep(0.35)


def line(p, q, n):
    return [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(1, n + 1)]


def small_then(p0, q, n=12):
    """three short 6 px moves off the tile (a hand starting a drag), then n steps to q"""
    first = [(p0[0] + 3 * k, p0[1] + 6 * k) for k in (1, 2, 3)]
    return first + line(first[-1], q, n)


def status_text():
    """the workspace status text is not readable from Python; returns the drop's own state kind instead"""
    st = drop_mod()._preview["state"]
    return st.get("kind"), st.get("reason")


def scene_names():
    return sorted(o.name for o in bpy.context.scene.objects)


def run(gen_fn, limit=165.0):
    t_start = perf()
    gen = gen_fn()
    S = dict(wait=None)

    def finish():
        OUT["elapsed_s"] = round(perf() - t_start, 1)
        OUT["all_ok"] = all(c["ok"] for c in OUT["checks"]) and "error" not in OUT
        json.dump(OUT, open(os.path.join(RESULTS, "live_%s_%s.json" % (TAG, BACKEND)), "w"), indent=1, default=str)
        log("RESULT", TAG, BACKEND, "all_ok=", OUT["all_ok"])
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            os._exit(0)

    def tick():
        if perf() - t_start > limit:
            OUT["error"] = "self-quit: more than %.0f s" % limit
            finish(); return None
        if S["wait"] is not None:
            if perf() < S["wait"]:
                return 0.01
            S["wait"] = None
        try:
            r = next(gen)
        except StopIteration:
            finish(); return None
        except Exception:
            OUT["error"] = traceback.format_exc(); log(OUT["error"]); finish(); return None
        if r and r[0] == "sleep":
            S["wait"] = perf() + r[1]
        return 0.01
    bpy.app.timers.register(tick, first_interval=1.5)


def boot():
    """registers the add-on from the builder folder as the launcher does (nothing installed)"""
    import bfa_rigging
    bfa_rigging.register()
    import gpu
    log("BOOT backend=", gpu.platform.backend_type_get(), "version", bpy.app.version_string, "file", os.path.basename(bpy.data.filepath))
    OUT["gpu_backend"] = gpu.platform.backend_type_get()
    return bfa_rigging
