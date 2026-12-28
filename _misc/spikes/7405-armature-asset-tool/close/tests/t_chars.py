# SPDX-License-Identifier: GPL-2.0-or-later
"""Whole-limb drops on a few humanoid characters through the tool (headless): arm, leg with X-Axis Mirror, spine, one Build. Copies of single models in tmp/chars; the
shared file is only read. Records carry letters, not model names.  run_bfa.sh - tests/t_chars.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_tool.py")).read().split("@section")[0])
SRC = os.environ["RV_CHARS"]          # the shared test set, read only
NAMES = tuple(ARGS)          # model names (the prefix of their objects), given on the command line: they stay out of the records
os.makedirs(os.path.join(W, "tmp", "chars"), exist_ok=True)
for letter, name in zip("ABCDEF", NAMES):
    bpy.ops.wm.open_mainfile(filepath=SRC)
    keep = [o for o in bpy.data.objects if o.name.split(".")[0] == name]
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o)
    for o in keep:
        o.hide_set(False); o.hide_viewport = False
    path = os.path.join(W, "tmp", "chars", letter + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    open_blend(path)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    V = np.array([tuple(o.matrix_world @ Vector(c)) for o in meshes for c in o.bound_box])
    lo, hi = V.min(0), V.max(0)
    H = hi[2] - lo[2]
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    pts = np.array([tuple(o.matrix_world @ v.co) for o in meshes for v in o.data.vertices])
    bpy.context.scene.cursor.location = (cx, cy, lo[2])
    rig = new_armature()
    tool.activate(bpy.context); tool.sync(force=True)
    found = {}
    for kind, part in (("spine", "Part Spine"), ("arm", "Part Arm"), ("leg", "Part Leg")):
        rig.data.use_mirror_x = kind != "spine"
        d = defn(part)
        st = None
        if kind == "spine":
            tries = [(cx + dx * H, lo[2] + z * H) for z in (0.62, 0.68, 0.55) for dx in (0, 0.02)]
        elif kind == "leg":
            tries = [(cx + x * H, lo[2] + z * H) for z in (0.30, 0.36, 0.22) for x in (0.06, 0.09, 0.04, 0.12)]
        else:          # a point on the arm: the vertices far out from the middle
            tries = []
            for f in (0.6, 0.5, 0.7):
                xa = cx + (hi[0] - cx) * f
                s = pts[(np.abs(pts[:, 0] - xa) < 0.01 * H) & (pts[:, 2] > lo[2] + 0.45 * H)]
                if len(s):
                    tries.append((xa, float((s[:, 2].min() + s[:, 2].max()) / 2)))
        for x, z in tries:
            rig.update_from_editmode()
            socks = [s for s in drop.find_sockets(bpy.context.scene, d["plug"]) if s["armature"] == rig.name]
            st = state(d, kind, Vector((x, lo[1] - 5.0, z)), Vector((0, 1, 0)), sockets=socks)
            if st.get("kind") == "ok":
                break
        found[kind] = None if st is None else (st.get("kind"), (st.get("guess") or {}).get("kind"))
        if st is None or st.get("kind") != "ok":
            continue
        st["attach"] = None
        drop.prepare_build(bpy.context, st)
        A.add_new(bpy.context, st, d)
    waiting = [p["label"] for p in A.pending_new()]
    try:
        words = A.apply(bpy.context) if waiting else "nothing"
        rig = bpy.context.edit_object
        check("character %s" % letter, len(A.asset_colls(rig)) == len(waiting) and waiting, waiting=waiting, found=found, words=words)
    except Exception as ex:
        traceback.print_exc()
        check("character %s" % letter, False, err=repr(ex), found=found)
    A.end_session(bpy.context, quiet=True)
dump("t_chars.json", CHECKS)
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
