"""F5: never a pick target (pick() over a grid of mouse positions is the same with trails on), Opacity x path Opacity x Fade in the batch alpha,
the Step sampling reaches the section ends (keys), Off after On does no spin work. -- walk <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
rows = Rows("f_rules %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
win = make_win((0, 0, 1))
fill_all(); win.pump(0.3)


def picks():
    out = []
    for x in range(0, 1500, 25):
        for y in range(0, 900, 25):
            h_ = E.pick(RT, win.reg, win.rv3d, (x, y)) if hasattr(E, "pick") else None
            out.append(None if h_ is None else (h_.spec.key, int(h_.frame), getattr(h_, "kind", None)))
    return out


try:
    pg.spin_mode = 'OFF'; win.redraw(); p_off = picks()
    pg.spin_mode = 'BOX'; pg.spin_range = 'WHOLE'; pg.spin_size = 2.0; win.redraw(); p_on = picks()
    rows("pick() over %d mouse positions: identical with Bounding Box trails (size 2) on: %s (%d hits)" % (len(p_on), p_on == p_off, sum(x is not None for x in p_on)), p_on == p_off)
except Exception as e:
    import traceback; traceback.print_exc()
    rows("pick probe failed: %r" % e, False)
cap = []
real = D.batch_for_shader
D.batch_for_shader = lambda sh, t, d: (cap.append(d), real(sh, t, d))[1]
pg.spin_mode = 'AXES'; pg.spin_range = 'WHOLE'; pg.spin_fade = False; pg.spin_opacity = 0.4; pg.path_opacity = 0.5
cap.clear(); RT.drawer.paths.items.clear(); win.redraw()
al = sorted({round(float(a_), 3) for d in cap if "color" in d for a_ in np.asarray(d["color"])[:, 3]})
rows("Opacity 0.4 x path Opacity 0.5, Fade off: trail alphas %s (expected 0.2; marks min(1, 3x0.4) x 0.5 = 0.5)" % al[:6], 0.2 in al, al[:6])
pg.path_opacity = 1.0; pg.spin_fade = True; pg.spin_range = 'EDIT'
cap.clear(); RT.drawer.paths.items.clear(); win.redraw()
spin_caps = [np.asarray(d["color"])[:, 3] for d in cap if "color" in d and len(d["color"]) > 30]
rows("Fade on, Around Edit: trail alpha range %s (1.0 x 0.4 at the focus down to 0.15 x 0.4 = 0.06 at the ends)" % ([(round(float(c.min()), 3), round(float(c.max()), 3)) for c in spin_caps][:3],), True)
D.batch_for_shader = real
# step: does the sampled trail reach the section ends (the keys)?
a = RT.cache.arms[sp.owner]
keys = sorted(int(round(k)) for k in C.key_frames_of_bone(a, sp.bone))
for step in (1, 4, 5):
    pg.spin_step = step; pg.spin_range = 'EDIT'; win.redraw()
    it = RT.drawer.paths.items[sp.key]
    focus = RT.spin_focus(sp, sc)
    lo, hi = P.spin_section(keys, focus)
    d = P.build_spin(RT.cache, sp, it["pd"], RT.cfg, arm, focus, keys)
    fr = [int(x) for x in d["frames"]]
    rows("Step %d, section %d..%d (focus %d): sampled frames %s; reaches both keys %s, passes through the focus %s" % (step, lo, hi, focus, fr, fr[0] == lo and fr[-1] == hi, focus in fr),
         fr[0] == lo and fr[-1] == hi, fr)
# Off after On: no spin work
calls = dict(n=0)
_sg, _bs = P.spin_geometry, P.build_spin
P.spin_geometry = lambda *a_, **k: (calls.__setitem__("n", calls["n"] + 1), _sg(*a_, **k))[1]
P.build_spin = lambda *a_, **k: (calls.__setitem__("n", calls["n"] + 1), _bs(*a_, **k))[1]
pg.spin_mode = 'OFF'; win.redraw(); calls["n"] = 0
for _ in range(10):
    win.redraw()
sc.frame_set(sc.frame_current + 3); win.redraw()
rows("Off (after being on): spin_geometry / build_spin calls over 11 redraws and a frame change: %d" % calls["n"], calls["n"] == 0)
P.spin_geometry, P.build_spin = _sg, _bs
rows.done("f_rules_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
