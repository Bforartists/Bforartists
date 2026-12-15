# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Real Grease Pencil Layers panel for comparison: Grease Pencil object in draw mode, Properties editor on Object Data.
# bforartists.exe --factory-startup --enable-event-simulate --window-geometry 0 0 1600 900 --python screenshot_gp.py
import os, bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "pictures")
os.makedirs(OUT, exist_ok=True)
win = bpy.context.window_manager.windows[0]
v3d = [a for a in win.screen.areas if a.type == 'VIEW_3D'][0]
props = [a for a in win.screen.areas if a.type == 'PROPERTIES'][0]


def sim(**kw):
    win.event_simulate(**kw)


def setup():
    with bpy.context.temp_override(window=win, area=v3d, region=[r for r in v3d.regions if r.type == 'WINDOW'][0]):
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete()
        bpy.ops.object.grease_pencil_add(type='STROKE')
        ob = bpy.context.object
        gp = ob.data
        for n in ("Paint", "Color", "Ink"):
            gp.layers.new(n)
        gp.layers.active = gp.layers[0]
        bpy.ops.object.mode_set(mode='PAINT_GREASE_PENCIL')
    print("GP: mode", bpy.context.object.mode, [l.name for l in bpy.context.object.data.layers])


def data_tab():
    props.tag_redraw()
    sp = props.spaces.active
    print('GP: contexts', [i.identifier for i in sp.bl_rna.properties['context'].enum_items])
    sp.context = 'DATA'


def shot():
    p = os.path.join(OUT, "grease_pencil_layers_panel.png")
    with bpy.context.temp_override(window=win, area=props):
        bpy.ops.screen.screenshot(filepath=p, check_existing=False)
    print("GP: wrote", p, os.path.exists(p))


ACTIONS = [
    (lambda: sim(type='MOUSEMOVE', value='NOTHING', x=700, y=60), 0.5),
    (lambda: sim(type='ESC', value='PRESS'), 0.2),
    (lambda: sim(type='ESC', value='RELEASE'), 0.8),
    (setup, 1.5),
    (lambda: props.tag_redraw(), 1.0),
    (data_tab, 1.0),
    (lambda: sim(type='MOUSEMOVE', value='NOTHING', x=700, y=400), 0.5),
    (shot, 0.3),
    (lambda: bpy.ops.wm.quit_blender(), 1.0),
]
step = {"n": 0}


def tick():
    n = step["n"]; step["n"] += 1
    if n >= len(ACTIONS):
        return None
    fn, d = ACTIONS[n]
    try:
        fn()
    except Exception as e:
        import traceback; traceback.print_exc()
    return d


bpy.app.timers.register(tick, first_interval=4.0)
