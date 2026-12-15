# SPDX-License-Identifier: GPL-2.0-or-later
"""Makes parts.blend (and the three tile pictures) of the add-on: three armature objects, "Part Arm", "Part Spine" and "Part Leg", each marked as an asset. The object is NOT linked into any scene or collection
(it lives as an asset only); one custom property carries the part contract (#7324: bfa_rigging_part, built by contract.recipe_contract from the recipes).
Run headless: bforartists -b --factory-startup --python make_parts.py [-- <out dir>]   (default: the add-on folder)"""
import bpy, os, sys, json, zlib, struct
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(os.path.dirname(HERE), "bfa_rigging")      # the add-on folder: this script lives outside it, next to it
sys.path.insert(0, os.path.dirname(ROOT))
import bfa_rigging.contract as contract
_a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out_dir = _a[0] if _a else ROOT
os.makedirs(out_dir, exist_ok=True)
PARTS = [
    dict(name="Part Arm", file="part_arm_preview.png", kind="limb", default="arm", plug="limb_root,digit_root",
         variants=[dict(id="arm", label="Arm (two-bone IK)"), dict(id="chain2", label="Chain, two elbows"), dict(id="chain3", label="Chain, three elbows")],
         desc="Limb part with variants: arm (two-bone IK), chain with two elbows, chain with three elbows. Drag it onto a socket or a limb; the wheel changes the variant."),
    dict(name="Part Spine", file="part_spine_preview.png", kind="trunk", default="spine", plug="",
         variants=[dict(id="spine", label="Spine")],
         desc="Spine: hips, two spine bones and a chest, with sockets at the shoulders, the hips and the neck. Drag it onto the torso of a mesh."),
    dict(name="Part Leg", file="part_leg_preview.png", kind="limb", default="leg", plug="leg_root",
         variants=[dict(id="leg", label="Leg (two-bone IK, foot roll)")],
         desc="Leg: thigh, shin, foot with a two-bone IK and a foot roll. Drag it onto a leg or onto a hip socket."),
]


def write_png(path, kind, size=128):
    """one tile picture per part, drawn in plain Python (no GPU): arm = a limb with two joints and a ring at each end; spine = a vertical chain with
    rings at the shoulders, the hips and the neck; leg = hip, knee, ankle and a foot"""
    img = [[(40, 40, 46, 255)] * size for _ in range(size)]

    def disc(cx, cy, r, col):
        for y in range(size):
            for x in range(size):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    img[y][x] = col

    def ring(cx, cy, r, col, w=2.2):
        for y in range(size):
            for x in range(size):
                d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                if abs(d - r) <= w / 2:
                    img[y][x] = col

    def seg(pts, rr, col_a, col_b):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            for i in range(201):
                t = i / 200
                disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rr, col_a)
                disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rr * 0.4, col_b)
    BONE, CORE = (70, 80, 90, 255), (210, 210, 210, 255)
    if kind == "arm":
        pts = [(18, 40), (52, 66), (88, 58), (112, 92)]
        seg(pts, 5, BONE, CORE)
        for p, col in zip(pts, ((255, 210, 50, 255), (120, 200, 255, 255), (120, 200, 255, 255), (120, 255, 160, 255))):
            disc(p[0], p[1], 7, col)
    elif kind == "spine":
        pts = [(64, 108), (64, 82), (64, 56), (64, 28)]
        seg(pts, 5, BONE, CORE)
        for p in pts:
            disc(p[0], p[1], 6, (120, 200, 255, 255))
        disc(64, 108, 8, (255, 210, 50, 255))
        for (x, y) in ((32, 36), (96, 36)):          # shoulder sockets
            ring(x, y, 8, (140, 220, 255, 255))
        for (x, y) in ((46, 104), (82, 104)):         # hip sockets
            ring(x, y, 7, (140, 220, 255, 255))
        ring(64, 14, 7, (140, 220, 255, 255))         # neck socket
    else:
        pts = [(58, 14), (62, 54), (60, 92)]
        seg(pts, 5, BONE, CORE)
        seg([(60, 92), (98, 108)], 5, BONE, CORE)     # the foot
        for p, col in zip(pts + [(98, 108)], ((255, 210, 50, 255), (120, 200, 255, 255), (120, 200, 255, 255), (120, 255, 160, 255))):
            disc(p[0], p[1], 7, col)
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in img)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


bpy.ops.wm.read_factory_settings(use_empty=True)
made = []
for P in PARTS:
    png_path = os.path.join(out_dir, P["file"])
    write_png(png_path, {"Part Arm": "arm", "Part Spine": "spine", "Part Leg": "leg"}[P["name"]])
    recipes = {v["id"]: json.load(open(os.path.join(ROOT, "recipes", v["id"] + ".json"))) for v in P["variants"]}
    arm = bpy.data.armatures.new(P["name"])
    obj = bpy.data.objects.new(P["name"], arm)          # never linked into a scene
    c = contract.recipe_contract(P["name"], P["kind"], P["variants"], recipes, default=P["default"], plug=P["plug"], tile=P["file"], description=P["desc"])
    contract.write(obj, c)                              # the contract is the only data of the part the drop, the guesses and the adjust mode read
    obj.asset_mark()
    obj.asset_data.tags.new("bfa_rig_part")
    obj.asset_data.description = P["desc"]
    with bpy.context.temp_override(id=obj):
        bpy.ops.ed.lib_id_load_custom_preview(filepath=png_path)
    made.append((P["name"], obj.preview is not None, list(recipes)))
out = os.path.join(out_dir, "parts.blend")
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("ASSET_MADE", out, made, "in_scene", [o.name for o in bpy.context.scene.objects])
