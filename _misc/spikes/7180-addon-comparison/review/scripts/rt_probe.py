"""Review probe for retargeting. args: tool(bulletproof|retarget) src_key tgt_key [variant] [jack_fk]
Own metrics (not the first report's): which bones get keys (FK / IK / DEF / ORG / MCH / other),
the rig's IK/FK switch values, limb world directions, palm normal and foot direction (twist proxies),
hand error relative to the shoulder in arm lengths, foot slide on the source's planted frames.
Saves the result .blend under review/work for the plain-Blender check (rt_probe_verify.py)."""
import bpy, sys, os, json, time, math, traceback
sys.path.insert(0, "D:/bfa_spikes_work/7180-addon-comparison/scripts")
from rt_common import load_source, load_target, open_target_file, action_of, frame_range_of, heading_basis, count_keys
from mathutils import Vector, Matrix
REVIEW = "D:/bfa_spikes_work/7180-addon-comparison/review"
a = sys.argv[sys.argv.index('--') + 1:]
tool, src_key, tgt_key = a[:3]
variant = a[3] if len(a) > 3 else 'default'
tag = f"{tool}__{src_key}__{tgt_key}__{variant}"
res = dict(tool=tool, src=src_key, tgt=tgt_key, variant=variant, app=bpy.app.version_string)

MIX = dict(hips='Hips', head='Head', shL='LeftArm', elL='LeftForeArm', haL='LeftHand', shR='RightArm', elR='RightForeArm', haR='RightHand',
           thL='LeftUpLeg', knL='LeftLeg', ftL='LeftFoot', toL='LeftToeBase', thR='RightUpLeg', knR='RightLeg', ftR='RightFoot', toR='RightToeBase',
           ixL='LeftHandIndex1', pkL='LeftHandPinky1', ixR='RightHandIndex1', pkR='RightHandPinky1')
RIG = dict(hips='DEF-spine', head='DEF-spine.006', shL='DEF-upper_arm.L', elL='DEF-forearm.L', haL='DEF-hand.L', shR='DEF-upper_arm.R', elR='DEF-forearm.R', haR='DEF-hand.R',
           thL='DEF-thigh.L', knL='DEF-shin.L', ftL='DEF-foot.L', toL='DEF-toe.L', thR='DEF-thigh.R', knR='DEF-shin.R', ftR='DEF-foot.R', toR='DEF-toe.R',
           ixL='DEF-f_index.01.L', pkL='DEF-f_pinky.01.L', ixR='DEF-f_index.01.R', pkR='DEF-f_pinky.01.R')

def names_for(ob, fam):
    if fam == 'mixamo':
        pre = next(b.name.split(':')[0] for b in ob.data.bones if b.name.endswith(':Hips'))
        return {k: pre + ':' + v for k, v in MIX.items()}
    d = dict(RIG)
    if not all(n in ob.data.bones for n in d.values()):
        alt = {'DEF-spine': 'DEF-hips', 'DEF-spine.006': 'DEF-head'}
        for k, v in d.items():
            if v not in ob.data.bones and v in alt: d[k] = alt[v]
    missing = [v for v in d.values() if v not in ob.data.bones]
    if missing: res.setdefault('missing_markers', []).extend(missing)
    return d

def heads(ob, nm, frames):
    sc = bpy.context.scene; out = []
    for f in frames:
        sc.frame_set(f)
        out.append({k: ob.matrix_world @ ob.pose.bones[n].head for k, n in nm.items() if n in ob.pose.bones})
    return out

def rest_heads(ob, nm):
    return {k: ob.matrix_world @ ob.data.bones[n].head_local for k, n in nm.items() if n in ob.data.bones}

def ang(u, v):
    return math.degrees(u.normalized().angle(v.normalized(), 0))

