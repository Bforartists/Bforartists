import json,glob,os
B=os.path.basename
for k in ('plain','rigify'):
    a=json.load(open('out/a_drag_%s_a_drag_%s.json'%(k,k)))['cases']; b=json.load(open('out/a_drag_%s_pa_drag_%s.json'%(k,k)))['cases']
    diff=[n for n in a if 'chest' not in n and not n.startswith('3s') and not n.startswith('2a') and a[n].get('max_moved_mm')!=b[n].get('max_moved_mm')]
    print(k,'non-chest cases differing',diff)
    print('  switch jumps patched', [s['jump_mm'] for n in b if n.startswith('3s') for s in b[n]['switches']])
for f in sorted(glob.glob('out/a_var_*_patch.json')):
    d=json.load(open(f)); print(B(f), [(n, c.get('plan_kind'), c.get('pops'), list(c.get('pin_moved_vs_press_mm',{}).values())) for n,c in d['cases'].items()])
for f in sorted(glob.glob('out/a_spinepop_*_patch.json')):
    d=json.load(open(f)); print(B(f), 'pops', sum(c['pops'] for c in d.values()), 'of', len(d), 'worst pin', max(max(c['pin_moved_vs_press_mm'].values()) for c in d.values()))
for f in sorted(glob.glob('out/p_q5/launch_*.json')):
    d=json.load(open(f)); s=d.get('surface') or {}
    print(B(f), 'err', bool(d.get('error')), 'drag', round(d['drag']['moved_mm'],1), 'undo', d['undo']['pose_back_mm'], 'surface', {k:v for k,v in s.items() if not isinstance(v,(list,dict))} if s else None)
