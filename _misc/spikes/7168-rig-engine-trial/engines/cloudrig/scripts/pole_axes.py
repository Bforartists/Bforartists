import bpy, importlib.util
spec = importlib.util.spec_from_file_location("hm", "<work>/method/harness_v2.py")
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
R=[o for o in bpy.data.objects if o.name.startswith('CLOUD RIG')][0]
dn=H.deform_names(R)
def mats(): 
    bpy.context.view_layer.update(); return H.deform_matrices(R,dn)
base=mats()
for b in ("POLE-Arm.L","POLE-Leg.L"):
  pb=R.pose.bones[b]
  for ax in range(3):
    for amt in (0.1,):
        pb.location=[0,0,0]; pb.location[ax]=amt
        c=H.compare_matrices(base,mats())
        print(b,'axis',ax,amt,'mm',round(c['max_translation_mm'],3),'deg',round(c['max_rotation_deg'],3), c['worst_bone'])
    pb.location=[0,0,0]
# bend the arm by moving IK hand, then pole
pb=R.pose.bones["IK-Hand.L"]; 
pb.location=[0.15,0,0]
b2=mats()
pp=R.pose.bones["POLE-Arm.L"]
for ax in range(3):
    pp.location=[0,0,0]; pp.location[ax]=0.1
    c=H.compare_matrices(b2,mats()); print('bent arm pole axis',ax,'mm',round(c['max_translation_mm'],3),'deg',round(c['max_rotation_deg'],3))
