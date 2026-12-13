# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 12, C3 (windowed, real events): two Image Editors side by side, UI scale from env UISCALE (1.0 or 1.5).
# Pair A: editor 1 shows a layered image, editor 2 a plain one: the layer-only UI (sidebar tab Layers, header menu Layer, tool shelf tab Layer)
# is in editor 1 and not in editor 2 (found by button rectangles), the layer tool stays the active tool after operations in the plain editor.
# Pair B: both editors show a DIFFERENT layered image: keys (Ctrl+G, Shift+D, Delete, A, Alt+A) and a transform act on the painting of
# the editor under the mouse only. Screenshots tmp_ui\shots\two_editors_<scale>_{a,b}.png
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403

SC = float(os.environ.get("UISCALE", "1.0"))
T = Test("y2_two_editors_%s" % os.environ.get("UISCALE", "1.0"))


def ev(t, val, x, y, **kw):
    S["win"].event_simulate(type=t, value=val, x=int(x), y=int(y), **kw)


def keypress(k, x, y, **kw):
    ev(k, 'PRESS', x, y, **kw)
    ev(k, 'RELEASE', x, y, **kw)


def nlayers(name):
    return len(bpy.data.images[name].bfa_layers.layers)


def sel(name):
    return [i for i, l in enumerate(bpy.data.images[name].bfa_layers.layers) if l.select or i == bpy.data.images[name].bfa_layers.active_index]


def labels(ed, region):
    return {r.label for r in button_rects(ed, region)}


