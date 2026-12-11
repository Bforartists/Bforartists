"""RV64 review probe (headless). -- <out>    env PUPPET_CODE = code dir under test, RV_KIND = steps | tentacle
K: the right-button event path through the REAL key configuration. bpy.utils.keyconfig_init() is run first (a window runs it at start; -b does not, wm.cc
   WM_keyconfig_reload), so the Bforartists keymap (factory pref active_keyconfig = "Bforartists") and the tool's merged keymap are the real data. The handler
   ORDER is the one of the C code (area.cc ed_default_handlers: tool keymap, then space_view3d.cc view3d_main_region_init: Pose ... 3D View; then window
   "Window"/"Screen"), the CLICK / CLICK_DRAG rules are those of wm_event_system.cc wm_handlers_do (a handled PRESS cancels both; drag test per axis
   > drag_threshold_mouse * ui scale; CLICK at the press position). Puppet operators: real poll + real invoke (context stand-in). Other operators: a keymap
   that is active in Pose Mode takes the event (wm.call_menu FINISHED, view3d.rotate RUNNING_MODAL); keymaps whose C poll is false in Pose Mode are skipped.
U: unregister leaves nothing; S: stale joint; M: menu draw (title once); H: status hint refresh."""
import sys, os, json, math, traceback
P61 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/tests/p61"); P64 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/tests/p64")
sys.path.insert(0, P64); sys.path.insert(0, P61)
import bpy
bpy.utils.keyconfig_init()          # what a window does at start (the factory prefs pick the "Bforartists" preset)
import numpy as np, rv, ev64
from ev64 import ev61
OUT = sys.argv[sys.argv.index("--") + 1]; KIND = os.environ.get("RV_KIND", "steps"); os.makedirs(OUT, exist_ok=True)
G = rv.init(KIND, OUT); C, R, S, E, PW, V57 = G["C"], G["R"], G["S"], G["E"], G["PW"], G["V57"]
wm = bpy.context.window_manager; wm.keyconfigs.update()
RES = dict(kind=KIND, code=rv.CODE, checks=[], info={}); FAIL = []
def check(name, ok, info=""):
    RES["checks"].append(dict(test=name, ok=bool(ok), info=str(info)[:800])); print("RV64", "OK  " if ok else "FAIL", name, str(info)[:300], flush=True)
    if not ok: FAIL.append(name)
kcs = wm.keyconfigs
RES["info"]["keyconfig"] = dict(active=kcs.active.name, pref=bpy.context.preferences.keymap.active_keyconfig, drag_threshold_mouse=bpy.context.preferences.inputs.drag_threshold_mouse, ui_scale=bpy.context.preferences.system.ui_scale)
TOOLKM = "3D View Tool: Pose, Puppet Pose"
def km_get(kc, name):
    return kc.keymaps.get(name) if kc is not None else None
src = "user"; ktool = km_get(kcs.user, TOOLKM)
if ktool is None or len(ktool.keymap_items) == 0: src = "addon"; ktool = km_get(kcs.addon, TOOLKM)
RES["info"]["tool_keymap_source"] = src
RES["info"]["tool_keymap_items"] = [(k.idname, k.type, k.value, k.shift, k.ctrl, k.alt) for k in ktool.keymap_items] if ktool else None
check("K0 the tool keymap exists in the key configuration with the two RMB items", ktool is not None and sorted((k.idname, k.value) for k in ktool.keymap_items if k.type == 'RIGHTMOUSE') == [("puppet.context_open", "CLICK"), ("puppet.pie_open", "PRESS")], RES["info"]["tool_keymap_items"])
REGION = ["Paint Face Mask (Weight, Vertex, Texture)", "Paint Vertex Selection (Weight, Vertex)", "Paint Curve", "Weight Paint", "Vertex Paint", "Grease Pencil Weight Paint", "Pose", "Object Mode",
          "Curve", "Curves", "Image Paint", "Sculpt", "Mesh", "Armature", "Metaball", "Lattice", "Particle", "Point Cloud", "Sculpt Curves", "Grease Pencil Selection", "Grease Pencil Edit Mode",
          "Grease Pencil Draw Mode", "Grease Pencil Sculpt Mode", "Grease Pencil Vertex Paint", "Grease Pencil Brush Stroke", "Grease Pencil Fill Tool", "Font", "Object Non-modal", "Frames", "3D View Generic", "3D View"]
