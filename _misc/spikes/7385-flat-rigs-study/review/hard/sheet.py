# SPDX-License-Identifier: GPL-2.0-or-later
"""In ONE window: opens every hard character, looks along its plane's normal, puts a small sphere empty on every ground-truth pivot and saves a screenshot, so the
characters are checked by eye before any number is believed. -- <case> ..."""
import bpy, sys, os, json, time
from mathutils import Vector, Matrix
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(H), "screens", "sheet")
os.makedirs(OUT, exist_ok=True)
CASES = sys.argv[sys.argv.index("--") + 1:] or sorted(f[:-6] for f in os.listdir(os.path.join(H, "blend")) if f.endswith(".blend"))
T0 = time.time()
S = dict(i=0, step=0)


def area():
    w = bpy.context.window_manager.windows[0]
    return w, max((a for a in w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)


def tick():
    if time.time() - T0 > 165 or S["i"] >= len(CASES):
        print("SHEET done", S["i"], "of", len(CASES), flush=True)
        bpy.ops.wm.quit_blender()
        return None
    c = CASES[S["i"]]
    if S["step"] == 0:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(H, "blend", c + ".blend"), load_ui=False)
        T = json.load(open(os.path.join(H, "blend", c + ".json")))
        w, a = area()
        s = a.spaces.active
        s.clip_end = 1e5
        s.clip_start = 0.01 * min(1, T["size"])
        s.shading.type = 'MATERIAL'
        s.overlay.show_floor = s.overlay.show_axis_x = s.overlay.show_axis_y = s.overlay.show_relationship_lines = False
        for l, d in T["joints"].items():
            for j, p in d.items():
                e = bpy.data.objects.new(l + j, None)
                e.empty_display_type, e.empty_display_size, e.location, e.show_in_front = 'SPHERE', 0.018 * T["size"], p, True
                bpy.context.scene.collection.objects.link(e)
        n, up = Vector(T["normal"]), Vector(T["up"])
        rv = s.region_3d
        rv.view_perspective = 'ORTHO'
        rv.view_rotation = Matrix((up.cross(n), up, n)).transposed().to_quaternion()
        rv.view_location = up * 0.92 * T["size"]
        rv.view_distance = 2.9 * T["size"]
        S["step"] = 1
        return 1.6 if not c.startswith("gp") else 0.7
    w, a = area()
    with bpy.context.temp_override(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW')):
        bpy.ops.screen.screenshot_area(filepath=os.path.join(OUT, c + ".png"))
    S["i"] += 1
    S["step"] = 0
    return 0.05


bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
