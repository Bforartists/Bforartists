# SPDX-License-Identifier: GPL-2.0-or-later
"""Helpers of the live window tests (round 3 of #7178): step machine on timers, simulated events, screenshots, json results.
Runs INSIDE the test window started by run_live.ps1. Never used headless."""
import bpy, os, sys, json, time, traceback, math
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # the work folder
sys.path.insert(0, W)
SCREENS = os.path.join(os.path.dirname(W), "screens"); RESULTS = os.path.join(W, "results", "live"); LOGS = os.path.join(W, "logs")
for p in (SCREENS, RESULTS, LOGS):
    os.makedirs(p, exist_ok=True)
perf = time.perf_counter
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BACKEND = ARGS[0] if ARGS else "opengl"
TAG = ARGS[1] if len(ARGS) > 1 else "test"
OUT = dict(tag=TAG, backend=BACKEND, checks=[])
_log = open(os.path.join(LOGS, "live_%s_%s.log" % (TAG, BACKEND)), "w")


def log(*a):
    s = " ".join(str(x) for x in a)
    _log.write(s + "\n"); _log.flush(); print(s, flush=True)


def check(name, ok, **kw):
    OUT["checks"].append(dict(name=name, ok=bool(ok), **kw))
    log("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:400])


def sleep(s): return ("sleep", s)
def until(fn, timeout=3.0): return ("until", fn, timeout)


def win():
    return bpy.context.window_manager.windows[0]


def area3d():
    w = win()
    for a in w.screen.areas:
        if a.type == 'VIEW_3D':
            return w, a
    raise RuntimeError("no 3D view")


def region(area, typ):
    for r in area.regions:
        if r.type == typ:
            return r
    return None


def override(typ='WINDOW'):
    w, a = area3d()
    return bpy.context.temp_override(window=w, area=a, region=region(a, typ), screen=w.screen)


def send(type_, value, x, y, **kw):
    win().event_simulate(type=type_, value=value, x=int(x), y=int(y), **kw)


def screenshot(name):
    p = os.path.join(SCREENS, "%s_%s_%s.png" % (TAG, BACKEND, name))
    try:
        with override():
            bpy.ops.screen.screenshot(filepath=p)
    except Exception as e:
        log("screenshot failed", name, repr(e))
    return p


def active_shelf():
    w, a = area3d()
    r = region(a, 'ASSET_SHELF')
    if r is None:
        return None
    with bpy.context.temp_override(window=w, area=a, region=r):
        sh = getattr(bpy.context, "asset_shelf", None)
        return sh.bl_idname if sh else None


def view_to_window(pos3):
    from bpy_extras import view3d_utils
    w, a = area3d(); r = region(a, 'WINDOW'); rv = r.data
    p = view3d_utils.location_3d_to_region_2d(r, rv, pos3)
    return None if p is None else (r.x + p.x, r.y + p.y)


def regions_info():
    w, a = area3d()
    return {r.type: (r.x, r.y, r.width, r.height) for r in a.regions}


def run(gen_fn, limit=170.0):
    """Runs the generator on timers; a watchdog quits the window itself after `limit` s (the launcher stops the PID at 180 s)."""
    t_start = perf()
    gen = gen_fn()
    state = dict(wait=None, until=None, done=False)

    def finish(code=0):
        OUT["elapsed_s"] = round(perf() - t_start, 1)
        OUT["all_ok"] = all(c["ok"] for c in OUT["checks"]) and "error" not in OUT
        json.dump(OUT, open(os.path.join(RESULTS, "%s_%s.json" % (TAG, BACKEND)), "w"), indent=1, default=str)
        log("RESULT", TAG, BACKEND, "all_ok=", OUT["all_ok"])
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            os._exit(0)

    def tick():
        if perf() - t_start > limit:
            OUT["error"] = "watchdog: test took more than %.0f s" % limit
            finish(); return None
        s = state
        if s["wait"] is not None:
            if perf() < s["wait"]:
                return 0.01
            s["wait"] = None
        if s["until"] is not None:
            fn, deadline = s["until"]
            try:
                if fn() or perf() > deadline:
                    s["until"] = None
                else:
                    return 0.02
            except Exception:
                s["until"] = None
        try:
            r = next(gen)
        except StopIteration:
            finish(); return None
        except Exception:
            OUT["error"] = traceback.format_exc(); log(OUT["error"]); finish(); return None
        if r:
            if r[0] == "sleep":
                s["wait"] = perf() + r[1]
            elif r[0] == "until":
                s["until"] = (r[1], perf() + r[2])
        return 0.01
    bpy.app.timers.register(tick, first_interval=1.0, persistent=True)          # a test that opens a file must go on after it


# ------------------------------------------------------------------------------------------------------------ gestures
def dismiss_splash():
    """The start splash (Quick Setup) swallows events: click its Continue button (found by position in the 1300x800 window)."""
    send('MOUSEMOVE', 'NOTHING', 648, 199)
    yield sleep(0.3)
    send('LEFTMOUSE', 'PRESS', 648, 199)
    yield sleep(0.1)
    send('LEFTMOUSE', 'RELEASE', 648, 199)
    yield sleep(0.5)
    send('MOUSEMOVE', 'NOTHING', 700, 300)
    yield sleep(0.3)


def frame_on(objs, axis='FRONT', persp=False, height_px=430, centre_px=(500, 420), focus=None, view=None):
    """Frames the world bounding box of `objs` in the 3D view with a given pixel height: sets axis, location and distance, waits for
    redraws and corrects the scale from the measured projection (view_distance means different things in ortho and persp).
    `focus`: world point to put at centre_px instead of the bbox centre; `view`: (rotation quaternion) to use instead of an axis."""
    from mathutils import Vector
    w, a = area3d()
    pts = []
    for o in objs:
        pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = focus if focus is not None else (lo + hi) / 2
    r = region(a, 'WINDOW'); rv = r.data
    if view is None:
        with override():
            bpy.ops.view3d.view_axis(type=axis)
    else:
        rv.view_rotation = view
    rv.view_perspective = 'PERSP' if persp else 'ORTHO'
    rv.view_location = c
    rv.view_distance = max(hi.z - lo.z, 0.5) * (2.5 if persp else 1.2)
    for _ in range(4):
        for rr in a.regions:
            rr.tag_redraw()
        yield sleep(0.35)
        pa, pb = view_to_window(Vector((c.x, c.y, lo.z))), view_to_window(Vector((c.x, c.y, hi.z)))
        if pa is None or pb is None:
            continue
        h = abs(pb[1] - pa[1]) if axis in ('FRONT', 'BACK', 'LEFT', 'RIGHT') and view is None else None
        if h is None:
            break
        rv.view_distance = rv.view_distance * (h / height_px) if not persp else rv.view_distance * (h / height_px)
    for rr in a.regions:
        rr.tag_redraw()
    yield sleep(0.4)
    # shift so that the framed centre sits at centre_px
    pc = view_to_window(c)
    OUT.setdefault("frame", {})[axis] = dict(centre_px=pc, distance=rv.view_distance)
    if pc is not None and abs(pc[0] - centre_px[0]) + abs(pc[1] - centre_px[1]) > 4:
        with override():
            from mathutils import Vector as V
            m = rv.view_matrix.inverted().to_3x3()
            scale = rv.view_distance if persp else rv.view_distance
            # pixels per metre at the centre
            q = view_to_window(c + m @ V((1, 0, 0)))
            ppm = abs(q[0] - pc[0]) if q else 300.0
            rv.view_location = c - m @ V(((centre_px[0] - pc[0]) / ppm, (centre_px[1] - pc[1]) / ppm, 0))
        for rr in a.regions:
            rr.tag_redraw()
        yield sleep(0.4)


def shelf_item_pos(index=0):
    w, a = area3d()
    r = region(a, 'ASSET_SHELF')
    return (r.x + 40 + 70 * index, r.y + r.height / 2.0 - 2)


def lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def drag_to(p0, p1, steps=12, dt=0.06):
    """press at p0, move to p1 in steps (button held). Does not release. The first moves are small (6 px) and repeated until the drop
    operator reports its invoke: the shelf starts its drag from consecutive small moves in this simulated setup (a big first jump or
    too few moves did not start it on Vulkan). Returns nothing; the caller checks drop.INVOKES."""
    from bfa_rigging import drop
    n0 = len(drop.INVOKES)
    send('MOUSEMOVE', 'NOTHING', p0[0] + 3, p0[1] + 3)
    yield sleep(0.25)
    send('MOUSEMOVE', 'NOTHING', *p0)
    yield sleep(0.4)
    send('LEFTMOUSE', 'PRESS', *p0)
    yield sleep(0.3)
    i = 0
    while len(drop.INVOKES) == n0 and i < 40:
        i += 1
        send('MOUSEMOVE', 'NOTHING', p0[0] + i * 6, p0[1] + i * 12)
        yield sleep(0.1)
    OUT.setdefault("drag_wiggles", []).append(i)
    q0 = (p0[0] + i * 6, p0[1] + i * 12)
    for k in range(1, steps + 1):
        send('MOUSEMOVE', 'NOTHING', *lerp(q0, p1, k / steps))
        yield sleep(dt)
    yield sleep(0.4)


def release_at(p):
    send('LEFTMOUSE', 'RELEASE', *p)
    yield sleep(0.8)


def pixel_count(path, rgb, tol=40, box=None):
    """Counts pixels of a screenshot that are within tol of rgb (0-255), inside box=(x0,y0,x1,y1) in image coordinates (origin top left)."""
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size
        px = list(img.pixels)
    finally:
        bpy.data.images.remove(img)
    import numpy as np
    a = np.array(px, dtype=np.float32).reshape(h, w, 4)[::-1] * 255.0      # image rows are bottom-up in Blender
    if box:
        x0, y0, x1, y1 = box
        a = a[y0:y1, x0:x1]
    d = np.abs(a[..., :3] - np.array(rgb, dtype=np.float32)).max(axis=2)
    return int((d <= tol).sum())


def _load_rgb(path):
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3] * 255.0      # top row first
    finally:
        bpy.data.images.remove(img)
    return px


