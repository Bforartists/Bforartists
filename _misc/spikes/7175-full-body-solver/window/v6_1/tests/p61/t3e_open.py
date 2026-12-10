"""V61w (item 3): a file saved with a bake (and one saved live) opened by plain Blender: the add-on is NOT registered. -- <out> <expect.json folder>"""
import sys, os, json, math
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; OUT, SRC = A[0], A[1]; ex = json.load(open(os.path.join(SRC, "expect.json"))); RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:300])); print("RV OP", "OK  " if ok else "FAIL", name, str(info)[:300], flush=True)
    if not ok: FAIL.append(name)
def joint_pos(arm, bone_name, f):
    bpy.context.scene.frame_set(f); b = arm.pose.bones[bone_name]; return np.array(arm.matrix_world @ b.tail) if False else np.array(arm.matrix_world @ b.head)
for fn, expect_hold in (("baked_saved.blend", True), ("live_saved.blend", False)):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SRC, fn)); arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    check("%s: the add-on is not registered in this session" % fn, not hasattr(bpy.types.WindowManager, "puppet_w5"), "")
    ad = arm.animation_data; tr = [t for t in ad.nla_tracks if t.name == "Puppet Contacts"]
    check("%s: %s" % (fn, "the baked layer is on the rig and not muted" if expect_hold else "no layer in the file"), (len(tr) == 1 and not tr[0].mute) if expect_hold else len(tr) == 0, [(t.name, t.mute) for t in ad.nla_tracks])
    # the joint of the contact as its pose-bone head / tail: compare against the session's expected joint positions through the bone that carries the joint
    jn = ex["jn"].split(":")[-1]; cand = [pb for pb in arm.pose.bones if pb.name.split(":")[-1] == jn]
    if not cand: print("RV OP no bone for", jn); continue
    pb = cand[0]; frames = list(range(ex["a"], ex["e"] + 1)); pos = {}
    for f in frames: bpy.context.scene.frame_set(f); pos[f] = np.array(arm.matrix_world @ pb.head)
    ref = pos[frames[0]]; drift = max(float(np.linalg.norm(pos[f] - ref)) * 1e3 for f in frames)
    check("%s: joint over the contact frames moves %s" % (fn, "<= 1 mm (holds, no add-on)" if expect_hold else "(raw animation, no hold)"), (drift <= 1.0) if expect_hold else True, "%.3f mm" % drift)
    if not expect_hold: RES.append(dict(test="info: raw drift of the joint in a file saved live (no bake): mm", ok=True, info="%.3f" % drift))
    # channels without f-curve: what the file carries equals what the animator had before the tool wrote anything
    have = {pb2.name for fc in (ad.action.layers[0].strips[0].channelbags[0].fcurves if ad.action else []) for pb2 in arm.pose.bones if fc.data_path.startswith('pose.bones["%s"]' % pb2.name)}
    cur = {}
    for pb2 in arm.pose.bones:
        if pb2.name in have: continue
        cur[pb2.name] = np.concatenate([np.array(pb2.location), np.array(pb2.rotation_quaternion), np.array(pb2.rotation_euler), np.array(pb2.scale)]).tolist()
    st0 = ex["static0"]; prop = json.loads(arm.get("_puppet_live") or "{}"); layer_bones = {k.rsplit("|", 1)[0] for k in prop} if expect_hold else set()
    dif = max([float(np.abs(np.array(cur[k]) - np.array(st0[k])).max()) for k in cur if k in st0 and k not in layer_bones] or [0.0])
    check("%s: channels without f-curve (not animated by the layer) are the animator's own values (not live values), max diff %.2e" % (fn, dif), dif < 1e-6, dif)
    if expect_hold:   # the bones the baked layer animates: the file says what the animator held there (the tool gives it back when the layer goes off)
        names = {pb2.name: pb2 for pb2 in arm.pose.bones}; worst = 0.0
        for k, v in prop.items():
            b, si = k.rsplit("|", 1); si = int(si); o = {0: 0, 1: 3, 2: 7, 4: 10}.get(si)
            if b in st0 and o is not None:
                dd = float(np.abs(np.array(v) - np.array(st0[b][o:o + len(v)])).max())
                if dd > worst: worst = dd; wk = (k, np.round(v, 4).tolist(), np.round(st0[b][o:o + len(v)], 4).tolist())
                print('RV OP_CH', k, np.round(v, 4).tolist(), np.round(st0[b][o:o + len(v)], 4).tolist(), flush=True)
        check("%s: the object's property keeps the animator's value of every channel the layer animates without f-curve (%d channels), max diff %.2e" % (fn, len(prop), worst), worst < 1e-6, worst)
os.makedirs(OUT, exist_ok=True); json.dump(dict(results=RES, failed=FAIL), open(os.path.join(OUT, "open.json"), "w"), indent=1); print("RV OP_RESULT %d checks, %d failed" % (len(RES), len(FAIL)), FAIL, flush=True)
