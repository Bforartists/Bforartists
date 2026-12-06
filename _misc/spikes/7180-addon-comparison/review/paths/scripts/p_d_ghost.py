"""(d) Ghost Tool (PR 7087 copy): does recalculate_handles (used by set_ghost_position AND by the default
interactive RESHAPE drag) hit the requested value? Pure F-curve, modes x deltas x key spacing."""
import bpy, sys, os, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import dump
sys.path.insert(0, r"D:\bfa_spikes_work\7180-addon-comparison\addons\pr7087_parent")
res = dict(rows=[])
try:
    import ghost_tool
    from ghost_tool import fcurve_utils as fu
    res['consts'] = {k: getattr(fu, k) for k in dir(fu) if k.isupper()}
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    ob = bpy.data.objects.new('E', None); bpy.context.scene.collection.objects.link(ob)
    def fresh(spacing, interp='BEZIER'):
        if ob.animation_data and ob.animation_data.action:
            a = ob.animation_data.action; ob.animation_data.action = None; bpy.data.actions.remove(a)
        for i, f in enumerate((1, 1 + spacing, 1 + 2 * spacing)):
            ob.location.z = (0.0, 1.0, 0.2)[i]; ob.keyframe_insert('location', index=2, frame=f)
        return fu.resolve_fcurve(ob, '', 'location.z')
    for spacing in (10, 24):
        for mode in ('free', 'locked', 'smooth'):
            for frac in (0.3, 0.5):
                for dv in (0.002, 0.01, 0.05, 0.1, 0.3, -0.3):
                    fc = fresh(spacing)
                    f = 1 + spacing + frac * spacing
                    v0 = fc.evaluate(f); want = v0 + dv
                    ok = fu.recalculate_handles(fc, f, want, mode=mode)
                    v1 = fc.evaluate(f)
                    res['rows'].append(dict(spacing=spacing, mode=mode, frame=f, dv=dv, returned=ok, achieved=v1 - v0,
                                            miss=want - v1, keys_values_unchanged=[round(k.co.y, 6) for k in fc.keyframe_points]))
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump('d_ghost_handles.json', res)
print("RESULT", res.get('error'))
