"""combo_pick.py - combinations that PICK one method's graph per mesh (review, step 5). System Python.
a  thickness classifier: share of the surface that is sheet-like (classify_sheet.py: shortest in-plane ray from the
   wall middle > 2 half-thicknesses) above 0.03 -> m3 (contraction), else m1 (voxel thinning).  The threshold is the
   middle of the gap on the 20 test meshes between glove_hand (0.020, m1 is right) and starfish (0.043, m3 is right).
d  cross-check: run m1 and m3; when m1 has more than 2 x (m3 ends) + 4 end points the voxel graph is bushy (sheets) ->
   take m3, else m1.  Constants set on the 20 test meshes (duck: 4 vs limit 8; tree_bare_shells: 74 vs limit 68).
   NOTE: this rule was written after the held-out results of m1 and m3 had been seen, so its held-out numbers are not
   a clean test (said so in REVIEW.md).  Rule a's threshold uses the 20 meshes only.
Writes combo/{a,d}_{orig,heldout}/<name>.skel.json (+ pick.json with the choice and the time = sum of what runs).
"""
import json, os, shutil
R = os.path.dirname(os.path.abspath(__file__))
SETS = {'orig': ('rerun', 'combo/sheet_orig.json', os.path.join(R, '..', '..', 'meshes', 'out')),
        'heldout': ('heldout/res', 'combo/sheet_heldout.json', os.path.join(R, 'heldout', 'out'))}


def ends(g):
    deg = {}
    for a, b in g['edges']:
        deg[a] = deg.get(a, 0) + 1; deg[b] = deg.get(b, 0) + 1
    return sum(1 for v in deg.values() if v == 1)


for setname, (res, sheetf, tdir) in SETS.items():
    sheet = json.load(open(os.path.join(R, sheetf)))
    names = list(json.load(open(os.path.join(tdir, 'manifest.json'))))
    for combo in ('a', 'd'):
        od = os.path.join(R, 'combo', '%s_%s' % (combo, setname)); os.makedirs(od, exist_ok=True)
        pick = {}
        for n in names:
            g1 = json.load(open(os.path.join(R, res, 'm1', n + '.skel.json')))
            g3 = json.load(open(os.path.join(R, res, 'm3', n + '.skel.json')))
            t1 = json.load(open(os.path.join(R, res, 'm1', n + '.time.json')))['median_s']
            t3 = json.load(open(os.path.join(R, res, 'm3', n + '.time.json')))['median_s']
            if combo == 'a':
                m = 'm3' if sheet[n]['gt2'] > 0.03 else 'm1'
                t = (t3 if m == 'm3' else t1)
                why = 'sheet share %.3f' % sheet[n]['gt2']
            else:
                e1, e3 = ends(g1), ends(g3)
                m = 'm3' if e1 > 2 * e3 + 4 else 'm1'
                t = t1 + t3
                why = 'ends m1 %d, m3 %d, limit %d' % (e1, e3, 2 * e3 + 4)
            shutil.copy(os.path.join(R, res, m, n + '.skel.json'), os.path.join(od, n + '.skel.json'))
            pick[n] = {'method': m, 'why': why, 'time_s_excluding_classifier': t}
            print(combo, setname, n, m, why)
        json.dump(pick, open(os.path.join(od, 'pick.json'), 'w'), indent=1)
