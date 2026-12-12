"""T9: writes the cached path data used by the matplotlib plots (pictures/). -- biped"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
sc = bpy.context.scene
arm = bpy.data.objects["PLAIN ARMATURE A"]; ball = bpy.data.objects["Ball"]; cam = bpy.data.objects["Camera"]
pc = C.PoseCache(sc); a = pc.track_arm(arm); pc.track_obj(ball); pc.track_obj(cam)
pc.need_bones[arm.name] = set(range(len(a.bnames))); pc.set_window(1, 48); fill_all(pc)
cf = cfg()
def path(spec): return P.build_path(pc, spec, 1, 48, 1, cf, sc)
out = {}
def put(name, pd):
    out[name + "_pos"] = pd.pos; out[name + "_frames"] = pd.frames; out[name + "_speed"] = pd.speed; out[name + "_jitter"] = pd.jitter; out[name + "_key"] = pd.iskey
specs = dict(hand=P.PathSpec('BONE', arm.name, "mixamorig:LeftHand", 'TIP'), hips=P.PathSpec('BONE', arm.name, "mixamorig:Hips", 'HEAD'), foot=P.PathSpec('BONE', arm.name, "mixamorig:LeftFoot", 'HEAD'),
             ball=P.PathSpec('OBJ', "Ball"), cam=P.PathSpec('OBJ', "Camera"))
for k, sp in specs.items(): put(k, path(sp))
# a pop in the ball's motion: move the key at frame 25 up and see the evenness colouring
fc = [f for f in C.iter_fcurves(ball) if f.data_path == "location" and f.array_index == 2][0]
kp = [k for k in fc.keyframe_points if abs(k.co[0] - 25) < 0.1][0]
z0 = kp.co[1]; kp.co[1] += 0.18; fc.update(); pc.scan_changes(); fill_all(pc)
put("ball_pop", path(specs["ball"]))
kp = [k for k in fc.keyframe_points if abs(k.co[0] - 25) < 0.1][0]; kp.co[1] = z0; fc.update(); pc.scan_changes(); fill_all(pc)
# drag demo: hips key 25 moved by the manipulation core; hand tip aimed; before/after
def drag(spec, frame, delta, two=False):
    s = M.DragSession(pc, spec, frame, cf)
    if two:
        b = arm.data.bones[spec.bone]; M.prepare_bones(s, [b.parent.name, b.parent.parent.name])
    T = s.p0 + np.asarray(delta, np.float32); s.update(T, two_bone=two, budget=1.0)
    return s, T
for name, spec, fr, delta, two in (("drag_hips", specs["hips"], 25, (0.0, 0.0, 0.12), False), ("drag_handaim", specs["hand"], 25, (0.0, 0.10, 0.10), False), ("drag_hand2", specs["hand"], 25, (0.0, 0.08, 0.10), True)):
    before = path(spec).pos.copy()
    s, T = drag(spec, fr, delta, two)
    after = path(spec).pos.copy()
    out[name + "_before"] = before; out[name + "_after"] = after; out[name + "_target"] = T; out[name + "_frame"] = np.array([fr])
    s.cancel()
pc.finish()
np.savez(os.path.join(V1, "pictures", "path_data.npz"), **out)
print("saved", len(out))
