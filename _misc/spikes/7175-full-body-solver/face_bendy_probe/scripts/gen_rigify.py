"""Rigify human metarig (bundled, incl. face) -> generated rig -> skinned test mesh (own tubes + head ellipsoid, distance weights). bforartists -b --python gen_rigify.py -- <out.blend> <info.json>"""
import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, rk
out, info = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.preferences.addon_enable(module="rigify")
bpy.ops.object.armature_human_metarig_add(); meta = bpy.context.object
bpy.ops.pose.rigify_generate()
rig = bpy.data.objects["rig"]; rig.name = "RIGIFY HUMAN FACE"; bones = rig.data.bones
bpy.data.objects.remove(meta)   # the generated rig does not need the metarig; one armature in the file keeps the kit tools unambiguous
dfm = [b.name for b in bones if b.use_deform]
FACE_KEYS = ("lip", "lid", "brow", "cheek", "nose", "ear", "chin", "jaw", "tongue", "teeth", "forehead", "temple")
face = [n for n in dfm if n.startswith("DEF-") and any(n[4:].startswith(k) for k in FACE_KEYS)]   # prefix test: "forearm" contains "ear"
fingers = [n for n in dfm if any(k in n for k in ("f_index", "f_middle", "f_ring", "f_pinky", "thumb", "palm"))]
body = [n for n in dfm if n not in face and n not in fingers]
Mw = np.array(rig.matrix_world)
def H(n): return Mw[:3, :3] @ np.array(bones[n].head_local) + Mw[:3, 3]
def T(n): return Mw[:3, :3] @ np.array(bones[n].tail_local) + Mw[:3, 3]
def chain(names): return [tuple(H(names[0]))] + [tuple(T(n)) for n in names]
meshes = []
# trunk + neck
sp = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-spine.004", "DEF-spine.005"]
m = rk.tube_mesh("M trunk", chain([n for n in sp if n in bones]), 0.13, ring_step=0.04, nside=16, radius_fn=lambda t: 0.13 if t < 0.8 else 0.055); rk.skin(m, rig, body, k=2, power=3.0); meshes.append(m)
for s in ("L", "R"):
    arm = [n for n in ("DEF-upper_arm.%s" % s, "DEF-upper_arm.%s.001" % s, "DEF-forearm.%s" % s, "DEF-forearm.%s.001" % s, "DEF-hand.%s" % s) if n in bones]
    m = rk.tube_mesh("M arm.%s" % s, chain(arm), 0.04, ring_step=0.03, nside=10, radius_fn=lambda t: 0.05 - 0.02 * t); rk.skin(m, rig, body, k=2, power=3.0); meshes.append(m)
    leg = [n for n in ("DEF-thigh.%s" % s, "DEF-thigh.%s.001" % s, "DEF-shin.%s" % s, "DEF-shin.%s.001" % s, "DEF-foot.%s" % s, "DEF-toe.%s" % s) if n in bones]
    m = rk.tube_mesh("M leg.%s" % s, chain(leg), 0.07, ring_step=0.04, nside=12, radius_fn=lambda t: 0.08 - 0.045 * t); rk.skin(m, rig, body, k=2, power=3.0); meshes.append(m)
# head: ellipsoid fitted around the face deform bones, weighted to face bones + head + neck bones
pts = np.array([H(n) for n in face] + [T(n) for n in face]); lo, hi = pts.min(0), pts.max(0); c = (lo + hi) / 2; r = (hi - lo) / 2 * 1.05 + np.array([0.01, 0.02, 0.02])
hd = bpy.data.objects.get("x"); 
head = rk.ellipsoid_mesh("M head", c, r, nu=64, nv=40); rk.skin(head, rig, face + ["DEF-spine.006", "DEF-spine.005"], k=3, power=2.5); meshes.append(head)
rig.show_in_front = True
inf = dict(n_bones=len(bones), n_deform=len(dfm), n_face_deform=len(face), n_finger_deform=len(fingers), n_body_deform=len(body), head_ellipsoid_center=c.tolist(), head_radii=r.tolist(),
           bbone_segments={b.name: b.bbone_segments for b in bones if b.use_deform and b.bbone_segments > 1}, n_bbone_deform=sum(1 for b in bones if b.use_deform and b.bbone_segments > 1))
# controls of the face: lock flags, constraint types, rotation modes
ctl = {}
for n in ("jaw_master", "jaw", "eye.L", "eye.R", "eyes", "master_eye.L", "tongue_master", "tongue", "tongue.001", "tongue.002", "tongue.003", "lips.L", "lips.R", "lip.T", "lip.B", "lip.T.L.001", "brow.T.L", "brow.T.L.002", "brow.B.L.002", "ear.L", "ear.L.002", "ear.L.003", "ear.L.004", "nose", "nose_master", "chin", "cheek.B.L.001", "lid.T.L.002", "head", "neck", "torso", "hips", "chest", "hand_fk.L", "hand_ik.L"):
    if n not in rig.pose.bones: ctl[n] = None; continue
    pb = rig.pose.bones[n]; ctl[n] = dict(lock_loc=list(pb.lock_location), lock_rot=list(pb.lock_rotation), lock_rotw=bool(pb.lock_rotation_w), rotmode=pb.rotation_mode, cons=[c.type for c in pb.constraints], parent=pb.parent.name if pb.parent else None, deform=bones[n].use_deform, custom_shape=bool(pb.custom_shape))
inf["face_controls"] = ctl
dcons = {}
for n in ("DEF-jaw", "DEF-lip.T.L", "DEF-spine.006", "DEF-upper_arm.L", "DEF-forearm.L", "DEF-tongue", "DEF-brow.T.L", "DEF-ear.L", "DEF-nose"):
    if n in rig.pose.bones: dcons[n] = [(c.type, getattr(c, "subtarget", None)) for c in rig.pose.bones[n].constraints]
inf["def_constraints"] = dcons
inf["def_bones_with_constraints"] = sum(1 for n in dfm if len(rig.pose.bones[n].constraints) > 0)
inf["def_bones_with_drivers"] = len([d for d in (rig.animation_data.drivers if rig.animation_data else [])])
inf["total_drivers"] = inf["def_bones_with_drivers"]
inf["face_def_names"] = face
json.dump(inf, open(info, "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=out)
print("SAVED", out, {k: v for k, v in inf.items() if k not in ("face_controls", "face_def_names", "bbone_segments", "def_constraints")})
