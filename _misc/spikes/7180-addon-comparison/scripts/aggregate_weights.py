import json,glob,os,csv
R=r"D:\bfa_spikes_work\7180-addon-comparison\results"
rows=[]
for f in sorted(glob.glob(R+r"\weights__*.json")):
    r=json.load(open(f))
    for m,e in r['methods'].items():
        if 'weights' not in e: rows.append(dict(char=r['char'],world=('+w' in os.path.basename(f)),cond=r['condition'],method=m,error=e.get('error'))); continue
        w=e['weights']; p1=e['pose_error_vs_authored']['p1']; p2=e['pose_error_vs_authored']['p2']
        rows.append(dict(char=os.path.basename(f).split('__')[1],cond=r['condition'],method=m,verts=r['verts'],shells=r['shells'],nonmanifold_edges=r['non_manifold_edges'],seconds=round(e['seconds'],2),
            unweighted_pct=round(w['unweighted_orig_pct'],1),dom_mismatch_pct=round(w['dominant_bone_mismatch_pct'],1),finger_mismatch_pct=round(w['finger_dominant_mismatch_pct'],1),
            l1=round(w['l1_mean'],3),opp_side_w=round(w['opposite_side_weight_mean'],4),opp_side_w_authored=round(w['opposite_side_weight_mean_authored'],4),opp_side_over_0_1_pct=round(w['opposite_side_verts_over_0_1_pct'],2),
            pose_mean_pctH=round((p1['mean_pct_height']+p2['mean_pct_height'])/2,2),pose_p95_pctH=round((p1['p95_pct_height']+p2['p95_pct_height'])/2,2),pose_max_pctH=round(max(p1['max_pct_height'],p2['max_pct_height']),1),
            avg_influences=round(w['avg_influences'],2),shell_verts_unweighted=e.get('appended_shell_unweighted'),shell_verts=e.get('appended_shell_verts'),op=str(e['info'].get('op',''))))
keys=[]
for r in rows:
    for k in r:
        if k not in keys: keys.append(k)
w=csv.DictWriter(open(R+r"\weights_summary.csv",'w',newline=''),fieldnames=keys); w.writeheader(); [w.writerow(r) for r in rows]
for r in rows: print(r.get('char'),r.get('cond'),r.get('method'),'unw',r.get('unweighted_pct'),'dom',r.get('dom_mismatch_pct'),'fing',r.get('finger_mismatch_pct'),'L1',r.get('l1'),'opp',r.get('opp_side_w'),'pmean',r.get('pose_mean_pctH'),'p95',r.get('pose_p95_pctH'),'max',r.get('pose_max_pctH'),'s',r.get('seconds'),'shell',r.get('shell_verts_unweighted'),r.get('shell_verts'))
