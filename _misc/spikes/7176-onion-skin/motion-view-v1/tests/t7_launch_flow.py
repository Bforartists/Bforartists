"""T7: the launch script's own steps, run headless (no window is opened; the timer callback is called by hand). -- <walk|tentacle|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
kind = args()[0]
chk = Check("T7 launch flow (headless stand-in for the window): " + kind)
cap = {}
real_register = bpy.app.timers.register
bpy.app.timers.register = lambda fn, **k: cap.setdefault("tick", fn)
sys.argv = [sys.argv[0], "--", kind, os.path.join(V1, "tmp", "launchlogs")]
exec(compile(open(os.path.join(V1, "code", "launch_motion_view_user.py")).read(), "launch_motion_view_user.py", "exec"), {"__name__": "launch", "__file__": os.path.join(V1, "code", "launch_motion_view_user.py")})
bpy.app.timers.register = real_register
tick = cap["tick"]
r1 = tick(); r2 = tick()

RT = R.RT
chk("step 1 returned a delay for step 2", r1 == 1.0, r1)
chk("add-on active after the launch script", RT.active)
chk("default paths: %s" % [s.label for s in RT.specs][:5], len(RT.specs) >= 2, len(RT.specs))
for _ in range(60):
    RT.tick()
    if not RT.cache.pending(): break
pg = bpy.context.window_manager.motion_view
chk("defaults: ghosts on keys, speed colouring", (pg.ghost_mode, pg.color_mode, pg.ghost_on, pg.paths_on) == ('KEYS', 'SPEED', True, True), (pg.ghost_mode, pg.color_mode))
chk("cache filled for the defaults", not RT.cache.pending(), len(RT.cache.pending()))
rep = json.load(open(os.path.join(V1, "tmp", "launchlogs", "ready_%s.json" % {"biped": "walk"}.get(kind, kind))))
chk("ready file written", rep["ready"], rep["errors"])
print("LAUNCH ERRORS (tool/view calls need a real window; expected headless):", rep["errors"])
RT.disable(); MV.unregister()
chk.done("t7_checks_" + kind)