def measure(S, T, Bs, Bt, Rs, Rt):
    Ms = Bs.to_3x3().transposed(); Mt = Bt.to_3x3().transposed()
    out = {}
    segs = dict(upper_arm=('sh', 'el'), forearm=('el', 'ha'), thigh=('th', 'kn'), shin=('kn', 'ft'), foot=('ft', 'to'))
    for nm, (p, q) in segs.items():
        e = []
        for s, t in zip(S, T):
            for sd in 'LR':
                e.append(ang(Ms @ (s[q + sd] - s[p + sd]), Mt @ (t[q + sd] - t[p + sd])))
        out['dir_deg_' + nm] = sum(e) / len(e)
    e = []
    for s, t in zip(S, T):
        for sd in 'LR':
            ns = (s['ix' + sd] - s['ha' + sd]).cross(s['pk' + sd] - s['ha' + sd]); nt = (t['ix' + sd] - t['ha' + sd]).cross(t['pk' + sd] - t['ha' + sd])
            e.append(ang(Ms @ ns, Mt @ nt))
    out['palm_normal_deg'] = sum(e) / len(e)
    # hand relative to shoulder, in arm lengths
    e = []
    for sd in 'LR':
        ls = (Rs['el' + sd] - Rs['sh' + sd]).length + (Rs['ha' + sd] - Rs['el' + sd]).length
        lt = (Rt['el' + sd] - Rt['sh' + sd]).length + (Rt['ha' + sd] - Rt['el' + sd]).length
        for s, t in zip(S, T):
            e.append(((Ms @ (s['ha' + sd] - s['sh' + sd])) / ls - (Mt @ (t['ha' + sd] - t['sh' + sd])) / lt).length * 100)
    out['hand_from_shoulder_pct_armlen'] = sum(e) / len(e)
    # foot slide during source plant (source ankle low and slow), as % of leg length per frame
    e = []; es = []
    for sd in 'LR':
        lls = (Rs['hips'] - Rs['ft' + sd]).z; llt = (Rt['hips'] - Rt['ft' + sd]).z
        zs = [s['ft' + sd].z for s in S]; zmin = min(zs)
        for i in range(1, len(S)):
            ds = (S[i]['ft' + sd] - S[i - 1]['ft' + sd]); ds.z = 0
            if zs[i] - zmin < 0.03 * lls * 2 and ds.length < 0.01 * lls * 2:
                dt = (T[i]['ft' + sd] - T[i - 1]['ft' + sd]); dt.z = 0
                e.append(100 * dt.length / llt); es.append(100 * ds.length / lls)
    out['foot_slide_pct_leg_per_frame'] = sum(e) / len(e) if e else None
    out['foot_slide_source_pct_leg_per_frame'] = sum(es) / len(es) if es else None
    out['planted_samples'] = len(e)
    return out

def ikfk_props(ob):
    d = {}
    for pb in ob.pose.bones:
        for k in pb.keys():
            if 'ik' in k.lower() and ('fk' in k.lower() or 'stretch' not in k.lower()):
                try: d[pb.name + '["' + k + '"]'] = float(pb[k])
                except Exception: pass
    return d

def keyed_bones(act):
    bones = {}
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    if fc.data_path.startswith('pose.bones["'):
                        b = fc.data_path.split('"')[1]
                        bones.setdefault(b, set()).add(fc.data_path.split('.')[-1].split('[')[0] if '"]["' not in fc.data_path else 'custom:' + fc.data_path.split('"')[3])
                    else:
                        bones.setdefault('<object>', set()).add(fc.data_path)
    cat = {}
    for b in bones:
        l = b.lower()
        c = ('DEF' if b.startswith('DEF-') else 'ORG' if b.startswith('ORG-') else 'MCH' if b.startswith('MCH-') else
             'FK' if '_fk' in l or l.endswith('fk') else 'IK' if '_ik' in l or 'ik_target' in l or '_pole' in l or 'ik' in l.split('.')[0].split('_') else
             'tweak' if 'tweak' in l else 'other')
        cat.setdefault(c, []).append(b)
    return {k: sorted(v) for k, v in cat.items()}, {b: sorted(v) for b, v in bones.items()}

