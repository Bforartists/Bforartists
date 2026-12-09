import bpy
for o in bpy.data.objects:
    if o.type=='ARMATURE' and o.name.startswith("RIG"):
        n=0
        for p in o.pose.bones:
            ch=[]
            if p.location.length>1e-6: ch.append(("loc",tuple(round(x,4) for x in p.location)))
            if p.rotation_mode=='QUATERNION':
                if abs(p.rotation_quaternion.w-1)>1e-6: ch.append(("q",tuple(round(x,4) for x in p.rotation_quaternion)))
            elif p.rotation_euler.to_quaternion().angle>1e-6: ch.append(("e",tuple(round(x,4) for x in p.rotation_euler)))
            if (p.scale-__import__("mathutils").Vector((1,1,1))).length>1e-6: ch.append(("s",tuple(p.scale)))
            if ch: print(o.name,p.name,ch); n+=1
        print(o.name,"non rest",n)
