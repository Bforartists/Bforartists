import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
a = rigload.args(); key = a[0]; names = a[1:]
rigload.open_rig(key); rig = rigload.find_armature(rigload.RIGS[key].get("arm"))
for n in names:
    p = rig.pose.bones.get(n)
    if not p: print(n, "MISSING"); continue
    b = p.bone
    chain = []; q = b.parent
    while q: chain.append(q.name); q = q.parent
    print("BONE", n, "deform", b.use_deform, "parent", b.parent.name if b.parent else None, "chain", chain[:5], "children", [c.name for c in b.children][:6])
    print("   head", tuple(round(x,3) for x in b.head_local), "tail", tuple(round(x,3) for x in b.tail_local), "len", round(b.length,3), "shape", p.custom_shape.name if p.custom_shape else None,
          "lockrot", tuple(p.lock_rotation), "lockloc", tuple(p.lock_location), "mode", p.rotation_mode, "hide", b.hide, "colls", [c.name for c in b.collections])
    for c in p.constraints:
        print("   CON", c.type, c.name, "inf", round(c.influence,2), "target", getattr(c,'subtarget',None), "mute", c.mute)
    ws = []
    for ob in bpy.data.objects:
        if ob.type=='MESH' and n in ob.vertex_groups: ws.append(ob.name)
    print("   vgroup in", ws)
