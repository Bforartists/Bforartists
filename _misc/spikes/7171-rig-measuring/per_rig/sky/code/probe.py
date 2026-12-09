import json, numpy as np, sys, math
r=json.load(open('results/devF_sky.json')); A=dict(np.load('results/devF_sky_resp.npz')); M=r['meta']
names=[d['name'] for d in M['deform']]
R=M['responses']
def show(ctrl, bone, states=None):
    b=names.index(bone)
    for i,x in enumerate(R):
        if x['ctrl']!=ctrl or x['kind']!='rot': continue
        if states is not None and x['state'] not in states: continue
        rot=A['rot'][i]; dp=A['dpos'][i]; ang=np.linalg.norm(rot[b]); 
        piv=np.linalg.norm(dp[b])/(2*math.sin(min(ang,3)/2)) if ang>0 else 0
        nm=int(((np.linalg.norm(rot,axis=1)>M['eps_r'])|(np.linalg.norm(dp,axis=1)>M['eps_t'])).sum())
        print(ctrl,'st',x['state'],'ax',x['axis'],'sign',x['sign'],'ang/step %.3f'%(ang/x['step']),'piv %.4f'%piv,'nmoved',nm,'axdot', None)
if __name__=='__main__':
    show(sys.argv[1], sys.argv[2], None if len(sys.argv)<4 else set(map(int,sys.argv[3].split(','))))
