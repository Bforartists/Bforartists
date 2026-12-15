"""Chain handling: mirrored arms (X-mirror), a chain with a side branch (selected and not selected), children that hang on the chain.
Reports rest displacement and the structure. Run: run_bfa.sh - tests/t_chains.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
res = {}


def disp(meshes, V0s):
    return max(float(np.abs(eval_verts(m) - v0).max()) for m, v0 in zip(meshes, V0s))


def load(fix):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, fix + ".blend"))
    arm = bpy.data.objects["Rig"]
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    return arm, meshes, [orig_verts(m) for m in meshes]

# ---- arms: select only the left arm, X-mirror on -> the right arm is converted too, result symmetric
for label, cfg in (("one unit per arm", dict(units='ALL')), ("per bone", dict(units='PER_BONE')), ("2 units", dict(units='COUNT', unit_count=2))):
    arm, meshes, V0 = load("arms")
    sel = {"upper_arm.L", "forearm.L", "hand.L"}
    r = convert(arm, names=sel, **cfg)
    bones = arm.data.bones
    L = {b.name[:-2]: b for b in bones if b.name.endswith(".L")}
    R = {b.name[:-2]: b for b in bones if b.name.endswith(".R")}
    maxd = 0.0; mism = []
    for k, bl in L.items():
        br = R.get(k)
        if br is None:
            mism.append("missing R for " + k); continue
        for a, b in ((bl.head_local, br.head_local), (bl.tail_local, br.tail_local)):
            maxd = max(maxd, abs(a.x + b.x), abs(a.y - b.y), abs(a.z - b.z))
        # roll: compare local z axes mirrored
        zl = bl.matrix_local.col[2].xyz; zr = br.matrix_local.col[2].xyz
        maxd = max(maxd, abs(zl.x + zr.x), abs(zl.y - zr.y), abs(zl.z - zr.z))
        if (bl.bbone_segments, bl.use_deform, round(bl.bbone_easein, 5), (bl.parent.name[:-2] if bl.parent else None)) != \
           (br.bbone_segments, br.use_deform, round(br.bbone_easein, 5), (br.parent.name[:-2] if br.parent else None)):
            mism.append("settings differ for " + k)
    wL = sum(1 for g in meshes[0].vertex_groups)
    res["arms " + label] = dict(result=str(r), bones=len(bones), L=sorted(L), R=sorted(R), max_mirror_error_m=maxd, mismatches=mism,
                                rest_disp_m=disp(meshes, V0), chest_parent_of_first_ctrl_L=[b.parent.name for b in bones if b.name.startswith("upper_arm.ctrl.001") and b.name.endswith(".L")],
                                groups_L=[g.name for g in meshes[0].vertex_groups], groups_R=[g.name for g in meshes[1].vertex_groups])
    print("arms", label, {k: v for k, v in res["arms " + label].items() if k not in ('L', 'R')})

# ---- branch
for label, sel, cfg in (("trunk+branch selected, one unit each", None, dict(units='ALL')),
                        ("trunk+branch selected, per bone", None, dict(units='PER_BONE')),
                        ("only trunk selected (branch hangs on it)", {"Trunk.%03d" % i for i in range(1, 7)}, dict(units='ALL')),
                        ("only trunk selected, per bone", {"Trunk.%03d" % i for i in range(1, 7)}, dict(units='PER_BONE'))):
    arm, meshes, V0 = load("branch")
    head0 = {b.name: b.head_local.copy() for b in arm.data.bones}
    r = convert(arm, names=sel, **cfg)
    bones = arm.data.bones
    info = dict(result=str(r), bones=sorted(b.name for b in bones), rest_disp_m=disp(meshes, V0))
    if sel is None:
        bc = [b for b in bones if b.name.startswith("Branch.ctrl.001")]
        info["branch_first_control_parent"] = bc[0].parent.name if bc and bc[0].parent else None
        info["branch_first_control_head"] = list(bc[0].head_local) if bc else None
    else:
        b1 = arm.data.bones.get("Branch.001")
        info["Branch.001_parent"] = b1.parent.name if b1.parent else None
        info["Branch.001_connected"] = b1.use_connect
        info["Branch.001_head_moved_m"] = float((b1.head_local - head0["Branch.001"]).length)
    res["branch " + label] = info
    print("branch", label, info)
save_json("t_chains.json", res)
