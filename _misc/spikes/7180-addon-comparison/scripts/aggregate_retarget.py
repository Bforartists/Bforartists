import json,glob,os,statistics as st,csv
R=r"D:\bfa_spikes_work\7180-addon-comparison\results"
ver=json.load(open(R+r"\verify_plain_blender.json"))
rows=[]
for f in sorted(glob.glob(R+r"\bulletproof__*.json")+glob.glob(R+r"\retarget__*.json")+glob.glob(R+r"\bonecraft__*.json")):
    r=json.load(open(f)); tag=os.path.basename(f)[:-5]
    row=dict(run=tag,tool=r['tool'],src=r['src'],tgt=r['tgt'],mode=r.get('control_mode',''))
    if r.get('error') or 'metrics' not in r:
        row['status']='FAIL: '+(r.get('error') or '')[:150]; rows.append(row); continue
    m=r['metrics']; ee=m['end_effector_error']; lm=m['limb_direction_error']
    row['status']='ok'
    mp=r.get('mapping',{})
    row['mapped']=mp.get('items_with_both',mp.get('matched',''))
    row['frames']=m['frames']
    row['bake_s']=round(r.get('bake_seconds',0)+r.get('bind_seconds',0)+r.get('match_seconds',0),2)
    act=r['leftovers'].get('action',{})
    row['curves_keys']='%s/%s'%tuple(act.get('fcurves_keys',['?','?']))
    row['limb_dir_mean_deg']=round(st.mean(v['raw_mean_deg'] for v in lm.values()),1)
    row['limb_dir_max_deg']=round(max(v['raw_max_deg'] for v in lm.values()),1)
    row['arm_dir_mean_deg']=round(st.mean(lm[k]['raw_mean_deg'] for k in lm if k.startswith(('upperarm','forearm'))),1)
    row['leg_dir_mean_deg']=round(st.mean(lm[k]['raw_mean_deg'] for k in lm if k.startswith(('thigh','shin'))),1)
    row['hand_err_mm']=round(st.mean(ee[k]['mean_mm'] for k in ('handL','handR')))
    row['hand_err_pct_H']=round(st.mean(ee[k]['mean_pct_height'] for k in ('handL','handR')),1)
    row['foot_err_mm']=round(st.mean(ee[k]['mean_mm'] for k in ('footL','footR')))
    row['foot_err_pct_H']=round(st.mean(ee[k]['mean_pct_height'] for k in ('footL','footR')),1)
    row['hand_pose_delta_mm']=round(st.mean(ee[k]['posedelta_mean_mm'] for k in ('handL','handR')))
    row['foot_pose_delta_mm']=round(st.mean(ee[k]['posedelta_mean_mm'] for k in ('footL','footR')))
    fs=m['foot_slide']
    sl=[fs[k]['tgt_slide_mm_per_frame'] for k in fs if fs[k]['tgt_slide_mm_per_frame'] is not None]
    ss=[fs[k]['src_slide_mm_per_frame'] for k in fs if fs[k]['src_slide_mm_per_frame'] is not None]
    row['foot_slide_tgt_mm_per_frame']=round(st.mean(sl),1) if sl else ''
    row['foot_slide_src_mm_per_frame']=round(st.mean(ss),1) if ss else ''
    fo=[fs[k].get('floor_offset_mm') for k in fs if fs[k].get('floor_offset_mm') is not None]
    row['floor_offset_mm']=round(st.mean(fo)) if fo else ''
    row['planted_frames']=sum(fs[k]['planted_frames'] for k in fs)
    rt=m['root_travel']; row['root_travel_ratio']=round(rt['tgt_m']/rt['expected_tgt_m'],2) if rt['expected_tgt_m']>1e-6 else ''
    row['tgt_height_m']=round(m['tgt_height_m'],2); row['src_height_m']=round(m['src_height_m'],2)
    lo=r['leftovers']
    row['constraints_left']=lo['target_constraints']; row['drivers_left']=lo['target_drivers']
    row['new_datablocks']=';'.join(f"{k}:{len(v['added'])}" for k,v in lo['datablock_diff'].items() if v['added'])
    row['action_custom_props']=','.join(act.get('custom_props',[]))
    row['interp']=json.dumps(act.get('interpolation',{}))
    v=ver.get(tag,{}); row['plain_blender_maxdiff_mm']=v.get('max_diff_mm','')
    row['plain_blender_texts']=','.join(v.get('texts',[]))
    rows.append(row)
keys=[]
for r in rows:
    for k in r:
        if k not in keys: keys.append(k)
w=csv.DictWriter(open(R+r"\retarget_summary.csv",'w',newline=''),fieldnames=keys); w.writeheader(); [w.writerow(r) for r in rows]
for r in rows: print({k:r.get(k) for k in ('run','status','mapped','bake_s','limb_dir_mean_deg','arm_dir_mean_deg','leg_dir_mean_deg','hand_err_mm','foot_err_mm','foot_slide_tgt_mm_per_frame','foot_slide_src_mm_per_frame','floor_offset_mm','root_travel_ratio','curves_keys','plain_blender_maxdiff_mm')})