def green_count(path, box=(140, 150, 860, 670)):
    """Pixels of the screenshot that are clearly green-tinted (the patch and ring colour of the preview) inside box = (x0, y0, x1, y1), image coordinates."""
    a = _load_rgb(path)[box[1]:box[3], box[0]:box[2]]
    return int(((a[..., 1] - a[..., 0] > 50) & (a[..., 1] - a[..., 2] > 30)).sum())


def cyan_count(path, box=(140, 150, 860, 670)):
    """Pixels close to the hot socket colour (0.6, 1, 1) of the preview."""
    a = _load_rgb(path)[box[1]:box[3], box[0]:box[2]]
    return int(((a[..., 0] > 120) & (a[..., 1] > 220) & (a[..., 2] > 220) & (a[..., 1] - a[..., 0] > 40)).sum())


def yellow_count(path, box):
    a = _load_rgb(path)[box[1]:box[3], box[0]:box[2]]
    return int(((a[..., 0] > 200) & (a[..., 1] > 170) & (a[..., 2] < 120)).sum())


def colour_count(path, rgb, box, tol=24):
    a = _load_rgb(path)[box[1]:box[3], box[0]:box[2]]
    return int((abs(a - __import__("numpy").array(rgb, dtype=__import__("numpy").float32)).max(axis=2) <= tol).sum())


