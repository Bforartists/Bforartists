"""Two 3D views that look from different directions (the Animation workspace has two, quad view has four): every redraw of one view
rebuilds every path with Spacing Ticks on (the tick direction follows 'the' view, PathLayer.view_dir), so the views take turns
rebuilding everything, and the pick cache of the view under the mouse is rebuilt on every mouse move. -- <walk|rigify> <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *

kind, tag = args()[0], args()[1]
rows = Rows("p_twoviews %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
for pb in arm.pose.bones:
    pb.select = not pb.bone.hide
RT.targets_flag = True
fill_all(800)
c = np.array(arm.matrix_world.translation) + np.array((0, 0, 1.0))
vA, pA = side_view(c, 4.0, (1, 0, 0))
vB, pB = side_view(c, 4.0, (0.3, -1, 0.4))
A, Bw = Window(vA, pA), Window(vB, pB)
A.redraw(); Bw.redraw()
for show_ticks in (True, False):
    pg.show_ticks = show_ticks
    A.redraw(); Bw.redraw(); A.redraw(); Bw.redraw()
    b0 = D.STATS["path_built"]; t0 = time.perf_counter()
    pc0 = dict(RT.pick_stats)
    for i in range(10):
        A.redraw(); Bw.redraw()
        A.mouse = (W / 2 + i, H / 2); A.highlight_find()
    dt = (time.perf_counter() - t0) * 1e3 / 20
    built = D.STATS["path_built"] - b0
    rows("Spacing Ticks %s, %d paths, 10 redraws of each view: %d path rebuilds, %.1f ms per redraw; pick cache builds %d of %d moves" % (
        "on" if show_ticks else "off", len(RT.specs), built, dt, RT.pick_stats["builds"] - pc0["builds"], 10), built == 0)
rows.done("p_twoviews_%s_%s" % (kind, tag))
RT.cache.finish(); pg.enabled = False; MV.unregister()
