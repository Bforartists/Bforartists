"""V66 item 4: contact keys are Hold keys (MOVING_HOLD); animator pose keys stay Extreme; they survive bake, save / load, Dope Sheet select-by-type and copy / paste. -- <out> <tag>"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/tests/p66"))
import numpy as np, bpy, oct as O, h60
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; TAG = A[1] if len(A) > 1 else "m6"
G = O.setup(OUT); C = G["C"]; E = G["E"]; LIVE = G["LIVE"]; R = G["R"]; V57 = G["V57"]; RES = {}; ok = {}
def chk(name, cond, val=None): ok[name] = bool(cond); print("T66", name, "PASS" if cond else "FAIL", val if val is not None else "", flush=True)
def types(ob=None):
    """{'contact': {type: n}, 'pose': {type: n}} over the rig's action"""
    out = dict(contact={}, pose={}); ob = ob or R.ob
    for fc, _ in V57.all_fcurves(ob):
        kind = "contact" if ('["contact' in fc.data_path or '["lock_' in fc.data_path) else "pose"
        for k in fc.keyframe_points: out[kind][k.type] = out[kind].get(k.type, 0) + 1
    return out
O.build(); t0 = types(); RES["after_build"] = t0; print("TYPES build", t0)
chk("contact keys are all MOVING_HOLD", set(t0["contact"]) == {"MOVING_HOLD"} and t0["contact"]["MOVING_HOLD"] >= 5, t0["contact"])
chk("animator pose keys are all EXTREME (puppet poses)", set(t0["pose"]) == {"EXTREME"}, t0["pose"])
# a re-keyed on / off (the key replaced at the same frame) keeps the type
O.op_toggle(O.MID, 60); O.op_toggle(O.MID, 64); O.op_toggle(O.MID, 64); t1 = types(); chk("on, off, on again at the same frame: still MOVING_HOLD only", set(t1["contact"]) == {"MOVING_HOLD"}, t1["contact"])
# bake
ok_, b = LIVE.bake_blocking(C); t2 = types(); RES["after_bake"] = t2; chk("bake ran", ok_, str(b)[:80]); chk("after the bake the contact keys are still MOVING_HOLD and the pose keys EXTREME (no GENERATED in the animator's action)", set(t2["contact"]) == {"MOVING_HOLD"} and set(t2["pose"]) == {"EXTREME"}, t2)
# save / load
fp = os.path.join(OUT, "t66_types.blend"); bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
bpy.ops.wm.open_mainfile(filepath=fp); ob = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; t3 = types(ob); RES["after_load"] = t3
chk("after save and load the key types are the same", t3 == t2, t3)
# Dope Sheet: select by type, copy, paste (real operators in a Dope Sheet area)
win = bpy.context.window_manager.windows[0]; area = [a for a in win.screen.areas if a.type == 'DOPESHEET_EDITOR'][0]; region = [r for r in area.regions if r.type == 'WINDOW'][0]
sp = area.spaces.active; sp.dopesheet.show_only_selected = False; sp.dopesheet.show_hidden = True
sc = bpy.context.scene; bpy.context.view_layer.objects.active = ob; ob.select_set(True)
if ob.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
def sel_counts():
    n = dict(contact=0, pose=0)
    for fc in ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if hasattr(ob.animation_data.action, "layers") and ob.animation_data.action.layers else ob.animation_data.action.fcurves:
        kind = "contact" if ('["contact' in fc.data_path or '["lock_' in fc.data_path) else "pose"
        n[kind] += sum(1 for k in fc.keyframe_points if k.select_control_point)
    return n
with bpy.context.temp_override(window=win, area=area, region=region):
    bpy.ops.action.select_all(action='DESELECT'); r1 = bpy.ops.action.select_by_type(extend=False, type='MOVING_HOLD'); s_hold = sel_counts()
    bpy.ops.action.select_all(action='DESELECT'); r2 = bpy.ops.action.select_by_type(extend=False, type='EXTREME'); s_ext = sel_counts()
RES["select_by_type"] = dict(hold=s_hold, extreme=s_ext); print("SEL", RES["select_by_type"])
chk("Dope Sheet select by type MOVING_HOLD picks exactly the contact keys", s_hold["pose"] == 0 and s_hold["contact"] == t3["contact"]["MOVING_HOLD"], s_hold)
chk("Dope Sheet select by type EXTREME picks only pose keys (no contact key; the sheet lists the channels of the visible bones only)", s_ext["contact"] == 0 and s_ext["pose"] > 0, s_ext)
# copy / paste the hold keys one frame range later
before = types(ob)["contact"].get("MOVING_HOLD", 0)
with bpy.context.temp_override(window=win, area=area, region=region):
    bpy.ops.action.select_all(action='DESELECT'); bpy.ops.action.select_by_type(extend=False, type='MOVING_HOLD'); rc = bpy.ops.action.copy(); sc.frame_set(3); rp = bpy.ops.action.paste(offset='START', merge='MIX')
after = types(ob); chk("copy / paste of the hold keys: the pasted keys are Hold keys too (no other type appears)", set(after["contact"]) == {"MOVING_HOLD"}, (rc, rp, after["contact"], before))
chk("paste added keys", after["contact"]["MOVING_HOLD"] > before, (before, after["contact"]["MOVING_HOLD"]))
h60.G["OUT"] = OUT; RES["ok"] = ok; h60.dump("%s.json" % TAG, RES); print("T66 SUMMARY", sum(ok.values()), "of", len(ok), "pass", [k for k, v in ok.items() if not v])
