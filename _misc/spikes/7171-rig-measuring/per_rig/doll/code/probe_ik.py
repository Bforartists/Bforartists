import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigload
rigload.open_rig("doll"); rig = rigload.find_armature(None); bpy.context.view_layer.objects.active = rig
P = rig.pose.bones
def dump_con(n):
    for c in P[n].constraints:
        d = dict(type=c.type, name=c.name, infl=c.influence, mute=c.mute, target=c.target.name if getattr(c,'target',None) else None, sub=getattr(c,'subtarget',None))
        if c.type == 'IK':
            d.update(chain=c.chain_count, use_tail=c.use_tail, use_stretch=c.use_stretch, use_rotation=c.use_rotation, use_location=c.use_location, weight=c.weight, orient_weight=c.orient_weight, pole=c.pole_subtarget, iterations=c.iterations, ik_type=c.ik_type)
        if c.type == 'LIMIT_LOCATION':
            d.update(minx=c.min_x, maxx=c.max_x, use_min_x=c.use_min_x, use_max_x=c.use_max_x, miny=c.min_y, maxy=c.max_y, use_min_y=c.use_min_y, use_max_y=c.use_max_y, minz=c.min_z, maxz=c.max_z, use_min_z=c.use_min_z, use_max_z=c.use_max_z, owner_space=c.owner_space)
        if c.type == 'COPY_ROTATION':
            d.update(use_x=c.use_x, use_y=c.use_y, use_z=c.use_z, mix=c.mix_mode, target_space=c.target_space, owner_space=c.owner_space)
        print("CON", n, d)
for n in ["Bone","Bone.008","Bone.001","Bone.009","arm.L","forearm.L","arm.R.001","forearm.R.001","lap.L","leg.L","foot.L","Toe.L","lap.R.001","leg.R.001","foot.R","toe.R","finger401.L","finger1ctrl.L","body","chest","neck","Head"]:
    dump_con(n)
for n in ["Bone","Bone.008","Bone.001","Bone.009"]:
    pb = P[n]; print("SW", n, "loc", tuple(pb.location), "head", tuple(pb.bone.head_local), "lock", tuple(pb.lock_location), tuple(pb.lock_rotation), "shape", pb.custom_shape.name if pb.custom_shape else None, "parent", pb.parent)
# evaluated influence
dg = bpy.context.evaluated_depsgraph_get(); ev = rig.evaluated_get(dg)
for n in ["arm.L","forearm.L","lap.L","leg.L","lap.R.001","leg.R.001","arm.R.001"]:
    print("EVALINFL", n, [(c.name, round(c.influence,4)) for c in ev.pose.bones[n].constraints])
# does anything text-wise label the switches (Text.000/001 meshes are custom shapes of Bone.001/009)
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name.startswith("Text"): print("TEXTOBJ", o.name, len(o.data.vertices), tuple(round(x,3) for x in o.dimensions))
# flip tests for switches
def snap():
    dg = bpy.context.evaluated_depsgraph_get(); ev = rig.evaluated_get(dg); W = rig.matrix_world
    return {b.name: tuple(round(x,4) for x in (W @ b.head).to_tuple()) for b in ev.pose.bones if b.name in ("lap.L","leg.L","foot.L","Toe.L","arm.L","forearm.L","palm.L","lap.R.001","leg.R.001","foot.R","toe.R","arm.R.001","forearm.R.001","palm.R.001")}
import mathutils
def setloc(n, v):
    P[n].location = v; rig.update_tag(); bpy.context.view_layer.update()
base = snap()
for sw in ("Bone","Bone.008"):
    for v in (-1.0, -0.5, 0.0, 0.5, 1.0, 2.0):
        l0 = tuple(P[sw].location)
        setloc(sw, (v, l0[1], l0[2]))
        dg = bpy.context.evaluated_depsgraph_get(); ev = rig.evaluated_get(dg)
        infl = {n: round(ev.pose.bones[n].constraints[0].influence,3) for n in (["arm.L","forearm.L"] if sw=="Bone" else ["lap.L","leg.L","lap.R.001","leg.R.001"])}
        s = snap(); moved = {k: tuple(round(a-b,3) for a,b in zip(s[k], base[k])) for k in s if max(abs(a-b) for a,b in zip(s[k], base[k]))>1e-3}
        print("FLIP", sw, v, "loc actual", tuple(P[sw].location), "evaluated loc(after limit)", tuple(round(x,3) for x in ev.pose.bones[sw].location), "infl", infl, "moved", moved)
        setloc(sw, l0)