# ------------------------------------------------------------------------------------------------------------ round 4 helpers
TILE = {"arm": 0, "leg": 1, "spine": 2}          # the order of the tiles in the shelf (screenshots/l1_*_01_kit_on.png): arm, leg, spine
CUR = [None]                                       # the simulated mouse position (window coordinates)


def tile_pos(part):
    return shelf_item_pos(TILE[part])


def mv(p, steps=8, dt=0.05):
    """move the simulated mouse from where it is to p in steps (button state unchanged)"""
    q0 = CUR[0] or p
    for k in range(1, steps + 1):
        q = lerp(q0, p, k / steps)
        send('MOUSEMOVE', 'NOTHING', *q)
        yield sleep(dt)
    CUR[0] = tuple(p)


def drag_part(part, p1, steps=14):
    """press on the tile of `part`, drag into the viewport to p1 (button held)"""
    p0 = tile_pos(part)
    yield from drag_to(p0, p1, steps=steps)
    CUR[0] = tuple(p1)


def state():
    from bfa_rigging import drop
    return drop._preview["state"]


def target_of(st=None):
    """name of the mesh the drop preview treats as the target now: round 4's state["target"]; round 3 has none, so the object the limb patch is on"""
    st = st if st is not None else state()
    if "target" in st:
        return st.get("target")
    t = st.get("tube") or {}
    o = t.get("obj")
    return o.name if o is not None else None


