#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Check that a file looks the same in Bforartists and in plain Blender (#7174).

Our animation and rigging tools promise that a finished file is ordinary Blender data. This tool
opens the same .blend in both programs, without our add-ons and with scripts in the file switched
off, and compares two things on every frame asked for:

- The shape: every vertex of every rendered mesh, after bones, constraints and modifiers.
- The picture: the same frame rendered with Cycles on the CPU with a fixed seed.

The shape is the strict test and says how far off a mesh is, in millimetres. The picture also
catches materials, lights and the camera. Playback speed is not compared.

Usage (both programs should be builds of the same Blender version):
    python tools/utils/bforartists_vanilla_render_check.py file.blend --frames 1 12 24 \
        --bforartists <bforartists executable> --blender <blender executable> --output <folder>

`--setup script.py` runs a script in Bforartists only, before the first frame. Use it to switch on a
speed-up or a live tool (a cache, the puppet's live holds), so the check compares the live result
in Bforartists with what plain Blender shows from the saved file.

Exit code: 0 when everything matches, 1 when something differs, 2 when a program could not run.
The .blend is never saved.
"""

__all__ = (
    "main",
)

import argparse
import json
import os
import subprocess
import sys
import tempfile


# -----------------------------------------------------------------------------
# Inside Bforartists or Blender

def worker_render(job):
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector

    scene = bpy.context.scene
    if job["setup"]:
        with open(job["setup"], encoding="utf-8") as fh:
            exec(compile(fh.read(), job["setup"], 'exec'), {"__name__": "__main__", "__file__": job["setup"]})

    def shapes():
        depsgraph = bpy.context.evaluated_depsgraph_get()
        result = {}
        for inst in depsgraph.object_instances:
            ob = inst.object
            if ob.type != 'MESH' or ob.hide_render:
                continue
            mesh = ob.data
            co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.vertices.foreach_get("co", co)
            mat = np.array(inst.matrix_world, dtype=np.float64)
            # Instances share a name, the number keeps them apart. The order is the same in both programs.
            key = "{:s}#{:d}".format(ob.name, sum(k.rpartition("#")[0] == ob.name for k in result))
            result[key] = co.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
        return result

    render = scene.render
    render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = job["samples"]
    scene.cycles.seed = 0
    scene.cycles.use_animated_seed = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    render.resolution_x, render.resolution_y, render.resolution_percentage = job["size"], job["size"], 100
    render.use_compositing = False
    render.use_sequencer = False
    render.image_settings.file_format = 'PNG'
    render.image_settings.color_mode = 'RGB'

    info = {"version": bpy.app.version_string, "objects": 0}
    for frame in job["frames"]:
        scene.frame_set(frame)
        found = shapes()
        info["objects"] = len(found)
        if not found:
            raise RuntimeError("no rendered mesh on frame {:d}".format(frame))
        if scene.camera is None:
            # Test files often have no camera. The first program frames the meshes, the second reuses that view.
            if job["camera"] is None:
                co = np.concatenate(list(found.values()))
                center = Vector((co.min(axis=0) + co.max(axis=0)) / 2)
                radius = float(np.linalg.norm(co - np.array(center), axis=1).max()) or 1.0
                rotation = Vector((-0.5, 1.0, -0.35)).to_track_quat('-Z', 'Y')
                distance = radius * 3.2
                matrix = Matrix.LocRotScale(center + rotation @ Vector((0, 0, distance)), rotation, None)
                job["camera"] = {"matrix": [list(row) for row in matrix], "distance": distance}
            data = bpy.data.cameras.new("render_check")
            data.clip_start, data.clip_end = job["camera"]["distance"] * 0.01, job["camera"]["distance"] * 10
            scene.camera = bpy.data.objects.new("render_check", data)
            scene.collection.objects.link(scene.camera)
            scene.camera.matrix_world = Matrix(job["camera"]["matrix"])
            sun = bpy.data.objects.new("render_check_sun", bpy.data.lights.new("render_check_sun", 'SUN'))
            sun.data.energy = 3.0
            scene.collection.objects.link(sun)
            sun.matrix_world = scene.camera.matrix_world
        np.savez_compressed("{:s}_{:04d}.npz".format(job["prefix"], frame), **found)
        render.filepath = "{:s}_{:04d}.png".format(job["prefix"], frame)
        bpy.ops.render.render(write_still=True)
    info["camera"] = job["camera"]
    return info


def worker_compare(job):
    # Runs inside Bforartists because it always has numpy and an image reader.
    import bpy
    import numpy as np

    def pixels(path):
        image = bpy.data.images.load(path)
        image.colorspace_settings.name = 'Non-Color'
        px = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(px)
        return px.reshape(image.size[1], image.size[0], -1)[:, :, :3]

    rows = []
    for frame in job["frames"]:
        a, b = (np.load("{:s}_{:04d}.npz".format(p, frame)) for p in job["prefixes"])
        row = {"frame": frame, "shape_mm": 0.0, "worst_object": "", "missing": sorted(set(a.files) ^ set(b.files))}
        for name in set(a.files) & set(b.files):
            if a[name].shape != b[name].shape:
                row["missing"].append(name + " (vertex count)")
                continue
            if not len(a[name]):
                continue
            mm = float(np.linalg.norm(a[name] - b[name], axis=1).max()) * 1000.0
            if not mm <= row["shape_mm"]:  # Also catches NaN.
                row["shape_mm"], row["worst_object"] = mm, name
        pa, pb = (pixels("{:s}_{:04d}.png".format(p, frame)) for p in job["prefixes"])
        diff = np.abs(pa - pb).max(axis=2)
        row["pixels_percent"] = float((diff > job["pixel_tolerance"]).mean() * 100.0)
        row["pixel_worst"] = float(diff.max())
        # A picture of one flat colour proves nothing.
        row["empty"] = bool(np.ptp(pa.reshape(-1, 3), axis=0).max() < 0.01)
        if row["pixels_percent"] > 0.0:
            out = np.ones((*diff.shape, 4), dtype=np.float32)
            out[:, :, :3] = np.clip(diff * 10.0, 0.0, 1.0)[:, :, None]
            image = bpy.data.images.new("difference", diff.shape[1], diff.shape[0])
            image.pixels.foreach_set(out.ravel())
            image.file_format = 'PNG'
            image.filepath_raw = "{:s}_{:04d}.png".format(job["difference"], frame)
            image.save()
        rows.append(row)
    return {"rows": rows}


def worker():
    job_path = sys.argv[sys.argv.index("--") + 2]
    with open(job_path, encoding="utf-8") as fh:
        job = json.load(fh)
    result = {"render": worker_render, "compare": worker_compare}[job["do"]](job)
    with open(job_path + ".result", "w", encoding="utf-8") as fh:
        json.dump(result, fh)


# -----------------------------------------------------------------------------
# Command line

def run(executable, blend, job, output, name):
    path = os.path.join(output, name + ".json")
    if os.path.exists(path + ".result"):
        os.remove(path + ".result")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(job, fh)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as user_dir:
        # Own settings folder: no user add-ons, and the user's settings are never touched.
        env = {**os.environ, "BLENDER_USER_RESOURCES": user_dir, "PYTHONDONTWRITEBYTECODE": "1"}
        cmd = [executable, "-b", "--factory-startup", "-Y", "--python-exit-code", "1"]
        cmd += ([blend] if blend else []) + ["--python", os.path.abspath(__file__), "--", "--worker", path]
        with open(os.path.join(output, name + ".log"), "w", encoding="utf-8") as log:
            code = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT).returncode
    if code != 0 or not os.path.exists(path + ".result"):
        print("ERROR: {:s} stopped with code {:d}, see {:s}.log".format(name, code, os.path.join(output, name)))
        sys.exit(2)
    with open(path + ".result", encoding="utf-8") as fh:
        return json.load(fh)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("blend", help="The file to check")
    parser.add_argument("--bforartists", required=True, help="Bforartists executable")
    parser.add_argument("--blender", required=True, help="Plain Blender executable of the same version")
    parser.add_argument("--blender-blend", help="Other file for plain Blender, for example an exported copy")
    parser.add_argument("--frames", type=int, nargs="+", default=[1], help="Frames to compare")
    parser.add_argument("--setup", help="Python script run in Bforartists only, before the first frame")
    parser.add_argument("--output", required=True, help="Folder for the pictures and logs")
    parser.add_argument("--shape-tolerance", type=float, default=0.1, help="Largest vertex distance in mm")
    parser.add_argument("--pixel-tolerance", type=float, default=0.02, help="Colour difference a pixel may have, 0 to 1")
    parser.add_argument("--pixels", type=float, default=0.1, help="Percent of pixels that may differ more than that")
    parser.add_argument("--size", type=int, default=480, help="Picture size")
    parser.add_argument("--samples", type=int, default=16, help="Cycles samples")
    args = parser.parse_args()

    output = os.path.abspath(args.output)
    os.makedirs(output, exist_ok=True)
    blend = os.path.abspath(args.blend)
    job = {
        "do": "render", "frames": args.frames, "size": args.size, "samples": args.samples, "camera": None,
        "setup": os.path.abspath(args.setup) if args.setup else None, "prefix": os.path.join(output, "bforartists"),
    }
    ours = run(args.bforartists, blend, job, output, "bforartists")
    job.update(setup=None, camera=ours["camera"], prefix=os.path.join(output, "blender"))
    other_blend = os.path.abspath(args.blender_blend) if args.blender_blend else blend
    theirs = run(args.blender, other_blend, job, output, "blender")
    result = run(args.bforartists, None, {
        "do": "compare", "frames": args.frames, "pixel_tolerance": args.pixel_tolerance,
        "prefixes": [os.path.join(output, "bforartists"), os.path.join(output, "blender")],
        "difference": os.path.join(output, "difference"),
    }, output, "compare")

    print("Bforartists on Blender {:s}, plain Blender {:s}, {:d} meshes".format(
        ours["version"], theirs["version"], ours["objects"]))
    if ours["version"].split(".")[:2] != theirs["version"].split(".")[:2]:
        print("WARNING: different Blender versions, differences can come from Blender itself")
    failed = False
    for row in result["rows"]:
        why = []
        if row["missing"]:
            why.append("meshes do not match: " + ", ".join(row["missing"][:5]))
        if not row["shape_mm"] <= args.shape_tolerance:
            why.append("shape differs on " + row["worst_object"])
        if row["pixels_percent"] > args.pixels:
            why.append("picture differs")
        if row["empty"]:
            why.append("the picture is empty, check the camera")
        failed |= bool(why)
        print("{:s}  frame {:4d}  shape {:8.4f} mm  pixels {:6.2f} %  {:s}".format(
            "FAIL" if why else "ok  ", row["frame"], row["shape_mm"], row["pixels_percent"], "; ".join(why)))
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    if "--" in sys.argv and "--worker" in sys.argv:
        worker()
    else:
        sys.exit(main())
