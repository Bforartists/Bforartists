import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *
T = Test("u0_look")
def gen():
    win, ie, v3 = yield from setup_ui_window()
    yield 0.5
    build_scene()
    s = bpy.context.scene
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    flat = stack_min.all_stacks()[-1]
    S["space"].image = flat
    S["space"].mode = 'PAINT'
    yield 1.0
    print("WINDOW", win.width, win.height, "ie", ie.x, ie.y, ie.width, ie.height)
    p, a = shot("u0_window.png")
    print("shot", p, a.shape)
    p, a = shot("u0_header.png", box=(ie.x, ie.y + ie.height - 30, ie.x + ie.width, ie.y + ie.height))
    S["space"].mode = 'VIEW'
    yield 0.6
    shot("u0_header_view.png", box=(ie.x, ie.y + ie.height - 30, ie.x + ie.width, ie.y + ie.height))
    print("done")
run_gen(T, gen)
