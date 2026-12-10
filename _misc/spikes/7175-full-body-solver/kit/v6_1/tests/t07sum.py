import json,glob,sys
for lb in sys.argv[1:]:
    for f in glob.glob((__import__("os").environ.get("PUPPET_WORK", ".") + '/kit/v6_1/results/%s/r_*.json')%lb):
        d=json.load(open(f)); o=[]
        for t in d['tasks']:
            o.append((t['task'].split()[0]+t['route'],[round(dr['miss_release_mm'],1) for dr in t['drags']],[dr['pops_in_reach'] for dr in t['drags']],[round(dr['pop_max_in_reach']) for dr in t['drags']]))
        print(lb,f.split('r_')[-1][:8],o)
