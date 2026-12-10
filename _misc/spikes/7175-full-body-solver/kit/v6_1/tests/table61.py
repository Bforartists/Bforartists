import json,glob,sys,os,collections
import numpy as np
RV=(__import__("os").environ.get("PUPPET_WORK", ".") + '/puppet-round')
SRC=[('v5.3',RV+'/v6/review/out/bud_v53'),('v6',RV+'/v6/review/out/bud_v6'),('v6+patch',RV+'/v6/review/out/bud_pS'),('v6.1',RV+'/v6_1/results/bud_final')]
def load(base,rg):
    f=[x for x in glob.glob('%s/r_%s_*.json'%(base,rg)) if os.path.basename(x).startswith('r_%s_'%rg)]
    return json.load(open(f[0])) if f else None
print('| rig | kit | in-reach pops (all) | worst in-reach pop mm | pin slip max mm | miss median mm | unfollowed | GN iterations | step ms median / p95 (sim) |'); print('|---|---|---|---|---|---|---|---|---|')
for rg in ['plain','rigify','arp','mixamo','cloudrig','rigcreator']:
    for lab,base in SRC:
        r=load(base,rg)
        if r is None: continue
        D=[d for t in r['tasks'] for d in t['drags']]; pin=[p for d in D for p in d['pops_all']]; inr=[p for p in pin if p['where']=='in reach']
        print('| %s | %s | %d (%d) | %.0f | %.2f | %.1f | %d | %s | %.1f / %.1f |'%(rg,lab,len(inr),len(pin),max([p['mm'] for p in inr],default=0),max(d['slip_max_mm'] for d in D),float(np.median([d['miss_release_mm'] for d in D])),sum(len(d['unfollowed'] or []) for d in D),r.get('stats',{}).get('inner_iters'),float(np.median([d['step_ms']['median'] for d in D])),float(np.median([d['step_ms']['p95'] for d in D]))))
