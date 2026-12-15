# SPDX-License-Identifier: GPL-2.0-or-later
"""pdrag.py - review of round 2, point 3: ONE real simulated drag in a Puppet Pose window (the Puppet prototype's own launch_user.py runs first and gets the window
ready; this script waits for it, then sends real mouse events: move onto a tip joint, left press, 14 moves up and to the right by 25 % of the shape's size, release).
Screenshots before, during (button held) and after; result json; the window quits itself. Started only by run_puppet_drag.ps1 (own PID, watchdog).
Config by environment: PD_JOINT (joint name or 'auto' = the tip farthest from the joints' mean), PD_OUT (folder for json + screens), PD_TAG."""
import sys, os, json, time, traceback
import numpy as np
import bpy
from bpy_extras import view3d_utils
from mathutils import Vector
CODE = os.environ['PD_CODE']
sys.path.insert(0, CODE)
OUTD = os.environ['PD_OUT']; TAG = os.environ.get('PD_TAG', 'drag'); JOINT = os.environ.get('PD_JOINT', 'auto')
os.makedirs(OUTD, exist_ok=True)
LOG = open(os.path.join(OUTD, 'pdrag_%s.log' % TAG), 'w')
T0 = time.perf_counter()
RES = dict(tag=TAG, steps=[])


def log(*a):
    s = '%7.2f ' % (time.perf_counter() - T0) + ' '.join(str(x) for x in a); LOG.write(s + '\n'); LOG.flush(); print(s, flush=True)


def win():
    return bpy.context.window_manager.windows[0]


def send(t, v, x, y, **kw):
    win().event_simulate(type=t, value=v, x=int(x), y=int(y), **kw)


def area():
    for a in win().screen.areas:
        if a.type == 'VIEW_3D':
            return a, [r for r in a.regions if r.type == 'WINDOW'][0], a.spaces.active


def to_window(p):
    a, r, sp = area(); v = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, Vector(p)); return (r.x + v.x, r.y + v.y)


def shot(name):
    a, r, sp = area()
    with bpy.context.temp_override(window=win(), area=a, region=r, screen=win().screen):
        bpy.ops.screen.screenshot(filepath=os.path.join(OUTD, '%s_%s.png' % (TAG, name)))
    log('screenshot', name)


def gen():
    import puppet_window as PW
    t_wait = time.perf_counter()
    while not (getattr(PW, 'CORE', None) is not None and PW.CORE.ready and getattr(PW.CORE, 'R', None) is not None):
        if time.perf_counter() - t_wait > 60:
            RES['error'] = 'puppet window not ready after 60 s'; return
        yield 0.5
    yield 2.0                                           # the launcher's own steps 2 and 3 (sidebar tab, ready file)
    C = PW.CORE; R = C.R; S = R.S
    P = C.joint_positions().copy()
    tips = [k for k in S.idx if k.endswith('.tip')]
    mid = P.mean(0)
    jn = JOINT if JOINT != 'auto' else max(tips, key=lambda k: float(np.linalg.norm(P[S.idx[k]] - mid)))
    j0 = P[S.idx[jn]].copy()
    size = float(np.linalg.norm(P.max(0) - P.min(0)))
    tot = (np.asarray(R.up) + (-np.asarray(R.lat))) * 0.25 * size / np.sqrt(2)     # up and to the right in the character's frame, 25 % of the joints' box diagonal
    RES.update(joint=jn, joints=int(S.N), size_m=size, start=j0.tolist(), offset=tot.tolist(), tool=bpy.context.workspace.tools.from_space_view3d_mode('POSE', create=False).idname,
               mode=bpy.context.object.mode if bpy.context.object else None)
    log('joint', jn, 'joints', S.N, 'size', round(size, 3), 'tool', RES['tool'])
    shot('1_before')
    p0 = to_window(j0)
    send('MOUSEMOVE', 'NOTHING', p0[0] + 9, p0[1] + 7); yield 0.2
    send('MOUSEMOVE', 'NOTHING', *p0); yield 0.4
    RES['hover'] = C.hover
    send('LEFTMOUSE', 'PRESS', *p0); yield 0.5
    RES['drag_started'] = C.drag is not None
    log('press at', [round(x) for x in p0], 'drag started', RES['drag_started'], 'hover', C.hover)
    n = 14; px = p0
    for i in range(1, n + 1):
        f = i / n; f = f * f * (3 - 2 * f)
        px = to_window(j0 + tot * f)
        s0 = C.solved
        send('MOUSEMOVE', 'NOTHING', *px)
        t = time.perf_counter()
        while C.solved <= s0 and time.perf_counter() - t < 1.5:
            yield 0.02
        RES['steps'].append(dict(i=i, px=[round(px[0]), round(px[1])], solved=int(C.solved)))
    yield 0.6
    held = C.joint_positions()[S.idx[jn]].copy()
    shot('2_held')
    send('LEFTMOUSE', 'RELEASE', *px)
    t = time.perf_counter()
    while C.drag is not None and time.perf_counter() - t < 5:
        yield 0.05
    yield 0.8
    C.dirty = True
    end = C.joint_positions()[S.idx[jn]].copy()
    a, r, sp = area()
    # where the mouse ray meets the drag plane (view plane through the start joint): the target the tool solves for
    from bpy_extras.view3d_utils import region_2d_to_origin_3d, region_2d_to_vector_3d
    from mathutils.geometry import intersect_line_plane
    mx, my = px[0] - r.x, px[1] - r.y
    o = region_2d_to_origin_3d(r, sp.region_3d, (mx, my)); d = region_2d_to_vector_3d(r, sp.region_3d, (mx, my))
    vn = sp.region_3d.view_rotation @ Vector((0, 0, -1))
    tgt = intersect_line_plane(o, o + d, Vector(j0), vn)
    RES.update(released=C.drag is None, end=end.tolist(), held=held.tolist(), target_on_plane=list(tgt) if tgt else None,
               miss_mm=float(np.linalg.norm(end - np.array(tgt)) * 1e3) if tgt else None, miss_pct_size=float(np.linalg.norm(end - np.array(tgt)) / size * 100) if tgt else None,
               moved_mm=float(np.linalg.norm(end - j0) * 1e3), screen_miss_px=float(np.linalg.norm(np.array(to_window(end)) - np.array(px))),
               result=(C.last_drag.result if (C.last_drag is not None and getattr(C.last_drag, 'result', None)) else None))
    shot('3_after')
    log('RESULT', json.dumps({k: v for k, v in RES.items() if k != 'steps'}, default=str)[:900])


G = gen()


def tick():
    try:
        if time.perf_counter() - T0 > 150:
            RES['error'] = 'time limit 150 s'; raise StopIteration
        w = next(G)
        return w
    except StopIteration:
        pass
    except Exception:
        RES['error'] = traceback.format_exc(); log(RES['error'])
    json.dump(RES, open(os.path.join(OUTD, 'pdrag_%s.json' % TAG), 'w'), indent=1, default=str)
    log('quit')
    bpy.app.timers.register(lambda: bpy.ops.wm.quit_blender() and None, first_interval=0.5)
    return None


bpy.app.timers.register(tick, first_interval=4.0, persistent=True)