WINDOW = ["Window", "Screen"]
POSE_ACTIVE = {"Pose", "Object Non-modal", "Frames", "3D View Generic", "3D View", "Window", "Screen"}   # keymap polls (C) that are true in Pose Mode of an armature; the rest are other modes
base = kcs.active
def kmis(name):
    if name == TOOLKM: return list(ktool.keymap_items)
    km = km_get(kcs.user, name)
    if km is None or len(km.keymap_items) == 0: km = km_get(base, name) or km_get(kcs.default, name)
    return list(km.keymap_items) if km else []
CHAIN = [TOOLKM] + REGION + WINDOW
RES["info"]["rmb_items_in_chain"] = {n: [(k.idname, k.value, k.shift, k.ctrl, k.alt, k.any, getattr(k.properties, "name", "") if k.properties and "name" in k.properties.bl_rna.properties else "") for k in kmis(n) if k.type == 'RIGHTMOUSE'] for n in CHAIN}
RES["info"]["rmb_items_in_chain"] = {k: v for k, v in RES["info"]["rmb_items_in_chain"].items() if v}
def kmatch(k, e):
    if not k.active or k.type != e.type: return False
    if k.value != 'ANY' and k.value != e.value: return False
    if k.any: return True
    return bool(k.shift) == e.shift and bool(k.ctrl) == e.ctrl and bool(k.alt) == e.alt and bool(k.oskey) == False and k.key_modifier == 'NONE'
P = C.joint_positions().copy()
C.dirty = True
cam = ev61.Cam(R, P, yaw=0.0); region, rv3d = ev61.install(PW, cam); ctx = ev61.Ctx(G, region, rv3d)
wmp = bpy.context.window_manager.puppet_w5; wmp.surface_drag = True
POPS = []
def fake_popup(draw, title="", icon='NONE'):
    lay = ev64.RL(); draw(types_ns(layout=lay), bpy.context); POPS.append(dict(title=title, icon=icon, log=lay.log))
import types
def types_ns(**k): return types.SimpleNamespace(**k)
ctx.window_manager.popup_menu = fake_popup
PIES = ev61.stub_menu_calls(PW)
CLS = {"puppet.drag": PW.PUPPET_OT_drag, "puppet.hover": PW.PUPPET_OT_hover, "puppet.toggle": PW.PUPPET_OT_toggle, "puppet.pie_open": PW.PUPPET_OT_pie_open, "puppet.context_open": PW.PUPPET_OT_context_open}
def walk(e):
    """one wm_handlers_do_intern pass over the chain: returns (keymap, idname, result) of the handler that took it, or a list of passes"""
    seen = []
    for n in CHAIN:
        if n not in POSE_ACTIVE and n != TOOLKM: continue
        for k in kmis(n):
            if not kmatch(k, e): continue
            if n == TOOLKM:
                c = CLS.get(k.idname)
                if c is None or not c.poll(ctx): seen.append((n, k.idname, "poll false")); continue
                r = ev61.make_op(c).invoke(ctx, e)
                if r == {'PASS_THROUGH'}: seen.append((n, k.idname, "PASS_THROUGH")); continue
                return dict(by=(n, k.idname, sorted(r)), passed=seen)
            return dict(by=(n, k.idname, getattr(k.properties, "name", "") if k.properties and "name" in k.properties.bl_rna.properties else ""), passed=seen)
    return dict(by=None, passed=seen)
TH = bpy.context.preferences.inputs.drag_threshold_mouse * (bpy.context.preferences.system.ui_scale or 1.0)   # -b reports ui_scale 0.0 (no window); a window at 100 % has UI_SCALE_FAC 1.0
def rmb(x, y, dx=0, dy=0):
    n0p, n0q = len(POPS), len(PIES)
    e = ev61.ev('RIGHTMOUSE', 'PRESS', x, y); pr = walk(e); out = dict(press=pr["by"], press_passed=pr["passed"], drag=None, click=None)
    if pr["by"] is None:                                   # not handled: event_queue_check_click / _drag armed
        if abs(dx) > TH or abs(dy) > TH:                   # WM_event_drag_test: per axis
            e2 = ev61.ev('RIGHTMOUSE', 'CLICK_DRAG', x + dx, y + dy); out["drag"] = walk(e2)["by"]
        else:
            e3 = ev61.ev('RIGHTMOUSE', 'CLICK', x, y); out["click"] = walk(e3)["by"]   # CLICK carries the press position
    out["popups"] = [(p["title"], p["icon"]) for p in POPS[n0p:]]; out["pies"] = PIES[n0q:]
    return out
