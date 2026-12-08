import json, math
from mathutils import Matrix
a=json.load(open('<work>/engines/mixamo/results/addon_off.json'));b=json.load(open('<work>/engines/mixamo/results/addon_on.json'))
print("ADDON", {k:a[k] for k in ('addon_registered','mr_ops','handlers')},{k:b[k] for k in ('addon_registered','mr_ops','handlers')})
def d(x,y):
    mt=mr=0
    for n in x:
        A=Matrix(x[n]);B=Matrix(y[n]); mt=max(mt,(A.translation-B.translation).length*1000); q=A.to_quaternion().rotation_difference(B.to_quaternion()); mr=max(mr,math.degrees(q.angle))
    return round(mt,4),round(mr,4)
res = {k: d(a['states'][k],b['states'][k]) for k in a['states']}
res['keyed'] = max(d(a['keyed'][f],b['keyed'][f]) for f in a['keyed'])
print("RES", res)
json.dump(res, open('<work>/engines/mixamo/results/addon_onoff_compare.json','w'))
