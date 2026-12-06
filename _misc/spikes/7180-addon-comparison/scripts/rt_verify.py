"""Open each saved result .blend (add-on NOT installed), re-sample marker tracks, compare to the in-session tracks.
args: out.json json1 json2 ...   Runs in plain Blender or Bforartists."""
import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
a = sys.argv[sys.argv.index('--') + 1:]
out = a[0]; res = {}
for jp in a[1:]:
    r = json.load(open(jp))
    if not r.get('saved'): continue
    tag = os.path.basename(jp)[:-5]
    ent = dict(blend=r['saved'], app=bpy.app.version_string, hash=bpy.app.build_hash.decode() if isinstance(bpy.app.build_hash, bytes) else bpy.app.build_hash)
    try:
        bpy.ops.wm.open_mainfile(filepath=r['saved'], load_ui=False)
        tgt = [o for o in bpy.data.objects if o.name.startswith('TGT_')][0]
        fam = r['tgt_fam']; f0, f1 = r['frames_compared']
        ent['addons_enabled_user_ext'] = [k for k in bpy.context.preferences.addons.keys() if k.startswith('bl_ext')]
        tp = sample(tgt, fam, f0, f1)
        ref = r['tracks_saved_session']
        d = []
        for k in ref:
            for i in range(len(ref[k])):
                d.append((Vector(ref[k][i]) - Vector(tp[k][i])).length)
        ent['max_diff_mm'] = 1000 * max(d); ent['mean_diff_mm'] = 1000 * sum(d) / len(d)
        ent['n_samples'] = len(d)
        ent['constraints'] = sum(len(pb.constraints) for pb in tgt.pose.bones)
        ent['drivers'] = len(tgt.animation_data.drivers) if tgt.animation_data else 0
        ent['texts'] = [t.name for t in bpy.data.texts]
        ent['unregistered_props_seen'] = [k for k in bpy.context.scene.keys() if not k.startswith('_')]
        act = tgt.animation_data.action if tgt.animation_data else None
        ent['action'] = act.name if act else None
        if act: ent['fcurves_keys'] = count_keys(act)
    except Exception as e:
        ent['error'] = repr(e)
    res[tag] = ent
dump(out, res)
print("VERIFY done", len(res))
