# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7288: helpers of the reviewer's live window tests (runs INSIDE a window started by rv_live.ps1). A step machine on timers, simulated events,
screenshots into review/screens, results into review/results/live. The add-on comes from the builder's folder (read-only) or review/code_patched (CODE=patched)."""
import sys, os, json, time, traceback, math
sys.dont_write_bytecode = True
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
W = os.path.dirname(R)
CODE = os.environ.get("CODE", "")
sys.path.insert(0, os.path.join(R, "code_patched") if CODE == "patched" else W)
import bpy
from mathutils import Vector
SCREENS = os.path.join(R, "screens"); RESULTS = os.path.join(R, "results", "live"); LOGS = os.path.join(R, "logs")
for p_ in (SCREENS, RESULTS, LOGS):
    os.makedirs(p_, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BACKEND = ARGS[0] if ARGS else "opengl"
TAG = (ARGS[1] if len(ARGS) > 1 else "test") + ("_patched" if CODE == "patched" else "")
EXTRA = ARGS[2:]
OUT = dict(tag=TAG, backend=BACKEND, checks=[], notes={})
_log = open(os.path.join(LOGS, "live_%s_%s.log" % (TAG, BACKEND)), "w")
perf = time.perf_counter
import bfa_rigging
bfa_rigging.register()
from bfa_rigging import drop, adjust as A, adjust_ui as AU


def log(*a):
    s = " ".join(str(x) for x in a)
    _log.write(s + "\n"); _log.flush(); print(s, flush=True)


log("REVIEW add-on from", os.path.dirname(bfa_rigging.__file__), "backend", BACKEND, "file", bpy.data.filepath)


def check(name, ok, **kw):
    OUT["checks"].append(dict(name=name, ok=bool(ok), **kw))
    log("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:600])


def note(k, v):
    OUT["notes"][k] = v
    log("NOTE", k, json.dumps(v, default=str)[:800])


def sleep(s): return ("sleep", s)
def until(fn, timeout=3.0): return ("until", fn, timeout)
def win(): return bpy.context.window_manager.windows[0]


def area3d(index=0):
    w = win()
    a3 = [a for a in w.screen.areas if a.type == 'VIEW_3D']
    return w, a3[index]


def region(area, typ):
    return next((r for r in area.regions if r.type == typ), None)


def override(typ='WINDOW', index=0):
    w, a = area3d(index)
    return bpy.context.temp_override(window=w, area=a, region=region(a, typ), screen=w.screen)


def send(type_, value, x, y, **kw):
    win().event_simulate(type=type_, value=value, x=int(x), y=int(y), **kw)


CUR = [(650, 400)]


def mv(p, steps=6, dt=0.04, **kw):
    q0 = CUR[0]
    for k in range(1, steps + 1):
        send('MOUSEMOVE', 'NOTHING', q0[0] + (p[0] - q0[0]) * k / steps, q0[1] + (p[1] - q0[1]) * k / steps, **kw)
        yield sleep(dt)
    CUR[0] = (p[0], p[1])


def click(p, **kw):
    yield from mv(p)
    send('LEFTMOUSE', 'PRESS', *p, **kw); yield sleep(0.08)
    send('LEFTMOUSE', 'RELEASE', *p, **kw); yield sleep(0.5)


def key(k, **kw):
    send(k, 'PRESS', *CUR[0], **kw); yield sleep(0.06)
    send(k, 'RELEASE', *CUR[0], **kw); yield sleep(0.5)


def button_drag(btn, p0, p1, steps=10, dt=0.05, release=True, **kw):
    yield from mv(p0)
    send(btn, 'PRESS', *p0, **kw); yield sleep(0.12)
    for k in range(1, steps + 1):
        q = (p0[0] + (p1[0] - p0[0]) * k / steps, p0[1] + (p1[1] - p0[1]) * k / steps)
        send('MOUSEMOVE', 'NOTHING', *q, **kw); yield sleep(dt)
    CUR[0] = p1
    if release:
        send(btn, 'RELEASE', *p1, **kw); yield sleep(0.5)


def screenshot(name, full=True):
    p = os.path.join(SCREENS, "%s_%s_%s.png" % (TAG, BACKEND, name))
    try:
        with override():
            bpy.ops.screen.screenshot(filepath=p) if full else bpy.ops.screen.screenshot_area(filepath=p)
    except Exception as e:
        log("screenshot failed", name, repr(e))
    return p


def to_win(pos3, index=0):
    from bpy_extras import view3d_utils
    w, a = area3d(index); r = region(a, 'WINDOW')
    p = view3d_utils.location_3d_to_region_2d(r, r.data, pos3)
    return None if p is None else (r.x + p.x, r.y + p.y)


def rv3d(index=0):
    w, a = area3d(index); return region(a, 'WINDOW').data


def view_sig(index=0):
    r = rv3d(index)
    return (tuple(round(x, 5) for x in r.view_location), tuple(round(x, 5) for x in r.view_rotation), round(r.view_distance, 5), r.view_perspective)


def anchors():
    return {(pi, n): A.ADJ["parts"][pi]["pos"][n].copy() for pi, n in A.ADJ.get("flat", [])}


def frame(objs, axis='FRONT', px=440, centre=(560, 420)):
    """frame the world box of objs: axis view, orthographic, scaled so the box is about px pixels high, centred at `centre` (window px)"""
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (lo + hi) / 2
    with override():
        bpy.ops.view3d.view_axis(type=axis)
    r = rv3d(); r.view_perspective = 'ORTHO'; r.view_location = c
    r.view_distance = max((hi - lo).length, 0.3)
    for _ in range(3):
        yield sleep(0.3)
        a_, b_ = to_win(Vector((c.x, c.y, lo.z))), to_win(Vector((c.x, c.y, hi.z)))
        if axis in ('LEFT', 'RIGHT'):
            pass
        if a_ and b_ and abs(b_[1] - a_[1]) > 2:
            r.view_distance *= abs(b_[1] - a_[1]) / px
    yield sleep(0.3)
    pc = to_win(c)
    if pc:
        m = r.view_matrix.inverted().to_3x3()
        q = to_win(c + m @ Vector((1, 0, 0)))
        ppm = abs(q[0] - pc[0]) if q else 300.0
        r.view_location = c - m @ Vector(((centre[0] - pc[0]) / ppm, (centre[1] - pc[1]) / ppm, 0))
    yield sleep(0.4)


def shelf_tile(i):
    w, a = area3d(); r = region(a, 'ASSET_SHELF')
    return (r.x + 40 + 70 * i, r.y + r.height / 2.0 - 2) if r else None


def drag_tile(i, target, steps=12):
    """press on shelf tile i, wiggle until the drop operator starts, then move to target (button held, not released)"""
    p0 = shelf_tile(i)
    n0 = len(drop.INVOKES)
    yield from mv((p0[0] + 3, p0[1] + 3))
    yield from mv(p0)
    yield sleep(0.3)
    send('LEFTMOUSE', 'PRESS', *p0); yield sleep(0.3)
    k = 0
    while len(drop.INVOKES) == n0 and k < 40:
        k += 1
        send('MOUSEMOVE', 'NOTHING', p0[0] + 6 * k, p0[1] + 12 * k); yield sleep(0.1)
    q0 = (p0[0] + 6 * k, p0[1] + 12 * k)
    for s in range(1, steps + 1):
        send('MOUSEMOVE', 'NOTHING', q0[0] + (target[0] - q0[0]) * s / steps, q0[1] + (target[1] - q0[1]) * s / steps); yield sleep(0.06)
    CUR[0] = target
    yield sleep(0.6)
    note("drag_start_wiggles_%d" % len(drop.INVOKES), k)


def release_drop(timeout=25.0):
    send('LEFTMOUSE', 'RELEASE', *CUR[0])
    yield until(lambda: not drop._session_handles, timeout)
    yield sleep(0.8)


def scene_census():
    """what the scene holds: objects, meshes, armatures, orphans, temporary names, draw handlers of the session"""
    return dict(objects=len(bpy.data.objects), meshes=len(bpy.data.meshes), armatures=len(bpy.data.armatures), collections=len(bpy.data.collections),
                orphan_meshes=sum(1 for m in bpy.data.meshes if m.users == 0), tmp=[x.name for x in list(bpy.data.objects) + list(bpy.data.meshes) if "tmp" in x.name.lower()],
                adjust=A.active(), offer=bool(A.OFFER))


def run(gen_fn, limit=220.0):
    t0 = perf()
    gen = gen_fn()
    st = dict(wait=None, until=None)

    def finish():
        OUT["elapsed_s"] = round(perf() - t0, 1)
        OUT["all_ok"] = all(c["ok"] for c in OUT["checks"]) and "error" not in OUT
        json.dump(OUT, open(os.path.join(RESULTS, "%s_%s.json" % (TAG, BACKEND)), "w"), indent=1, default=str)
        log("RESULT", TAG, BACKEND, "all_ok=", OUT["all_ok"], "checks", sum(c["ok"] for c in OUT["checks"]), "/", len(OUT["checks"]))
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            os._exit(0)

    def tick():
        if perf() - t0 > limit:
            OUT["error"] = "watchdog: more than %.0f s" % limit
            finish(); return None
        if st["wait"] is not None:
            if perf() < st["wait"]:
                return 0.01
            st["wait"] = None
        if st["until"] is not None:
            fn, dl = st["until"]
            try:
                done = fn()
            except Exception:
                done = True
            if not done and perf() < dl:
                return 0.02
            st["until"] = None
        try:
            r = next(gen)
        except StopIteration:
            finish(); return None
        except Exception:
            OUT["error"] = traceback.format_exc(); log(OUT["error"]); finish(); return None
        if r:
            if r[0] == "sleep":
                st["wait"] = perf() + r[1]
            elif r[0] == "until":
                st["until"] = (r[1], perf() + r[2])
        return 0.01
    bpy.app.timers.register(tick, first_interval=1.5, persistent=True)      # survives a file load inside the test
