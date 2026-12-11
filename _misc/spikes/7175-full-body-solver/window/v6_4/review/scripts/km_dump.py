# RV64: dump the RIGHTMOUSE items of the real key configuration (headless)
import bpy, json, sys
wm = bpy.context.window_manager; kcs = wm.keyconfigs
# RV64: -b does not run keyconfig_init (wm.cc: WM_keyconfig_reload skips G.background); run what a window runs at start: the "Blender" preset (BFA keymap_data) and the active one from the prefs
print("active_keyconfig pref:", bpy.context.preferences.keymap.active_keyconfig)
WHICH = sys.argv[sys.argv.index("--") + 2] if len(sys.argv) > sys.argv.index("--") + 2 else "init"
if WHICH == "init": bpy.utils.keyconfig_init()
else: bpy.utils.keyconfig_set(bpy.utils.preset_find(WHICH, "keyconfig"))
out = dict(pref_active=bpy.context.preferences.keymap.active_keyconfig, which=WHICH, active=kcs.active.name if kcs.active else None, default=kcs.default.name, n_default=len(kcs.default.keymaps), names=[k.name for k in kcs],
           prefs_select_mouse=getattr(bpy.context.preferences.inputs, "select_mouse", None) if hasattr(bpy.context.preferences.inputs, "select_mouse") else None,
           drag_threshold_mouse=bpy.context.preferences.inputs.drag_threshold_mouse, drag_threshold=bpy.context.preferences.inputs.drag_threshold, drag_threshold_tablet=bpy.context.preferences.inputs.drag_threshold_tablet)
try:
    kp = kcs.active.preferences
    out["kc_prefs"] = {p: str(getattr(kp, p)) for p in kp.bl_rna.properties.keys() if p != "rna_type"} if kp else None
except Exception as e: out["kc_prefs_err"] = repr(e)
rows = []
for kcname in ("active", "default", "user", "addon"):
    kc = getattr(kcs, kcname)
    if kc is None: continue
    for km in kc.keymaps:
        for kmi in km.keymap_items:
            if kmi.type == 'RIGHTMOUSE':
                rows.append(dict(kc=kcname, km=km.name, space=km.space_type, region=km.region_type, modal=km.is_modal, idname=kmi.idname, value=kmi.value,
                                 any=kmi.any, shift=kmi.shift, ctrl=kmi.ctrl, alt=kmi.alt, oskey=kmi.oskey, keymod=kmi.key_modifier, active=kmi.active,
                                 props={k: str(getattr(kmi.properties, k)) for k in (kmi.properties.bl_rna.properties.keys() if kmi.properties else []) if k not in ("rna_type",)} if kmi.properties else {}))
out["rmb"] = rows
json.dump(out, open(sys.argv[sys.argv.index("--") + 1], "w"), indent=1)
print("dumped", len(rows))
