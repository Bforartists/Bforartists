import json,sys,numpy as np
def load(l,rg):
    d=json.load(open('out/%s/r_%s_v53_%s.json'%(l,rg,rg))); return d['sweep'][0]
def series(r,k):
    p=np.array(r['pos'][k]); return np.linalg.norm(p[1:]-p[:-1],axis=1)
for rg in ('plain','rigify'):
    print('==',rg)
    rows=[]
    for l in sys.argv[1:]:
        try: r=load(l,rg)
        except Exception as e: print(l,'missing',e); continue
        frm=r['frm']; ek=np.array(r['ev_k']); i0=int(np.searchsorted(ek,frm))
        out=[]
        for k in ('HeadTop','LeftHandTip','RightHandTip','Hips'):
            st=series(r,k)[i0:]; jerk=np.abs(np.diff(st)) if len(st)>1 else np.zeros(1)
            out.append('%s step max %5.1f jerk max %5.1f'%(k[:5],st.max(),jerk.max()))
        print('%-9s'%l,' | '.join(out),'| slip %.2f pops %d popmax %.1f limx %.1f k1 %d'%(r['slip_max'],r['pops'],r['pop_max'],r['limx_max'],r['k1_calls']))
