"""make_tables.py - builds the markdown tables of REVIEW.md from the result files (system Python).
Writes tables/*.md; REVIEW.md is assembled by build_review.py from review_text.txt + these tables."""
import json, os
R = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(R, 'tables'); os.makedirs(T, exist_ok=True)
MESH = os.path.join(R, '..', '..', 'meshes', 'out')
orig = list(json.load(open(os.path.join(MESH, 'manifest.json'))))
held = list(json.load(open(os.path.join(R, 'heldout', 'out', 'manifest.json'))))
cmpb = json.load(open(os.path.join(R, 'rerun', 'compare_builders.json')))['per_mesh']
V = json.load(open(os.path.join(R, 'verdicts.json')))
short = {'good': 'good', 'usable': 'clean-up', 'unusable': 'unusable'}


def sc(d, n):
    p = os.path.join(R, d, 'scores.json')
    return json.load(open(p)).get(n) if os.path.exists(p) else None


def cell(s):
    if s is None:
        return '-'
    return '%.2f, %d/%d, %d' % (s['chain_coverage']['fraction'], s['ends']['found'], s['ends']['truth'], s['components']['found'])


def tm(d, n):
    p = os.path.join(R, d, n + '.time.json')
    return json.load(open(p))['median_s'] if os.path.exists(p) else None


# 1. re-run of the 20 meshes
L = ['| mesh | tris | m1 cov, ends f/t, comps | m1 s record / review | m2 cov, ends, comps | m2 s record / review | m3 cov, ends, comps | m3 s record / review |',
     '|---|---|---|---|---|---|---|---|']
man = json.load(open(os.path.join(MESH, 'manifest.json')))
for n in orig:
    row = ['%s' % n, str(man[n]['triangles'])]
    for m in ('m1', 'm2', 'm3'):
        row.append(cell(sc('rerun/' + m, n)))
        row.append('%.2f / %.2f' % (cmpb[n][m]['builder_s'], cmpb[n][m]['review_median_s']))
    L.append('| ' + ' | '.join(row) + ' |')
tot = {m: (sum(cmpb[n][m]['builder_s'] for n in orig), sum(cmpb[n][m]['review_median_s'] for n in orig)) for m in ('m1', 'm2', 'm3')}
L.append('| **sum of times** | | | %.0f / %.0f | | %.0f / %.0f | | %.0f / %.0f |' % (tot['m1'] + tot['m2'] + tot['m3']))
open(os.path.join(T, 't1_rerun.md'), 'w').write('\n'.join(L) + '\n')

# 2. held-out
hman = json.load(open(os.path.join(R, 'heldout', 'out', 'manifest.json')))
L = ['| mesh | tris | m1 cov, ends f/t, comps (s) | m2 (s) | m3 (s) | b remesh+m3 (s) | d pick |', '|---|---|---|---|---|---|---|']
dp = json.load(open(os.path.join(R, 'combo', 'd_heldout', 'pick.json')))
for n in held:
    row = [n, str(hman[n]['triangles'])]
    for m, d in (('m1', 'heldout/res/m1'), ('m2', 'heldout/res/m2'), ('m3', 'heldout/res/m3'), ('b', 'combo/b_heldout')):
        row.append('%s (%.2f)' % (cell(sc(d, n)), tm(d, n)))
    row.append(dp[n]['method'])
    L.append('| ' + ' | '.join(row) + ' |')
open(os.path.join(T, 't2_heldout.md'), 'w').write('\n'.join(L) + '\n')

# 3. verdicts
for setname, names in (('orig', orig), ('heldout', held)):
    cols = ['m1', 'm2', 'm3', 'b', 'a', 'd']
    L = ['| mesh | m1 voxel | m2 spheres | m3 contraction | b remesh+m3 | a classifier pick | d cross-check pick |', '|---|---|---|---|---|---|---|']
    for n in names:
        row = [n]
        for c in cols:
            v = V[setname][n].get(c)
            if v is None:
                row.append('-'); continue
            t = short[v['final']]
            if v['override_reason']:
                t += ' *'
            row.append(t)
        L.append('| ' + ' | '.join(row) + ' |')
    cnt = V[setname]['_counts']
    L.append('| **good / clean-up / unusable** | ' + ' | '.join('%d / %d / %d' % (cnt[c]['good'], cnt[c]['usable'], cnt[c]['unusable']) for c in cols) + ' |')
    open(os.path.join(T, 't3_verdict_%s.md' % setname), 'w').write('\n'.join(L) + '\n')
# overrides list
L = []
for setname in ('orig', 'heldout'):
    for n, d in V[setname].items():
        if n.startswith('_'):
            continue
        for c, v in d.items():
            if v['override_reason'] and c in ('m1', 'm2', 'm3', 'b'):
                L.append('- %s, %s: %s (rule said %s): %s.' % (n, c, short[v['final']], short[v['auto']], v['override_reason']))
open(os.path.join(T, 't3_overrides.md'), 'w').write('\n'.join(L) + '\n')

# 4. chains
C = json.load(open(os.path.join(R, 'chains', 'chains_measure.json')))
L = ['| mesh | graph | chains | tiny chains | bones (tol 0.25 / 0.5 / 1.0 r) | node spacing (r) | jitter (deg) | junction error median / max (r) | radius ratio (share within 25 %) |',
     '|---|---|---|---|---|---|---|---|---|']
