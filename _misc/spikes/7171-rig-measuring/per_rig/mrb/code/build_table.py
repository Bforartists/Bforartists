"""build candidate tables (per rig, per joint: truth + all qualifying candidates with feature dicts) for a given analysis variant; pickled for offline order search"""
import sys, pickle; sys.path.insert(0,'.')
import harness as H
variant = sys.argv[1]; kw = eval(sys.argv[2]) if len(sys.argv) > 2 else {}
tab = {}
for tr in H.RIGS:
    out = H.run("mine_base", [tr], list_cap=999, **kw)
    k = tr[1]; o = out[k][3]; an = out[k][4]
    rows = []
    for r in o['rows']:
        b = r['mapped_bone']; f = an['fk'].get(b) if b else None
        cands = [dict(ctrl=q['ctrl'], f=q['feats']) for q in (f['qualifying'] if f else [])]
        rows.append(dict(joint=r['joint'], bone=b, tc=r['truth_ctrl'], virtual=r['virtual'], cands=cands, v0_ok=r['A']))
    tab[k] = rows
    print(k, "built", flush=True)
pickle.dump(tab, open("../results/table_%s.pkl" % variant, "wb"))
