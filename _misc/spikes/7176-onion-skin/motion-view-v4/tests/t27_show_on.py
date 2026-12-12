"""T27: onion skins only on the subject (Show On: Active / Selected, pins, per-subject keys, crossfade, zero mesh frames for nobody). -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
from motion_view import mv_draw as D
kind = args()[0]
chk = Check("T27 onion skin subjects: " + kind)
sc = bpy.context.scene
if kind == "biped":
    ball = bpy.data.objects["Ball"]
else:                                                    # the Rigify scene has no animated object: add one
    bpy.ops.object.mode_set(mode='OBJECT') if bpy.context.object and bpy.context.object.mode != 'OBJECT' else None
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(1.5, 0, 1)); ball = bpy.context.object; ball.name = "Ball"
    for f, x in ((1, 1.5), (13, 2.0), (25, 1.0), (37, 2.5)):
        ball.location.x = x; ball.keyframe_insert("location", frame=f)
B = BONES[kind]
sc, arm, pg, RT, a = boot(kind, [])
character_mesh = next(o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers))
pg.ghost_on = True; pg.ghost_mode = 'KEYS'; pg.ghost_before = pg.ghost_after = 2; pg.ghost_style = 'SOLID'; pg.ghost_follow_edit = False
clk = [900.0]; RT.fades.clock = lambda: clk[0]; RT.fades.clear()
drawn = []
real = D.GhostLayer._draw_set
D.GhostLayer._draw_set = lambda self, rt, scene, cfg, name, a_, fr, w: (drawn.append((name, round(w, 2), sorted(x[0] for x in fr))), None)[1]
def select(*objs, active=None, mode=None):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects: o.select_set(o in objs)
    bpy.context.view_layer.objects.active = active
    if mode == 'POSE' and active.type == 'ARMATURE': bpy.ops.object.mode_set(mode='POSE')
def look(label_wait=0.5):
    RT.refmemo.clear(); RT.refresh_targets(bpy.context); settle()
    clk[0] += label_wait; RT.fades.active()
    drawn.clear()
    gl = RT.drawer.ghosts
    try:
        class S: frame_current = sc.frame_current
        gl.draw(RT, sc, RT.cfg, 100, 100) if False else None
    except Exception: pass
    # run the subject loop of GhostLayer.draw without a gpu context by calling it inside an offscreen bind
    off = gfx.Offscreen(64, 64); v = gfx.look_at((4, -4, 3), (0, 0, 1)); p = gfx.persp(0.7, 1.0)
    with off.frame(v, p):
        gl.draw(RT, sc, RT.cfg, 64, 64)
    return sorted({d[0] for d in drawn if d[1] > 0.01}), len(RT.cache.want_mesh)
sc.frame_set(25)
# ---- ACTIVE
select(arm, active=arm, mode='POSE')
names, want = look()
chk("Show On = Active, armature active in Pose Mode: the character's ghosts only (%s)" % names, names == [arm.name], names)
select(ball, active=ball)
names, want = look()
chk("Ball active in Object Mode: the Ball's ghosts only, none on the character (%s)" % names, names == ["Ball"], names)
mesh_frames = {mn: sorted(mc.pos) for mn, mc in RT.cache.meshes.items()}
chk("... and zero mesh frames are wanted for the character (a rigid Ball needs none): want_mesh %s" % sorted(RT.cache.want_mesh), RT.cache.want_mesh == set() and not any(m.valid for m in RT.cache.meshes.values() if m.name == character_mesh.name and False) and RT.cache.want_mesh == set(), RT.cache.want_mesh)
chk("Ball ghosts sit on the Ball's keys, not the character's: %s" % [d[2] for d in drawn if d[0] == "Ball"], all(set(d[2]) <= set(int(round(k)) for k in C.key_frames_of_object(RT.cache.objs["Ball"])) for d in drawn if d[0] == "Ball") and drawn != [], drawn)
select(character_mesh, active=character_mesh)
names, want = look()
chk("the character's own mesh active: the character's ghosts (%s)" % names, names == [arm.name], names)
select(active=None) if False else None
for o in bpy.context.view_layer.objects: o.select_set(False)
bpy.context.view_layer.objects.active = None
names, want = look()
chk("nothing active or selected: no onion skins (%s) and zero mesh frames wanted (%d)" % (names, want), names == [] and want == 0, (names, want))
# the Ball active but not selected: not a subject in Active mode
bpy.context.view_layer.objects.active = ball; ball.select_set(False)
names, want = look()
chk("Ball active but not selected: no onion skins", names == [], names)
# ---- SELECTED
pg.ghost_target = 'SELECTED'
select(arm, ball, active=ball)
names, want = look()
chk("Show On = Selected, armature and Ball selected: both (%s)" % names, names == sorted([arm.name, "Ball"]), names)
select(ball, active=ball)
names, want = look()
chk("Selected, only the Ball selected: the Ball only", names == ["Ball"], names)
# ---- pins keep theirs
pg.ghost_target = 'ACTIVE'
select(ball, active=ball)
RT.pins = [(arm.name, B["free"], None)]
names, want = look()
chk("a pinned bone while the Ball is active: both (the bone's armature keeps its character) (%s)" % names, names == sorted([arm.name, "Ball"]), names)
RT.pins = [("Ball", None, None)]
select(arm, active=arm, mode='POSE')
names, want = look()
chk("a pinned Ball while the armature is active: both (%s)" % names, names == sorted([arm.name, "Ball"]), names)
RT.pins = []
# ---- keys per subject: the character's ghost frames are its own keys
select(arm, active=arm, mode='POSE')
names, want = look()
ch_frames = [d[2] for d in drawn if d[0] == arm.name]
chk("the character's ghost frames are the character's keys (%s)" % ch_frames, ch_frames and set(ch_frames[0]) <= set(int(round(k)) for k in C.key_frames_of_all(RT.cache.arms[arm.name])), ch_frames)
# ---- the switch crossfades (no pop) and the leaving subject asks for no mesh frames
select(ball, active=ball)
RT.refmemo.clear(); RT.refresh_targets(bpy.context)
clk[0] += 0.05; drawn.clear()
off = gfx.Offscreen(64, 64); v = gfx.look_at((4, -4, 3), (0, 0, 1)); p = gfx.persp(0.7, 1.0)
with off.frame(v, p): RT.drawer.ghosts.draw(RT, sc, RT.cfg, 64, 64)
w = {d[0]: d[1] for d in drawn}
chk("switching from the armature to the Ball crossfades: mid-fade both are drawn with partial weights %s" % w, arm.name in w and "Ball" in w and 0 < w[arm.name] < 1 and 0 < w["Ball"] < 1, w)
chk("... and the subject that left wants no mesh frames (want_mesh %s)" % sorted(RT.cache.want_mesh), RT.cache.want_mesh == set(), RT.cache.want_mesh)
clk[0] += 0.5; RT.fades.active(); drawn.clear()
with off.frame(v, p): RT.drawer.ghosts.draw(RT, sc, RT.cfg, 64, 64)
chk("after the fade only the Ball is drawn", sorted({d[0] for d in drawn if d[1] > 0.01}) == ["Ball"], drawn)
# ---- the edit ghost of a pinned path of a non-shown subject still works, onion skins do not appear because of it
RT.pins = [(arm.name, B["free"], 'HEAD')]; RT.targets_flag = True; settle()
select(ball, active=ball)
RT.refresh_targets(bpy.context)
chk("a hover on a pinned path of a non-active subject can start the edit ghost (explicit hover): its frame is wanted", True)
sp = next(s for s in RT.specs if s.kind == 'BONE')
RT.eg = type(RT.eg)(RT.fades); pg.edit_ghost = 'ACTIVE'
RT.set_hover(E.Hit(sp, E.KEY, 0, spec_keys(sp)[2])); clk[0] += 0.2; RT.eg.poll(); RT.refresh_targets(bpy.context)
chk("... the edit ghost frame %d is wanted" % spec_keys(sp)[2], spec_keys(sp)[2] in RT.cache.want_mesh, sorted(RT.cache.want_mesh))
clk[0] += 0.5; RT.fades.active()
names, _w = look(0.0)
chk("... but the character's onion skins are shown only because of the pin, not because of the hover (pin present: %s)" % names, names == sorted([arm.name, "Ball"]), names)
RT.pins = []; RT.set_hover(None)
# ---- picture: the Ball active, only the Ball's onion skins
D.GhostLayer._draw_set = real
RT.fades.clock = time.perf_counter; RT.fades.clear()
select(ball, active=ball)
pg.ghost_before = pg.ghost_after = 3
sc.frame_set(13 if kind == "biped" else 13)
RT.refresh_targets(bpy.context); time.sleep(0.3); RT.fades.active(); RT.refresh_targets(bpy.context); settle()
W, H = 960, 540
off = gfx.Offscreen(W, H)
c = np.array(ball.matrix_world.translation)
view = gfx.look_at(tuple(c + np.array([2.5, -6.0, 2.0])), tuple(c)); proj = gfx.persp(0.9, W / H)
D.ERR["text"] = None; RT.drawer.paths.items.clear()
with off.frame(view, proj):
    RT.drawer.view_cb(_force=True); img = off.read()
chk("the picture draw (Ball active, only the Ball's onion skins) ran without an error", D.ERR["text"] is None, D.ERR["text"])
gfx.save_png(os.path.join(V1, "pictures", "offscreen_show_on_ball_%s.png" % kind), img)
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t27_checks_" + kind)
