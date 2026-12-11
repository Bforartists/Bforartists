"""Edit ghost and Follows Edit in the window stand-in: (a) the timer while the mouse rests on a dot, (b) cost and cache fills of settled hovers
with Follows Edit on / off, (c) playback started while a settled ghost is up (Blender stops drawing and hit-testing 3D gizmos during
playback, wm_gizmo.cc WM_gizmo_context_check_drawstep, so nothing clears the hover), (d) the single-ghost invariant in a random
sequence. -- <walk|rigify> <tag>"""
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *

kind, tag = args()[0], args()[1]
rows = Rows("p_ghost %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
if len(args()) > 2:                                    # optional onion mode, e.g. EVERY (frames) with step 2
    pg.ghost_mode = args()[2]; pg.ghost_step = 2
    rows.title += " " + args()[2]
if kind == "rigify":                                   # the torso bobs in place (its keys overlap): use the IK hand, it travels
    for pb in arm.pose.bones:
        pb.select = pb.name == "hand_ik.L"
    RT.targets_flag = True
fill_all()
sp = next(x for x in RT.specs if x.kind == 'BONE')
a = RT.cache.arms[arm.name]
ks = [f for f in (int(round(k)) for k in C.key_frames_of_bone(a, sp.bone)) if f in a.mats]


def pt(f):
    m = a.mats[f][a.bidx[sp.bone]]
    return m[:3, 3] if sp.point == 'HEAD' else m[:3, 3] + m[:3, 1] * a.length[a.bidx[sp.bone]]


pos = np.array([pt(f) for f in ks])
best = None
for side in ((1, 0, 0), (0, -1, 0), (0, 0, 1), (1, -1, 0.5)):
    for dist in (max(0.6, float(np.ptp(pos, 0).max()) * 1.4), max(1.2, float(np.ptp(pos, 0).max()) * 2.2)):
        view, proj = side_view(pos.mean(0), dist=dist, side=side)
        w_ = Window(view, proj)
        xy = project(w_, pos)
        ok_k = [f for i, f in enumerate(ks) if 30 < xy[i][0] < W - 30 and 30 < xy[i][1] < H - 30 and
                min([np.linalg.norm(xy[i] - xy[j]) for j in range(len(ks)) if j != i] + [1e9]) > 14]
        if best is None or len(ok_k) > len(best[2]):
            best = (view, proj, ok_k, xy)
view, proj, ok_k, xy = best
win = Window(view, proj)
win.redraw()
K = {f: xy[ks.index(f)] for f in ok_k}
print("NOTE path", sp.label, "keys", ks, "usable", ok_k, flush=True)
win.enter(K[ok_k[0]] + np.array([150.0, 60.0]))
win.pump(0.6)

# (a) the timer while the mouse rests on a dot
calls0 = RT.counters["timer_calls"]
win.move(K[ok_k[1]], 3)
win.pump(0.5)                                       # the dwell ends, the ghost fades in
calls1 = RT.counters["timer_calls"]
win.pump(2.0)                                       # resting: no test_select calls at all
calls2 = RT.counters["timer_calls"]
rows("resting 2 s on a settled key: %d timer ticks (idle is 0.25 s: about 8)" % (calls2 - calls1), calls2 - calls1 <= 12, dict(during_settle=calls1 - calls0))
rows("one edit ghost up after the settle: %s" % [(i[1], round(i[2], 2)) for i in RT.eg.items(drag_point=RT.drag_point())],
     len(RT.eg.items(drag_point=RT.drag_point())) == 1)

# (b) settled hovers over the keys, Follows Edit on, then off: fills and the longest timer slice
def tour(n_keys=6):
    st0 = dict(RT.cache.stats)
    worst = 0.0
    t_ticks = []
    orig = R.timer_tick

    def timed():
        t0 = time.perf_counter(); r = orig(); t_ticks.append((time.perf_counter() - t0) * 1e3); return r
    R.timer_tick = timed
    try:
        for f in (ok_k * 3)[:n_keys]:
            win.move(K[f], 4)
            win.pump(0.45)
    finally:
        R.timer_tick = orig
    filled = RT.cache.stats["frames_filled"] - st0["frames_filled"]
    return filled, (max(t_ticks) if t_ticks else 0.0), len(t_ticks), RT.cache.stats.get("evicted", 0) - st0.get("evicted", 0)


pg.ghost_follow_edit = True
win.pump(0.3)
f_on = tour()
cent = RT.follow_centre(sc)
rows("Follows Edit ON, 6 settled hovers: %d frames filled, longest timer slice %.1f ms over %d ticks, %d evicted; centre now %s" % (f_on[0], f_on[1], f_on[2], f_on[3], cent), True)
win.move(K[ok_k[0]] + np.array([150.0, 60.0]), 3); win.pump(0.8)
pg.ghost_follow_edit = False
win.pump(0.3)
f_off = tour()
rows("Follows Edit OFF, 6 settled hovers: %d frames filled, longest timer slice %.1f ms over %d ticks, %d evicted" % f_off, True)
pg.ghost_follow_edit = True
win.move(K[ok_k[0]] + np.array([150.0, 60.0]), 3); win.pump(0.8)
rows("mouse off the path: the onion skins are back on the playhead %s" % RT.follow_centre(sc), RT.follow_centre(sc) == [(sc.frame_current, 1.0)])

# (c) playback while a settled ghost is up
win.move(K[ok_k[min(2, len(ok_k) - 1)]], 3); win.pump(0.6)
before = (RT.follow_centre(sc), [(i[1]) for i in RT.eg.items(drag_point=RT.drag_point())])
RT.playing = lambda: True                           # Spacebar: the C++ side now skips the 3D gizmos (no test_select, no draw, no poll)
win.gz.is_highlight = False
for f in range(sc.frame_current + 1, sc.frame_current + 9):
    sc.frame_set(f)
    R.on_frame(sc)
    R.timer_tick()
    with win.off.frame(win.view, win.proj):
        RT.drawer.view_cb(_force=True)                    # playback redraws the viewport every frame; the gizmo map does not draw
    time.sleep(0.04)
cent = RT.follow_centre(sc)
items = RT.drawer.ghosts.edit_items(RT, RT.cfg)
rows("playback (frame %d) with a settled hover: onion skins centred on %s (want the playhead), edit ghost items %s (want none)" % (
    sc.frame_current, cent, [(s.label, f) for s, f, _ in items]), cent == [(sc.frame_current, 1.0)] and not items, dict(before=before))
del RT.playing
win.pump(0.6)

# (d) the single-ghost invariant in a random sequence of hovers, sweeps, rests, clicks and leaves
random.seed(7)
worst_items, worst_slots = 0, 0
for step in range(60):
    r = random.random()
    f = random.choice(ok_k)
    if r < 0.35:
        win.move(K[f], 2); win.pump(random.choice([0.02, 0.05, 0.1, 0.2, 0.35]))
    elif r < 0.55:
        for g in random.sample(ok_k, min(4, len(ok_k))):
            win.move(K[g], 1)
    elif r < 0.7:
        win.click(K[f], settle=random.choice([0.02, 0.2]))
    elif r < 0.8:
        win.leave(); win.pump(0.1); win.enter(K[f] + np.array([90.0, 0]))
    else:
        win.move(K[f], 2); win.press(); win.move(K[f] + np.array([25.0, 12.0]), 3); win.release(); win.pump(0.1)
    worst_items = max(worst_items, len(RT.eg.items(drag_point=RT.drag_point())))
    worst_slots = max(worst_slots, len(RT.eg.slots))
rows("random sequence of 60 actions: at most %d edit ghosts drawn, %d slots" % (worst_items, worst_slots), worst_items <= 2 and worst_slots <= 2)
rows("no gizmo failure, no draw error", not RT.gizmo_failed and not D.ERR["text"], D.ERR["text"])
rows.done("p_ghost_%s_%s" % (kind, tag))
RT.cache.finish(); pg.enabled = False; MV.unregister()
