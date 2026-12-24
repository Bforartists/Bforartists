import bpy, sys
for f in sys.argv[sys.argv.index("--")+1:]:
    bpy.ops.wm.open_mainfile(filepath=f)
    print("FILE", f)
    for o in bpy.data.objects:
        if o.type=='ARMATURE':
            b=o.data.bones
            print("  RIG", o.name, len(b), "deform", sum(x.use_deform for x in b), "vis", not o.hide_get())
            if len(b)<14 or 1:
                for x in b:
                    if x.use_deform or len(b)<14:
                        print("     ", x.name, "D" if x.use_deform else "-", [round(v,3) for v in x.head_local],[round(v,3) for v in x.tail_local], "p=",x.parent.name if x.parent else None, "conn" if x.use_connect else "")
