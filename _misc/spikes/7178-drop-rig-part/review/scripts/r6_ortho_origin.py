"""R6: where does a real ORTHOGRAPHIC viewport put the ray origin, and does the prototype's drop still reach the mesh?
The prototype's RegionView calls bpy_extras.view3d_utils.region_2d_to_origin_3d. For an orthographic view that origin lies
on the near end of the depth range, which Blender centres on the eye: [-clip_end/2, +clip_end/2]
(BKE_camera_params_from_view3d, camera.cc; with BFA Auto Clipping clip_end = 2 * far_auto, far_auto >= 100 x view distance,
view3d_auto_clip.cc). place_part casts at most max_dist = 20 m from that origin.
Here a stand-in region and RegionView3D carry matrices built the same way (no window, no GPU); the real bpy_extras function
and the prototype's RegionView and place_part are used unchanged.
args: <out json>"""
import os, sys, math, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
out_path = argv()[0]
sys.path.insert(0, argv()[1] if len(argv()) > 1 else CODE)     # optional: the patched copy
import placement
import bfa_rig_drop as rd
R = {}
# what the subject file's own 3D views say
views = []
for scr in bpy.data.screens:
    for a in scr.areas:
        if a.type == 'VIEW_3D':
            s = a.spaces.active
            views.append(dict(screen=scr.name, clip_start=s.clip_start, clip_end=s.clip_end, use_auto_clip=bool(getattr(s, "use_auto_clip", False)),
                              lens=s.lens, persp=s.region_3d.view_perspective, view_distance=s.region_3d.view_distance))
R["file_views"] = views
body = bpy.data.objects["BIPED Light"]
MW = body.matrix_world
shoulder = MW @ Vector((0.195, 0, 1.415))
with bpy.data.libraries.load(os.path.join(WORK, "assets", "rig_parts.blend"), link=False) as (src, dst):
    dst.objects = ["Part Arm"]
tpl = rd.template_from(rd.definition_from_object(dst.objects[0]))
dg = bpy.context.evaluated_depsgraph_get()
W, H = 1500, 900

def ortho_rv3d(pivot, dist, clip_total, lens=50.0, sensor=36.0):
    fwd = Vector((0, 1, 0)); up = Vector((0, 0, 1)); right = fwd.cross(up)
    eye = pivot - fwd * dist
    view = Matrix((tuple(right) + (-right.dot(eye),), tuple(up) + (-up.dot(eye),), tuple(-fwd) + (fwd.dot(eye),), (0, 0, 0, 1)))
    scale = dist * sensor / lens                         # ortho_scale, as in BKE_camera_params_from_view3d
    r_, t_ = scale / 2, scale / 2 * H / W
    n, f = -clip_total / 2, clip_total / 2
    win = Matrix(((1 / r_, 0, 0, 0), (0, 1 / t_, 0, 0), (0, 0, -2 / (f - n), -(f + n) / (f - n)), (0, 0, 0, 1)))
    rv = types.SimpleNamespace(is_perspective=False, view_perspective='ORTHO', perspective_matrix=win @ view, view_matrix=view)
    return rv, eye

region = types.SimpleNamespace(width=W, height=H)
rows = {}
pivot = MW @ Vector((0, 0, 1.0))
for label, dist, clip_total in (("clip_end 1000 (Blender default)", 3.0, 1000.0), ("clip_end 100", 3.0, 100.0),
                                ("clip_end 40", 3.0, 40.0), ("auto clip, view distance 3 m (far_auto >= 300 m)", 3.0, 2 * 300.0),
                                ("auto clip, view distance 0.5 m (far_auto >= 50 m)", 0.5, 2 * 50.0)):
    rv, eye = ortho_rv3d(pivot, dist, clip_total)
    view = rd.RegionView(region, rv)
    # pixel of the shoulder for this ortho view
    p = rv.perspective_matrix @ shoulder.to_4d()
    xy = ((p.x / p.w + 1) * W / 2, (p.y / p.w + 1) * H / 2)
    o, d = view.ray_at(xy)
    r20 = placement.place_part(dg, view, xy, tpl)
    rbig = placement.place_part(dg, view, xy, tpl, max_dist=1.0e4)
    # the operator's own place() (what a drop in the window calls), with a stand-in self and context
    fake = types.SimpleNamespace(template=tpl, sockets=[])
    ctx = types.SimpleNamespace(window_manager=types.SimpleNamespace(bfa_rig_follow_limb=False), evaluated_depsgraph_get=lambda: dg)
    rop = rd.BFA_RIG_OT_drop_part.place(fake, ctx, view, xy)
    rows[label] = dict(operator_place_state=rop["state"],origin_behind_eye_m=(eye - o).dot(Vector((0, 1, 0))), origin_to_shoulder_m=(shoulder - o).length,
                       state_default_max_dist_20m=r20["state"], state_max_dist_10km=rbig["state"],
                       shoulder_err_mm_10km=(rbig["markers"]["shoulder"]["pos"] - shoulder).length * 1000 if rbig["markers"] else None)
R["ortho"] = rows
dump(out_path, R)
print("R6 file views", views)
for k, v in rows.items():
    print("  %-48s %s" % (k, {a: (round(b, 2) if isinstance(b, float) else b) for a, b in v.items()}))
