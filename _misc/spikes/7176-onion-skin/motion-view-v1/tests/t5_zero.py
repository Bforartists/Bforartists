"""T5: everything off = nothing runs. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T5 zero cost when off: " + kind)
sc = bpy.context.scene
arm = bpy.data.objects[ARM[kind]]
def bench(n=300):
    t = time.perf_counter()
    for i in range(n):
        sc.frame_set(sc.frame_start + (i % 40))
        bpy.context.view_layer.update()
    return (time.perf_counter() - t) / n * 1e3
base0 = bench(); base1 = bench()
MV.register()
pg = bpy.context.window_manager.motion_view
RT = R.RT; RT.setup(R.CfgView(pg, RT), sc)
inv = R.handler_inventory()
chk("registered, overlay off: only file-event handlers (save/load), no timer, no draw handle, no depsgraph/frame handler", all(n in ("save_pre", "save_post", "load_pre", "load_post") for n, _ in inv), inv)
before = dict(RT.counters)
reg_off = bench(); reg_off2 = bench()
chk("with the overlay off the handlers received no call during 600 frame changes", RT.counters == before, (before, RT.counters))
chk("no hidden scene ever created while off", not any(s.name.startswith(C.HID) for s in bpy.data.scenes))
res = dict(frame_set_plus_update_ms_baseline=(base0, base1), registered_off_ms=(reg_off, reg_off2))
pg.enabled = True
RT.pins = []
inv_on = R.handler_inventory()
chk("overlay on: the handlers, timer and 2 draw handles are installed", len(inv_on) >= 8, inv_on)
for _ in range(60):
    RT.tick()
    if not RT.cache.pending(): break
# idle: nothing changes -> timer slice cost
t = time.perf_counter(); n = 200
for _ in range(n): RT.tick()
idle_us = (time.perf_counter() - t) / n * 1e6
res["idle_tick_us"] = idle_us
chk("idle timer slice (nothing to do) costs little (microseconds)", idle_us < 3000, idle_us)
w0 = RT.counters["timer_work"]
for _ in range(50): RT.tick()
chk("idle: the timer did no fill/scan work", RT.counters["timer_work"] == w0, RT.counters["timer_work"] - w0)
res["interval_idle_s"] = RT.tick()
on_ms = bench(); on_ms2 = bench()
res["overlay_on_ms"] = (on_ms, on_ms2)
pg.enabled = False
inv_off = R.handler_inventory()
chk("switched off again: back to only the file-event handlers", all(n in ("save_pre", "save_post", "load_pre", "load_post") for n, _ in inv_off), inv_off)
chk("switched off: no hidden scene, cache dropped", not any(s.name.startswith(C.HID) for s in bpy.data.scenes) and not RT.cache.arms)
off_again = bench()
res["off_again_ms"] = off_again
MV.unregister()
chk("unregistered: no handler of ours anywhere", not R.handler_inventory(), R.handler_inventory())
after = bench()
res["after_unregister_ms"] = after
chk.done("t5_checks_" + kind)
save("t5_" + kind, res)
print(json.dumps(res))
