import sys, types, json, numpy as np
for n in ("bpy","mathutils"):
    m=types.ModuleType(n); sys.modules[n]=m
sys.modules["mathutils"].Matrix=sys.modules["mathutils"].Quaternion=sys.modules["mathutils"].Euler=sys.modules["mathutils"].Vector=object
import measure_dbg as M
R='D:/bfa_spikes_work/7171-measure/results/'
k=sys.argv[1]; tag=sys.argv[2]
d=json.load(open(R+'%s_%s.json'%(tag,k))); a=dict(np.load(R+'%s_%s_resp.npz'%(tag,k))); ana=M.analyse(d['meta'],a)
for b in sys.argv[3:]:
    print(b)
    for s in ana['fk'][b]['all_summ']:
        print('   %-18s st%d ch%s piv%.3f nm%d nall%d carry%d mixed%d key%s'%(s['ctrl'],s['state'],s['channels'],s['pivot'],s['nmoved'],s['n_all'],s['carries_children'],s['mixed'],s['key'][:8]))
