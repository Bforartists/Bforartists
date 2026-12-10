import json,sys
for tg in sys.argv[1:]:
    d=json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + '/kit/v5_2/out/%s/rv51_plain_reach.json')%tg))
    for r in d['reach']:
        sw=r['sweep']; fm={x['delta_mm']:x['miss_after_release_mm'] for x in r['fresh']}
        print(tg,'|',r['pins'],'| maxmiss',sw['max_miss_mm'],'| popmax',max([p['jump_mm'] for p in sw['pops']] or [0]),max([p['deg'] for p in sw['pops']] or [0]),'n',len(sw['pops']),'| fresh miss +0/10/30/60/100:',[fm.get(k) for k in (0.0,10.0,30.0,60.0,100.0)])