for n, d in C.items():
    for k, v in d.items():
        if k == 'd':
            continue
        lab = 'truth graph (artist: %d chains, %d bones)' % (v['artist_chains'], v['artist_bones']) if k == 'truth_graph' else k
        jm = '-' if v['junction_err_median_r'] is None else '%.2f / %.2f' % (v['junction_err_median_r'], v['junction_err_max_r'])
        rr = '-' if v['radius_ratio_median'] is None else '%.2f (%.0f %%)' % (v['radius_ratio_median'], 100 * v['radius_within25'])
        L.append('| %s | %s | %d | %d | %d / %d / %d | %.2f | %s | %s | %s |' % (n, lab, v['chains'], v['tiny_chains'], v['bones_tol0.25'], v['bones_tol0.50'],
                 v['bones_tol1.00'], v['spacing_median_r'], '-' if v['jitter_median_deg'] is None else '%.1f' % v['jitter_median_deg'], jm, rr))
open(os.path.join(T, 't4_chains.md'), 'w').write('\n'.join(L) + '\n')

# 5. retri
L = ['| mesh | m1 plain -> retri | m2 plain -> retri | m3 plain -> retri | b plain -> retri |', '|---|---|---|---|---|']
for n in ['duck_rubber', 'teddy_biped', 'tentacle', 'snake_coiled', 'glove_hand', 'octopus', 'tree_bare']:
    row = [n]
    for m, d0 in (('m1', 'rerun/m1'), ('m2', 'rerun/m2'), ('m3', 'rerun/m3'), ('combo_b', 'combo/b_orig')):
        a, b = sc(d0, n), sc('claims/retri/' + m, n)
        row.append('%s -> %s' % (cell(a), cell(b)))
    L.append('| ' + ' | '.join(row) + ' |')
open(os.path.join(T, 't5_retri.md'), 'w').write('\n'.join(L) + '\n')

# 6. ablation
L = ['| mesh | m3 default cov, ends f/t | m3 one contraction step | record (one step) |', '|---|---|---|---|']
rec = {'tree_bare': 0.99, 'cactus': 1.00, 'teddy_biped': 0.64, 'flower_stalk': 0.86, 'balloon_dog': 0.83, 'glove_hand': 0.80, 'duck_rubber_lowpoly': 0.61}
for n in orig:
    a, b = sc('rerun/m3', n), sc('claims/m3_ablation_iter1', n)
    L.append('| %s | %.2f, %d/%d | %.2f, %d/%d | %s |' % (n, a['chain_coverage']['fraction'], a['ends']['found'], a['ends']['truth'],
             b['chain_coverage']['fraction'], b['ends']['found'], b['ends']['truth'], rec.get(n, '')))
open(os.path.join(T, 't6_ablation.md'), 'w').write('\n'.join(L) + '\n')

# 7. weights
W = json.load(open(os.path.join(R, 'claims', 'weights.json')))
rec = {'tentacle': 1.00, 'balloon_dog': 0.86, 'octopus': 0.78, 'glove_hand': 0.58, 'teddy_biped': 0.58, 'duck_rubber': 0.43}
L = ['| mesh | record: m3 map | review: m3 map | m3 graph, nearest node | m3 graph, nearest edge point | m1 nearest edge point | m2 nearest edge point |', '|---|---|---|---|---|---|---|']
for n, d in W.items():
    L.append('| %s | %.2f | %.2f | %.2f | %.2f | %.2f | %.2f |' % (n, rec[n], d['m3']['map'], d['m3']['nearest_node'], d['m3']['nearest_edge_point'],
             d['m1']['nearest_edge_point'], d['m2']['nearest_edge_point']))
open(os.path.join(T, 't7_weights.md'), 'w').write('\n'.join(L) + '\n')

# 8. combination b timing split
L = ['| mesh | voxel (mm) | remesh quads | thickness s | remesh + decimate s | m3 s | total median s | peak MB |', '|---|---|---|---|---|---|---|---|']
for setname, d, names in (('orig', 'combo/b_orig', orig), ('heldout', 'combo/b_heldout', held)):
    for n in names:
        t = json.load(open(os.path.join(R, d, n + '.time.json'))); s = t['steps'][-1]; i = t['info']
        L.append('| %s | %.2f | %d | %.2f | %.2f | %.2f | %.2f | %.0f |' % (n, i['voxel'] * 1000, i['remesh_quads'], s['thickness'], s['remesh_decimate'], s['m3_total'], t['median_s'], t['peak_mb_process']))
open(os.path.join(T, 't8_combo_b_time.md'), 'w').write('\n'.join(L) + '\n')

# 9. sheet classifier + picks
S0 = json.load(open(os.path.join(R, 'combo', 'sheet_orig.json'))); S1 = json.load(open(os.path.join(R, 'combo', 'sheet_heldout.json')))
L = ['| mesh | sheet share (>2) | a picks | d picks (m1 ends, m3 ends, limit) |', '|---|---|---|---|']
for setname, S, names in (('orig', S0, orig), ('heldout', S1, held)):
    pa = json.load(open(os.path.join(R, 'combo', 'a_' + setname, 'pick.json')))
    pd = json.load(open(os.path.join(R, 'combo', 'd_' + setname, 'pick.json')))
    for n in names:
        L.append('| %s%s | %.3f | %s | %s (%s) |' % (n, ' (held-out)' if setname == 'heldout' else '', S[n]['gt2'], pa[n]['method'], pd[n]['method'], pd[n]['why']))
open(os.path.join(T, 't9_picks.md'), 'w').write('\n'.join(L) + '\n')
print('tables written')
