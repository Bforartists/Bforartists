"""Lightest rig Rigify can make by itself: metarig parameters / rig types only, then Generate (the button).
bforartists -b -t 1 --factory-startup <file> --python s3_lightest.py -- <leg|biped> <out.json>"""
import bpy, sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv_common as C

kind, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
SRC = bpy.data.filepath
WORK = os.path.join(C.REVIEW, "work")
LAB = "LEG Single" if kind == "leg" else "BIPED Light"
res = {"file": SRC, "variants": {}}

LIMBS = {"leg": ["thigh.L"], "biped": ["thigh.L", "thigh.R", "upper_arm.L", "upper_arm.R"]}[kind]
LEGS = [n for n in LIMBS if n.startswith("thigh")]


def p(meta, n):
    return meta.pose.bones[n].rigify_parameters


def limbs(meta, seg=None, bb=None, pivot=None):
    for n in LIMBS:
        if seg is not None:
            p(meta, n).segments = seg
        if bb is not None:
            p(meta, n).bbones = bb
    for n in LEGS:
        if pivot:
            p(meta, n).foot_pivot_type = pivot


def spine_min(meta):
    for pb in meta.pose.bones:
        if pb.rigify_type == "spines.basic_spine":
            pb.rigify_parameters.make_fk_controls = False
            pb.rigify_parameters.spine_bbones = 1
        if pb.rigify_type == "spines.super_head":
            pb.rigify_parameters.spine_bbones = 1


def fk_only(meta):
    """every chain as basic.copy_chain (FK control -> ORG -> DEF); heels lose their rig role"""
    for pb in meta.pose.bones:
        t = pb.rigify_type
        if t in ("limbs.leg", "limbs.arm", "spines.basic_spine", "spines.super_head"):
            pb.rigify_type = "basic.copy_chain"
            pb.rigify_parameters.make_controls = True
            pb.rigify_parameters.make_deforms = True


def spine_fk(meta):
    for pb in meta.pose.bones:
        if pb.rigify_type in ("spines.basic_spine", "spines.super_head"):
            pb.rigify_type = "basic.copy_chain"


V_LEG = [
    ("L0 as in file (segments 2, B-Bone segments 10, foot pivot ANKLE_TOE)", lambda m: None),
    ("L1 B-Bone segments 1", lambda m: limbs(m, bb=1)),
    ("L2 limb segments 1", lambda m: limbs(m, seg=1)),
    ("L3 segments 1 + B-Bones 1", lambda m: limbs(m, seg=1, bb=1)),
    ("L4 L3 + foot pivot ANKLE", lambda m: limbs(m, seg=1, bb=1, pivot="ANKLE")),
    ("L5 L3 + foot pivot TOE", lambda m: limbs(m, seg=1, bb=1, pivot="TOE")),
    ("L6 FK only: basic.copy_chain", fk_only),
]
V_BIP = [
    ("B0 as in file", lambda m: None),
    ("B1 limbs segments 1 + B-Bones 1 + foot pivot ANKLE", lambda m: limbs(m, seg=1, bb=1, pivot="ANKLE")),
    ("B2 B1 + spine without FK controls, spine/neck B-Bones 1", lambda m: (limbs(m, seg=1, bb=1, pivot="ANKLE"), spine_min(m))),
    ("B3 FK only: limbs, spine, neck as basic.copy_chain", fk_only),
    ("B4 hybrid: IK limbs as B1, spine and neck as basic.copy_chain", lambda m: (limbs(m, seg=1, bb=1, pivot="ANKLE"), spine_fk(m))),
]


def behaviour(R, kind):
    """does the IK leg still respond: raise the IK foot 0.15 m, how far does the foot deform bone move"""
    out = {}
    if "foot_ik.L" in R.pose.bones:
        d = C.deform_world(R)
        R.pose.bones["foot_ik.L"].location = (0, 0, 0.15)
        C.update()
        e = C.deform_world(R)
        out["ik_foot_up_0.15m_moves_DEF-foot.L_mm"] = round((e["DEF-foot.L"].translation - d["DEF-foot.L"].translation).length * 1000, 1)
        R.pose.bones["foot_ik.L"].location = (0, 0, 0)
        C.update()
    return out


ONLY = sys.argv[sys.argv.index("--") + 1:][2:]
for name, fn in (V_LEG if kind == "leg" else V_BIP):
    if ONLY and not any(name.startswith(o) for o in ONLY):
        continue
    bpy.ops.wm.open_mainfile(filepath=SRC)
    C.enable_rigify()
    meta = bpy.data.objects["META " + LAB]
    try:
        fn(meta)
        r, ms = C.press(meta)
        R = meta.data.rigify_target_rig
        s = C.size(R)
        h = C.hops(R)
        h.pop("per_bone")
        rec = {"op": r, "press_ms": ms, "size": s, "hops": h, "d1": C.d1_ops(R, WORK), **behaviour(R, kind)}
        rec["bendy_deform"] = s["bendy_deform"]
        pbh = C.hops(R)["per_bone"]
        rec["hops_per_part"] = {k: max([v for n, v in pbh.items() if k in n] or [0]) for k in ("thigh", "shin", "foot", "toe", "upper_arm", "forearm", "hand", "spine", "pelvis", "shoulder", "breast")}
        rec["properties"] = sorted({k for pb in R.pose.bones for k in pb.keys() if not k.startswith("_")})
        rec["drivers_by_target"] = {}
        for o in (R, R.data):
            if o.animation_data:
                for fc in o.animation_data.drivers:
                    t = fc.data_path.rsplit(".", 1)[-1] if not fc.data_path.endswith('"]') else "custom property"
                    rec["drivers_by_target"][t] = rec["drivers_by_target"].get(t, 0) + 1
        res["variants"][name] = rec
    except Exception as e:
        import traceback
        res["variants"][name] = {"error": repr(e), "tb": traceback.format_exc()[-1200:]}
    C.dump(res, OUT)
print("S3 DONE")
