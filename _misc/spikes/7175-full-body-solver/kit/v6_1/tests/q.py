import json,sys
sh2=lambda x:'/'.join('%.1f'%a for a in list(x.values())[1:4])
for f in sys.argv[1:]:
    d=json.load(open(f))['rows']
    for k,v in d.items():
        if 'miss_mm' not in v: continue
        sh=lambda x:'/'.join('%.1f'%a for a in list(x.values())[1:4])
        print(f.split('/')[-1][:-5],k[:14],'miss',v['miss_mm'],'twT',v.get('twist_total_deg'),'leanT',v.get('lean_total_deg'),'twist',sh(v['twist_share']),'side',sh(v['bend_side_share']),'fwd',sh2(v['bend_fwd_share']),'hipsmv',v.get('Hips_moved_mm'),'slip',v.get('pin_slip_mm'),'head',v.get('HeadTop_moved_mm'),'rel',v.get('head_rel_chest_mm'),v.get('hands_rel_chest_mm'),'big',v['largest_sample_move_mm'])
