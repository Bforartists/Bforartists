"""compare_builders.py - my re-run scores and times next to the builders' records (system Python).
Writes rerun/compare_builders.json and prints a markdown table."""
import json, os, statistics
R = os.path.dirname(os.path.abspath(__file__))
M = os.path.normpath(os.path.join(R, '..'))
B = {'m1': 'm1_voxel', 'm2': 'm2_spheres', 'm3': 'm3_contract'}
names = list(json.load(open(os.path.join(M, '..', 'meshes', 'out', 'manifest.json'))))
out = {}
maxdiff = {}
rows = []
for m, folder in B.items():
    bs = json.load(open(os.path.join(M, folder, 'out', 'scores.json')))
    bt = json.load(open(os.path.join(M, folder, 'out', 'timing.json')))
    ms = json.load(open(os.path.join(R, 'rerun', m, 'scores.json')))
    md = 0.0
    for n in names:
        a, b = bs[n], ms[n]
        diffs = [abs(a['chain_coverage']['fraction'] - b['chain_coverage']['fraction']),
                 abs((a['found_to_truth']['mean_rel'] or 0) - (b['found_to_truth']['mean_rel'] or 0)),
                 abs(a['ends']['found'] - b['ends']['found']), abs(a['branches']['found'] - b['branches']['found']),
                 abs(a['components']['found'] - b['components']['found'])]
        md = max(md, max(diffs))
        t = bt[n]
        btime = t.get('seconds') or t.get('time_total_s') or t.get('wall_s')
        mt = json.load(open(os.path.join(R, 'rerun', m, n + '.time.json')))
        out.setdefault(n, {})[m] = {'builder_s': btime, 'review_median_s': mt['median_s'], 'review_times': mt['times'],
                                    'peak_mb': mt['peak_mb_process'], 'score_maxdiff': max(diffs)}
    maxdiff[m] = md
json.dump({'per_mesh': out, 'max_score_difference': maxdiff}, open(os.path.join(R, 'rerun', 'compare_builders.json'), 'w'), indent=1)
print('max score difference per method', maxdiff)
print('| mesh | m1 record s | m1 review s | m2 record s | m2 review s | m3 record s | m3 review s | m1 peak MB |')
print('|---|---|---|---|---|---|---|---|')
for n in names:
    o = out[n]
    print('| %s | %.2f | %.2f | %.2f | %.2f | %.2f | %.2f | %.0f |' % (n, o['m1']['builder_s'], o['m1']['review_median_s'], o['m2']['builder_s'],
          o['m2']['review_median_s'], o['m3']['builder_s'], o['m3']['review_median_s'], o['m1']['peak_mb']))
tot = {m: (sum(out[n][m]['builder_s'] for n in names), sum(out[n][m]['review_median_s'] for n in names)) for m in B}
print('totals record/review', tot)
