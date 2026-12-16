# SPDX-License-Identifier: GPL-2.0-or-later
"""Review R-STALE: the round 3 complaint "dragging onto one mesh, then onto another, sometimes kept highlighting the previous mesh", on the dense sculpt next to
the 3k arm (nothing selected, limb radius 0.3). Runs with round 3's add-on (RV_BASE=1) or round 4's. The cursor goes B (3k), A (198k), B, A, B with a pause of
`pause` s on each, moving in 8 small steps between them. Every redraw of the 3D view is recorded with the preview's target: the time the preview showed the
PREVIOUS mesh while the cursor was already over the new one, and the longest time the window did not redraw. -- <backend> <tag> [pause]"""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import rv_boot as RV
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from bfa_rigging import drop

BIG = "Mirrored skin modifier mesh.001__0.001"
SMALL = "Mirrored skin modifier mesh__0.001"
PAUSE = float(L.ARGS[2]) if len(L.ARGS) > 2 else 0.6
perf = time.perf_counter


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    wm.bfa_rig_max_radius = 0.3
    big, small = bpy.data.objects[BIG], bpy.data.objects[SMALL]
    L.deselect_all()
    yield L.sleep(1.0)
    yield from L.frame_on([big, small], 'FRONT', height_px=420, centre_px=(500, 410))
    pa = L.view_to_window(L.arm_seeds(big, fracs=(0.35,))[0])
    pb = L.view_to_window(L.arm_seeds(small, fracs=(0.35,))[0])
    L.OUT["px"] = dict(A=pa, B=pb)
    yield from L.drag_part("arm", pb)
    yield L.sleep(1.0)
    legs = []
    seq = [(pa, BIG), (pb, SMALL), (pa, BIG), (pb, SMALL), (pa, BIG)]
    cur = pb
    shots = 0
    under = {}
    t_all = perf()
    for k, (p, nm) in enumerate(seq):
        t_leave = perf()
        for j in range(1, 9):
            q = L.lerp(cur, p, j / 8)
            under[(int(q[0]), int(q[1]))] = RV.mesh_under(int(q[0]), int(q[1]))
            L.send('MOUSEMOVE', 'NOTHING', int(q[0]), int(q[1])); RV.mark("leg%d" % k)
            yield L.sleep(0.02)
        t_arrive = perf()
        cur = p
        L.CUR[0] = tuple(p)
        if shots < 2 and nm == SMALL:
            yield L.sleep(0.05)
            L.screenshot("leg%d_right_after_arrival_on_3k" % k); shots += 1
        yield L.sleep(PAUSE)
        t_end = perf()
        fr = RV.frames_between(t_arrive, t_end)
        other = BIG if nm == SMALL else SMALL
        stale = [f for f in fr if f[2] == other]
        right = [f for f in fr if f[2] == nm]
        first_right = right[0][0] - t_arrive if right else None
        legs.append(dict(to=("A 198k" if nm == BIG else "B 3k"), frames=len(fr), stale_frames=len(stale),
                         stale_until_ms=round((stale[-1][0] - t_arrive) * 1000, 1) if stale else 0.0,
                         first_right_frame_ms=None if first_right is None else round(first_right * 1000, 1),
                         gaps=RV.gap_stats(t_leave, t_end),
                         searches=[(round(s[1], 1), s[3][-12:] if s[3] else None) for s in RV.searches_between(t_leave, t_end)]))
    L.OUT["legs"] = legs
    L.OUT["stale_report"] = RV.stale_report(t_all, perf(), under)
    L.OUT["freeze"] = RV.gap_stats(t_all, perf())
    L.OUT["search_ms_on_A"] = sorted(round(s[1], 1) for s in RV.SEARCHES if s[3] == BIG)[-6:]
    L.log("STALE", json.dumps(L.OUT["stale_report"]), "FREEZE", json.dumps(L.OUT["freeze"]), "SEARCH_A", L.OUT["search_ms_on_A"])
    L.screenshot("end_on_A")
    L.send('ESC', 'PRESS', *L.CUR[0]); yield L.sleep(0.2); L.send('ESC', 'RELEASE', *L.CUR[0]); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0]); yield L.sleep(0.3)
    for lg in legs:
        L.log("LEG", json.dumps(lg))


L.run(test, limit=150.0)
