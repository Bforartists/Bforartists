import bpy,sys
A=[o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith('CLOUD RIG')][0]
for n in sys.argv[sys.argv.index('--')+1:]:
    b=A.data.bones.get(n)
    if not b: print(n,'MISSING');continue
    m=b.matrix_local.to_3x3()
    f=lambda v:tuple(round(x,2) for x in v)
    print(n,'X',f(m.col[0]),'Y',f(m.col[1]),'Z',f(m.col[2]),'len',round(b.length,3), 'head',f(b.head_local))
