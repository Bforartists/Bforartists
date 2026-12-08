import bpy, math
R=[o for o in bpy.data.objects if o.name.startswith('CLOUD RIG')][0]
P=R.pose.bones
def upd(): R.update_tag(); bpy.context.view_layer.update()
def val(path):
    ev=R.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return ev.path_resolve(path)
c1='pose.bones["STR-Thigh_1.L"].constraints["Transformation (Counter-Rotate)"].to_min_y_rot'
c2='pose.bones["IK-M-Foot.L"].constraints["Limit Distance"].distance'
P['Properties']['ik_left_leg']=0.0; upd()
print('FK mode: counter-rotate driven value at rest', val(c1))
P['FK-Thigh.L'].rotation_euler[1]=0.4; upd()
print('FK-Thigh.L rot Y 0.4 rad -> driven value', val(c1), 'Thigh.L local rotY via bone:', P['Thigh.L'].rotation_euler[:] )
P['FK-Thigh.L'].rotation_euler[1]=0.0
print('distance at rest', val(c2))
P['SCALE-Thigh.L'].scale[1]=1.1; upd()
print('SCALE-Thigh.L scale Y 1.1 -> distance', val(c2))
