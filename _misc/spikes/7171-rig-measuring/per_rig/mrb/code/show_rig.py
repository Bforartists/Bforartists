import sys; sys.path.insert(0,'.')
import harness as H
key=sys.argv[1]; rel=sys.argv[2]=="1"; order=sys.argv[3] if len(sys.argv)>3 else "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
kw={}
for a in sys.argv[4:]:
    k,v=a.split("="); kw[k]=eval(v)
out=H.run("mine_base",[x for x in H.RIGS if x[1]==key],list_cap=999,order=order,rel=rel,**kw)
o=out[key][3]; an=out[key][4]
print("A",o['A'],"inQ",o['A_in_qualifying'])
for r in o['rows']:
    b=r['mapped_bone']; f=an['fk'].get(b)
    print(("ok  " if r['A'] else "MISS"),"%-8s bone %-16s truth %-16s measured %-16s"%(r['joint'],b,r['truth_ctrl'],r['measured_ctrl']))
    if (not r['A']) and f:
        for q in f['qualifying'][:6]:
            print("      %-16s st%d nm%3d nall%3d nout%3d car%d c2 %.2f piv%5.1fmm dof%d mix%d shape%d r%.2f %s" % (q['ctrl'],q['state'],q['nmoved'],q['n_all'],q['n_out'],q['carries_children'],q['c2'],q['pivot']*1000,len(q['channels']),q['mixed'],q['shape'],q['ratio'],"<== TRUTH" if q['ctrl']==r['truth_ctrl'] else ""))
        if r['truth_ctrl'] and not any(q['ctrl']==r['truth_ctrl'] for q in f['qualifying']): print("      (truth not qualifying) coupled", [(c['ctrl'],round(c['ratio'],2),round(c['pivot']*1000,1)) for c in f['coupled']])
