"""Ground truth: the working skeleton JSONs of the 7175 settings spike (org = deform bone per joint, ctrl = FK control per joint, None = no control for that joint),
plus the translation control (body control) taken from overrides.py / RIGS_RESULTS.md, with the source of each entry."""
import json
T = "<folder with the skeleton tables of the earlier spike>/"
JOINTS = ["hips", "spine1", "spine2", "spine3", "neck", "head"] + [j + "_" + s for s in "LR" for j in ("clav", "uarm", "farm", "hand", "thigh", "shin", "foot", "toe")]
FILES = dict(sky="skel_sky_after.json", rigify="skel_rigify_after.json", mixamo="skel_mixamo_after.json", rain="skel_rain_after.json", cartoon="skel_cartoon_after.json",
             mrb="skel_mrb_after.json", doll="skel_doll_after.json", bm_jack="skel_bm_jack_after.json", bm_jill="skel_bm_jill_after.json")
# body (translation) control: (name, source)
BODY = dict(
    sky=("torso", "overrides.py translate"),
    rigify=("torso", "skel ctrl of hips (no override needed); Rigify torso control"),
    mixamo=("mixamorig:Hips", "plain skeleton: hips bone"),
    rain=("MSTR-Pelvis", "RIGS_RESULTS.md correction: residual on MSTR-Pelvis"),
    cartoon=("torso", "RIGS_RESULTS.md correction: move unlocked torso"),
    mrb=("bodyRoot", "RIGS_RESULTS.md correction: translating bodyRoot (hips location is locked)"),
    doll=("waist.001", "skel ctrl of hips (root of the doll)"),
    bm_jack=("torso", "bodymech/ov.py hips: torso"), bm_jill=("torso", "bodymech/ov.py hips: torso"))
def load(key):
    d = json.load(open(T + FILES[key])); out = {}
    for n, o, c in zip(d["names"], d["org"], d["ctrl"]):
        if n in JOINTS: out[n] = dict(bone=o, ctrl=c)
    return out, BODY[key]
