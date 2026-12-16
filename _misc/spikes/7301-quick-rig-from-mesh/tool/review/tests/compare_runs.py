"""compare_runs.py TAG1 TAG2 ... - table of bones / chains / bend measure per mesh for several result folders (plain python)."""
import json, os, sys, glob
import numpy as np
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results')
tags = sys.argv[1:]
data = {t: {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(os.path.join(R, t, '*.json')) if not f.endswith('scores.json')} for t in tags}
names = sorted(data[tags[0]])
print('%-20s %6s | ' % ('mesh', 'truth') + ' | '.join('%-22s' % t for t in tags))
tot = {t: [0, 0, [], []] for t in tags}
for n in names:
    tb = data[tags[0]][n]['truth_bones']
    row = []
    for t in tags:
        d = data[t].get(n)
        if not d:
            row.append('%-22s' % '-')
            continue
        row.append('%4d b %3d c dev %5.2f/%4.2f' % (d['nbones'], d['nchains'], d['dev_max_r'], d['dev_p95_r']))
        tot[t][0] += d['nbones']; tot[t][1] += abs(d['nbones'] - tb)
        tot[t][2].append(d['nbones'] / tb); tot[t][3].append(d['dev_max_r'])
    print('%-20s %6d | ' % (n, tb) + ' | '.join(row))
for t in tags:
    r = np.array(tot[t][2])
    print('%-12s total bones %4d, sum |bones - truth| %4d, ratio to truth median %.2f, within 0.67..1.5x of truth: %d of %d, dev max median %.2f, >1.5 r: %d' % (
        t, tot[t][0], tot[t][1], np.median(r), int(((r >= 0.67) & (r <= 1.5)).sum()), len(r), np.median(tot[t][3]), int((np.array(tot[t][3]) > 1.5).sum())))
