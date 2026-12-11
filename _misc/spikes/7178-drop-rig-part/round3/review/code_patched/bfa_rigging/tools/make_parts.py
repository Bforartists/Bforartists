# SPDX-License-Identifier: GPL-2.0-or-later
"""Makes parts.blend (and part_arm_preview.png) of the add-on: one armature object "Part Arm" marked as an asset. The object is NOT linked into any scene or collection
(it lives as an asset only); its custom properties carry the part: kind, variants and the recipes of the variants.
Run headless: bforartists -b --factory-startup --python make_parts.py [-- <out dir>]   (default: the add-on folder)"""
import bpy, os, sys, json, zlib, struct
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
_a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out_dir = _a[0] if _a else ROOT
os.makedirs(out_dir, exist_ok=True)
VARIANTS = [dict(id="arm", label="Arm (two-bone IK)"), dict(id="chain2", label="Chain, two elbows"), dict(id="chain3", label="Chain, three elbows")]
recipes = {v["id"]: json.load(open(os.path.join(ROOT, "recipes", v["id"] + ".json"))) for v in VARIANTS}


def write_png(path, size=128):
    """a limb with a ring at each end and two joints, plain Python (no GPU)"""
    img = [[(40, 40, 46, 255)] * size for _ in range(size)]

    def disc(cx, cy, r, col):
        for y in range(size):
            for x in range(size):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    img[y][x] = col
    pts = [(18, 40), (52, 66), (88, 58), (112, 92)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        for i in range(201):
            t = i / 200
            disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 5, (70, 80, 90, 255))
            disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 2, (210, 210, 210, 255))
    for p, col in zip(pts, ((255, 210, 50, 255), (120, 200, 255, 255), (120, 200, 255, 255), (120, 255, 160, 255))):
        disc(p[0], p[1], 7, col)
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in img)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


bpy.ops.wm.read_factory_settings(use_empty=True)
png_path = os.path.join(out_dir, "part_arm_preview.png")
write_png(png_path)
arm = bpy.data.armatures.new("Part Arm")
obj = bpy.data.objects.new("Part Arm", arm)          # never linked into a scene
obj["bfa_part_kind"] = "limb"
obj["bfa_part_variants"] = json.dumps(VARIANTS)
obj["bfa_part_default"] = "arm"
obj["bfa_part_plug"] = "limb_root,digit_root"      # a limb root, or a wrist (a chain on a hand)
obj["bfa_part_recipes"] = json.dumps(recipes)
obj.asset_mark()
obj.asset_data.tags.new("bfa_rig_part")
obj.asset_data.description = "Limb part with variants: arm (two-bone IK), chain with two elbows, chain with three elbows. Drag it onto a socket or a limb; the wheel changes the variant."
with bpy.context.temp_override(id=obj):
    bpy.ops.ed.lib_id_load_custom_preview(filepath=png_path)
out = os.path.join(out_dir, "parts.blend")
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("ASSET_MADE", out, "preview", obj.preview is not None, "recipes", list(recipes), "in_scene", [o.name for o in bpy.context.scene.objects], "users_collection", len(obj.users_collection))
