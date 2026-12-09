import bpy, sys, json, re
R=[o for o in bpy.data.objects if o.name.startswith('CLOUD RIG')][0]
res=json.load(open(sys.argv[sys.argv.index('--')+1]))
path=[res['B_depth']['levels_parents_free']['longest_example']['deform_bone']]+[p.split('-> ')[1] for p in res['B_depth']['levels_parents_free']['longest_example']['path'][1:]]
# also include the strict chain to the toe for the full picture
strict=res['B_depth']['strict']['all_edges']['longest_chain_example']['path']
def rel(x,y):
    pb=R.pose.bones[x]; out=[]
    if pb.parent and pb.parent.name==y: out.append('parent')
    for c in pb.constraints:
        ts=[]
        if hasattr(c,'subtarget') and getattr(c,'target',None)==R and c.subtarget==y: ts.append('target')
        if hasattr(c,'pole_subtarget') and c.pole_subtarget==y: ts.append('pole')
        if c.type=='ARMATURE':
            for t in c.targets:
                if t.subtarget==y: ts.append('arm-target')
        if ts:
            drv=[fc for fc in (R.animation_data.drivers if R.animation_data else []) if fc.data_path.startswith('pose.bones["%s"].constraints["%s"]'%(x,c.name))]
            out.append("con %s [%s] on %s%s%s"%(c.type,c.name,x,'('+','.join(ts)+')',(' influence-driver' if any('influence' in d.data_path for d in drv) else '')))
        if c.type=='IK':
            pass
    for fc in (R.animation_data.drivers if R.animation_data else []):
        if fc.data_path.startswith('pose.bones["%s"]'%x):
            for v in fc.driver.variables:
                t=v.targets[0]
                if t.bone_target==y or ('"%s"'%y) in t.data_path:
                    out.append("driver %s on %s reads %s (%s)"%(fc.data_path.split('"].')[-1], x, y, v.type))
    # ik chain
    return out or ['(ik chain / other)']
for name,p in (('parents-free (levels) path',path),('strict path to DEF-Toes.L',strict)):
    print('==',name)
    for a,b in zip(p,p[1:]):
        print('  ',a,'->',b,':','; '.join(rel(a,b)))