jn = [n for n in S.names if not S.is_end[S.idx[n]]][3]
x, y = [round(v) for v in cam.to2(P[S.idx[jn]])]
dg = bpy.context.evaluated_depsgraph_get(); sk = None; scr = [cam.to2(p) for p in P]
for mn in R.map["meshes"]:
    ob = bpy.data.objects[mn].evaluated_get(dg); M = np.array(ob.matrix_world); w = np.array([v.co[:] for v in ob.data.vertices]) @ M[:3, :3].T + M[:3, 3]
    for i in np.random.RandomState(5).permutation(len(w))[:3000]:
        px, py = cam.to2(w[i]); px, py = round(px), round(py)
        if min(math.hypot(px - a_, py - b_) for a_, b_ in scr) < 45: continue
        o, v = cam.ray(px, py); hit = C.skin_ray(np.array(o), np.array(v))
        if hit is not None and hit["joint"] is not None: sk = (px, py, S.names[hit["joint"]]); break
    if sk: break
RES["info"]["targets"] = dict(joint=jn, dot=(x, y), skin=sk, threshold_px=TH)
SC = []
for mode in ("MENU", "PIE", "MENU"):                      # live switch both ways, no re-register
    wmp.right_click = mode
    for where, (px, py) in (("dot", (x, y)), ("skin", sk[:2]), ("empty", (5, 5))):
        for (dx, dy) in ((0, 0), (2, -2), (3, 3), (4, 0), (0, -40), (40, 25)):
            C.pie_joint = None; r = rmb(px, py, dx, dy); r.update(mode=mode, where=where, move=(dx, dy), pie_joint=C.pie_joint); SC.append(r)
RES["scenarios"] = SC
def find(mode, where, move): return [s for s in SC if s["mode"] == mode and s["where"] == where and tuple(s["move"]) == move]
for s in SC:
    small = abs(s["move"][0]) <= TH and abs(s["move"][1]) <= TH
    want_j = jn if s["where"] == "dot" else (sk[2] if s["where"] == "skin" else None)
    if s["mode"] == "MENU":
        if small and want_j:
            ok = s["press"] is None and s["click"] == ("3D View Tool: Pose, Puppet Pose", "puppet.context_open", ["FINISHED"]) and s["popups"] == [(V57.pretty(want_j), 'NONE')] and s["pies"] == [] and s["pie_joint"] == want_j
        elif small:
            ok = s["press"] is None and s["click"] == ("Pose", "wm.call_menu", "VIEW3D_MT_pose_context_menu") and s["popups"] == [] and s["pies"] == []
        else:
            ok = s["press"] is None and s["click"] is None and s["drag"] == ("3D View", "view3d.rotate", "") and s["popups"] == [] and s["pies"] == [] and s["pie_joint"] is None
    else:
        if want_j:
            ok = s["press"] == ("3D View Tool: Pose, Puppet Pose", "puppet.pie_open", ["FINISHED"]) and s["click"] is None and s["drag"] is None and s["pies"] == ["PUPPET_MT_pie"] and s["popups"] == [] and s["pie_joint"] == want_j
        elif small:
            ok = s["press"] is None and s["click"] == ("Pose", "wm.call_menu", "VIEW3D_MT_pose_context_menu") and s["pies"] == [] and s["popups"] == []
        else:
            ok = s["press"] is None and s["drag"] == ("3D View", "view3d.rotate", "") and s["pies"] == []
    check("K1 %s %s move %s" % (s["mode"], s["where"], tuple(s["move"])), ok, dict(press=s["press"], click=s["click"], drag=s["drag"], popups=s["popups"], pies=s["pies"], pj=s["pie_joint"], passed=s["press_passed"]))
