# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2: widths of the guide's words at the interface font, and the contrast of its colours in every shipped theme. run_bfa.sh - tests/r2_text.py"""
import os, sys, glob
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["RV_ADDON"])
import bpy, bfa_rigging
bfa_rigging.register()
from bfa_rigging import overlay
def lum(c):
    f = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])
def con(a, b):
    a, b = sorted((lum(a), lum(b))); return (b + 0.05) / (a + 0.05)
print("RES font", overlay.font(), "unit", overlay.unit(), "ui", overlay.ui())
for w in ("Rig 'Armature'", "1 asset waiting", "2 assets waiting  ·  Leg.L attached to Spine: hip L", "Leg.L: on no socket, will hang on the rig's root bone", "Step 3 of 4  ·  Click the joint it attaches at", "New asset 'Arm'", "Drag more, adjust, or Build"):
    print("RES width", w, round(overlay.width_of(w, overlay.font())))
for names in (("Build", "Cancel", "Remove"), ("Build 2", "Cancel All", "Remove"), ("Back", "Next", "Skip", "Less Bends", "More Bends", "Leave"), ("Back", "Next", "Skip", "Leave"), ("Back", "Save Asset", "Capture Picture", "Load Picture", "Leave"), ("Save Asset", "Test Drop", "Done", "Cancel")):
    ws = overlay.button_widths([dict(text=t) for t in names], True); print("RES buttons", names, ws, sum(ws))
d = os.path.join(bpy.utils.system_resource('SCRIPTS'), "presets", "interface_theme")
extra = os.path.join(bpy.utils.system_resource("SCRIPTS"), "addons_core", "bfa_default_addons", "Default_Extensions", "theme_*", "*.xml")
for f in [None] + sorted(glob.glob(d + "/*.xml") + glob.glob(extra)):
    if f:
        import _rna_xml as rna_xml
        from bl_operators.presets import ExecutePreset
        bpy.ops.preferences.reset_default_theme(); rna_xml.xml_file_run(bpy.context, f, bpy.types.USERPREF_MT_interface_theme_presets.preset_xml_map, secure_types=getattr(bpy.types.USERPREF_MT_interface_theme_presets, "preset_xml_secure_types", None))
    t = bpy.context.preferences.themes[0]; h = tuple(t.view_3d.space.header); w = t.user_interface.wcol_tool
    if len(h) == 4: h = tuple(a * h[3] + 0.2 * (1 - h[3]) for a in h[:3])
    i = tuple(w.inner); body = tuple(a * i[3] + b * (1 - i[3]) for a, b in zip(i[:3], h))
    print("RES props", [p.identifier for p in t.view_3d.space.bl_rna.properties]) if not f else None
    ht = getattr(t.view_3d.space, "header_text", None) or getattr(t.view_3d.space, "text", (0,0,0))
    print("RES theme", os.path.basename(f) if f else "default", "header", [round(c, 2) for c in t.view_3d.space.header], "| tool text on strip %.1f" % con(w.text, h), "header text on strip %.1f" % con(ht, h), "| caption on button %.1f" % con(w.text, body), "inner alpha", round(i[3], 2), "round", round(w.roundness, 2), "make colour", [round(c, 2) for c in overlay.make_colour()])
