import json, sys, numpy as np
sys.path.insert(0,'.')
import truth as TR, audit_off as A
W=A.W
def best_ch(rows,key='ratio'):
    # best channel = highest ratio closest to 1 with smallest pivot
    rows=[r for r in rows if r['ratio'] and r['ratio']>0.05]
    return rows
tab={}
for k in ('bm_jack','bm_jill'):
    L,Z,E,chan,dn,dpar=A.load(k); d=json.load(open(W+'rep_%s.json'%k)); fk=d['analysis']['fk']; tr,_=TR.load(k)
    B={b['name']:b for b in E['bones']}
    print('=====',k)
    for jn in TR.JOINTS:
        t=tr[jn]; bone=t['bone']; mc=fk[bone]['best']['ctrl'] if fk[bone]['best'] else None
        line=[]
        for lab,c in (('T',t['ctrl']),('M',mc)):
            if c is None: line.append('%s=None'%lab); continue
            s=A.summarize(k,bone,c,L,Z,chan,dn,dpar)
            def f(st): 
                rs=[r for r in s[st] if r['ratio']>0.02]
                return '/'.join('%s:%.2f@%s(n%d)'%('xyz'[r['ch']],r['ratio'],'%.2f'%r['pivot'] if r['pivot'] is not None else '-',r['nmoved']) for r in rs) or 'dead'
            b=B[c]
            vis=any(b['collvis'])
            line.append('%s=%s vis=%d shp=%d S0[%s] S1[%s]'%(lab,c,vis,b['shape'] is not None,f('S0'),f('S1')))
        mark='' if t['ctrl']==mc else '   <== MISS'
        print('%-8s %-16s %s%s'%(jn,bone,' | '.join(line),mark))
