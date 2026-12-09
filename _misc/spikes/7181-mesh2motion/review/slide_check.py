# Review re-measure of foot sliding with several variants.
# Run: bforartists.exe -b --factory-startup --disable-autoexec --python slide_check.py -- <spike_dir> rig:Name rig:Name ...
import bpy, sys, os, json, math, statistics
args = sys.argv[sys.argv.index('--') + 1:]
base = args[0]
man = json.load(open(os.path.join(base, 'src', 'mesh2motion-app', 'static', 'assets', 'manifest.json')))['rigs']
dec = os.path.join(base, 'decoded')

# The spike's choice (bone heads) and the contact-point choice (leaf/tip bone, or tail of the last foot bone).
SPIKE = {
 'human': ['ball_l', 'ball_r'],
 'fox': ['back_leg_toe_l', 'back_leg_toe_r', 'front_leg_foot_l', 'front_leg_foot_r'],
 'horse': ['back_leg_toe_l', 'back_leg_toe_r', 'front_leg_foot_l', 'front_leg_foot_r'],
 'bird': ['Toes_L', 'Toes_R'],
 'spider': [f'leg_{x}_tip_{s}' for x in 'abcd' for s in 'lr'],
}

def leaf_tail(arm, name):
    """Walk down single-child chain to the last (leaf) bone; its head is the toe/hoof tip joint."""
    b = arm.data.bones[name]
    while b.children:
        b = b.children[0]
    return b.name

def measure(P, N, thr_abs, per_foot):
    vels = []
    for n, pts in P.items():
        zmin = min(p.z for p in pts) if per_foot else min(p.z for q in P.values() for p in q)
        thr = zmin + thr_abs
        for i in range(1, N):
            if pts[i].z < thr and pts[i - 1].z < thr:
                vels.append((pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y))
    if len(vels) < 3:
        return dict(steps=len(vels))
    mx = statistics.median(v[0] for v in vels); my = statistics.median(v[1] for v in vels)
    sp = math.hypot(mx, my) * 1000
    res = [math.hypot(v[0] - mx, v[1] - my) * 1000 for v in vels]
    return dict(steps=len(vels), treadmill_mm_f=round(sp, 1), resid_mean=round(sum(res) / len(res), 1),
                resid_median=round(statistics.median(res), 1), resid_pct_of_speed=round(100 * (sum(res) / len(res)) / sp, 0) if sp > 0.5 else None)

for spec in args[1:]:
    rig, name = spec.split(':', 1)
    an = [a for a in man[rig]['animations'] if a['name'] == name][0]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = int(an['fps'])
    bpy.ops.import_scene.gltf(filepath=os.path.join(dec, an['file']))
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    act = arm.animation_data.action
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    feet = SPIKE[rig]
    tips = {n: leaf_tail(arm, n) for n in feet}
    mw = arm.matrix_world; sc = bpy.context.scene
    H = {n: [] for n in feet}; T = {n: [] for n in feet}; hips = []; root = []
    hipname = 'pelvis' if rig == 'human' else 'hips'
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        for n in feet:
            H[n].append((mw @ arm.pose.bones[n].head).copy())
            T[n].append((mw @ arm.pose.bones[tips[n]].head).copy())  # head of leaf bone: glTF import recomputes tails, heads are the real joints
        hips.append((mw @ arm.pose.bones[hipname].head).copy())
        root.append((mw @ arm.pose.bones['root'].head).copy())
    N = f1 - f0 + 1
    # does any foot (tip) travel net over the cycle? (in place loop: should be ~0)
    net = {n: round(math.hypot(T[n][-1].x - T[n][0].x, T[n][-1].y - T[n][0].y), 3) for n in feet}
    # foot tip height range
    zr = {n: (round(min(p.z for p in T[n]), 3), round(max(p.z for p in T[n]), 3)) for n in feet}
    out = dict(clip=spec, fps=an['fps'], frames=N, loop=an['loop'], rm=an['root_motion'], tips=tips,
               hips_travel=round(math.hypot(hips[-1].x - hips[0].x, hips[-1].y - hips[0].y), 3),
               root_travel=round(math.hypot(root[-1].x - root[0].x, root[-1].y - root[0].y), 3),
               spike_method=measure(H, N, 0.03, False),
               tip_global_3cm=measure(T, N, 0.03, False),
               tip_perfoot_3cm=measure(T, N, 0.03, True),
               tip_perfoot_1cm=measure(T, N, 0.01, True),
               tip_z_range=zr, tip_net_travel_m=net)
    print('REVIEW', json.dumps(out))
