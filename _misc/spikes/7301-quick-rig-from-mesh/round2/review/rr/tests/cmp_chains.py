"""cmp_chains.py TAG_A TAG_B: compare results/<tag>/*.json of rv_chains.py: bones against truth, chains, bend measure (largest distance of a bone chain from its centre line in local radii), start ratio."""
import sys, os, json
import numpy as np
REV = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
tags = sys.argv[1:]
D = {t: {f[:-5]: json.load(open(os.path.join(REV, 'results', t, f))) for f in os.listdir(os.path.join(REV, 'results', t)) if f.endswith('.json') and f != 'scores.json'} for t in tags}
names = sorted(set.intersection(*[set(d) for d in D.values()]))
print('%-20s' % 'mesh' + ''.join('| %-34s' % t for t in tags))
print('%-20s' % '' + ''.join('| bones/truth chains/t devmax(r) p95  ' for t in tags))
for n in names:
    row = '%-20s' % n
    for t in tags:
        r = D[t][n]
        row += '| %4d/%-4s %3d/%-3s %5.2f %5.2f  ' % (r['nbones'], r['truth_bones'], r['nchains'], r['truth_chains'], r['dev_max_r'], r['dev_p95_r'])
    print(row)
print('--- totals over %d shapes' % len(names))
for t in tags:
    rs = [D[t][n] for n in names]
    tb = [r for r in rs if r['truth_bones']]
    inr = sum(1 for r in tb if 0.67 <= r['nbones'] / r['truth_bones'] <= 1.5)
    ratio = [r['nbones'] / r['truth_bones'] for r in tb]
    print('%-10s bones %d (truth %d)  within 0.67-1.5: %d of %d  median ratio %.2f  devmax median %.2f  shapes devmax>1.5: %d  dev p95 median %.2f  chain count diff sum %d' % (
        t, sum(r['nbones'] for r in rs), sum(r['truth_bones'] for r in tb), inr, len(tb), np.median(ratio), np.median([r['dev_max_r'] for r in rs]),
        sum(1 for r in rs if r['dev_max_r'] > 1.5), np.median([r['dev_p95_r'] for r in rs]), sum(abs(r['nchains'] - (r['truth_chains'] or 0)) for r in tb)))
    sr = [x for r in rs for x in r.get('start_ratio', [])]
    if sr:
        sr = np.array(sr)
        ee = np.array([x for r in rs for x in r.get('exit_err', [])])
        print('           limb starts: %d; distance of the first joint from the parent line / parent radius: median %.2f, share within 0.6..1.4: %.2f; error to the truth exit point (truth radii): median %.2f  within 1: %.2f' % (
            len(sr), np.median(sr), float(((sr > 0.6) & (sr < 1.4)).mean()), np.median(ee) if len(ee) else -1, float((ee <= 1).mean()) if len(ee) else -1))
