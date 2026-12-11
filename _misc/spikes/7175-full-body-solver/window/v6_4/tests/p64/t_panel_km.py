"""V64 (item 1): (1) the sidebar panel draws with the Right-click setting (recorded layout); (2) the real keymap the tool registered (headless: if the tool keymap exists in the key config) and the real classes are registered; (3) the property values / env. -- <out>"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "p61"))
import bpy, rv, ev61
OUT = sys.argv[sys.argv.index("--") + 1]; G = rv.init("steps", OUT); PW = G["PW"]; C = G["C"]; res = {}
wmp = bpy.context.window_manager.puppet_w5
res["default"] = wmp.right_click; res["items"] = [(i.identifier, i.name) for i in wmp.bl_rna.properties["right_click"].enum_items]
lay = ev61.FakeLayout(); PW.VIEW3D_PT_puppet_w5.draw(__import__("types").SimpleNamespace(layout=lay, _contacts_box=lambda *a: None), bpy.context)
props = [x for x in lay.log if x[0] == "prop"]; labs = [x for x in lay.log if x[0] == "label"]
res["panel_has_right_click_prop"] = any(p[2] == "right_click" for p in props); i = [k for k, x in enumerate(lay.log) if x[0] == "prop" and x[2] == "right_click"]
res["panel_label_before"] = lay.log[i[0] - 1] if i else None
res["registered"] = {n: hasattr(bpy.types, n) for n in ("PUPPET_OT_context_open", "PUPPET_OT_pie_open", "PUPPET_OT_pie_action", "PUPPET_MT_pie")}
res["operators_exist"] = {n: hasattr(bpy.ops.puppet, n) for n in ("context_open", "pie_open", "pie_action")}
kc = bpy.context.window_manager.keyconfigs; found = {}
for cfg in (kc.active, kc.default, kc.user, kc.addon):
    if cfg is None: continue
    for km in cfg.keymaps:
        if "uppet" in km.name:
            found.setdefault(cfg.name, {})[km.name] = [(it.idname, it.type, it.value) for it in km.keymap_items if it.type == 'RIGHTMOUSE']
res["real_tool_keymaps_with_RMB_items"] = found
res["keyconfig_names"] = [k.name for k in kc]; res["active_name"] = kc.active.name; res["n_keymaps_active"] = len(kc.active.keymaps); res["bforartists_keymaps_RMB"] = {}
for cfg in (kc.active,):
    for nm in ("Pose", "3D View", "3D View Generic", "Object Mode", "Window", "Screen"):
        km = cfg.keymaps.get(nm)
        if km: res["bforartists_keymaps_RMB"][nm] = [(it.idname, it.value, it.properties.get("name") if it.idname == "wm.call_menu" and it.properties else None, it.shift, it.ctrl, it.alt) for it in km.keymap_items if it.type == 'RIGHTMOUSE']
# the real operator poll through the real bpy.ops (background: no 3D area, so poll must be False and must not raise)
try: res["ops_poll_context_open_in_background"] = bool(bpy.ops.puppet.context_open.poll())
except Exception as e: res["ops_poll_context_open_in_background"] = "error " + repr(e)[:100]
# the popup draw callback itself, drawn into the recording layout
C.pie_joint = "mixamorig:LeftFoot"; rv.at(4); l2 = ev61.FakeLayout(); PW.draw_context_menu(l2, C, C.pie_joint); res["menu_rows"] = [(x[0], x[3] if x[0] == "operator" else (x[2] if x[0] == "label" else "")) for x in l2.log if x[0] in ("operator", "label", "separator")]
json.dump(res, open(os.path.join(OUT, "panel_km.json"), "w"), indent=1, default=str)
for k, v in res.items(): rv.log("PKM", k, json.dumps(v, default=str)[:600])
