"""During and right after a key drag on the path (our own gesture) and after a Graph-Editor-like key edit: which onion skin frames of the character
are drawn at each step (v3.1 draws only valid mesh frames and hides a 'moving' subject). -- <walk|rigify> <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

kind, tag = args()[0], args()[1]
rows = Rows("s6_drag %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
pg.ghost_follow_edit = False
if kind == "rigify":
    for pb in arm.pose.bones:
        pb.select = pb.name == "hand_ik.L"
    RT.targets_flag = True
fill_all()
sp = next(x for x in RT.specs if x.kind == 'BONE')
a = RT.cache.arms[arm.name]
ks = [f for f in (int(round(k)) for k in C.key_frames_of_bone(a, sp.bone)) if f in a.mats]


def pt(f):
    m = a.mats[f][a.bidx[sp.bone]]
    return m[:3, 3] if sp.point == 'HEAD' else m[:3, 3] + m[:3, 1] * a.length[a.bidx[sp.bone]]


pos = np.array([pt(f) for f in ks])
best = None
for side in ((1, 0, 0), (0, -1, 0), (1, -1, 0.5)):
    for dist in (max(0.6, float(np.ptp(pos, 0).max()) * 1.4), max(1.2, float(np.ptp(pos, 0).max()) * 2.2)):
        view, proj = side_view(pos.mean(0), dist=dist, side=side)
        w_ = Window(view, proj)
        xy = project(w_, pos)
        ok_k = [f for i, f in enumerate(ks) if 30 < xy[i][0] < W - 30 and 30 < xy[i][1] < H - 30 and
                min([np.linalg.norm(xy[i] - xy[j]) for j in range(len(ks)) if j != i] + [1e9]) > 14]
        if best is None or len(ok_k) > len(best[2]):
            best = (view, proj, ok_k, xy)
view, proj, ok_k, xy = best
win = Window(view, proj)
K = {f: xy[ks.index(f)] for f in ok_k}
win.enter(K[ok_k[0]] + np.array([150.0, 60.0]))
win.pump(0.6)
base = drawn(win).get(arm.name, (0, []))[1]
rows("before: character onion frames %s (playhead %d), keys of the dragged path %s" % (base, sc.frame_current, ok_k), bool(base))
f = min(ok_k, key=lambda k: abs(k - sc.frame_current) if k != sc.frame_current else 999)
win.move(K[f], 3); win.pump(0.3)
r = win.press()
seq = []
for i in range(10):
    win.move(K[f] + np.array([6.0 * (i + 1), 4.0 * (i + 1)]), 1)
    seq.append(drawn(win).get(arm.name, (0, []))[1])
win.release()
after = []
t0 = time.perf_counter()
for i in range(12):
    after.append((round(time.perf_counter() - t0, 3), drawn(win).get(arm.name, (0, []))[1]))
    win.pump(0.02)
missing_during = [sorted(set(base) - set(s)) for s in seq]
rows("drag of key %d (%s): onion frames missing at each of 10 moves %s" % (f, r, missing_during), all(not m for m in missing_during), seq)
rows("after the release (seconds, frames drawn): %s" % after, all(set(base) <= set(x[1]) for x in after), after)
win.pump(0.6)
# a key edit from outside (Graph Editor style): move one key value of the path's bone, depsgraph update, then watch
act = arm.animation_data.action
fcs = [fc for fc in getattr(act, "fcurves", [])] or [fc for l in act.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
fc = next(fc for fc in fcs if sp.bone in fc.data_path and "location" in fc.data_path)
kp = fc.keyframe_points[len(fc.keyframe_points) // 2]
kp.co.y += 0.05; kp.handle_left.y += 0.05; kp.handle_right.y += 0.05
fc.update()
arm.update_tag(); bpy.context.view_layer.update()
after2 = []
t0 = time.perf_counter()
for i in range(15):
    after2.append((round(time.perf_counter() - t0, 3), drawn(win).get(arm.name, (0, []))[1]))
    win.pump(0.02)
rows("a key value edited from outside (key at %d): onion frames drawn over the next 0.3 s %s" % (kp.co.x, after2), all(set(base) <= set(x[1]) for x in after2), after2)
# a pose bone selection click
win.pump(0.6)
pbs = [pb for pb in arm.pose.bones if not pb.select][:1]
after3 = []
for pb in pbs:
    pb.select = True
    bpy.context.view_layer.update()
    t0 = time.perf_counter()
    for i in range(15):
        after3.append((round(time.perf_counter() - t0, 3), len(drawn(win).get(arm.name, (0, []))[1]))); print("INFO sel", after3[-1], dict(RT.moving), RT.is_moving(arm.name), RT.is_static(arm.name), round(RT.fades.alpha(("subj", arm.name)), 3), RT.dirty_flag, RT.edit, {n: sum(1 for v in m.valid.values() if v) for n, m in RT.cache.meshes.items()})
        win.pump(0.02)
hidden = [x for x in after3 if x[1] == 0]
rows("a bone selection click: number of onion frames drawn over the next 0.3 s %s (hidden for %d of 15 redraws)" % (after3, len(hidden)), not hidden, after3)
rows.done("s6_drag_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
