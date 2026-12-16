"""Makes assets/rig_parts.blend: one armature object "Part Arm" marked as an asset (three marker bones).
Run headless: bforartists -b --factory-startup --python make_part_assets.py -- <out dir>"""
import bpy, os, sys, json, zlib, struct
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
out_dir = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(ROOT, "assets")
os.makedirs(out_dir, exist_ok=True)
# proportions: the light biped's left arm (reference joints), shoulder moved to the origin
SH, EL, WR = Vector((0.195, 0.0, 1.415)), Vector((0.470, 0.012, 1.410)), Vector((0.700, -0.003, 1.410))
MARK = {"shoulder": Vector(), "elbow": EL - SH, "wrist": WR - SH}
recipe_path = None
for cand in (os.path.join(ROOT, "..", "7179_arm_noscript", "code", "recipes", "arm.json"),
             os.path.join(ROOT, "..", "7179_arm_noscript", "src_from_engine_trial", "recipes", "arm.json")):
    if os.path.exists(cand):
        recipe_path = cand
        break
recipe = open(recipe_path).read() if recipe_path else "{}"
json.loads(recipe)


def write_png(path, size=128):
    """three dots and two lines, plain Python (no GPU)"""
    img = [[(40, 40, 46, 255)] * size for _ in range(size)]
    pts = [(20, 64), (64, 58), (108, 64)]

    def disc(cx, cy, r, col):
        for y in range(size):
            for x in range(size):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    img[y][x] = col
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        for i in range(201):
            t = i / 200
            disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 2, (210, 210, 210, 255))
    for p, col in zip(pts, ((255, 170, 40, 255), (120, 200, 255, 255), (120, 255, 160, 255))):
        disc(p[0], p[1], 8, col)
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in img)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    open(path, "wb").write(png)


bpy.ops.wm.read_factory_settings(use_empty=True)
png_path = os.path.join(out_dir, "part_arm_preview.png")
write_png(png_path)
arm = bpy.data.armatures.new("Part Arm")
obj = bpy.data.objects.new("Part Arm", arm)
bpy.context.scene.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
bpy.ops.object.mode_set(mode='EDIT')
names = ["shoulder", "elbow", "wrist"]
for i, n in enumerate(names):
    b = arm.edit_bones.new(n)
    nxt = MARK[names[i + 1]] - MARK[n] if i < 2 else MARK["wrist"] - MARK["elbow"]
    b.head = MARK[n]
    b.tail = MARK[n] + nxt.normalized() * 0.03        # 3 cm along the next segment; the wrist tail runs on along the forearm
bpy.ops.object.mode_set(mode='OBJECT')
obj["bfa_part_kind"] = "arm"
obj["bfa_part_markers"] = json.dumps(names)
obj["bfa_part_root"] = "shoulder"
obj["bfa_part_recipe"] = recipe
obj["bfa_part_max_thickness"] = 0.35        # a ray thicker than this (m) is doubtful: it runs along the limb
obj.asset_mark()
obj.asset_data.tags.new("bfa_rig_part")
obj.asset_data.description = "Arm part: three markers (shoulder, elbow, wrist). Drop it on a character to fit it inside the mesh."
with bpy.context.temp_override(id=obj):
    bpy.ops.ed.lib_id_load_custom_preview(filepath=png_path)
out = os.path.join(out_dir, "rig_parts.blend")
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("ASSET_MADE", out, "preview", obj.preview is not None, "recipe_chars", len(recipe), "recipe_src", "found" if recipe_path else "missing")
