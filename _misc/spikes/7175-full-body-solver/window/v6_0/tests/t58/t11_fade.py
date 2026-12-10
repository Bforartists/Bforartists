"""V58 item 11: alpha over time of the tint fade (pure function, simulated clock), no restart inside a section, cross-fade between sections, 0 = instant, timer only while active and gone after unregister. -- <code> plain <out> <tag>"""
import sys, os, json, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/scripts"))
import numpy as np, bpy
import b_common as B
from b_common import G
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, V57, PW = G["C"], G["V57"], G["PW"]
F = V57.TintFade(0.12, 0.18); res = {}; t = 0.0; F.update(None, t)
def run(target, dt_total, step=0.01):
    global t; out = []
    for _ in range(int(round(dt_total / step))): t += step; out.append(dict(F.alpha) if False else {k: round(v, 3) for k, v in F.alpha.items()})
    return out
# raw (unquantised) alphas
def sample(target, dur, step=0.01):
    global t; rows = []
    for _ in range(int(round(dur / step))): t += step; F.update(target, t); rows.append((round(t, 3), {k: round(v, 3) for k, v in F.alpha.items()}))
    return rows
r1 = sample(5, 0.20); res["fade_in_reaches_1_at_s"] = next(tt for tt, a in r1 if a.get(5, 0) >= 0.999); res["alpha_at_60ms"] = next(a for tt, a in r1 if abs(tt - 0.06) < 1e-6)
mid = sample(5, 0.20); res["same_section_no_restart_alpha_min"] = min(a[5] for tt, a in mid)
r2 = sample(7, 0.20); res["cross_fade_samples"] = [r2[i][1] for i in (2, 6, 11, 17)]; res["old_section_gone_at_s"] = next(round(tt - r2[0][0] + 0.01, 3) for tt, a in r2 if 5 not in a)
res["active_during"] = (F.update(9, t + 0.01) and F.active()); sample(9, 0.5); res["active_when_settled"] = F.active()
r3 = sample(None, 0.25); res["fade_out_gone_at_s"] = next(round(tt - r3[0][0] + 0.01, 3) for tt, a in r3 if not a); res["active_after_out"] = F.active()
F0 = V57.TintFade(0.0, 0.0); a = F0.update(3, 0.0); a = F0.update(3, 0.001); res["setting_0_instant_in"] = a; a = F0.update(None, 0.002); res["setting_0_instant_out"] = a
# timer
res["timer_registered_before"] = bpy.app.timers.is_registered(PW._fade_tick)
C.fade = V57.TintFade(0.12, 0.18); C.fade_timer = False; C.fade.update(4, time.perf_counter()); PW._fade_timer_start()
res["timer_registered_while_active"] = bpy.app.timers.is_registered(PW._fade_tick)
n = 0; nxt = 0.0
while nxt is not None and n < 100: time.sleep(0.016); nxt = PW._fade_tick(); n += 1
res["ticks_until_stop"] = n; res["tick_returned_None_when_settled"] = nxt is None; res["fade_timer_flag_after"] = C.fade_timer
if bpy.app.timers.is_registered(PW._fade_tick): bpy.app.timers.unregister(PW._fade_tick)   # headless there is no event loop that would drop it
C.fade = V57.TintFade(0.12, 0.18); C.fade_timer = False; C.fade.update(4, time.perf_counter()); PW._fade_timer_start(); PW.unregister()
res["timer_registered_after_unregister"] = bpy.app.timers.is_registered(PW._fade_tick); res["watch_timer_after_unregister"] = bpy.app.timers.is_registered(PW._watch)
B.dump("t11_fade_%s.json" % TAG, res); print(TAG, json.dumps(res)); print("DONE", TAG)
