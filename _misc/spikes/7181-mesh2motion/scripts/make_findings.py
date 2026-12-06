import json, os, collections, statistics
base='C:/3D_Stuff/bfa_spikes/7181-mesh2motion'
A=base+'/src/mesh2motion-app/static/assets/'
rigs=json.load(open(base+'/rigs_raw.json'))
src=json.load(open(base+'/results/blends_rigs.json'))
srcmap={os.path.basename(r['file'])[4:-6]:r['armatures'][0] for r in src}
clips=json.load(open(base+'/clips_all.json'))
man=json.load(open(A+'manifest.json'))['rigs']
def mb(b): return f"{b/1e6:.2f} MB"
def kb(b): return f"{b/1e3:.0f} KB"
# rig table
rt=["| Rig | Bones (deform GLB) | Roots | Depth | Mirrored L/R | Centre | Worst mirror error | Skeleton height or span (m) | Model height (m) | Source control rig (bones / constraints / drivers) | Skeleton + model file size |","|---|---|---|---|---|---|---|---|---|---|---|"]
tot_skel=0
for r,i in rigs.items():
    s=srcmap.get(r)
    sd=f"{s['bones']} / {s['constraints']} / {s['drivers']}" if s else "not read"
    sz=os.path.getsize(A+man[r]['skeleton']['file']); mz=os.path.getsize(A+man[r]['model']['file']); tot_skel+=sz
    ext=i['extent_xyz']
    rt.append(f"| {r} | {i['bone_count']} | {len(i['roots'])} ({i['roots'][0]}) | {i['max_depth']} | {i['sided']} | {i['centre']} | {i['max_mirror_headpos_err_m']*1000:.1f} mm | {i['height_m']} tall, {max(ext[0],ext[1]):.2f} long/wide | {i['model']['bbox_h_m']} | {sd} | {kb(sz)} + {kb(mz)} |")
# clip set table
groups=collections.OrderedDict()
def key(r):
    return r['rig'] if r['rig']!='human' else 'human, '+r['provenance']
for r in clips: groups.setdefault(key(r),[]).append(r)
ct=["| Clip set | Clips | Size | Loop flagged (manifest) | Root motion flagged | Keyed bones (all bones keyed) | Median of worst frame step | Clean | Not accepted |","|---|---|---|---|---|---|---|---|---|"]
for k,L in groups.items():
    ok=[r for r in L if r['accepted']]
    ct.append(f"| {k} | {len(L)} | {mb(sum(r['bytes'] for r in L))} | {sum(r['manifest_loop'] for r in L)} | {sum(r['manifest_root_motion'] for r in L)} | {sum(r['keyed_bones']==r['total_bones'] for r in L)}/{len(L)} | {statistics.median(r['max_step_deg'] for r in L):.0f} deg | {len(ok)} ({mb(sum(r['bytes'] for r in ok))}) | {len(L)-len(ok)} |")
rej=["| Rig | Clip | Frames at fps | Why not accepted |","|---|---|---|---|"]
for r in clips:
    if not r['accepted']:
        rej.append(f"| {r['rig']} | {r['name']} | {r['frames']} at {r['manifest_fps']} | {'; '.join(r['flags'])} |")
acc=collections.OrderedDict()
for k,L in groups.items():
    ok=[r for r in L if r['accepted']]; acc[k]=(len(ok),sum(r['bytes'] for r in ok))
at=["| Group | Accepted clips | Size |","|---|---|---|"]
for k,(n,b) in acc.items(): at.append(f"| {k} | {n} | {mb(b)} |")
tn=sum(n for n,b in acc.values()); tb=sum(b for n,b in acc.values())
at.append(f"| **All accepted clips** | **{tn}** | **{mb(tb)}** |")
at.append(f"| 9 deform skeleton GLB files (one per rig) | 9 | {kb(tot_skel)} |")
tierA=sum(b for k,(n,b) in acc.items() if k in('human, tagged quaternius','human, author mocopi capture'))
tierAn=sum(n for k,(n,b) in acc.items() if k in('human, tagged quaternius','human, author mocopi capture'))
out={'rig_table':'\n'.join(rt),'clip_table':'\n'.join(ct),'rej_table':'\n'.join(rej),'acc_table':'\n'.join(at),'tierA_n':tierAn,'tierA_b':tierA,'total_n':tn,'total_b':tb}
json.dump(out,open(base+'/results/tables.json','w'),indent=1)
json.dump({'accepted':[dict(rig=r['rig'],name=r['name'],file=r['file'],bytes=r['bytes'],provenance=r['provenance']) for r in clips if r['accepted']],'rejected':[dict(rig=r['rig'],name=r['name'],file=r['file'],bytes=r['bytes'],flags=r['flags']) for r in clips if not r['accepted']]},open(base+'/accepted_clips.json','w'),indent=1)
print(out['rig_table']);print(out['clip_table']);print(out['acc_table']);print(len(rej)-2,'rejected'); print(tierAn,tierA)
