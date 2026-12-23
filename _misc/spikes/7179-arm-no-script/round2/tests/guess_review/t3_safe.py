"""Review test 3: does Guess leave the artist's file alone? Auto-key on, turned eulers, a posed rig, an animated switch, a posed limb,
undo, active collection, selection. Then: what auto-key stores after a snap. Usage: -- <out name>"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json, time
from rv_lib import *
rig = get_rig(); engine = os.path.basename(bpy.data.filepath).split("__")[0]; res = {}
def fcurves(ob):
    ad = ob.animation_data
    if not ad or not ad.action: return {}
    a = ad.action
    out = {}
    for layer in a.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for f in bag.fcurves: out[f.data_path, f.array_index] = [tuple(k.co) for k in f.keyframe_points]
    return out
def usable(g): return [(l["side"], l["kind"], l.get("ik_control"), l.get("self_check_pct")) for l in g["limbs"] if l["status"] == "guessed"]
bpy.ops.object.mode_set(mode='POSE')
g0 = rig_guess.guess(rig); ref = usable(g0); print("T3 reference", ref)
limb = next(l for l in g0["limbs"] if l["status"] == "guessed" and l["kind"] == "arm")
pb = rig.pose.bones; fk = limb["fk_controls"]
# A auto-key on while guessing
ts = bpy.context.scene.tool_settings; ts.use_keyframe_insert_auto = True
before = channels(rig); rig_guess.guess(rig); keys = fcurves(rig)
print("T3 A auto-key on: keyed channels left by Guess:", len(keys), list(keys)[:3], "changed values", len(changed(before, channels(rig)))); res["autokey_fcurves"] = len(keys)
if rig.animation_data: rig.animation_data.action = None
ts.use_keyframe_insert_auto = False
# B more than one turn in an euler channel, several bones
tw = [n for n in fk if n]; old = {n: pb[n].rotation_mode for n in tw}
for n in tw: pb[n].rotation_mode = 'XYZ'; pb[n].rotation_euler = (0, math.radians(400), 0)
upd(rig); before = channels(rig); g = rig_guess.guess(rig); ch = changed(before, channels(rig))
print("T3 B euler 400 deg: channels changed", len(ch), ch[:3], tuple(math.degrees(v) for v in pb[tw[0]].rotation_euler)); res["euler_changed"] = len(ch)
for n in tw: pb[n].matrix_basis = Matrix(); pb[n].rotation_mode = old[n]
# C guess on a posed rig: body posed, limbs bent
pose_body(rig, engine, "left"); g = rig_guess.guess(rig); print("T3 C body posed:", usable(g), [(l["side"], l["kind"], l["message"]) for l in g["limbs"] if l["status"] != "guessed" and not l["kind"].startswith("small")]); res["posed_body"] = usable(g)
for p in pb: p.matrix_basis = Matrix()
upd(rig)
for l in g0["limbs"]:
    if l["status"] != "guessed": continue
    ch_ = rig.data.bones[l["solver_chain"][0]], rig.data.bones[l["solver_chain"][-1]]
    d = ch_[1].tail_local - ch_[0].head_local; switch(rig, l, l["ik_value"]); shift(rig, l["ik_control"], -d * 0.35 + Vector((0, -.1, 0)))
    turn(rig, l["fk_controls"][0], Vector((1, .5, 0)).normalized(), 60); turn(rig, l["fk_controls"][1], Vector((.3, 0, 1)).normalized(), 50)
posed = channels(rig); g = rig_guess.guess(rig)
print("T3 D limbs posed:", usable(g), [(l["side"], l["kind"], l["message"]) for l in g["limbs"] if l["status"] != "guessed" and not l["kind"].startswith("small")], "changed", changed(posed, channels(rig))[:6]); res["posed_limbs"] = usable(g)
for p in pb: p.matrix_basis = Matrix()
upd(rig)
# E object moved, turned, scaled
rig.location = (3, 1, 2); rig.rotation_euler = (0.3, 0, 1); rig.scale = (2, 2, 2); upd(rig)
g = rig_guess.guess(rig); print("T3 E object turned and scaled 2x:", usable(g)); res["object_xform"] = usable(g)
rig.location = (0, 0, 0); rig.rotation_euler = (0, 0, 0); rig.scale = (1, 1, 1)
# F active collection, selection, modifiers
rig.data.collections.active_index = 0; sel = {p.name for p in pb if p.select}; act = rig.data.bones.active; cols = [c.name for c in rig.data.collections_all]
mods = {(o.name, m.name): m.show_viewport for o in bpy.data.objects if o.type == 'MESH' for m in o.modifiers}
rig_guess.guess(rig)
print("T3 F active collection", rig.data.collections.active_index, "selection kept", sel == {p.name for p in pb if p.select}, "active kept", act == rig.data.bones.active, "collections kept", cols == [c.name for c in rig.data.collections_all], "mods kept", mods == {(o.name, m.name): m.show_viewport for o in bpy.data.objects if o.type == 'MESH' for m in o.modifiers})
# G an error inside the test snap: does the skin come back on?
real = rig_guess.self_check
def boom(*a): raise RuntimeError("test")
rig_guess.self_check = boom
try: rig_guess.guess(rig)
except RuntimeError: pass
rig_guess.self_check = real
off = [k for k, v in mods.items() if v and not bpy.data.objects[k[0]].modifiers[k[1]].show_viewport]
print("T3 G error during test snap leaves skin modifiers off:", len(off)); res["mods_off_after_error"] = len(off)
for k, v in mods.items(): bpy.data.objects[k[0]].modifiers[k[1]].show_viewport = v
# H auto-key of a snap: IK pose at frame 1 and another at frame 20, snapped to FK, then played back
bfa_rig_ops.register(); rig_guess.write_description(rig, g0); ts.use_keyframe_insert_auto = True
c0, c1 = rig.data.bones[limb["solver_chain"][0]], rig.data.bones[limb["solver_chain"][-1]]; ax = (c1.tail_local - c0.head_local)
sc = bpy.context.scene; want = {}
for fr, k in ((1, -.35), (20, .05)):
    sc.frame_set(fr); pb[limb["ik_control"]].matrix_basis = Matrix(); switch(rig, limb, limb["ik_value"]); shift(rig, limb["ik_control"], ax * k + Vector((0, -.08, 0)))
    want[fr] = bones_state(rig); rig.data.bones.active = rig.data.bones[limb["ik_control"]]; bpy.ops.bfa_rig.switch_ikfk(mode='FK')
fc = fcurves(rig); print("T3 H keyed", sorted({k[0].split('"')[1] + k[0].split('"]')[-1] if not k[0].endswith('"]') else k[0][-20:] for k in fc})); res["playback"] = {}
sw = [k for k in fc if limb["switch_prop"] in k[0]]
for fr in (1, 20):
    sc.frame_set(fr); switch(rig, limb, limb["fk_value"]); mm, deg, w = bone_diff(want[fr], bones_state(rig), rig); print("T3 H playback frame", fr, "off %.3f mm %.2f deg %s" % (mm, deg, w)); res["playback"][fr] = mm
json.dump(res, open(os.path.join(R, "results", sys.argv[sys.argv.index("--") + 1]), "w"), indent=1)
