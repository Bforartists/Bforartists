# What it is: "With Volume Weights", the merged candidate (issue #7356): heat balance in cubes with thick bone
#   cores and surface walls, plus the joint ring, cut, protect and the clothes copy.
# Must never: derive weights, falloffs or wall positions from distances through the cubes, change geometry,
#   transforms or selection, switch envelope deformation on, or save files.
"""compute_weights(mesh_obj, arm_obj, options=None) -> dict

Fixed default settings (from the reviews): solid_rule "centre", core 0.5, tie 100, surface_walls on,
skeleton_walls off, wall_eps 0.02, orient on, gate / overlap off, spheres off.

Controls, all unused by default:
  ring        the bone envelope radius at a joint sets the blend width there
  radii       "marked" (7356-review, default): only a ring that the ring drag stored on its bone counts (custom
              property controls.MARK, a factor on the measured size); every other radius is ignored;
              "auto": a radius that is neither a Blender default nor the measured one counts as set by hand;
              "measure": measure again and overwrite; "keep": use the bone's radius as it is
  write_radii write the measured radii to the bones, so that the rings can be seen and dragged
  cut         vertex group "weights_cut"; cut_seams: mesh seams cut too; cut_depth: None = through the body
  protect     vertex group "weights_protect"; protect_depth: 0 = the skin only
  clothes     names of objects that get a copy of the weights of the skin below (default: one body with it)
  crossing_check  warn where surfaces of different parts cross (no wall can form there)

Without cut, protect or a changed ring, the weights come from volume_heat.compute_weights alone.
"session": True forces the controls path (for tests).
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controls
import vh_crossing
import vh_marks
import volume_heat

DEFAULTS = dict(volume_heat.DEFAULTS, solid_rule="centre", core=0.5, tie=100.0, surface_walls=True,
                skeleton_walls=False, wall_eps=0.02, orient=True, gate=0, overlap=0.0,
                ring=True, radii="marked", write_radii=True, ring_scale=1.0, cut=True, cut_depth=None,
                cut_seams=False, protect=True, protect_depth=0.5, clothes=(), crossing_check=True, session=False)


def crossing_report(meshes, arm, o):
    am = np.array(arm.matrix_world, np.float64)
    bones = [b for b in arm.data.bones if b.use_deform]
    points, _, tris, _ = volume_heat.collect(meshes)
    centre = (points.min(0) + points.max(0)) / 2

    def place(v):
        return am[:3, :3] @ np.array(v) + am[:3, 3] - centre
    segments = [(place(b.head_local), place(b.tail_local)) for b in bones]
    return vh_crossing.find(points - centre, tris, bones, segments, place)


def warnings_from(reply, rings, o):
    out = []
    walls = reply.get("walls") or {}
    if walls.get("lines_not_trusted"):
        out.append("%d grid lines went through holes or bad faces: no wall was made along them"
                   % walls["lines_not_trusted"])
    cross = reply.get("crossing")
    if cross and cross["places"]:
        out.append("surfaces of different parts cross in %d places (near %s): no wall can form there, "
                   "check those weights" % (cross["places"], ", ".join("%s / %s" % (a, b) for a, b, _ in cross["near"])))
    if rings and rings.kept:
        out.append("%d joint rings differ from the measured size and are used as set (first: %s); "
                   "radii = measure resets them" % (len(rings.kept), rings.kept[0]))
    return out


def compute_weights(mesh_obj, arm_obj, options=None):
    start = time.perf_counter()
    o = dict(DEFAULTS)
    o.update(options or {})
    meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    bones = [b for b in arm_obj.data.bones if b.use_deform]
    cloth = [m for m in meshes if m.name in set(o["clothes"])]
    skin = [m for m in meshes if m not in cloth]
    if not bones or not skin or not any(len(m.data.polygons) for m in skin):
        return {"ok": False, "seconds": 0.0, "message": "no deform bones or no mesh with faces", "warnings": []}
    core_options = {k: o[k] for k in volume_heat.DEFAULTS}

    t = time.perf_counter()
    rings = controls.Rings(skin, arm_obj, o) if o["ring"] else None
    if rings:
        rings.write_measured()
    ring_seconds = time.perf_counter() - t

    marks = (o["cut"] and (o["cut_seams"] or vh_marks.marked_points(skin, vh_marks.CUT).any())) \
        or (o["protect"] and vh_marks.marked_points(skin, vh_marks.PROTECT).any())
    if o["session"] or marks or (rings and rings.changed()):
        s = controls.Session(skin, arm_obj, o, rings)
        w = s.weights()
        s.write(w)
        names = s.names
        lost = int((w.sum(1) < 1e-4).sum())        # Blender divides by the sum, so a small sum still deforms
        reply = {"ok": lost == 0 and s.residual < o["tol"], "path": "controls", "points": len(s.points),
                 "bones": len(names), "cubes": int(s.cubes.n), "cube_size": s.h, "walls": s.wall_info,
                 "points_without_weight": lost, "points_from_nearest_cube": int(s.stencil.lost),
                 "cut_links": s.cut_count, "protected_points": int(s.protected.sum()),
                 "stage_seconds": {k: round(v, 3) for k, v in s.times.items()}}
        warnings = list(s.warnings)
    else:
        reply = volume_heat.compute_weights(skin, arm_obj, dict(core_options, keep=bool(cloth) or o["keep"]))
        reply["path"] = "core"
        reply["cut_links"] = reply["protected_points"] = 0
        warnings = []
        data = reply.pop("_data", None) if not o["keep"] else reply.get("_data")
        if cloth:
            w, names = data["weights"], data["names"]
    if cloth:
        import vh_clothes
        vh_clothes.copy_from_skin(cloth, skin, arm_obj, names, w, controls.read_groups)

    reply["joints"] = len(rings.joints) if rings else 0
    reply["rings_kept"] = len(rings.kept) if rings else 0
    reply["rings_kept_names"] = rings.kept[:20] if rings else []
    reply["radius_disagreements"] = rings.disagreements if rings else []
    t = time.perf_counter()
    reply["crossing"] = crossing_report(skin, arm_obj, o) if o["crossing_check"] else None
    reply["crossing_seconds"] = time.perf_counter() - t
    reply["ring_measure_seconds"] = ring_seconds
    reply["warnings"] = warnings + warnings_from(reply, rings, o)
    reply["seconds"] = time.perf_counter() - start
    reply["message"] = "%d points, %d bones, %d cubes, %.2f s, %d warnings" % (
        reply.get("points", 0), len(bones), reply.get("cubes", 0), reply["seconds"], len(reply["warnings"]))
    return reply