def box_of(objs, pad=0):
    """image-coordinate box (x0, y0, x1, y1), top left origin, of the world bounding boxes of objs, from their projection into the window"""
    from mathutils import Vector
    xs, ys = [], []
    for o in objs:
        for c in o.bound_box:
            p = view_to_window(o.matrix_world @ Vector(c))
            if p:
                xs.append(p[0]); ys.append(p[1])
    H = win().height
    return (int(min(xs)) - pad, int(H - max(ys)) - pad, int(max(xs)) + pad, int(H - min(ys)) + pad)


def mean_lum(path, box):
    import numpy as np
    a = _load_rgb(path)[max(0, box[1]):box[3], max(0, box[0]):box[2]]
    return float(a.mean())


def white_count(path, box, thr=225):
    """pixels whose three channels are all above thr (the white target highlight over a mid-grey mesh)"""
    a = _load_rgb(path)[max(0, box[1]):box[3], max(0, box[0]):box[2]]
    return int(((a[..., 0] > thr) & (a[..., 1] > thr) & (a[..., 2] > thr)).sum())


def deselect_all():
    for o in bpy.context.view_layer.objects:
        o.select_set(False)


def set_selected(objs):
    deselect_all()
    for o in objs:
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]


def hot_tail():
    """the last lines the drop printed to the console: not available from Python; tests read drop.INVOKES and drop.LAST_BUILT instead"""
    from bfa_rigging import drop
    return dict(invokes=len(drop.INVOKES), last_built=dict(armature=drop.LAST_BUILT.get("armature"), bones=len(drop.LAST_BUILT.get("bones", []))))


