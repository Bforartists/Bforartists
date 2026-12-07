import sys, types, json, numpy as np
for n in ("bpy","mathutils"):
    m=types.ModuleType(n); sys.modules[n]=m
sys.modules["mathutils"].Matrix=sys.modules["mathutils"].Quaternion=sys.modules["mathutils"].Euler=sys.modules["mathutils"].Vector=object
import measure_frozen as M
R='D:/bfa_spikes_work/7171-measure/results/'
def load(tag,k):
    d=json.load(open(R+'%s_%s.json'%(tag,k))); a=dict(np.load(R+'%s_%s_resp.npz'%(tag,k))); return d,a
if __name__=="__main__":
    k=sys.argv[1]; d,a=load('heldF',k); m=d['meta']; ana=M.analyse(m,a)
    H=m['height']
    for b in sys.argv[2:]:
        f=ana['fk'][b]
        print(b)
        for s in [f['best']]+f['runners_up']:
            if s: print('   ',{x:(round(v,3) if isinstance(v,float) else v) for x,v in s.items()})
