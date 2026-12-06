"""(a) self-trigger: does a bake lead to another scheduled bake? Drive EMP's timer by hand (timers don't run in -b)."""
import bpy, sys, os, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *
res = {}
try:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    rig = make_rigify()
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 60
    key_motion(rig, ['hand_ik.L', 'torso'], frames=[1, 20, 40, 60])
    api, core, state = enable_emp()
    hc = HandlerCounter()
    n = dict(sr=0, bake_jobs=0)
    o_sr = state.schedule_rebake
    def sr(*a, **k): n['sr'] += 1; return o_sr(*a, **k)
    state.schedule_rebake = sr
    o_init = core.BakeJob.__init__
    def init(self, *a, **k): n['bake_jobs'] += 1; return o_init(self, *a, **k)
    core.BakeJob.__init__ = init
    api.add_paths(rig.name, ['hand_ik.L'], mode='LOCATION')
    log = []
    def snap(label):
        log.append(dict(label=label, sr=n['sr'], bake_jobs=n['bake_jobs'], due=state._bake_timer_on, job=state._job is not None))
    snap('after add_paths'); bpy.context.view_layer.update(); snap('after next update')
    # an edit that EMP must react to: change a key of torso (not the path's own channels)
    fc = None
    rig.pose.bones['torso'].location.z += 0.05; rig.pose.bones['torso'].keyframe_insert('location', frame=20)
    bpy.context.view_layer.update(); snap('after torso key edit')
    # run the timer by hand until it stops asking, counting rounds; after each, one view-layer update like a redraw would
    rounds = []
    for i in range(12):
        sr0 = n['sr']
        if i > 0 and not rounds[-1]['sr_new'] and state._job is None:
            break
        state._bake_due = time.time() - 1
        m = hc.mark(); t = time.perf_counter()
        try:
            r = state._bake_timer()
        except Exception as e:
            r = 'EXC ' + repr(e)
        dt = 1000 * (time.perf_counter() - t)
        bpy.context.view_layer.update()
        rounds.append(dict(i=i, sr_new=n['sr'] - sr0, ret=r, ms=dt, handlers=hc.since(m), sr=n['sr'], bake_jobs=n['bake_jobs'], timer_on=state._bake_timer_on, job=state._job is not None))
        if r is None:
            state._bake_timer_on = False   # (Blender drops a timer returning None)
    res['rounds'] = rounds
    snap('end')
    res['log'] = log
    res['scenes'] = [s.name for s in bpy.data.scenes]
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump('a2_loop.json', res)
print("RESULT", res.get('error'))
