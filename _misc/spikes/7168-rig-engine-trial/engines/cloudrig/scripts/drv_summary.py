import json
from collections import Counter
def grp(x):
    p=x['prop']; c=x['con'] or ''
    if p in ('bbone_scalein','bbone_scaleout'): return '1 bendy-bone end scale (reads tweak bone scale)'
    if p in ('bbone_easein','bbone_easeout'): return '2 bendy-bone ease (reads tweak bone Y/XZ scale)'
    if p=='influence' and ('Copy Transforms IK' in c or c=='Limit Scale' or 'IK' in c) and x['type']=='SUM': return '3 IK/FK blend (constraint influence = ik_<limb>)'
    if p.startswith('targets[') and 'weight' in p:
        if 'Toe FK/IK' in c: return '4a toe FK/IK weight'
        return '4 space switch weights (pole follow, FK hinge, IK parents)'
    if p=='ik_stretch' or c=='Limit Distance': return '5 IK stretch on/off (ik_stretch, Limit Distance)'
    if p=='to_min_y_rot': return '6 twist counter-rotation (reads a bone rotation)'
    if p=='hide': return '7 hide pole line with pole bone'
    return '8 other ('+c+'.'+p+')'
for id in ('leg_single','biped_light','hand_realistic','quad_dog'):
    d=json.load(open('results/drivers__%s.json'%id))
    g=Counter(grp(x) for x in d)
    reads_t=sum(1 for x in d if any(v['type']=='TRANSFORMS' for v in x['vars']))
    print('==',id,len(d),'drivers; reading a bone transform:',reads_t,'; reading a custom property or other property:',len(d)-reads_t)
    for k in sorted(g): print('  ',g[k],k)
