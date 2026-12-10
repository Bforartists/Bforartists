import json,os
R=(__import__("os").environ.get("PUPPET_WORK", ".") + '/kit/v6_1/results/trunk/')
RIGS=['plain','rigify','arp','mixamo','cloudrig','rigcreator']
def row(rg,lb,c):
    f=R+'%s_%s.json'%(rg,lb); 
    return json.load(open(f))['rows'].get(c,{}) if os.path.exists(f) else {}
sh=lambda d,keys=('Spine','Spine1','Spine2'): '/'.join('%.1f'%d.get(k,0) for k in keys)
print('### Item 2 (hips pinned, skin point 120 mm in front pulled straight sideways 150 mm): before = v6+patch, after = v6.1\n')
print('| rig | twist before / after deg | lean before / after deg | twist per spine joint after | miss mm b/a | head travel mm b/a | hands rel. to chest mm | hips slip mm b/a | largest sample mm b/a |'); print('|---|---|---|---|---|---|---|---|---|')
for rg in RIGS:
    b=row(rg,'base1','s150h'); a=row(rg,'tw_final4','s150h')
    print('| %s | %.1f / %.1f | %.1f / %.1f | %s | %.1f / %.1f | %.0f / %.0f | %s | %.2f / %.2f | %.1f / %.1f |'%(rg,abs(b['twist_total_deg']),abs(a['twist_total_deg']),b['lean_total_deg'],a['lean_total_deg'],sh(a['twist_share']),b['miss_mm'],a['miss_mm'],b['HeadTop_moved_mm'],a['HeadTop_moved_mm'],a['hands_rel_chest_mm'],b['pin_slip_mm'],a['pin_slip_mm'],b['largest_sample_move_mm'],a['largest_sample_move_mm']))
print('\nPull length sweep, hips pinned (v6.1: twist total deg / lean total deg / miss mm): ')
print('| rig | 20 mm | 50 mm | 100 mm | 150 mm | feet pinned 150 mm | arc 40 deg hips |'); print('|---|---|---|---|---|---|---|')
for rg in RIGS:
    c=[row(rg,'tw_final4',k) for k in ('s20h','s50h','s100h','s150h','s150f','a40h')]
    print('| %s | %s |'%(rg,' | '.join('%.1f / %.1f / %.1f'%(abs(x['twist_total_deg']),x['lean_total_deg'],x['miss_mm']) for x in c)))
print('\n### Items 3 and 4 (waist suite)\n')
print('| rig | W5 hips 100 fwd, chest pinned: hips moved mm b/a | spine bend a (deg per joint) | hips drag, chest + feet pinned 60 fwd (hips mm, a) | W1 chest 100 fwd hips pinned: bend b | bend a | head moved mm b/a | largest sample mm b/a |'); print('|---|---|---|---|---|---|---|---|')
for rg in RIGS:
    b5=row(rg,'wp','W5_hips_fwd100_chestpinned'); a5=row(rg,'wf3','W5_hips_fwd100_chestpinned'); b1=row(rg,'wp','W1_chest_fwd100_hips'); a1=row(rg,'wf3','W1_chest_fwd100_hips'); hc=row(rg,'tw_final4','hcf60')
    print('| %s | %.1f / %.1f | %s | %.1f | %s | %s | %.0f / %.0f | %.1f / %.1f |'%(rg,b5['Hips_moved_mm'],a5['Hips_moved_mm'],sh(a5['bend_fwd_share']),hc.get('Hips_moved_mm',-1),sh(b1['bend_fwd_share']),sh(a1['bend_fwd_share']),b1['HeadTop_moved_mm'],a1['HeadTop_moved_mm'],b1['largest_sample_move_mm'],a1['largest_sample_move_mm']))
