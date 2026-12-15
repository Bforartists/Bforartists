# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check a .blend written by test_out_of_date.py (background run):
  bforartists.exe -b D:\\bfa_wt\\paint-spike\\tmp\\proto\\ood_saved_<byte|float>.blend --factory-startup --python verify_saved.py -- <byte|float>
 * the stack reloads identical (names, order, flags, opacity, blend, transform, active);
 * layer pixels and the stored flat equal what was in memory at save time (flat equals the reference blend);
 * layer images are dot-prefixed, the flat is not; pickers: what the image drop-downs list (rule of
   interface_template_id.cc) is only the flat; layer images survive an orphan purge and a second save/load."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcommon as P
from pcommon import *
kind = sys.argv[sys.argv.index("--") + 1]
P.FLT = kind == "float"
T = Test("verify_saved_" + kind)
T.name = "verify_saved_" + kind
npz = np.load(os.path.join(TMP, "ood_saved_%s.npz" % kind))
exp_stack = json.load(open(os.path.join(TMP, "ood_saved_%s.json" % kind)))
flat = bpy.data.images["flat"]
d = describe(flat)
T.check("stack reloads identical", json.loads(json.dumps(d)) == exp_stack, "" if json.loads(json.dumps(d)) == exp_stack else (d, exp_stack))
ok = True
for i, t in enumerate(d["layers"]):
    a, b = pix(bpy.data.images[t[0]]), npz["L%d" % i]
    n = int((a != b).any(axis=2).sum())
    ok &= n == 0
    T.check("layer %d (%s) pixels identical after reload" % (i, t[1]), n == 0, "%d px differ" % n)
n, m = ref_diff(pix(flat), npz["ref"])
T.check("stored flat equals the reference blend of the stack at save time", n == 0, "%d px off, max %.5f" % (n, m))
T.check("layer image names are dot-prefixed", all(t[0].startswith(".flat.") for t in d["layers"]), [t[0] for t in d["layers"]])
T.check("flat name is not dot-prefixed", not flat.name.startswith("."))
T.check("flat has a fake user (else it would not be saved)", flat.use_fake_user)
T.check("layer images are packed (pixels live in the file)", all(bpy.data.images[t[0]].has_data and len(bpy.data.images[t[0]].packed_files) > 0 for t in d["layers"]), [(t[0], bpy.data.images[t[0]].source, len(bpy.data.images[t[0]].packed_files)) for t in d["layers"]])
T.check("the flat is packed too", len(flat.packed_files) > 0, len(flat.packed_files))
# pickers (OPTIONS.md, option B)
hide = not bpy.context.preferences.show_hidden_ids
listed = [im.name for im in bpy.data.images if not (hide and im.name.startswith("."))]
T.check("preference 'show hidden IDs' is off by default", hide)
T.check("an image picker (template_ID rule) lists the flat and no layer image", "flat" in listed and not any(n.startswith(".") for n in listed), listed)
T.check("bpy.data.images (Python, Outliner Blender File) still lists the layer images", sum(1 for im in bpy.data.images if im.name.startswith(".flat.")) == len(d["layers"]))
src = open(r"D:\bfa_wt\paint-spike\src\source\blender\editors\interface\templates\interface_template_id.cc", encoding="utf-8").read()
T.check("C++ picker code still has the dot rule (USER_HIDE_DOT_DATABLOCK)", "USER_HIDE_DOT_DATABLOCK" in src)
try:
    bpy.ops.outliner.orphans_purge(do_recursive=True)
except Exception as e:
    T.log("purge raised", e)
T.check("layer images survive an orphan purge (held by the stack)", all(bpy.data.images.get(t[0]) for t in d["layers"]))
p = os.path.join(TMP, "verify_resaved_%s.blend" % kind)
bpy.ops.wm.save_as_mainfile(filepath=p)
bpy.ops.wm.open_mainfile(filepath=p)
d2 = json.loads(json.dumps(describe(bpy.data.images["flat"])))
T.check("a second save and load keeps the stack", d2 == exp_stack, "" if d2 == exp_stack else (d2, exp_stack))
T.done()