def arm_seeds(obj, fracs=(0.1, 0.25, 0.4, 0.55, 0.7, 0.85)):
    """world surface points of a sculpted arm along its principal axis (the nearest vertex to the axis at each fraction)"""
    import numpy as np
    from mathutils import Vector
    n = len(obj.data.vertices)
    c = np.empty(n * 3, np.float32); obj.data.vertices.foreach_get("co", c)
    M = np.array(obj.matrix_world)
    w = c.reshape(n, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3]
    ctr = w.mean(axis=0)
    _u, _s, vt = np.linalg.svd(w[::max(1, n // 4000)] - ctr, full_matrices=False)
    ax = vt[0]
    pr = (w - ctr) @ ax
    off = np.linalg.norm((w - ctr) - np.outer(pr, ax), axis=1)
    out = []
    for f in fracs:
        t = pr.min() + f * (pr.max() - pr.min())
        i = int(np.argmin(np.abs(pr - t) + 5 * off))
        out.append(Vector(w[i]))
    return out


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length


def mesh_coords(mesh):
    ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); c = [mesh.matrix_world @ v.co for v in me.vertices]; ev.to_mesh_clear(); return c


def pose_probe(mesh, rig, bone, defs, move=None, rot=None, near=0.08, far=0.30, legs_below_z=None):
    """move (world vector) or rotate (euler) one pose bone; which vertices follow. "Near" = vertices within `near` of the part's deform bones `defs` AND nearer to them than to
    any other deform bone of the rig (the other leg of a body whose legs touch is not the part's neighbourhood); they must (most of them) follow. "Far" = vertices beyond `far`
    of the part's deform bones; they must not move. The pose is put back. numpy for the distances."""
    import numpy as np
    from mathutils import Vector
    bpy.context.view_layer.objects.active = rig
    if rig.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    c0 = mesh_coords(mesh)
    P = np.array([tuple(v) for v in c0])
    Mw = rig.matrix_world
    names = [b.name for b in rig.data.bones if b.use_deform]
    A = np.array([tuple(Mw @ rig.data.bones[n].head_local) for n in names]); B = np.array([tuple(Mw @ rig.data.bones[n].tail_local) for n in names])
    AB = B - A
    t = np.clip(((P[:, None, :] - A[None]) * AB[None]).sum(axis=2) / np.maximum((AB * AB).sum(axis=1), 1e-12)[None], 0.0, 1.0)
    D = np.linalg.norm(P[:, None, :] - (A[None] + t[..., None] * AB[None]), axis=2)          # vertices x deform bones
    mine = np.array([n in defs for n in names])
    d_mine = D[:, mine].min(axis=1)
    d_other = D[:, ~mine].min(axis=1) if (~mine).any() else np.full(len(P), 9.0)
    is_near = (d_mine <= near) & (d_mine <= d_other)
    is_far = d_mine >= far
    if move is not None:
        pb[bone].location = Vector(pb[bone].location) + (pb[bone].matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ move)
    if rot is not None:
        pb[bone].rotation_mode = 'XYZ'; pb[bone].rotation_euler = rot
    rig.update_tag(); bpy.context.view_layer.update()
    c1 = mesh_coords(mesh)
    mv = np.linalg.norm(np.array([tuple(v) for v in c1]) - P, axis=1) * 1000
    nr, fr = mv[is_near], mv[is_far]
    legs = mv[P[:, 2] < legs_below_z] if legs_below_z is not None else np.zeros(0)
    pb[bone].location = (0, 0, 0); pb[bone].rotation_euler = (0, 0, 0)
    rig.update_tag(); bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    return dict(bone=bone, near_vertices=int(is_near.sum()), near_followed_over_5mm=int((nr > 5.0).sum()), near_max_mm=round(float(nr.max()), 1) if len(nr) else None,
                far_vertices=int(is_far.sum()), far_moved_over_1mm=int((fr > 1.0).sum()), far_max_mm=round(float(fr.max()), 1) if len(fr) else 0.0,
                legs_vertices=int(len(legs)), legs_moved_over_1mm=int((legs > 1.0).sum()), legs_max_mm=round(float(legs.max()), 1) if len(legs) else 0.0)


def release_and_wait(timeout=20.0):
    """release the left button where the mouse is and wait until the drop operator is done (no handler left) and the build has finished"""
    from bfa_rigging import drop
    before = drop.LAST_BUILT.get("armature"), tuple(drop.LAST_BUILT.get("bones", []))
    send('LEFTMOUSE', 'RELEASE', *CUR[0])
    yield until(lambda: not drop._session_handles, timeout)
    yield sleep(0.8)
    return before


def tear_probe(mesh, rig, label, apply_fn):
    """pose with apply_fn(pose_bones), measure the edges stretched over 2x and 4x (posed length / rest length) and the largest stretch, put the pose back"""
    import numpy as np
    from mathutils import Vector
    n = len(mesh.data.vertices)
    c0 = np.empty(n * 3, np.float32); mesh.data.vertices.foreach_get("co", c0); c0 = c0.reshape(n, 3).astype(np.float64)
    ne = len(mesh.data.edges); ed = np.empty(ne * 2, np.int32); mesh.data.edges.foreach_get("vertices", ed); ed = ed.reshape(ne, 2)
    l0 = np.linalg.norm(c0[ed[:, 0]] - c0[ed[:, 1]], axis=1)
    bpy.context.view_layer.objects.active = rig
    if rig.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    apply_fn(pb)
    rig.update_tag(); bpy.context.view_layer.update()
    ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
    c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1); ev.to_mesh_clear(); c1 = c1.reshape(n, 3).astype(np.float64)
    r = np.linalg.norm(c1[ed[:, 0]] - c1[ed[:, 1]], axis=1) / np.maximum(l0, 1e-9)
    out = dict(pose=label, edges_over_2x=int((r > 2).sum()), edges_over_4x=int((r > 4).sum()), max_stretch=round(float(r.max()), 1))
    for b in pb:
        b.location = (0, 0, 0); b.rotation_mode = 'XYZ'; b.rotation_euler = (0, 0, 0)
    rig.update_tag(); bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    return out


def fcurves_of(act):
    """the F-curves of an action in the layered action API (Blender 5): every channelbag of every strip of every layer"""
    out = []
    if act is None:
        return out
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out
