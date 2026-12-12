# SPDX-License-Identifier: GPL-2.0-or-later
"""Stale-target reproduction (round 4, point 3 of the first hands-on): the two sculpted arms side by side (198k vertices A, 3k vertices B). One drag: the cursor goes
onto A and waits for its search; then it moves onto B and the state's target is sampled every 20 ms. Run against round 3's add-on (BFA_RIG_BASE) to reproduce the
stale highlight, and against the final add-on to show it fixed. -- <backend> <tag>"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from bfa_rigging import drop

NA, NB = "Mirrored skin modifier mesh.001__0.001", "Mirrored skin modifier mesh__0.001"


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    wm.bfa_rig_max_radius = 0.3
    yield L.sleep(1.0)
    A, B = bpy.data.objects[NA], bpy.data.objects[NB]
    L.deselect_all()
    yield from L.frame_on([A, B], 'FRONT', height_px=330, centre_px=(500, 400))
    pA = L.view_to_window(L.arm_seeds(A)[2])
    pB = L.view_to_window(L.arm_seeds(B)[2])
    L.OUT["aim_px"] = dict(A=pA, B=pB)
    L.check("both aims inside the viewport", all(p and 150 < p[0] < 850 and 170 < p[1] < 650 for p in (pA, pB)), A=pA, B=pB)
    # start the drag with the cursor already over the viewport edge, then jump onto A and, 0.3 s later (A's first search is still running on a dense mesh
    # in round 3), jump onto B. Sample the target every 10 ms from the moment of the jump onto B.
    from live_lib import send, sleep
    yield from L.drag_part("arm", (pA[0] + 60, pA[1] + 80), steps=6)
    yield L.sleep(0.3)
    send('MOUSEMOVE', 'NOTHING', *pA)
    t_A = time.perf_counter()
    yield sleep(0.3)
    send('MOUSEMOVE', 'NOTHING', *pB)
    t0 = time.perf_counter()
    samples, t_switch, tA_seen = [], None, None
    while time.perf_counter() - t0 < 8.0:
        tg = L.target_of()
        samples.append((round(time.perf_counter() - t0, 2), tg))
        if tg == NA and tA_seen is None:
            tA_seen = time.perf_counter() - t_A
        if tg == NB and t_switch is None:
            t_switch = time.perf_counter() - t0
        if t_switch is not None and time.perf_counter() - t0 > t_switch + 0.4:
            break
        yield sleep(0.01)
    L.CUR[0] = tuple(pB)
    L.OUT["target_switched_to_B_after_s"] = None if t_switch is None else round(t_switch, 2)
    L.OUT["A_first_seen_after_s"] = None if tA_seen is None else round(tA_seen, 2)
    L.OUT["samples"] = samples[:60]
    L.screenshot("02_on_B_right_after_switch")
    yield L.sleep(2.0)
    L.screenshot("03_on_B_settled")
    L.check("the target is B within 0.5 s of the jump onto B", t_switch is not None and t_switch < 0.5, switched_after_s=None if t_switch is None else round(t_switch, 2))
    L.send('ESC', 'PRESS', *L.CUR[0])
    yield L.sleep(0.8)


L.run(test)
