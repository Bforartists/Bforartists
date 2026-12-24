"""Side by side pictures of several methods (issue #7356, bench version 2). Run through ../run.sh:

    sh ../run.sh <full path>/compare.py --results <dir> --methods a,b,c [--cases x,y] [--out <dir>/compare]

One column per method, one row per camera, same pose. Reads only the stored weights; never saves a rig file.
"""
import argparse
import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
from benchlib import cases as C, metrics as M, poses as PS, sheets as SH

# case -> (pose, bone whose weight is coloured). Few on purpose: only ten are looked at.
SHORT = {
    "body_male_realistic": ("stress_kick", "DEF-upper_arm.L"),
    "body_male_far8": ("stress_kick", "DEF-thigh.L"),
    "biped_light_far100": ("stress_crouch", "DEF-thigh.L"),
    "female_legs_touch": ("hip90", "DEF-thigh.L"),
    "heavy_arm_touch": ("arm_up90", "DEF-upper_arm.L"),
    "biped_heavy_dressed": ("stress_crouch", "DEF-thigh.L"),
    "biped_light_loose": ("spine_twist90", "DEF-spine.003"),
    "hand_closed": ("only_middle", "DEF-f_middle.01.L"),
    "hand_far8": ("stress_fist", "DEF-f_middle.01.L"),
    "wing_bird": ("stress_fold", "DEF-wing.01.L"),
}
HANDS = ("hand.L", "index.L", "middle.L", "ring.L", "pinky.L", "thumb.L")


def cameras(case):
    """(name, screen axes, faces) for every row of the sheet."""
    kind, bones = case["kind"], case["bones"]
    front = SH.view_axes(kind, bones)
    a = np.radians(70)
    spin = np.array(((np.cos(a), -np.sin(a), 0), (np.sin(a), np.cos(a), 0), (0, 0, 1)))
    frame = np.array(case["extra"].get("frame") or np.eye(3))
    if case["extra"].get("frame"):
        front = front @ frame.T
    side = front @ frame @ spin.T @ frame.T
    faces, home = [], []
    for p in case["pieces"]:
        base = len(home)
        faces += [[i + base for i in f] for f in p.faces]
        home += p.home.tolist()
    out = [("front", front, faces), ("side", side, faces)]
    names = case["part_names"]
    if kind == "biped" and "hand.L" in names:
        keep = {names.index(n) for n in HANDS if n in names}
        out.append(("left hand", front, [f for f in faces if all(home[i] in keep for i in f)]))
    return out


def load_weights(results, method, name):
    path = os.path.join(results, method, name + ".npz")
    note = ""
    info = os.path.join(results, method, name + ".json")
    if os.path.exists(info):
        r = json.load(open(info))
        reply = r.get("method_reply") or {}
        if reply.get("points_from_nearest_bone"):
            note = " [%d pts nearest bone]" % reply["points_from_nearest_bone"]
        if r.get("method_exception"):
            note += " [crashed]"
    if not os.path.exists(path):
        return None, " [no result]"
    z = np.load(path)
    return (z["vi"].astype(np.int64), z["bi"].astype(np.int64), z["w"].astype(np.float64)), note


def sheet(path, title, rows, faces_of_row, views):
    """rows: per camera a list of (label, view coordinates, colours). Each row is scaled to fill its cells.
    Whole body rows share one camera, so a body that moves or stays is seen. Hand rows share only the size:
    each hand is centred by itself, or one method that throws its hand away shrinks all the others."""
    made = []
    for row, faces, view in zip(rows, faces_of_row, views):
        used = sorted({i for f in faces for i in f})
        remap = {v: k for k, v in enumerate(used)}
        small = [[remap[i] for i in f] for f in faces]
        lows = [c[used].min(0) for _, c, _ in row]
        highs = [c[used].max(0) for _, c, _ in row]
        if view == "left hand":
            size = np.max([h - l for l, h in zip(lows, highs)], axis=0)
            centres = [(l + h) / 2 for l, h in zip(lows, highs)]
        else:
            lo, hi = np.min(lows, axis=0), np.max(highs, axis=0)
            size, centres = hi - lo, [(lo + hi) / 2] * len(row)
        k = min(1.0 / max(size[0], 1e-12), 1.15 / max(size[2], 1e-12))
        for (label, c, colours), centre in zip(row, centres):
            made.append((label, (c[used] - centre) * k, colours[used], small))
    render(path, title, made, len(rows[0]))


