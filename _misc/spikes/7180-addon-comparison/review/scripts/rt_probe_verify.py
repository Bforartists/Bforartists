"""Open saved retarget results with no add-on, compare full world matrices of every deform bone at every frame
with the in-session track. args: out.json tag1 tag2 ..."""
import bpy, sys, os, json, math, addon_utils
from mathutils import Matrix
REVIEW = "D:/bfa_spikes_work/7180-addon-comparison/review"
a = sys.argv[sys.argv.index('--') + 1:]
out = {}
for tag in a[1:]:
    tr = json.load(open(os.path.join(REVIEW, 'results', tag + '__track.json')))
    ent = dict(app=bpy.app.version_string, hash=bpy.app.build_hash.decode())
    try:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(REVIEW, 'work', tag + '.blend'), load_ui=False)
        ent['enabled_addons'] = sorted(bpy.context.preferences.addons.keys())
        ent['autoexec'] = bpy.app.autoexec_fail is False and bpy.context.preferences.filepaths.use_scripts_auto_execute
        tgt = bpy.data.objects[tr['tgt']]
        dp = 0.0; dr = 0.0; H = max(tgt.dimensions)
        for i, f in enumerate(tr['frames']):
            bpy.context.scene.frame_set(f)
            for j, n in enumerate(tr['defs']):
                M = tgt.matrix_world @ tgt.pose.bones[n].matrix; R = Matrix(tr['track'][i][j])
                dp = max(dp, (M.translation - R.translation).length)
                dr = max(dr, math.degrees(M.to_quaternion().rotation_difference(R.to_quaternion()).angle))
        ent.update(max_pos_diff=dp, max_pos_diff_pct_of_rig_size=100 * dp / H, max_rot_diff_deg=dr, samples=len(tr['frames']) * len(tr['defs']),
                   drivers=len(tgt.animation_data.drivers) if tgt.animation_data else 0,
                   python_expr_drivers=sum(1 for d in (tgt.animation_data.drivers if tgt.animation_data else []) if d.driver.type == 'SCRIPTED' and not d.driver.is_simple_expression),
                   invalid_drivers=sum(1 for d in (tgt.animation_data.drivers if tgt.animation_data else []) if not d.driver.is_valid),
                   texts=[t.name for t in bpy.data.texts], action_custom_props=list(tgt.animation_data.action.keys()) if tgt.animation_data and tgt.animation_data.action else None)
    except Exception as e:
        ent['error'] = repr(e)
    out[tag] = ent
    print("VERIFY", tag, {k: v for k, v in ent.items() if k not in ('enabled_addons',)})
json.dump(out, open(a[0], 'w'), indent=1)
