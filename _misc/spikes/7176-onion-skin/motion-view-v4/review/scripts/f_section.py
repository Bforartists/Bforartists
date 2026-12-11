"""F2: Around Edit: which section the spin trails cover with nothing hovered, a hovered frame dot, a dragged key, several selected keys, the first
and the last key, a path with no keys; and what is really drawn (the item's spin sig after a redraw). -- walk <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
rows = Rows("f_section %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
pg.spin_mode = 'AXES'; pg.spin_range = 'EDIT'; pg.spin_step = 1; pg.spin_fade = True
win = make_win((0, 0, 1))
fill_all(); win.pump(0.4)
cfg = RT.cfg
a = RT.cache.arms[sp.owner]
keys = sorted(int(round(k)) for k in C.key_frames_of_bone(a, sp.bone))
rows("path %s keys %s, current frame %d" % (sp.label if hasattr(sp, "label") else sp.key, keys, sc.frame_current), True)


def state(label):
    win.redraw()
    it = RT.drawer.paths.items.get(sp.key)
    focus = RT.spin_focus(sp, sc)
    d = P.build_spin(RT.cache, sp, it["pd"], cfg, arm, focus, keys)
    drawn_sig = it["spin_sig"][1:] if "spin_sig" in it else it["sig"][-1]   # patched: the spin sig is separate
    rng = (int(d["frames"].min()), int(d["frames"].max())) if d else None
    rows("%s: focus %s, trail frames %s (drawn item sig section %s)" % (label, focus, rng, drawn_sig[6] if drawn_sig else None), True, dict(focus=focus, rng=rng))
    return focus, rng


E.set_selection(RT, {})
state("nothing hovered, nothing selected (playhead %d)" % sc.frame_current)
# a hovered frame dot between keys
it = RT.drawer.paths.items[sp.key]
pd = it["pd"]
mid = [f for f in range(keys[1] + 1, keys[2]) if f in set(int(x) for x in pd.frames)]
fdot = mid[len(mid) // 2]
xy = project(win, pd.pos[list(pd.frames).index(fdot)][None])[0]
win.move(tuple(xy), 3); win.pump(0.15)
f_, r_ = state("hover on the frame dot %d (keys %d..%d)" % (fdot, keys[1], keys[2]))
rows("hovered dot: the section is the one the dot is in (%s)" % (r_,), r_ == (keys[1], keys[2]) and f_ == fdot, (f_, r_))
win.leave(); win.pump(0.4)
# a hovered key: both sections
k = keys[2]
xy = project(win, pd.pos[list(pd.frames).index(k)][None])[0]
win.move(tuple(xy), 3); win.pump(0.15)
f_, r_ = state("hover on the key %d" % k)
rows("hovered key: both sections %d..%d" % (keys[1], keys[3]), r_ == (keys[1], keys[3]), r_)
# drag that key a few pixels
r = win.press()
for i in range(6):
    win.move((xy[0] + 3 * (i + 1), xy[1] + 4 * (i + 1)), 1)
f_, r_ = state("dragging the key %d (RT.edit %s)" % (k, RT.edit is not None))
rows("drag: focus is the dragged key (%s), trails around it" % f_, f_ == k and r_ == (keys[1], keys[3]), (r, f_, r_))
win.release(); win.pump(0.3)
bpy.ops.ed.undo() if False else None
win.leave(); win.pump(0.4)
# several selected keys: which one is the focus?
E.set_selection(RT, {sp.key: {keys[1], keys[3]}})
RT.last_selected = (sp.key, keys[3])                    # the user clicked keys[3] last
f_, r_ = state("keys %d and %d selected, %d selected last" % (keys[1], keys[3], keys[3]))
rows("several selected keys: the focus is the most recently selected key (%d) [code takes sorted(sel)[0] = %d]" % (keys[3], keys[1]), f_ == keys[3], f_)
# first key, last key
E.set_selection(RT, {sp.key: {keys[0]}})
f_, r_ = state("the first key %d selected" % keys[0])
rows("first key: one section %d..%d" % (keys[0], keys[1]), r_ == (keys[0], keys[1]), r_)
E.set_selection(RT, {sp.key: {keys[-1]}})
f_, r_ = state("the last key %d selected" % keys[-1])
rows("last key: one section %d..%d (path ends %d)" % (keys[-2], keys[-1], int(pd.frames.max())), r_ is not None and r_[0] == keys[-2], r_)
# a path with no keys: an unkeyed child bone moved only by its parent
unk = next((b.name for b in arm.pose.bones if not C.key_frames_of_bone(a, b.name)), None)
rows("an unkeyed bone in the walk: %s" % unk, True)
if unk:
    for pb in arm.pose.bones:
        pb.select = pb.name == unk
    RT.targets_flag = True; fill_all(); win.pump(0.3)
    sp2 = next((s for s in RT.specs if s.bone == unk), None)
    if sp2:
        win.redraw()
        it2 = RT.drawer.paths.items.get(sp2.key)
        d2 = P.build_spin(RT.cache, sp2, it2["pd"], cfg, arm, RT.spin_focus(sp2, sc), [])
        rows("no keys: trails %s around the playhead %d (+-6)" % (None if d2 is None else (int(d2['frames'].min()), int(d2['frames'].max())), sc.frame_current), d2 is not None)
rows.done("f_section_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
