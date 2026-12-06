import bpy, sys, json, math, os, re, statistics
from mathutils import Vector, Quaternion
base, manifest_path, outdir = sys.argv[sys.argv.index('--')+1:][:3]
only = sys.argv[sys.argv.index('--')+4:] if len(sys.argv) > sys.argv.index('--')+4 else None
manifest = json.load(open(manifest_path))['rigs']
FEET = {
 'human': ['ball_l','ball_r'],
 'fox': ['back_leg_toe_l','back_leg_toe_r','front_leg_foot_l','front_leg_foot_r'],
 'horse': ['back_leg_toe_l','back_leg_toe_r','front_leg_foot_l','front_leg_foot_r'],
 'dragon': ['back_toes_l','back_toes_r','front_toes_l','front_toes_r'],
 'kaiju': ['back_leg_foot_l','back_leg_foot_r'],
 'bird': ['Toes_L','Toes_R'],
 'spider': [f'leg_{x}_tip_{s}' for x in 'abcd' for s in 'lr'],
}
HIPS = {'human':'pelvis','shark':'pelvis','snake':'root'}
LOCO = re.compile(r'walk|run|jog|sprint|trot|sneak|strafe|crawl|swim_fwd|rope|slide$|moonwalk|wall_run|march', re.I)
def quat_angle(a,b):
    d=abs(a.dot(b)); d=min(1.0,d); return math.degrees(2*math.acos(d))
def channelbags(action):
    for l in action.layers:
        for s in l.strips:
            for cb in s.channelbags: yield cb
