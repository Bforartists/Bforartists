import json, os, glob, statistics, sys
base='C:/3D_Stuff/bfa_spikes/7181-mesh2motion'
A=base+'/src/mesh2motion-app/static/assets/'
allc=[]
for f in sorted(glob.glob(base+'/results/clips_*.json')):
    rig=os.path.basename(f)[6:-5]
    for r in json.load(open(f)):
        r['rig']=rig; r['bytes']=os.path.getsize(A+r['file']); allc.append(r)
def flags(r):
    fl=[]
    if 'error' in r: return ['ERROR '+r['error'][:60]]
    if r['frames']!=r['manifest_frames']: fl.append(f"frames {r['frames']}!=manifest {r['manifest_frames']}")
    if r['rest_max_diff_m']>0.001: fl.append(f"rest differs {r['rest_max_diff_m']}m")
    if r['keyed_bones']<r['total_bones']: fl.append(f"keyed {r['keyed_bones']}/{r['total_bones']}")
    if r['max_step_deg']>130: fl.append(f"pop {r['max_step_deg']}deg {r['max_step_bone']}@{r['max_step_frame']}")
    elif r['pop_ratio']>6 and r['max_step_deg']>60: fl.append(f"spike {r['max_step_deg']}deg ratio {r['pop_ratio']} {r['max_step_bone']}@{r['max_step_frame']}")
    if r['manifest_loop']:
        if r['loop_max_rot_diff_deg']>max(8,2*r['median_frame_max_step_deg']): fl.append(f"loop rot gap {r['loop_max_rot_diff_deg']}deg {r['loop_worst_bone']}")
        if r['loop_hips_diff_v_m']>0.02: fl.append(f"loop hips vertical gap {r['loop_hips_diff_v_m']}m")
        if not r['manifest_root_motion'] and r['hips_travel_h_m']>0.1: fl.append(f"loop in place but hips drift {r['hips_travel_h_m']}m")
    if not r['manifest_root_motion'] and r['hips_travel_h_m']>0.5 and not r['manifest_loop']: fl.append(f"hips drift {r['hips_travel_h_m']}m although flagged in place")
    if r['manifest_root_motion'] and r['hips_travel_h_m']<0.05: fl.append("flagged root motion but no travel")
    if r.get('lowest_foot_z_m') is not None and r['rig']=='human' and r['lowest_foot_z_m']<-0.05: fl.append(f"foot below ground {r['lowest_foot_z_m']}m")
    if r.get('contact_residual_mean_mm_per_frame') is not None and r['locomotion_name']:
        if r['contact_steps']>=10 and r['contact_residual_mean_mm_per_frame']>20: fl.append(f"foot slide mean {r['contact_residual_mean_mm_per_frame']}mm/f")
    if r['frames']<3 and 'rest' not in r['name'].lower(): fl.append(f"only {r['frames']} frames")
    return fl
def prov(r):
    t=r['tags']
    if r['rig']!='human': return 'author-made (no per-file statement)'
    if 'quaternius' in t: return 'tagged quaternius'
    if 'motion-capture' in t: return 'author mocopi capture'
    return 'untagged (author-made or unrecorded)'
for r in allc:
    r['flags']=flags(r); r['provenance']=prov(r)
    r['accepted']= (not r['flags'])

json.dump(allc,open(base+'/clips_all.json','w'),indent=1)
from collections import defaultdict
by=defaultdict(list)
for r in allc: by[r['rig']].append(r)
for rig,L in by.items():
    ok=[r for r in L if not r['flags']]
    print(rig,len(L),'clean',len(ok),'bytes',sum(r['bytes'] for r in L), 'clean bytes', sum(r['bytes'] for r in ok), 'fps', {r['scene_fps'] for r in L})
print()
for r in allc:
    if r['flags']: print(r['rig'],'|',r['name'],'|',r['frames'],'|',r['flags'])

import csv
with open(base+'/clips_all.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['rig','name','tags','provenance','fps','frames','duration_s','loop','root_motion','keyed','bones','max_step_deg','max_step_bone','loop_gap_deg','hips_travel_m','slide_mean_mm_f','slide_median_speed_mm_f','bytes','accepted','flags'])
    for r in allc:
        w.writerow([r['rig'],r['name'],'/'.join(r['tags']),r['provenance'],r['manifest_fps'],r.get('frames'),round(r.get('frames',0)/r['manifest_fps'],2),r['manifest_loop'],r['manifest_root_motion'],r.get('keyed_bones'),r.get('total_bones'),r.get('max_step_deg'),r.get('max_step_bone'),r.get('loop_max_rot_diff_deg'),r.get('hips_travel_h_m'),r.get('contact_residual_mean_mm_per_frame'),r.get('contact_median_speed_mm_per_frame'),r['bytes'],r['accepted'],'; '.join(r['flags'])])
print()
import collections
g=collections.defaultdict(lambda:[0,0,0,0])
for r in allc:
    k=(r['rig'] if r['rig']!='human' else 'human / '+r['provenance'])
    g[k][0]+=1; g[k][1]+=r['bytes']; 
    if r['accepted']: g[k][2]+=1; g[k][3]+=r['bytes']
tot=[0,0,0,0]
for k,v in sorted(g.items()):
    print(k,v); 
    for i in range(4): tot[i]+=v[i]
print('TOTAL',tot)
json.dump({k:dict(clips=v[0],bytes=v[1],accepted=v[2],accepted_bytes=v[3]) for k,v in g.items()},open(base+'/summary_groups.json','w'),indent=1)
