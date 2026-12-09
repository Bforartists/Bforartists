import bpy
def v3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                return dict(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW'), space_data=a.spaces.active)
    return {}
print("v3d", bool(v3d()), [a.type for w in bpy.context.window_manager.windows for a in w.screen.areas])
rig = bpy.data.objects["RC RIG LEG Single"]
vl = bpy.context.view_layer
for o in vl.objects: o.select_set(False)
rig.select_set(True); vl.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT'); eb = rig.data.edit_bones
for b in eb: b.select = b.select_head = b.select_tail = False
for n in ("thigh.L","shin.L","foot.L"): eb[n].select = eb[n].select_head = eb[n].select_tail = True
eb.active = eb["thigh.L"]
before = {b.name for b in eb}
with bpy.context.temp_override(**v3d()):
    r = bpy.ops.rgc.generatorsbones(type="Ik")
print("op", r)
bpy.ops.object.mode_set(mode='OBJECT')
after = {b.name for b in rig.data.bones}
print("new", sorted(after-before), "gone", sorted(before-after), len(after))
for n in sorted(after-before):
    pb = rig.pose.bones[n]; print(n, rig.data.bones[n].parent.name if rig.data.bones[n].parent else None, [(c.type, getattr(c,'subtarget','')) for c in pb.constraints])
for n in ("thigh.L","shin.L","foot.L"):
    print(n, [(c.type, c.subtarget) for c in rig.pose.bones[n].constraints])
