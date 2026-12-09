import sys, json, numpy as np
R='D:/bfa_spikes_work/7171-measure/results/'
def load(tag,k):
    d=json.load(open(R+'%s_%s.json'%(tag,k))); a=dict(np.load(R+'%s_%s_resp.npz'%(tag,k))); return d,a
if __name__=="__main__":
    k,ctrl,kind=sys.argv[1:4]; bones=sys.argv[4:]
    d,a=load('heldF',k); m=d['meta']; names=[x['name'] for x in m['deform']]
    for ri,r in enumerate(m['responses']):
        if r['ctrl']==ctrl and r['kind']==kind:
            rot=a['rot'][ri]; dp=a['dpos'][ri]; ang=np.linalg.norm(rot,axis=1); disp=np.linalg.norm(dp,axis=1)
            print('resp',ri,'st',r['state'],'axis',r['axis'],'sign',r['sign'],'moved',r['moved'],'nall',r['n_all_moved'],'step',r['step'])
            for b in bones:
                i=names.index(b); print('    %-16s ang %.4f disp %.4f rot %s'%(b,ang[i],disp[i],np.round(rot[i],3)))
