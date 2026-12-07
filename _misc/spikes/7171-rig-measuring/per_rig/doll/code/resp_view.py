import json, numpy as np, sys
d=json.load(open('results/heldF_doll.json')); m=d['meta']; a=np.load('results/heldF_doll_resp.npz')
names=[x['name'] for x in m['deform']]
def show(ctrl, kinds=('rot',), thr=1e-3):
    for i,r in enumerate(m['responses']):
        if r['ctrl']!=ctrl or r['kind'] not in kinds: continue
        ang=np.linalg.norm(a['rot'][i],axis=1); disp=np.linalg.norm(a['dpos'][i],axis=1)
        mv=[(names[k], round(float(ang[k]/r['step']),2), round(float(disp[k]/ (r['step']*m['rig_scale']) if r['kind']=='loc' else disp[k]*1000),1)) for k in np.where((ang>2e-4)|(disp>1e-5))[0]]
        print(ctrl, r['kind'], 'axis',r['axis'],'sign',r['sign'],'nmoved',len(mv), mv[:14])
if __name__=="__main__":
    for c in sys.argv[1:]: show(c, ('rot','loc'))
