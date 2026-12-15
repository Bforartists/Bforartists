# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Picture for the comparison of the layer cage with the compositor Transform node cage: a compositor tree
(Image -> Transform -> Viewer, the Transform node active, the same picture as the layer test, same angle and scale),
the Image Editor shows the viewer, the cage of the compositor gizmo group IMAGE_GGT_compositor_transform is drawn.
Saves D:\\bfa_wt\\paint-spike\\tmp_xform\\shots\\compositor_cage_*.png. Not a test (no PASS lines): the author looks at
the picture next to zoom_1_b_tool.png of test_layer_gizmo.py.
Run windowed: bforartists.exe --factory-startup --enable-event-simulate --window-geometry 0 0 1600 900 --python <this>.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("compositor_cage_shot")
SHOTS = r"D:\bfa_wt\paint-spike\tmp_xform\shots"
os.makedirs(SHOTS, exist_ok=True)


def gen():
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 256, 192, 100
    t = np.zeros((96, 128, 4), np.float32)
    t[...] = (1, 0, 1, 1)
    t[-18:, :18] = (1, 1, 1, 1)
    src = make_img("comp_src", 128, 96)
    set_pix(src, t)
    ng = bpy.data.node_groups.new("CompTest", 'CompositorNodeTree')
    sc.compositing_node_group = ng
    n_img = ng.nodes.new('CompositorNodeImage')
    n_img.image = src
    n_tr = ng.nodes.new('CompositorNodeTransform')
    n_tr.inputs['X'].default_value = 30.0
    n_tr.inputs['Y'].default_value = 20.0
    n_tr.inputs['Angle'].default_value = 0.35
    n_tr.inputs['Scale'].default_value = 0.8
    n_vw = ng.nodes.new('CompositorNodeViewer')
    ng.links.new(n_img.outputs[0], n_tr.inputs['Image'])
    ng.links.new(n_tr.outputs[0], n_vw.inputs[0])
    n_img.location, n_tr.location, n_vw.location = (-300, 0), (0, 0), (300, 0)
    ng.nodes.active = n_tr
    n_tr.select = True
    win = bpy.context.window_manager.windows[0]
    areas = [a for a in win.screen.areas if a.type in {'OUTLINER', 'PROPERTIES', 'TIMELINE'}]
    node_area = max(areas, key=lambda a: a.width * a.height)
    node_area.type = 'NODE_EDITOR'
    ns = node_area.spaces.active
    ns.tree_type = 'CompositorNodeTree'
    ns.node_tree = ng
    sp = setup_editor('VIEW', ui=False)
    sp.show_region_toolbar = True
    # show the compositor viewer in the Image Editor
    yield 1.0
    viewer = bpy.data.images.get("Viewer Node") or bpy.data.images.get("Render Result")
    T.log("INFO images:", [i.name for i in bpy.data.images], "viewer", viewer)
    for _ in range(10):
        if viewer is None:
            viewer = bpy.data.images.get("Viewer Node")
        yield 0.5
    if viewer is not None:
        sp.image = viewer
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    yield 1.0
    path = os.path.join(SHOTS, "compositor_cage_image_editor.png")
    with ctx():
        bpy.ops.screen.screenshot_area(filepath=path)
    T.log("INFO wrote", path, "image shown:", getattr(sp.image, "name", None))
    yield 0.3


run_gen(T, gen)
