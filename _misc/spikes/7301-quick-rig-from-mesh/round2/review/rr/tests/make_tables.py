"""make_tables.py: reads results/ and prints the tables of FINDINGS_R2.md (plain python)."""
import json, os, numpy as np
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results')
def J(p): return json.load(open(os.path.join(R, p)))
def L(d): return {f[:-5]: J(d + '/' + f) for f in os.listdir(os.path.join(R, d)) if f.endswith('.json') and f != 'scores.json'}
f1, f2 = L('f_r1'), L('f_r2')
s1, s2 = J('f_r1/scores.json'), J('f_r2/scores.json')
p1 = {f[:-10]: J('pose_r1b_AUTO/' + f) for f in os.listdir(R + '/pose_r1b_AUTO')}
p2 = {f[:-10]: J('pose_final_AUTO/' + f) for f in os.listdir(R + '/pose_final_AUTO')}
pc = {f[:-10]: J('pose_f_CENTRE_AUTO/' + f) for f in os.listdir(R + '/pose_f_CENTRE_AUTO')}
pk = {f[:-10]: J('pose_f_CONNECTOR_AUTO/' + f) for f in os.listdir(R + '/pose_f_CONNECTOR_AUTO')}
def fm(x, k=2): return '-' if x is None else '%.*f' % (k, x)
print('## POINT 1: six shapes (before = round 1, after = round 2)')
print('| shape | limb starts: first joint distance from parent line / parent radius (median) before -> after | pose: follow median before -> after | stretch max before -> after | bones before -> after (truth) | chains |')
for n in ['teddy_biped', 'trex', 'gingerbread', 'balloon_dog', 'giraffe', 'cactus']:
    a, b = f1[n], f2[n]
    sa = np.median(a['start_ratio']) if a['start_ratio'] else None; sb = np.median(b['start_ratio']) if b['start_ratio'] else None
    print('| %s | %s -> %s | %s -> %s | %s -> %s | %d -> %d (%s) | %d -> %d (truth %s) |' % (n, fm(sa), fm(sb), fm(p1[n]['follow_median']), fm(p2[n]['follow_median']), fm(p1[n]['stretch_max'], 1), fm(p2[n]['stretch_max'], 1), a['nbones'], b['nbones'], a['truth_bones'], a['nchains'], b['nchains'], a['truth_chains']))
print('\n## all 38: limb start distance, three modes, pose')
for nm, P in (('round 1', p1), ('CENTRE (round 1 start, round 2 code)', pc), ('OFFSET (chosen)', p2), ('CONNECTOR', pk)):
    fm_ = [v['follow_median'] for v in P.values() if v['follow_median'] is not None]; fmin = [v['follow_min'] for v in P.values() if v['follow_min'] is not None]
    print('%-40s follow median-of-medians %.3f mean-of-mins %.3f | stretch max median %.2f | 99.9 %% median %.2f | stay median %.3f | shapes with stretch max > 3: %d' % (
        nm, np.median(fm_), np.mean(fmin), np.median([v['stretch_max'] for v in P.values()]), np.median([v['stretch_p999'] for v in P.values()]), np.median([v['stay_median'] for v in P.values() if v['stay_median'] is not None]), sum(1 for v in P.values() if v['stretch_max'] > 3)))
print('\n## worse by >0.03 in follow median (round 1 -> round 2):', [(n, round(p1[n]['follow_median'], 2), round(p2[n]['follow_median'], 2)) for n in sorted(p1) if p1[n]['follow_median'] is not None and p2[n]['follow_median'] is not None and p2[n]['follow_median'] < p1[n]['follow_median'] - 0.03])
print('worse stretch max by >10 %:', [(n, round(p1[n]['stretch_max'], 1), round(p2[n]['stretch_max'], 1)) for n in sorted(p1) if p2[n]['stretch_max'] > p1[n]['stretch_max'] * 1.1])
print('worse stretch 99.9 by >5 %:', [(n, round(p1[n]['stretch_p999'], 2), round(p2[n]['stretch_p999'], 2)) for n in sorted(p1) if p2[n]['stretch_p999'] > p1[n]['stretch_p999'] * 1.05])
print('better stretch max by >10 %:', len([n for n in p1 if p2[n]['stretch_max'] < p1[n]['stretch_max'] / 1.1]), 'of', len(p1))
print('\n## POINT 2 hubs merged (round 2 default, factor 1.0):', {n: f2[n]['hubs'] for n in sorted(f2) if f2[n].get('hubs')})
print('\n## POINT 3 roles:', {n: f2[n]['roles'] for n in sorted(f2) if f2[n].get('roles')})
print('\n## chain/bone table, shapes outside 0.67-1.5 x truth bones:')
for t, F in (('r1', f1), ('r2', f2)):
    out = [(n, F[n]['nbones'], F[n]['truth_bones']) for n in sorted(F) if F[n]['truth_bones'] and not (0.67 <= F[n]['nbones'] / F[n]['truth_bones'] <= 1.5)]
    print(t, out)
