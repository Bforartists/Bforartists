import sys; sys.path.insert(0,'.')
import harness as H
out = H.run("mine_base", list_cap=999, order="ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio")
import truth as TR
for k,v in out.items():
    o=v[3]; an=v[4]
    print("=====",k)
    for r in o['rows']:
        if r['A'] or r['virtual']: continue
        b=r['mapped_bone']; f=an['fk'].get(b)
        print(" MISS %-8s bone %-18s truth %-18s measured %s" % (r['joint'],b,r['truth_ctrl'],r['measured_ctrl']))
        if not f: continue
        for q in f['qualifying'][:7]:
            mark = "<== TRUTH" if q['ctrl']==r['truth_ctrl'] else ""
            print("      %-18s st%d nm%3d nall%3d nout%3d car%d piv%5.1fmm dof%d mix%d shape%d dep%d r%.2f %s" % (q['ctrl'],q['state'],q['nmoved'],q['n_all'],q['n_out'],q['carries_children'],q['pivot']*1000*1,len(q['channels']),q['mixed'],q['shape'],q['depth'],q['ratio'],mark))
        tq=[q for q in f['qualifying'] if q['ctrl']==r['truth_ctrl']]
        if r['truth_ctrl'] and not tq: print("      (truth ctrl not qualifying) coupled:", [(c['ctrl'],round(c['ratio'],2),round(c['pivot']*1000,1)) for c in f['coupled']])