try:
    open_target_file(tgt_key)
    res['fps_before_imports'] = bpy.context.scene.render.fps
    tgt, tfam = load_target(tgt_key)
    src, sfam = load_source(src_key)
    res['fps_after_imports'] = bpy.context.scene.render.fps
    import addon_utils
    nm_s = names_for(src, sfam); nm_t = names_for(tgt, 'rigify')
    act = action_of(src); f0, f1 = frame_range_of(act); frames = list(range(f0, f1 + 1)); res['frames'] = [f0, f1]
    Bs = heading_basis(src, 'mixamo' if sfam == 'mixamo' else sfam); Bt = heading_basis(tgt, tfam)
    Rs = rest_heads(src, nm_s); Rt = rest_heads(tgt, nm_t)
    S = heads(src, nm_s, frames)
    res['ikfk_before'] = ikfk_props(tgt)
    t0 = time.perf_counter()
    if tool == 'bulletproof':
        addon_utils.enable('bl_ext.user_default.bulletproof_retarget', default_set=True, persistent=False)
        s = bpy.context.scene.bp_retarget
        s.source = src; s.target = tgt; s.control_mode = 'FK' if variant == 'default' else variant
        r = bpy.ops.bpr.retarget(); res['op'] = list(r); res['report'] = s.last_report
    else:
        addon_utils.enable('bl_ext.user_default.retarget', default_set=True, persistent=False)
        EXTRA = dict(align_rest_pose=True, match_transform="World", math_look_at=True) if variant == 'tuned' else {}
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = f0, f1
        for o in bpy.data.objects: o.select_set(False)
        src.select_set(True); tgt.select_set(True); bpy.context.view_layer.objects.active = src
        bpy.ops.object.mode_set(mode='POSE')
        from bl_ext.user_default.retarget import operators as RO, preset_handler as PH
        pre = dict(source=PH.findPreset(src), target=PH.findPreset(tgt)); res['presets'] = pre
        RO.ConstrainToArmature.current_m = 'POSE'
        r1 = bpy.ops.armature.retarget_constrain_to_armature(src_preset=pre['target'], trg_preset=pre['source'], **EXTRA)
        for o in bpy.data.objects: o.select_set(False)
        tgt.select_set(True); bpy.context.view_layer.objects.active = tgt
        r2 = bpy.ops.armature.retarget_bake_constrained_actions(do_bake=True)
        bpy.ops.object.mode_set(mode='OBJECT'); res['op'] = [list(r1), list(r2)]
    res['seconds'] = time.perf_counter() - t0
    tact = action_of(tgt)
    res['action'] = tact.name if tact else None
    if tact:
        res['fcurves_keys'] = count_keys(tact)
        cat, per = keyed_bones(tact)
        res['keyed_by_category'] = {k: len(v) for k, v in cat.items()}
        res['keyed_examples'] = {k: v[:12] for k, v in cat.items()}
        res['keyed_channels_sample'] = {b: per[b] for b in list(per)[:6]}
    res['ikfk_after'] = ikfk_props(tgt)
    res['ikfk_changed'] = {k: (res['ikfk_before'].get(k), v) for k, v in res['ikfk_after'].items() if res['ikfk_before'].get(k) != v}
    for o in list(bpy.data.objects):
        if o != tgt and o.type != 'MESH': bpy.data.objects.remove(o, do_unlink=True)
    T = heads(tgt, nm_t, frames)
    res['metrics'] = measure(S, T, Bs, Bt, Rs, Rt)
    # diagnostic for Jack: flip every IK/FK switch to the other end and measure again (no re-bake)
    if tgt_key == 'jack':
        alt = {}
        for k, v in res['ikfk_after'].items():
            bn, prop = k.split('["'); prop = prop[:-2]
            tgt.pose.bones[bn][prop] = 1.0 - v if v in (0.0, 1.0) else v
            alt[k] = float(tgt.pose.bones[bn][prop])
        res['metrics_switches_flipped'] = measure(S, heads(tgt, nm_t, frames), Bs, Bt, Rs, Rt); res['switches_flipped_to'] = alt
        for k, v in res['ikfk_after'].items():
            bn, prop = k.split('["'); prop = prop[:-2]; tgt.pose.bones[bn][prop] = v
    # full DEF matrices for the plain-Blender check
    sc = bpy.context.scene; defs = [b.name for b in tgt.data.bones if b.use_deform]
    track = []
    for f in frames:
        sc.frame_set(f); track.append([[list(r) for r in (tgt.matrix_world @ tgt.pose.bones[n].matrix)] for n in defs])
    res['def_bones'] = defs
    out = os.path.join(REVIEW, 'work', tag + '.blend'); bpy.ops.wm.save_as_mainfile(filepath=out); res['saved'] = out
    json.dump(dict(frames=frames, defs=defs, track=track, tgt=tgt.name), open(os.path.join(REVIEW, 'results', tag + '__track.json'), 'w'))
except Exception as e:
    res['error'] = repr(e); res['trace'] = traceback.format_exc()
json.dump(res, open(os.path.join(REVIEW, 'results', tag + '.json'), 'w'), indent=1, default=str)
print("RESULT", tag, res.get('error'), json.dumps(res.get('metrics')), res.get('keyed_by_category'), res.get('ikfk_changed'))
