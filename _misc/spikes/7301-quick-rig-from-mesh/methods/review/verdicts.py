"""verdicts.py - per-mesh rigger verdicts (good / usable after clean-up / unusable) for every method, both sets.
Automatic rule (see chains_verdict.py for the measures; the end-count term and the tree allowance were added after
the first table, because sheet fill was not counted by the far-chain test):
  extra   = max(found chains a rigger deletes (mostly farther than one truth radius from the truth),
                found ends - truth ends)
  misses  = truth chains covered below 0.5 (shared scorer, per chain)
  good    : no miss, extra <= 2, same component count as the truth
  usable  : no miss of a main part (minor parts listed in MINOR may be missing), extra <= max(8, half the truth chains),
            components off by at most 2
  unusable: anything else
Overrides after looking at the pictures (compare/<mesh>.png) are in OVERRIDE with the reason; the table shows both.
Usage: python verdicts.py   -> verdicts.json + verdicts.md
"""
import json, os, sys
sys.dont_write_bytecode = True
R = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, R)
import chains_verdict as CV

MINOR = ('ear_', 'fin_', 'head')        # duck head beak / teddy ears / squid fins: a rig still works without them
SETS = {'orig': (os.path.join(R, '..', '..', 'meshes', 'out'), {'m1': 'rerun/m1', 'm2': 'rerun/m2', 'm3': 'rerun/m3',
                                                                'b': 'combo/b_orig', 'a': 'combo/a_orig', 'd': 'combo/d_orig'}),
        'heldout': (os.path.join(R, 'heldout', 'out'), {'m1': 'heldout/res/m1', 'm2': 'heldout/res/m2', 'm3': 'heldout/res/m3',
                                                        'b': 'combo/b_heldout', 'a': 'combo/a_heldout', 'd': 'combo/d_heldout'})}
OVERRIDE = json.load(open(os.path.join(R, 'overrides.json'))) if os.path.exists(os.path.join(R, 'overrides.json')) else {}


def auto(a, truth):
    ends_extra = max(0, a['ends'][0] - a['ends'][1])
    extra = max(a['deletes'], ends_extra)
    main_miss = [m for m in a['misses'] if not m.startswith(MINOR)]
    nch = len(truth.get('chains') or [])
    if not a['misses'] and extra <= 2 and a['components_diff'] == 0:
        return 'good', extra
    if not main_miss and extra <= max(8, nch // 2) and abs(a['components_diff']) <= 2:
        return 'usable', extra
    return 'unusable', extra


def main():
    out = {}
    md = []
    for setname, (tdir, cols) in SETS.items():
        names = list(json.load(open(os.path.join(tdir, 'manifest.json'))))
        out[setname] = {}
        cols = {k: v for k, v in cols.items() if os.path.isdir(os.path.join(R, v))}
        md.append('\n### %s\n' % setname)
        md.append('| mesh | ' + ' | '.join(cols) + ' |')
        md.append('|---|' + '---|' * len(cols))
        counts = {k: {'good': 0, 'usable': 0, 'unusable': 0} for k in cols}
        for n in names:
            truth = json.load(open(os.path.join(tdir, n + '.skel.json')))
            row = []
            out[setname][n] = {}
            for k, d in cols.items():
                p = os.path.join(R, d, n + '.skel.json')
                if not os.path.exists(p):
                    row.append('-'); continue
                a = CV.analyse(truth, json.load(open(p)), 0.5, None)
                v, extra = auto(a, truth)
                key = k
                if k in ('a', 'd'):      # a pick inherits the override of the method it picked
                    key = json.load(open(os.path.join(R, d, 'pick.json')))[n]['method']
                ov = OVERRIDE.get('%s/%s/%s' % (setname, n, key))
                final = ov[0] if ov else v
                counts[k][final] += 1
                out[setname][n][k] = {'auto': v, 'final': final, 'override_reason': ov[1] if ov else None, 'extra': extra,
                                      'misses': a['misses'], 'coverage': a['coverage'], 'components_diff': a['components_diff'],
                                      'ends': a['ends']}
                cell = final + (' (auto %s)' % v if ov else '') + ' x%d' % extra + (' miss %d' % len(a['misses']) if a['misses'] else '')
                row.append(cell)
            md.append('| %s | %s |' % (n, ' | '.join(row)))
        md.append('| **count good / usable / unusable** | ' + ' | '.join('%d / %d / %d' % (c['good'], c['usable'], c['unusable']) for c in counts.values()) + ' |')
        out[setname]['_counts'] = counts
    json.dump(out, open(os.path.join(R, 'verdicts.json'), 'w'), indent=1)
    open(os.path.join(R, 'verdicts.md'), 'w').write('\n'.join(md) + '\n')
    print('\n'.join(md))


main()