# M: what the real popup shows (draw function into a recorder; the title row is drawn by Blender from title=)
wmp.right_click = 'MENU'; C.pie_joint = None; n0 = len(POPS); rmb(x, y)
p = POPS[n0]; labels = [l for l in p["log"] if l[0] == "label"]; seps = [i for i, l in enumerate(p["log"]) if l[0] == "separator"]; ops = [l for l in p["log"] if l[0] == "operator"]
RES["info"]["menu_rows"] = [str(l[:6]) for l in p["log"]]
check("M1 popup title is the joint name, no icon", p["title"] == V57.pretty(jn) and p["icon"] == 'NONE', (p["title"], p["icon"]))
check("M2 the draw adds no second title label (Blender draws title= as the first row)", not any(l[1] == V57.pretty(jn) for l in labels), labels)
check("M3 13 entries, 3 separators, all puppet.pie_action with the stored joint", len(ops) == 13 and len(seps) == 3 and all(o[1] == "puppet.pie_action" and o[6].joint == jn for o in ops), (len(ops), len(seps)))
check("M4 no sub-menu (no layout.menu rows)", not any(l[0] == "menu" for l in p["log"]), "")
# H: status line hint
C.status_set = True; wmp.right_click = 'PIE'; a = C.status_set; C.status_set = True; wmp.right_click = 'MENU'; b = C.status_set
check("H1 switching Right-click clears the written status hint so the next hover writes the new one", a is False and b is False, (a, b))
check("H2 hint texts", "Right-click: context menu" in PW.HINT_MENU and "Right-click: pie menu" in PW.HINT and PW.hint_text(ctx) == PW.HINT_MENU, PW.hint_text(ctx))
check("H3 operator tooltip/label no longer say pie", "pie" not in PW.PUPPET_OT_pie_action.bl_description.lower(), (PW.PUPPET_OT_pie_action.bl_label, PW.PUPPET_OT_pie_action.bl_description))
# S: stale joint (rig changed while the menu was open): the stored joint name is not in the rig any more
PW.bpy = bpy
try:
    r = bpy.ops.puppet.pie_action('EXEC_DEFAULT', what='PIN_LOC', joint='rv64_no_such_joint'); RES["info"]["stale"] = str(r); stale_ok = True
except Exception as ex:
    RES["info"]["stale"] = repr(ex); stale_ok = False
check("S1 an entry whose stored joint is no longer in the rig does not raise", stale_ok, RES["info"]["stale"])
# S2: the hover moving to another joint after the click does not change the menu's joint
other = [n for n in S.names if n != jn and not S.is_end[S.idx[n]]][5]; C.pie_joint = None; n0 = len(POPS); rmb(x, y); C.hover = other; C.active = other
ops = [l for l in POPS[n0]["log"] if l[0] == "operator"]
check("S2 entries carry the clicked joint, not the hover", all(o[6].joint == jn for o in ops) and C.pie_joint == jn, (jn, other))
# U: unregister leaves nothing behind
def leftovers():
    items = []
    for kn in ("default", "addon", "user", "active"):
        kc = getattr(kcs, kn)
        if kc is None: continue
        for km in kc.keymaps:
            for k in km.keymap_items:
                if k.idname.startswith("puppet."): items.append((kn, km.name, k.idname, k.type, k.value))
    hand = []
    for hn in dir(bpy.app.handlers):
        lst = getattr(bpy.app.handlers, hn)
        if isinstance(lst, list):
            for f in lst:
                if getattr(f, "__module__", "").startswith("puppet"): hand.append((hn, f.__name__))
    tim = [n for n in ("_watch", "_fade_tick") if hasattr(PW, n) and bpy.app.timers.is_registered(getattr(PW, n))]
    cls = [c.__name__ for c in PW._classes if getattr(bpy.types, c.__name__, None) is not None]
    return dict(items=items, handlers=hand, timers=tim, classes=cls, draw_handles=len(PW._handle), wm_prop=hasattr(bpy.types.WindowManager, "puppet_w5"))
before = leftovers(); PW.unregister(); wm.keyconfigs.update(); after = leftovers()
RES["info"]["unregister"] = dict(before=before, after=after)
check("U1 after unregister: no puppet keymap item in the default and add-on key configurations (where register_tool writes)", [i for i in after["items"] if i[0] in ("default", "addon")] == [], after["items"])
RES["info"]["unregister_user_leftover"] = sorted(set((i[0], i[1]) for i in after["items"]))   # the merged copy in wm userconf: Blender rebuilds user keymaps only from defaultconf keymaps (wm_keymap.cc WM_keyconfig_update_ex), so a removed tool keymap's merged copy stays; the tool is gone so nothing consults it
PW.register(G["MAP"], os.environ.get("TEMP", OUT), mode="keep", solver="PUPPET"); wm.keyconfigs.update(); again = leftovers()
n_user = len([i for i in again["items"] if i[0] == "user"]); n_addon = len([i for i in again["items"] if i[0] == "addon"])
check("U3 register again after unregister: the tool keymap is not doubled (user copy %d items, add-on %d)" % (n_user, n_addon), n_user == n_addon == len(before["items"]) // 2, (n_user, n_addon, len(before["items"])))
PW.unregister()
check("U2 after unregister: no app handlers, timers, draw handles, classes, property", after["handlers"] == [] and after["timers"] == [] and after["draw_handles"] == 0 and after["classes"] == [] and not after["wm_prop"], after)
RES["failed"] = FAIL; json.dump(RES, open(os.path.join(OUT, "rv64.json"), "w"), indent=1, default=str)
print("RV64 DONE checks", len(RES["checks"]), "failed", len(FAIL), FAIL, flush=True)
