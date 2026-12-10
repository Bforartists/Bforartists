import json,glob,sys
W=(__import__("os").environ.get("PUPPET_WORK", ".") + '/kit/v5_2/out/')
for t in sys.argv[1:]:
    d=json.load(open(glob.glob(W+t+'/rv51_*_feel*.json')[0]))
    print(t, [(r['case'][:9], r['path'][:3], r['n_pops'], round(max([x['solver_mm'] for x in r['return_err']] or [0]),1), round(r['step_ms']['median'])) for r in d['feel'] if r['path'] in ('erratic','jumps')])