def gen():
    bpy.context.preferences.view.ui_scale = SC
    win, e1, e2 = yield from setup_ui_window(factor=0.5)
    e2.type = 'IMAGE_EDITOR'
    s1, s2 = e1.spaces.active, e2.spaces.active
    for s in (s1, s2):
        s.mode = 'VIEW'
        s.show_region_ui = True
        s.show_region_toolbar = True
        s.show_toolshelf_tabs = True
    lay = bpy.data.images.new("lay_a", 128, 96, alpha=True)
    plain = bpy.data.images.new("plain_b", 128, 96, alpha=True)
    s1.image, s2.image = lay, plain
    with bpy.context.temp_override(window=win, area=e1, region=next(r for r in e1.regions if r.type == 'WINDOW')):
        bpy.ops.image.bfa_make_layered(image="lay_a")
        for _ in range(2):
            bpy.ops.image.bfa_layer_new(image="lay_a")
        bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
    yield 1.0
    for e in (e1, e2):
        e.tag_redraw()
    yield 0.8
    h1, h2 = labels(e1, 'HEADER'), labels(e2, 'HEADER')
    T.check("scale %s: header menu 'Layer' is in the layered editor (%s)" % (SC, "Layer" in h1), "Layer" in h1)
    T.check("scale %s: header menu 'Layer' is NOT in the plain editor" % SC, "Layer" not in h2, sorted(h2))
    ui1 = {r.label for r in button_rects(e1, 'UI') if r.prop == 'active_panel_category'}
    ui2 = {r.label for r in button_rects(e2, 'UI') if r.prop == 'active_panel_category'}
    T.check("scale %s: sidebar tab 'Layers' is in the layered editor %s" % (SC, sorted(ui1)), "Layers" in ui1)
    T.check("scale %s: sidebar tab 'Layers' is NOT in the plain editor %s" % (SC, sorted(ui2)), "Layers" not in ui2)
    tl1 = {r.label for r in button_rects(e1, 'TOOLS') if r.prop == 'active_panel_category'}
    tl2 = {r.label for r in button_rects(e2, 'TOOLS') if r.prop == 'active_panel_category'}
    T.check("scale %s: tool shelf tab 'Layer' is in the layered editor %s" % (SC, sorted(tl1)), "Layer" in tl1)
    T.check("scale %s: tool shelf tab 'Layer' is NOT in the plain editor %s" % (SC, sorted(tl2)), "Layer" not in tl2)
    shot("two_editors_%s_a.png" % os.environ.get("UISCALE", "1.0"))

    def active_tool():
        return win.workspace.tools.from_space_image_mode('VIEW', create=False).idname if win.workspace.tools.from_space_image_mode('VIEW', create=False) else None

    T.check("the layer tool is the active tool (%s)" % active_tool(), active_tool() == "builtin.layer_transform")
    # operations in the plain editor
    r2 = next(r for r in e2.regions if r.type == 'WINDOW')
    with bpy.context.temp_override(window=win, area=e2, region=r2):
        bpy.ops.image.view_all()
        bpy.ops.image.view_zoom_in()
        bpy.ops.image.new(name="made_in_plain", width=32, height=32)
    yield 0.5
    keypress('A', r2.x + 40, r2.y + 40)
    yield 0.3
    T.check("scale %s: after operations in the plain editor the layer tool is still the active tool (%s) and the layered editor still has the Layer UI" % (SC, active_tool()),
            active_tool() == "builtin.layer_transform" and "Layer" in labels(e1, 'HEADER'))
    # ---- pair B: two different layered images
    s2.image = bpy.data.images["plain_b"]
    with bpy.context.temp_override(window=win, area=e2, region=r2):
        bpy.ops.image.bfa_make_layered(image="plain_b")
        for _ in range(2):
            bpy.ops.image.bfa_layer_new(image="plain_b")
    s1.image = bpy.data.images["lay_a"]
    yield 0.8
    r1 = next(r for r in e1.regions if r.type == 'WINDOW')
    p1 = (r1.x + int(150 * SC), r1.y + r1.height // 2)      # left of the sidebar, which overlaps the middle of a narrow editor at a larger UI scale
    p2 = (r2.x + int(150 * SC), r2.y + r2.height // 2)
    T.log("INFO window %dx%d ui_scale %s | editor1 area %d,%d %dx%d WINDOW region %d,%d %dx%d | editor2 area %d,%d %dx%d WINDOW region %d,%d %dx%d | p1 %s p2 %s" % (
        win.width, win.height, SC, e1.x, e1.y, e1.width, e1.height, r1.x, r1.y, r1.width, r1.height, e2.x, e2.y, e2.width, e2.height, r2.x, r2.y, r2.width, r2.height, p1, p2))
    n1, n2 = nlayers("lay_a"), nlayers("plain_b")
    T.check("two layered images with %d and %d layers" % (n1, n2), n1 == 3 and n2 == 3, "%d %d" % (n1, n2))

    def snapshot():
        return nlayers("lay_a"), nlayers("plain_b")

    def mover(p):
        ev('MOUSEMOVE', 'NOTHING', *p)
        return 0.3

    # Shift+D (duplicate) over editor 2
    yield mover(p2)
    before = snapshot()
    keypress('D', *p2, shift=True)
    yield 0.6
    after = snapshot()
    T.check("scale %s: Shift+D over editor 2 duplicates in ITS painting only %s -> %s" % (SC, before, after), after == (before[0], before[1] + 1))
    # Ctrl+G over editor 1
    yield mover(p1)
    before = snapshot()
    keypress('G', *p1, ctrl=True)
    yield 0.6
    after = snapshot()
    T.check("scale %s: Ctrl+G over editor 1 groups in ITS painting only %s -> %s" % (SC, before, after), after == (before[0] + 1, before[1]))
    # Delete over editor 2
    yield mover(p2)
    before = snapshot()
    keypress('DEL', *p2)
    yield 0.6
    after = snapshot()
    T.check("scale %s: Delete over editor 2 deletes in ITS painting only %s -> %s" % (SC, before, after), after == (before[0], before[1] - 1))
    # A / Alt+A selection over editor 1
    yield mover(p1)
    sb = (sel("lay_a"), sel("plain_b"))
    keypress('A', *p1)
    yield 0.4
    sa = (sel("lay_a"), sel("plain_b"))
    T.check("scale %s: A over editor 1 selects all layers of ITS painting (%s -> %s) and leaves the other (%s)" % (SC, sb[0], sa[0], sa[1]),
            len(sa[0]) == nlayers("lay_a") and sa[1] == sb[1])
    keypress('A', *p1, alt=True)
    yield 0.4
    sd_ = (sel("lay_a"), sel("plain_b"))
    T.check("scale %s: Alt+A over editor 1 deselects in ITS painting (%s) and leaves the other (%s)" % (SC, sd_[0], sd_[1]), len(sd_[0]) < len(sa[0]) and sd_[1] == sb[1])
    # a transform over editor 2 moves the active layer of editor 2's painting only
    yield mover(p2)
    f1, f2 = bpy.data.images["lay_a"], bpy.data.images["plain_b"]
    o1 = [tuple(l.offset) for l in f1.bfa_layers.layers]
    o2 = [tuple(l.offset) for l in f2.bfa_layers.layers]
    with bpy.context.temp_override(window=win, area=e2, region=r2):
        bpy.ops.transform.translate('INVOKE_DEFAULT')
    yield 0.3
    ev('MOUSEMOVE', 'NOTHING', p2[0] + 30, p2[1] + 10)
    yield 0.3
    ev('MOUSEMOVE', 'NOTHING', p2[0] + 60, p2[1] + 10)
    yield 0.3
    keypress('RET', p2[0] + 60, p2[1] + 10)
    yield 0.6
    n1_ = [tuple(l.offset) for l in bpy.data.images["lay_a"].bfa_layers.layers]
    n2_ = [tuple(l.offset) for l in bpy.data.images["plain_b"].bfa_layers.layers]
    T.check("scale %s: a Move over editor 2 changed offsets of ITS painting only (editor 2 changed: %s, editor 1 changed: %s)" % (SC, n2_ != o2, n1_ != o1), n2_ != o2 and n1_ == o1)
    shot("two_editors_%s_b.png" % os.environ.get("UISCALE", "1.0"))


run_gen(T, gen)