os.makedirs(outdir, exist_ok=True)
for rig, rd in manifest.items():
    if only and rig not in only: continue
    results=[]
    skel_heads=None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f"{base}/{rd['skeleton']['file']}")
    sarm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
    skel_heads={b.name:(sarm.matrix_world@b.head_local).copy() for b in sarm.data.bones}
    for an in rd['animations']:
        rec=dict(tags=an.get('tags',[]), name=an['name'], file=an['file'], manifest_frames=an['frame_count'], manifest_loop=an['loop'], manifest_root_motion=an['root_motion'], manifest_fps=an['fps'])
        p=f"{base}/{an['file']}"
        rec['bytes_shipped']=os.path.getsize(p.replace(base, sys.argv[sys.argv.index('--')+1].replace('decoded','src/mesh2motion-app/static/assets'))) if False else None
        try:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.scene.render.fps=int(an['fps'])
            bpy.ops.import_scene.gltf(filepath=p)
            arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
            act=arm.animation_data.action if arm.animation_data else None
            if act is None: rec['error']='no action'; results.append(rec); continue
            rec['action']=act.name
            f0,f1=int(round(act.frame_range[0])),int(round(act.frame_range[1]))
            rec['frame_start']=f0; rec['frame_end']=f1; rec['frames']=f1-f0+1
            rec['scene_fps']=bpy.context.scene.render.fps
            keyed=set(); chan=set(); nkp=[]; 
            for cb in channelbags(act):
                for fc in cb.fcurves:
                    m=re.match(r'pose\.bones\["(.+)"\]\.(\w+)', fc.data_path)
                    if m: keyed.add(m.group(1)); chan.add(m.group(2))
                    nkp.append(len(fc.keyframe_points))
            rec['keyed_bones']=len(keyed); rec['total_bones']=len(arm.data.bones); rec['channels']=sorted(chan)
            rec['fcurves']=len(nkp); rec['min_keys_per_curve']=min(nkp) if nkp else 0; rec['max_keys_per_curve']=max(nkp) if nkp else 0
            rec['baked_every_frame']= bool(nkp) and min(nkp)>=rec['frames']-1
            # rest consistency
            rec['rest_max_diff_m']=round(max((((arm.matrix_world@b.head_local)-skel_heads[b.name]).length for b in arm.data.bones if b.name in skel_heads), default=0),5)
            # sample
            bnames=[b.name for b in arm.data.bones]
            hips=HIPS.get(rig,'hips') if HIPS.get(rig,'hips') in arm.pose.bones else 'root'
            feet=[n for n in FEET.get(rig,[]) if n in arm.pose.bones]
            rots=[]; hip_pos=[]; root_pos=[]; foot_pos={n:[] for n in feet}
            sc=bpy.context.scene
            mw=arm.matrix_world
            for f in range(f0,f1+1):
                sc.frame_set(f)
                rots.append({b.name:b.matrix_basis.to_quaternion() for b in arm.pose.bones})
                hip_pos.append(mw@arm.pose.bones[hips].head)
                root_pos.append(mw@arm.pose.bones['root'].head)
                for n in feet: foot_pos[n].append(mw@arm.pose.bones[n].head)
            N=len(rots)
            # pops: largest frame to frame
            big=(0,None,None); 
            for i in range(1,N):
                for n,q in rots[i].items():
                    a=quat_angle(rots[i-1][n],q)
                    if a>big[0]: big=(a,n,f0+i)
            rec['max_step_deg']=round(big[0],1); rec['max_step_bone']=big[1]; rec['max_step_frame']=big[2]
            # robust: median of per frame max step
            per=[max(quat_angle(rots[i-1][n],q) for n,q in rots[i].items()) for i in range(1,N)] if N>1 else [0]
            rec['median_frame_max_step_deg']=round(statistics.median(per),1)
            rec['pop_ratio']=round(big[0]/max(statistics.median(per),0.5),1)
            # loop closure
            lg=max((quat_angle(rots[0][n],rots[-1][n]),n) for n in rots[0])
            rec['loop_max_rot_diff_deg']=round(lg[0],1); rec['loop_worst_bone']=lg[1]
            d=hip_pos[-1]-hip_pos[0]
            rec['loop_hips_diff_h_m']=round(math.hypot(d.x,d.y),4); rec['loop_hips_diff_v_m']=round(abs(d.z),4)
            d=root_pos[-1]-root_pos[0]; rec['root_travel_h_m']=round(math.hypot(d.x,d.y),4)
            rec['hips_travel_h_m']=round(math.hypot(hip_pos[-1].x-hip_pos[0].x, hip_pos[-1].y-hip_pos[0].y),4)
            rec['hips_path_h_m']=round(sum(math.hypot(hip_pos[i].x-hip_pos[i-1].x,hip_pos[i].y-hip_pos[i-1].y) for i in range(1,N)),4)
            rec['hips_height_range_m']=[round(min(p.z for p in hip_pos),3), round(max(p.z for p in hip_pos),3)]
            # foot slide
            if feet and N>3:
                zmin=min(p.z for n in feet for p in foot_pos[n])
                thr=zmin+0.03
                rec['lowest_foot_z_m']=round(zmin,4)
                vels=[]
                for n in feet:
                    P=foot_pos[n]
                    for i in range(1,N):
                        if P[i].z<thr and P[i-1].z<thr:
                            vels.append((P[i].x-P[i-1].x, P[i].y-P[i-1].y))
                rec['contact_steps']=len(vels)
                if len(vels)>=3:
                    mx=statistics.median(v[0] for v in vels); my=statistics.median(v[1] for v in vels)
                    rec['contact_median_speed_mm_per_frame']=round(math.hypot(mx,my)*1000,2)
                    res=sorted(math.hypot(v[0]-mx,v[1]-my)*1000 for v in vels)
                    rec['contact_residual_mean_mm_per_frame']=round(sum(res)/len(res),2)
                    rec['contact_residual_p95_mm_per_frame']=round(res[int(0.95*(len(res)-1))],2)
                    rec['contact_raw_mean_mm_per_frame']=round(sum(math.hypot(v[0],v[1]) for v in vels)/len(vels)*1000,2)
            rec['locomotion_name']=bool(LOCO.search(an['name']))
        except Exception as e:
            rec['error']=repr(e)
        results.append(rec)
    json.dump(results, open(f"{outdir}/clips_{rig}.json",'w'), indent=1)
    print("DONE", rig, len(results), flush=True)
