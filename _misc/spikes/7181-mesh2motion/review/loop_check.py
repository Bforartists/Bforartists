# Review: per-frame hips height for loop clips, to see whether the end-to-start gap is one ordinary frame step.
# Run: bforartists.exe -b --factory-startup --disable-autoexec --python loop_check.py -- <spike_dir> rig:Name ...
import bpy, sys, os, json
args = sys.argv[sys.argv.index('--') + 1:]
base = args[0]
man = json.load(open(os.path.join(base, 'src', 'mesh2motion-app', 'static', 'assets', 'manifest.json')))['rigs']
for spec in args[1:]:
    rig, name = spec.split(':', 1)
    an = [a for a in man[rig]['animations'] if a['name'] == name][0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = int(an['fps'])
    bpy.ops.import_scene.gltf(filepath=os.path.join(base, 'decoded', an['file']))
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    act = arm.animation_data.action
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    hip = 'pelvis' if rig == 'human' else 'hips'
    z = []
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        z.append(round((arm.matrix_world @ arm.pose.bones[hip].head).z, 4))
    steps = [abs(z[i] - z[i - 1]) for i in range(1, len(z))]
    print('REVIEW', spec, 'frames', f0, f1, 'end-start gap', round(abs(z[-1] - z[0]), 4),
          'max step', round(max(steps), 4), 'step last->first would be', round(abs(z[0] - z[-1]), 4), 'z', z)
