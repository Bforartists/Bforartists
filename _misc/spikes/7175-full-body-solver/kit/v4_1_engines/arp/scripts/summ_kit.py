import json,sys
def J(p): return json.load(open(p))
out={}
for tag,p in (('v3_best','kit_v3/results'),('v41_best','kit_v41/results')):
    o={}
    f=J(p+'/t1_t2_fit_shift_mesh.json')
    def fitsum(rows):
        return dict(joint_mm_max=max(r['joints']['dist_mm']['max'] for r in rows),
            angle_deg_max=max(r['joints']['angle_deg']['max'] for r in rows),
            worst_angle=max((a for r in rows for a in r['joints']['worst_angle']),key=lambda x:x[1]),
            twist_angle_rows=max([a.get('twist',0) if isinstance(a,dict) else 0 for r in rows for a in r['angles']] or [0]),
            mesh_skinned_max=max(r['mesh_skinned_puppet_vs_rig']['max'] for r in rows), mesh_skinned_p95_max=max(r['mesh_skinned_puppet_vs_rig']['p95'] for r in rows),
            lag_mesh_max=max(r['lag_during_drag']['mesh_mm_max'] for r in rows), snap_release_mesh_max=max(r['snap_release_mesh_mm']['max'] for r in rows),
            seg_ratio_min=min(r['limb_segment_ratio']['min'] for r in rows), drag_miss_max=max(r['solver']['drag_miss_mm'] for r in rows), n=len(rows))
    o['fit_fk']=fitsum(f['fk']['rows']); o['fit_ik_found']=fitsum(f['ik']['found']['rows']); o['fit_ik_off']=fitsum(f['ik']['off']['rows'])
    # angle lists
    ang=[]
    for r in f['fk']['rows']:
        for a in r['angles']: ang.append((r['pose'],r['size'],a))
    o['fk_angles_example']=ang[:3]
    h=J(p+'/t4_foot_hold.json')
    o['hold']={m:{k:(h[m][k]['slip']['pos_mm_max'] if k=='generated_keys' else h[m][k]['pos_mm_max']) for k in ('slip','retime_B_to_30') if k in h[m]} for m in ('fk','ik') if m in h}
    o['hold_fk_keys']=dict(slip=h['fk']['generated_keys']['slip']['pos_mm_max'],retime=h['fk']['generated_keys']['retime_B_to_30']['pos_mm_max'])
    o['hold_ik']={k:(h['ik'][k]['pos_mm_max'] if 'pos_mm_max' in h['ik'][k] else h['ik'][k]['slip']['pos_mm_max']) for k in h['ik'] if isinstance(h['ik'][k],dict) and ('pos_mm_max' in h['ik'][k] or 'slip' in h['ik'][k])}
    out[tag]=o
print(json.dumps(out,indent=1)[:6000])
json.dump(out,open('results/SUMMARY_KIT_FIT_HOLD.json','w'),indent=1)
