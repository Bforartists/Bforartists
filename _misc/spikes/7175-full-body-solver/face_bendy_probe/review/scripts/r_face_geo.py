"""REVIEW: rest positions (world, mm) of the face bones that matter for the hand map. bforartists -b rigify_human_face.blend --python r_face_geo.py"""
import bpy, numpy as np
ob = bpy.data.objects["RIGIFY HUMAN FACE"]; Mw = np.array(ob.matrix_world); b = ob.data.bones; pb = ob.pose.bones
for n in ("jaw_master", "jaw", "chin", "DEF-jaw", "ORG-jaw", "MCH-jaw_master", "tongue_master", "tongue", "tongue.001", "tongue.002", "tongue.003", "DEF-tongue", "DEF-tongue.002",
          "lip.T", "lips.L", "lip.T.L.001", "DEF-lip.T.L", "DEF-lip.T.L.001", "brow.T.L", "brow.T.L.001", "brow.T.L.002", "brow.T.L.003", "nose", "DEF-brow.T.L", "DEF-brow.T.L.001", "DEF-brow.T.L.002", "DEF-brow.T.L.003",
          "ear.L", "DEF-ear.L", "eye.L", "eyes", "master_eye.L", "ORG-eye.L", "MCH-eye.L", "DEF-spine.006", "ORG-face", "head"):
    if n not in b: print(n, "MISSING"); continue
    h = Mw[:3, :3] @ np.array(b[n].head_local) + Mw[:3, 3]; t = Mw[:3, :3] @ np.array(b[n].tail_local) + Mw[:3, 3]
    print("%-18s head %s tail %s len %.1f parent %-16s cons %s" % (n, np.round(h * 1e3, 1), np.round(t * 1e3, 1), np.linalg.norm(t - h) * 1e3, b[n].parent.name if b[n].parent else None,
          [(c.type, getattr(c, "subtarget", ""), round(c.influence, 2)) for c in pb[n].constraints]))
# drivers on face bones
ad = ob.animation_data
if ad:
    print("drivers", len(ad.drivers), [d.data_path for d in ad.drivers if "jaw" in d.data_path or "lip" in d.data_path][:20])
