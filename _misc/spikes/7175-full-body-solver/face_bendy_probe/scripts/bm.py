"""bendy-bone measures: straight-bone linear blend skin vs the evaluated (B-bone) mesh; vertex picking; skin drags through the kit's own functions."""
import numpy as np, bpy, math, time
import fb
from fb import C


def rest_vertices(mesh_ob):
    me = mesh_ob.data; a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); return a.reshape(-1, 3).astype(float)


def weights(mesh_ob, names):
    me = mesh_ob.data; W = np.zeros((len(me.vertices), len(names)), float); gi = {g.index: names.index(g.name) for g in mesh_ob.vertex_groups if g.name in names}
    for v in me.vertices:
        for g in v.groups:
            if g.group in gi: W[v.index, gi[g.group]] += g.weight
    ws = W.sum(1, keepdims=True); W = W / np.maximum(ws, 1e-9)   # the armature modifier normalises the weights of a vertex
    return W


def straight_lbs(mesh_ob, arm_ob, names):
    """world positions of the mesh vertices if every bone were straight (bbone_segments = 1), from the evaluated pose matrices"""
    dg = bpy.context.evaluated_depsgraph_get(); ae = arm_ob.evaluated_get(dg); Mw = np.array(ae.matrix_world); Mwi = np.linalg.inv(Mw); Mo = np.array(mesh_ob.matrix_world)
    X = rest_vertices(mesh_ob) @ Mo[:3, :3].T + Mo[:3, 3]; Xa = X @ Mwi[:3, :3].T + Mwi[:3, 3]; W = weights(mesh_ob, names); out = np.zeros_like(Xa)
    for k, n in enumerate(names):
        pb = ae.pose.bones[n]; B = np.array(pb.matrix) @ np.linalg.inv(np.array(arm_ob.data.bones[n].matrix_local)); Y = Xa @ B[:3, :3].T + B[:3, 3]; out += W[:, [k]] * Y
    return out @ Mw[:3, :3].T + Mw[:3, 3]


def evaluated_mesh(mesh_ob):
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh_ob.evaluated_get(dg); me = ev.data; a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a)
    Mo = np.array(mesh_ob.matrix_world); return a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]


def gap_mm(mesh_ob, arm_ob, names):
    d = np.linalg.norm(evaluated_mesh(mesh_ob) - straight_lbs(mesh_ob, arm_ob, names), axis=1) * 1e3; return d


def pick_vertex(mesh_ob, arm_ob, bone, frac=0.5, side=(0, -1, 0)):
    """vertex of the REST mesh at fraction frac along the bone, on the side given (default -Y, towards a front camera): returns index"""
    b = arm_ob.data.bones[bone]; Mw = np.array(arm_ob.matrix_world); h = Mw[:3, :3] @ np.array(b.head_local) + Mw[:3, 3]; t = Mw[:3, :3] @ np.array(b.tail_local) + Mw[:3, 3]
    c = h + (t - h) * frac; Mo = np.array(mesh_ob.matrix_world); X = rest_vertices(mesh_ob) @ Mo[:3, :3].T + Mo[:3, 3]
    s = np.array(side, float); sc = X @ s - (c @ s)    # distance towards the side
    dist = np.linalg.norm(X - (c + s * float(sc.max())), axis=1); return int(np.argmin(dist))


def skin_drag(vidx, mesh_ob, offset, n=24, mode="auto", view=(0, 1, 0), pins=(), pin_kind="PIN_LOC", dist_back=0.6):
    """a press on the SKIN at the vertex vidx (the ray comes from the front along `view` and hits the evaluated surface at that vertex), then a drag by offset (scene units) through
    the same kit functions the operator calls (skin_ray, plan_surface, begin_drag(surf=), Drag.surface_move). Returns results and the tracked vertex."""
    R = C.R; S = R.S; reset_needed = False
    view = np.asarray(view, float); view /= np.linalg.norm(view)
    P0 = evaluated_mesh(mesh_ob)[vidx]; org = P0 - view * dist_back
    hit = C.skin_ray(org, view)
    out = dict(vidx=int(vidx), hit_ok=hit is not None)
    if hit is None: return out
    Pj = C.joint_positions(); mode0 = mode; plan = fb.V57.plan_surface(S, Pj, hit["joint"], hit["hit"], mode0, grab_ok=True); j = plan["dj"]
    surf = dict(J=hit["joint"], hit=hit["hit"], view=view, eye=None, plan=plan, mode=mode0)
    s0 = fb.state(); ev0 = evaluated_mesh(mesh_ob)
    d = C.begin_drag(j, surf=surf); off_solver = R.to_world(d.offP[surf["J"]]); T0 = np.array(surf["hit"], float); off = np.asarray(offset, float)
    out.update(joint=S.names[hit["joint"]], plan=plan["kind"], dj=S.names[j], hit_dist_to_vertex_mm=float(np.linalg.norm(hit["hit"] - P0) * 1e3))
    for t in fb.smooth(n): d.surface_move(T0 + off * t + off_solver, mode)
    if d.pending or not d.is_tight: fb.rest(d)
    d.finish(False, bpy.context.scene.frame_current); C.end_drag()
    s1 = fb.state(); ev1 = evaluated_mesh(mesh_ob)
    # which vertex is "under the mouse": the vertex nearest to the hit point at press, offset hit - vertex kept
    vn = int(np.argmin(np.linalg.norm(ev0 - hit["hit"], axis=1))); expect = ev0[vn] + off
    out.update(track_vertex=vn, miss_mm=float(np.linalg.norm(ev1[vn] - expect) * 1e3), mesh_moved_mm=float(np.linalg.norm(ev1[vn] - ev0[vn]) * 1e3), asked_mm=float(np.linalg.norm(off) * 1e3),
               step_ms_med=float(np.median(d.times)), step_ms_p95=float(np.percentile(d.times, 95)), step_ms_max=float(max(d.times)), state0=s0, state1=s1, ev0=ev0, ev1=ev1)
    return out
