"""Map variants for the review (data only, the code stays frozen). Runs in Bforartists to read the rig's own knee axes.
  fix_hand : hand joints are ball joints (box +-1.2 rad) instead of 'fixed'
  fix_knee : knee hinge axis = the FK shin control's own X axis (explicit world vector) instead of the rest chain normal
  fix_org  : every joint reads its orientation from the ORG bone (full twist) instead of the first DEF segment
  fix_all  : all three"""
import sys, os, json, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy
base = json.load(open(rvc.MAP)); ob = bpy.data.objects[base["armature"]]
Mw = np.array(ob.matrix_world)
outdir = rvc.RV + "/code_fixed/maps"; os.makedirs(outdir, exist_ok=True)


def knee_axis(c):
    x = np.array(ob.data.bones[c].matrix_local)[:3, 0]; x = Mw[:3, :3] @ x
    return [float(v) for v in x / np.linalg.norm(x)]


def fix(m, hand=False, knee=False, org=False):
    m = copy.deepcopy(m)
    J = m["joints"]
    if hand:
        for s in ("L", "R"):
            J["hand_" + s]["kind"] = "ball"; J["hand_" + s]["box_rad"] = [[-1.2, -1.2, -1.2], [1.2, 1.2, 1.2]]
    if knee:
        for s in ("L", "R"):
            J["shin_" + s]["hinge"]["axis"] = knee_axis("shin_fk." + s)
    if org:
        for n, e in J.items():
            b = e["bone"]
            if b.startswith("DEF-"):
                o = "ORG-" + b[4:]
                if o in ob.data.bones: e["bone"] = o
    return m


V = dict(fix_hand=dict(hand=True), fix_knee=dict(knee=True), fix_org=dict(org=True), fix_all=dict(hand=True, knee=True, org=True))
for k, kw in V.items():
    m = fix(base, **kw); m["note"] = "REVIEW variant %s of the v2 Rigify map: %s" % (k, kw)
    json.dump(m, open(os.path.join(outdir, "rigify__biped_light__%s.json" % k), "w"), indent=1)
    print("wrote", k)
