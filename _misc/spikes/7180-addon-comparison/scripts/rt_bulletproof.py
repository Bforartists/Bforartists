"""bulletproof_retarget scenario. args: src_key tgt_key [control_mode] [label]"""
import bpy, sys, time, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
a = sys.argv[sys.argv.index('--') + 1:]
src_key, tgt_key = a[0], a[1]
ctl = a[2] if len(a) > 2 else 'FK'
tag = f"bulletproof__{src_key}__{tgt_key}__{ctl}"
res = dict(tool='bulletproof_retarget', src=src_key, tgt=tgt_key, control_mode=ctl)
try:
    open_target_file(tgt_key)
    tgt, tfam = load_target(tgt_key)
    src, sfam = load_source(src_key)
    import addon_utils
    ok = addon_utils.enable('bl_ext.user_default.bulletproof_retarget', default_set=False)
    res['addon_enabled'] = bool(ok)
    act = action_of(src)
    f0, f1 = frame_range_of(act)
    res['frames'] = [f0, f1]
    ssz = rest_size(src, sfam); tsz = rest_size(tgt, tfam)
    sb = heading_basis(src, sfam); tb = heading_basis(tgt, tfam)
    spos = sample(src, sfam, f0, f1); srest = rest_pos(src, sfam); trest = rest_pos(tgt, tfam)
    before = snapshot_data()
    s = bpy.context.scene.bp_retarget
    t = time.perf_counter()
    s.source = src; s.target = tgt   # auto-map is triggered by the property update
    s.control_mode = ctl
    res['setup_seconds'] = time.perf_counter() - t
    from bl_ext.user_default.bulletproof_retarget import mapping
    both, only_src, only_tgt, missing = mapping.stats(s)
    res['mapping'] = dict(detected_source=s.detected_source, detected_target=s.detected_target, source_score=s.source_score, target_score=s.target_score,
                          mapped_both=len(both) if hasattr(both,'__len__') else both, only_src=len(only_src) if hasattr(only_src,'__len__') else only_src,
                          only_tgt=len(only_tgt) if hasattr(only_tgt,'__len__') else only_tgt, missing_core=[str(x) for x in missing],
                          items_total=len(s.mapping), items_with_both=sum(1 for i in s.mapping if i.source and i.target))
    res['manual_steps'] = ['select two rigs (or set pointers)', 'press Retarget']
    t = time.perf_counter()
    r = bpy.ops.bpr.retarget()
    res['bake_seconds'] = time.perf_counter() - t
    res['op_result'] = list(r)
    res['report'] = s.last_report
    res['last_ok'] = s.last_ok
    tact = action_of(tgt)
    res['result_action_range'] = list(tact.frame_range) if tact else None
    res['scene_fps'] = bpy.context.scene.render.fps
    res['result_action'] = tact.name if tact else None
    # detach source influence: result must stand alone. record whether constraints reference the source.
    f1e = int(min(f1, round(tact.frame_range[1]))) if tact else f1
    res['frames_compared'] = [f0, f1e]
    spos = {k: v[:f1e - f0 + 1] for k, v in spos.items()}
    tpos = sample(tgt, tfam, f0, f1e)
    res['metrics'] = metrics(spos, ssz, sb, tpos, tsz, tb, srest, trest)
    res['tracks'] = dict(src=spos, tgt=tpos)
    res['leftovers'] = leftovers(tgt, before)
    # remove the source rig + action link so the saved file has the target only
    for o in list(bpy.data.objects):
        if o != tgt and o.type != 'MESH': bpy.data.objects.remove(o, do_unlink=True)
    out = os.path.join(ROOT, 'work', tag + '.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out)
    # re-sample in-session after removing the source (what the file will contain)
    res['tracks_saved_session'] = sample(tgt, tfam, f0, f1e)
    res['saved'] = out
    res['tgt_fam'] = tfam
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump(os.path.join(ROOT, 'results', tag + '.json'), res)
print("RESULT", tag, res.get('error'), res.get('report'), json.dumps(res.get('metrics', {}).get('end_effector_error', {}))[:600])