print('\n## the 10 shapes for the bone count rule (6 of review round 1 + 4 of this round):')
for n in ['mushroom', 'trex', 'bananas', 'jellyfish', 'chair', 'trousers', 'hand_long', 'centipede', 'coral', 'spider']:
    a, b = f1[n], f2[n]
    print('  %-10s truth %3s  round 1 %3d (%.2f)  round 2 %3d (%.2f)  chains %d -> %d (truth %s) devmax %.2f -> %.2f' % (n, a['truth_bones'], a['nbones'], a['nbones'] / a['truth_bones'], b['nbones'], b['nbones'] / b['truth_bones'], a['nchains'], b['nchains'], a['truth_chains'], a['dev_max_r'], b['dev_max_r']))
print('\n## verdicts changed:')
for n in sorted(s1):
    if n.startswith('_'): continue
    if s1[n]['verdict'] != s2[n]['verdict'] or s1[n]['method'] != s2[n]['method']:
        print('  %-18s %s/%s -> %s/%s coverage %.2f -> %.2f ends(found,truth) %s -> %s' % (n, s1[n]['verdict'], s1[n]['method'], s2[n]['verdict'], s2[n]['method'], s1[n]['coverage'], s2[n]['coverage'], s1[n]['ends'], s2[n]['ends']))
print('  counts', s1['_counts'], '->', s2['_counts'])
print('  method picked changed:', [n for n in s1 if not n.startswith('_') and s1[n]['method'] != s2[n]['method']])
print('\n## puppet map r1 -> r2:')
for n in ['teddy_biped', 'trex', 'giraffe', 'balloon_dog', 'octopus', 'duck_rubber', 'tree_bare']:
    a = J('puppet_r1/%s_r1_rig.puppet.json' % n); b = J('puppet_r2/%s_r2_rig.puppet.json' % n)
    print('  %-12s joints %3d -> %3d | chest %s -> %s | limbs %d -> %d tail %d -> %d free %d -> %d | pins %d -> %d | drag miss %% size (max of 4) %.2f -> %.2f' % (n, a['map_joints'], b['map_joints'], a['chest'], b['chest'], a['branch_classes']['limb'], b['branch_classes']['limb'], a['branch_classes']['tail'], b['branch_classes']['tail'], a['branch_classes']['free'], b['branch_classes']['free'], len(a['default_pins']), len(b['default_pins']), max(d['miss_pct_size'] for d in a['drags']), max(d['miss_pct_size'] for d in b['drags'])))
print('\n## detail:')
for d in ('0.2', '0.6', '0.9'):
    for c in ('r1', 'r2'):
        try:
            X = L('det_%s_%s' % (c, d))
        except Exception:
            continue
        print('  %s detail %s:' % (c, d), {n: (X[n]['nbones'], X[n]['nchains']) for n in ['duck_rubber', 'teddy_biped', 'tree_bare', 'glove_hand', 'octopus']})
print('\n## pieces pose (RIGID/pieces):')
for t in ('piece_r1', 'piece_r2'):
    try:
        for f in sorted(os.listdir(R + '/%s_RIGID' % t)):
            r = J('%s_RIGID/%s' % (t, f)); print('  %s %-18s follow med %s min %s stay med %s stretch max %.2f matched %d/%d' % (t, f[:-10], fm(r['follow_median']), fm(r['follow_min']), fm(r['stay_median']), r['stretch_max'], r['matched'], r['chains_found']))
    except Exception as e:
        print(t, e)
print('\n## R4 timing (operator seconds) round 1 vs round 2')
for c in ('r1', 'r2'):
    for f in os.listdir(R + '/r4_' + c):
        d = J('r4_%s/%s' % (c, f)); print(c, {k: round(v['time_operator_s'], 2) for k, v in d.items() if isinstance(v, dict)})
