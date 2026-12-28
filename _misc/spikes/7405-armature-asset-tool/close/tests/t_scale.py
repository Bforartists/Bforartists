# SPDX-License-Identifier: GPL-2.0-or-later
"""Mirror to Other Side and the X-Axis Mirror drop on a body scaled 0.1, 1 and 10 (with the body at its own scale, and with the scale applied). run_bfa.sh - tests/t_scale.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_tool.py")).read().split("@section")[0])

from mathutils import Matrix
FLAT_CASE = [False]
for applied in (True, False):
  for k in (0.1, 1.0, 10.0):
    for mirrored_drop in (True, False):
        open_blend(os.path.join(W, "blend", "body3d.blend"))
        body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
        body.matrix_world = Matrix.Scale(k, 4) @ body.matrix_world
        bpy.context.view_layer.update()
        if applied:
            for o in bpy.context.view_layer.objects:
                o.select_set(o == body)
            bpy.context.view_layer.objects.active = body
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        vs = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices])
        lo, hi = vs.min(0), vs.max(0)
        H = hi[2] - lo[2]
        bpy.context.scene.cursor.location = ((lo[0] + hi[0]) / 2, 0, 0)
        rig = new_armature()
        rig.data.use_mirror_x = mirrored_drop
        tool.activate(bpy.context); tool.sync(force=True)
        tag = "scale %g%s %s" % (k, "" if applied else " unapplied", "x-mirror drop" if mirrored_drop else "mirror to other side")
        got = []
        for kind, part, x, z in (("arm", "Part Arm", 0.30, 0.66), ("leg", "Part Leg", 0.06, 0.30)):
            d = defn(part)
            st = None
            if kind == "arm":          # where the arm is, measured: the middle of the mesh at that x
                sl = vs[np.abs(vs[:, 0] - ((lo[0] + hi[0]) / 2 + x * H)) < 0.05 * H]
                z = (float((sl[:, 2].min() + sl[:, 2].max()) / 2) - lo[2]) / H
            for dx, dz in ((a, b) for a in (0, 0.03, -0.03, 0.06, -0.06) for b in (0, 0.04, -0.04, 0.08)):
                o = Vector(((lo[0] + hi[0]) / 2 + (x + dx) * H, -5 * k, lo[2] + (z + dz) * H))
                st = state(d, kind, o, Vector((0, 1, 0)), sockets=[])
                if st.get("kind") == "ok":
                    break
            if st.get("kind") != "ok":
                got.append((kind, "no drop", st.get("reason")))
                continue
            st["attach"] = None
            drop.prepare_build(bpy.context, st)
            res = A.add_new(bpy.context, st, d)
            note = res[1] if isinstance(res, tuple) else ""
            if not mirrored_drop:
                p = A.current()
                A.select(p["uid"])
                A.apply(bpy.context)
                built = next(q for q in A.parts() if q["kind"] == "built" and q["variant"] == p["variant"])
                A.select(built["uid"])
                try:
                    r = bpy.ops.bfa_rig.asset_mirror()
                    note = str(list(r))
                except RuntimeError as ex:
                    note = str(ex).strip()
            got.append((kind, (st.get("guess") or {}).get("kind"), len([q for q in A.parts() if q["variant"] == kind]), note))
        check(tag, len(got) == 2 and all(len(g) == 4 and g[2] == 2 for g in got), got=got)
        A.end_session(bpy.context, quiet=True)
        bpy.ops.object.mode_set(mode='OBJECT')
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
