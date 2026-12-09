"""Run the Auto-Rig Pro reviewer's lightest.py unchanged, then reset the pose and save the result as a small blend.
args after --:  <armature> <out.json> <save.blend> <refbone:key=v,...> ..."""
import bpy, sys, runpy
i = sys.argv.index("--")
a = sys.argv[i + 1:]
blend_out = a[2]
sys.argv = sys.argv[:i + 1] + [a[0], a[1]] + a[3:]
runpy.run_path("<work>/engines/arp/review/scripts/lightest.py", run_name="__main__")
rig = bpy.data.objects[a[0]]
if bpy.context.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
for pb in rig.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True, compress=True)
print("SAVED", blend_out, len(rig.pose.bones))
