"""RV65 (finding 11): where the display settings live. -- <out> <phase 1|2> <blend to save / read>   env PUPPET_CODE
phase 1: register, change the settings, Save As <blend>, change them again, re-open <blend> in the same session (File > Open / Revert keeps the window manager?)
phase 2 (a new process): open <blend>, register, read them (does a restart keep them?). Also: the panel poll in other cases, and the panel draw with a recording layout."""
import sys, os, json, types
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/p65"))
import bpy, rv65 as rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, PH, BL = A[0], A[1], A[2]; RES = {}
NAMES = ("show_overlay", "gizmo_opacity", "show_skeleton", "highlight_sections", "tint_strength", "fade_in_ms", "fade_out_ms", "show_contact_labels")
def rd(P): return {n: (round(getattr(P, n), 3) if isinstance(getattr(P, n), float) else getattr(P, n)) for n in NAMES}
if PH == "1":
    G = rv.init("steps", OUT); C, PW = G["C"], G["PW"]; P = bpy.context.window_manager.puppet_w5
    RES["defaults"] = rd(P)
    for n, v in dict(show_overlay=False, gizmo_opacity=0.3, show_skeleton=False, highlight_sections=False, tint_strength=0.2, fade_in_ms=77, fade_out_ms=99, show_contact_labels=False).items(): setattr(P, n, v)
    # panel poll in other situations (needs a context stand-in for the popover: no region_data)
    real = bpy.context; arm = bpy.data.objects[G["arm_name"]]
    other = bpy.data.armatures.new("rv_other"); ob2 = bpy.data.objects.new("rv_other", other); real.scene.collection.objects.link(ob2)
    cx = lambda **k: types.SimpleNamespace(**dict(dict(mode='POSE', object=arm, workspace=real.workspace, window_manager=real.window_manager, space_data=types.SimpleNamespace(overlay=types.SimpleNamespace(show_overlays=True))), **k))
    PW.tool_active = lambda c: getattr(c, "_tool", True)
    pol = {}
    for name, c in (("puppet armature, pose, tool", cx()), ("puppet armature, pose, other tool", cx(_tool=False)), ("other armature, pose, tool", cx(object=ob2)), ("object mode", cx(mode='OBJECT')), ("weight paint", cx(mode='PAINT_WEIGHT'))):
        try: pol[name] = bool(PW.VIEW3D_PT_puppet_overlay.poll(c))
        except Exception as e: pol[name] = "ERROR " + repr(e)
    RES["panel_poll"] = pol
    class Rec:
        def __init__(s, log, tag="L"): s.log = log; s.tag = tag; s.active = True; s.enabled = True; s.use_property_split = False
        def column(s, **k): s.log.append(("column",)); return Rec(s.log, "col")
        def row(s, **k): s.log.append(("row",)); return Rec(s.log, "row")
        def split(s, **k): s.log.append(("split",)); return Rec(s.log, "split")
        def separator(s, **k): s.log.append(("sep",))
        def label(s, text="", icon="NONE", **k): s.log.append(("label", text, icon))
        def prop(s, d, nm, **k): s.log.append(("prop", nm, k.get("text"), k.get("slider", False), k.get("icon")))
    for show in (True, False):
        P.show_overlay = show; lg = []; me = types.SimpleNamespace(layout=Rec(lg)); PW.VIEW3D_PT_puppet_overlay.draw(me, cx()); RES["panel_draw_master_%s" % ("on" if show else "off")] = lg
    RES["panel_label_icon"] = dict(bl_label=PW.VIEW3D_PT_puppet_overlay.bl_label, has_bl_icon=hasattr(PW.VIEW3D_PT_puppet_overlay, "bl_icon"), parent=PW.VIEW3D_PT_puppet_overlay.bl_parent_id, registered=hasattr(bpy.types, "VIEW3D_PT_puppet_overlay"))
    RES["set"] = rd(P); bpy.ops.wm.save_as_mainfile(filepath=BL, copy=True)
    P.gizmo_opacity = 0.9; bpy.ops.wm.open_mainfile(filepath=BL); P = bpy.context.window_manager.puppet_w5
    RES["after_open_same_session"] = rd(P)
else:
    bpy.ops.wm.open_mainfile(filepath=BL); G = rv.init("steps", OUT); P = bpy.context.window_manager.puppet_w5; RES["new_process_after_open_and_register"] = rd(P)
    RES["wm_idprops_in_file"] = list(bpy.context.window_manager.keys())
json.dump(RES, open(os.path.join(OUT, "s_store_%s.json" % PH), "w"), indent=1, default=str); print("S65", json.dumps(RES, default=str)[:3000], flush=True)
