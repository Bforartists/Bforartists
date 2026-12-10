# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Edits that would bypass the stack are refused on a layered image:
 * the Image menu operators that change pixels (Invert, Flip, Rotate, Resize, Reload) fail their poll with a
   message, on a plain image they work (control);
 * a projection stroke in the 3D View on a material that shows the layered flat is refused (nothing is
   painted), on a plain image the same stroke paints (control).
Run windowed:  bforartists.exe --factory-startup --enable-event-simulate --python test_refuse_edits.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("refuse_edits")


def poll_msg(fn):
    try:
        with ctx():
            fn()
        return None
    except RuntimeError as e:
        return str(e).strip().splitlines()[-1]


def gen():
    sp = setup_editor('VIEW', ui=False)
    flat = build_painting("flat", 64, 3)
    plain = make_img("plain", 64, 64)
    set_pix(plain, gradient(64, 64))
    yield 0.3
    menu_ops = [("invert", lambda: bpy.ops.image.invert(invert_r=True)),
                ("flip", lambda: bpy.ops.image.flip(use_flip_x=True)),
                ("rotate_orthogonal", lambda: bpy.ops.image.rotate_orthogonal(degrees='90')),
                ("resize", lambda: bpy.ops.image.resize(size=(32, 32))),
                ("reload", lambda: bpy.ops.image.reload())]
    # layered image in the editor
    sp.image = flat
    yield 0.2
    st = state()
    for name, fn in menu_ops:
        m = poll_msg(fn)
        T.check("image.%s refused on a layered image" % name, m is not None and "ayered" in m, str(m)[:100])
    T.check("... and nothing changed", not diff_states(state(), st))
    # plain image in the editor (control)
    sp.image = plain
    yield 0.2
    before = pix(plain).copy()
    m = poll_msg(menu_ops[0][1])
    T.check("control: image.invert works on a plain image", m is None and not np.array_equal(pix(plain), before), str(m))

    # ---- projection painting in the 3D View
    win = bpy.context.window_manager.windows[0]
    area3d = None
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            area3d = a
            break
    if area3d is None:
        # the setup turned the 3D View into the Image Editor: split off a new 3D View from the timeline
        a2 = next(a for a in win.screen.areas if a.type in {'TIMELINE', 'DOPESHEET_EDITOR', 'OUTLINER', 'PROPERTIES'})
        a2.type = 'VIEW_3D'
        area3d = a2
    yield 0.5
    reg = next(r for r in area3d.regions if r.type == 'WINDOW')
    cube = bpy.data.objects.get("Cube")
    if cube is None:
        bpy.ops.mesh.primitive_plane_add()
        cube = bpy.context.active_object
    mat = bpy.data.materials.new("proj")
    mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = plain
    nt.nodes.active = tex
    cube.data.materials.clear()
    cube.data.materials.append(mat)
    bpy.context.view_layer.objects.active = cube
    cube.select_set(True)
    ctx3d = lambda: bpy.context.temp_override(window=win, area=area3d, region=reg)
    with ctx3d():
        bpy.ops.object.mode_set(mode='TEXTURE_PAINT')
    ts = bpy.context.scene.tool_settings
    ts.image_paint.mode = 'MATERIAL'
    with ctx3d():
        bpy.ops.view3d.view_axis(type='TOP')
        bpy.ops.view3d.view_selected()
    yield 0.5
    cx, cy = reg.width // 2, reg.height // 2
    br = ts.image_paint.brush
    if br is None:
        with ctx3d():
            bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                         relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
        br = ts.image_paint.brush
    br.color = (1.0, 0.0, 0.0)
    br.size = 60
    br.strength = 1.0
    pts = [(cx - 40 + i * 4, cy + int(10 * np.sin(i / 3.0))) for i in range(20)]
    elems = [{"name": "", "is_start": i == 0, "location": (0, 0, 0), "mouse": p, "mouse_event": p,
              "pressure": 1.0, "size": 60.0, "time": i * 0.01, "x_tilt": 0.0, "y_tilt": 0.0}
             for i, p in enumerate(pts)]

    def proj_stroke():
        with ctx3d():
            return bpy.ops.paint.image_paint(stroke=elems)

    before = pix(plain).copy()
    r = proj_stroke()
    yield 0.5
    n_plain = int((np.abs(pix(plain) - before).max(axis=2) > 0).sum())
    T.check("control: a projection stroke paints a plain image", n_plain > 20, "%s, %d px changed" % (r, n_plain))
    # now the layered flat on the material
    tex.image = flat
    nt.nodes.active = tex
    yield 0.3
    st = state()
    r = proj_stroke()
    yield 0.5
    T.check("a projection stroke on the layered flat is refused", 'FINISHED' not in r and r != {'RUNNING_MODAL'}, str(r))
    T.check("... nothing was painted into the flat or a layer", not diff_states(state(), st))


run_gen(T, gen)