def render(path, title, tiles, cols):
    """Like sheets.render, but every tile brings its own faces."""
    scene = bpy.data.scenes.new("sheet")
    bpy.context.window.scene = scene
    cell_w, cell_h, text = 1.08, 1.30, 0.045
    rows = (len(tiles) + cols - 1) // cols
    total_w, total_h = cols * cell_w, rows * cell_h + 0.1

    def write(body, x, z, size):
        cu = bpy.data.curves.new("t", 'FONT')
        cu.body, cu.size, cu.align_x = body, size, 'CENTER'
        ob = bpy.data.objects.new("t", cu)
        ob.location, ob.rotation_euler = (x, -2.0, z), (np.pi / 2, 0, 0)
        scene.collection.objects.link(ob)

    write(title, total_w / 2, -0.06, text * 1.2)
    for k, (label, co, colours, faces) in enumerate(tiles):
        x, z = (k % cols + 0.5) * cell_w, -0.1 - (k // cols) * cell_h
        write(label, x, z - 0.05, text)
        me = SH._mesh("tile", co + (x, 0, z - 0.1 - 0.575), faces, colours)
        scene.collection.objects.link(bpy.data.objects.new("tile", me))
    cam = bpy.data.cameras.new("cam")
    cam.type, cam.ortho_scale = 'ORTHO', max(total_w, total_h)
    camob = bpy.data.objects.new("cam", cam)
    camob.location, camob.rotation_euler = (total_w / 2, -20, -total_h / 2), (np.pi / 2, 0, 0)
    scene.collection.objects.link(camob)
    scene.camera = camob
    world = bpy.data.worlds.new("w")
    world.color = (0.09, 0.09, 0.1)
    scene.world = world
    r = scene.render
    r.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'VERTEX'
    scene.display.render_aa = '5'
    scene.view_settings.view_transform = 'Standard'
    r.resolution_x, r.resolution_y = 1600, int(round(1600 * total_h / total_w))
    r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGB'
    r.image_settings.compression, r.dither_intensity = 90, 0.0
    r.filepath = path
    bpy.ops.render.render(write_still=True, scene=scene.name)


def one_case(a, name, methods):
    pose, bone = SHORT.get(name, ("rest", None))
    case = C.load(name)
    co = np.vstack([p.co for p in case["pieces"]])
    bones = case["bones"]
    names = [b["name"] for b in bones]
    frame = case["extra"].get("frame")
    mats = PS.transforms(bones, PS.poses_for(case["kind"])[pose], case["extra"].get("scale", 1.0), frame)
    views = cameras(case)
    grey_rows, bone_rows = [[] for _ in views], [[] for _ in views]
    for m in methods:
        weights, note = load_weights(a.results, m, name)
        if weights is None:
            posed, weighted, one = co, np.ones(len(co), bool), np.zeros(len(co))
            finger = one
        else:
            posed = PS.skin(co, weights, mats)
            w = M.dense(weights, len(co), len(bones))
            wn, weighted = M.normalised(w)
            one = wn[:, names.index(bone)] if bone else np.zeros(len(co))
            finger = wn[:, names.index("DEF-f_middle.01.L")] if "DEF-f_middle.01.L" in names else one
        grey = np.where(weighted[:, None], np.array(SH.GREY), np.array(SH.UNWEIGHTED))
        for i, (view, axes, _) in enumerate(views):
            placed = (posed - co.mean(0)) @ axes.T
            grey_rows[i].append(("%s, %s%s" % (m, view, note), placed, grey))
            shown = finger if view == "left hand" else one       # a hand says nothing about a thigh
            bone_rows[i].append(("%s, %s%s" % (m, view, note), placed, SH.heat(shown, weighted)))
    what_bone = "weight of %s%s" % (bone, " (hand row: DEF-f_middle.01.L)" if len(views) > 2 else "")
    for tag, rows, what in (("grey", grey_rows, "magenta = no weight"), ("bone", bone_rows, what_bone)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sheet(os.path.join(a.out, "%s__%s.png" % (name, tag)), "%s - pose %s - %s" % (name, pose, what),
              rows, [v[2] for v in views], [v[0] for v in views])
    print("COMPARE", name, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(os.environ.get("SKIN_WORK") or os.path.join(tempfile.gettempdir(), "skin_weights_7356"), "results"))
    ap.add_argument("--methods", required=True)
    ap.add_argument("--cases", default=",".join(SHORT))
    ap.add_argument("--out", default="")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    a.out = a.out or os.path.join(a.results, "compare")
    os.makedirs(a.out, exist_ok=True)
    for name in a.cases.split(","):
        one_case(a, name, a.methods.split(","))


main()
