"""BoneCraft (PR 7088) retargeter scenario. args: src_key tgt_key"""
import bpy, sys, time, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
a = sys.argv[sys.argv.index('--') + 1:]
src_key, tgt_key = a[:2]
tag = f"bonecraft__{src_key}__{tgt_key}"
res = dict(tool='bonecraft_pr7088', src=src_key, tgt=tgt_key)
try:
    open_target_file(tgt_key)
    tgt, tfam = load_target(tgt_key)
    src, sfam = load_source(src_key)
    sys.path.insert(0, ROOT + r"\addons\pr7088_boneforge_parent")
    from boneforge.autorig import retarget as BR
    act = action_of(src)
    f0, f1 = frame_range_of(act)
    res['frames'] = [f0, f1]
    ssz = rest_size(src, sfam); tsz = rest_size(tgt, tfam)
    sb = heading_basis(src, sfam); tb = heading_basis(tgt, tfam)
    spos = sample(src, sfam, f0, f1); srest = rest_pos(src, sfam); trest = rest_pos(tgt, tfam)
    before = snapshot_data()
    t = time.perf_counter()
    mappings = BR.auto_match_bones(act, tgt)
    res['match_seconds'] = time.perf_counter() - t
    res['mapping'] = dict(source_bones_with_keys=len(mappings), matched=sum(1 for m in mappings if m['matched']),
                          by_type={k: sum(1 for m in mappings if m['type'] == k) for k in set(m['type'] for m in mappings)},
                          matched_pairs=[(m['source'], m['target']) for m in mappings if m['matched']][:80])
    t = time.perf_counter()
    new = BR.retarget_to_new_action(src, tgt, mappings, 'BC_retarget')
    res['bake_seconds'] = time.perf_counter() - t
    res['returned_action'] = new.name if new else None
    if new:
        if tgt.animation_data is None: tgt.animation_data_create()
        tgt.animation_data.action = new
        try:
            if not tgt.animation_data.action_slot and len(new.slots): tgt.animation_data.action_slot = new.slots[0]
        except Exception as e: res['slot_note'] = repr(e)
        res['result_action_range'] = list(new.frame_range)
        f1e = int(min(f1, round(new.frame_range[1])))
    else:
        f1e = f1
    res['frames_compared'] = [f0, f1e]
    spos = {k: v[:f1e - f0 + 1] for k, v in spos.items()}
    for o in list(bpy.data.objects):
        if o != tgt and o.type != 'MESH': bpy.data.objects.remove(o, do_unlink=True)
    tpos = sample(tgt, tfam, f0, f1e)
    res['metrics'] = metrics(spos, ssz, sb, tpos, tsz, tb, srest, trest)
    res['tracks'] = dict(src=spos, tgt=tpos)
    res['leftovers'] = leftovers(tgt, before)
    out = os.path.join(ROOT, 'work', tag + '.blend')
    bpy.ops.wm.save_as_mainfile(filepath=out)
    res['tracks_saved_session'] = tpos; res['saved'] = out; res['tgt_fam'] = tfam
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
dump(os.path.join(ROOT, 'results', tag + '.json'), res)
print("RESULT", tag, res.get('error'), json.dumps(res.get('mapping', {}).get('matched')), res.get('returned_action'))
