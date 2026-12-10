"""Rebuilds the user's test scene: tentacle T12 (12 bones, FK) and a wall. 60 frames: the tip touches the wall at frame 15 (contact on), holds while the base moves in toward the wall until frame 40 (contact off),
then the tip curls off the wall until frame 55. Made the way an animator works, through the tool's API as the window does it: joint drags with Auto key (user keys), P pressed twice (the contact),
root control moved and keyed. After every edit the automatic refresh is run (what the timer does).
Run:  bforartists -b --factory-startup <copy of T12.blend> --python scenes/tentacle_wall.py -- <out folder> [save]
With `save` it writes <scenes>/tentacle_wall.blend and tentacle_wall_plain_blender.blend (the tool's ID properties stripped, the keys kept). Imported by the tests as `build(G)`."""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(HERE)
sys.path.insert(0, W + "/tests/p59")
import numpy as np, bpy
import h59

WALL_X = 1.5; PLANT = np.array([1.5, 0.15, 1.1])
POSES = [  # (frame, root x (m), a tool drag at that frame: (joint, world delta) or None)
    (1, 0.00, None), (8, 0.00, ("t12.tip", (-0.25, 0.10, 0.05))), (15, 0.00, ("t12.tip", "plant")), (22, 0.15, ("t06", (0.0, 0.04, 0.0))), (28, 0.28, ("t08", (0.0, 0.0, 0.08))),
    (34, 0.38, ("t05", (0.0, 0.0, -0.06))), (40, 0.45, ("t07", (0.0, 0.06, 0.0))), (48, 0.45, ("t12.tip", (-0.30, 0.05, 0.40))), (55, 0.45, ("t12.tip", (-0.30, 0.10, 0.40)))]


def add_wall():
    if "Wall" in bpy.data.objects: return
    bpy.ops.mesh.primitive_plane_add(size=2.5, location=(WALL_X, 0.15, 1.1), rotation=(0, np.pi / 2, 0)); w = bpy.context.active_object; w.name = "Wall"; w.display_type = 'WIRE'
    bpy.context.view_layer.objects.active = bpy.data.objects[h59.G["R"].map["armature"]]


def build(G, refresh_each=True, log=print):
    C, R, E = G["C"], G["R"], G["E"]; sc = h59.sc(); sc.frame_start = 1; sc.frame_end = 60
    ob = R.ob; bpy.context.view_layer.objects.active = ob
    if ob.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
    add_wall(); h59.autokey(True); C.pins = {}; steps = []
    x_prev = 0.0
    for f, rx, drag in POSES:
        h59.at(f)
        if abs(rx - x_prev) > 1e-9 or f == 1:
            h59.move_ctrl("t01", (rx - x_prev, 0, 0)); h59.key_bone("t01", f); x_prev = rx
        if f == 1: h59.key_all(1)
        if drag is not None:
            jn, d = drag
            if isinstance(d, str): d = PLANT - h59.Pw()[h59.jidx(jn)]
            h59.drag(jn, d)
        if f == 15: log("press P at 15:", C.toggle("t12.tip", "PIN_LOC"))
        if f == 40: log("press P at 40:", C.toggle("t12.tip", "PIN_LOC"))
        if f in (15, 40): C.contacts.dirty_hint = True
        if f == 40: C.pins.pop("t12.tip", None)
        if refresh_each: steps.append((f, E.refresh_now()))
    h59.at(1); return steps


def strip_plain(ob):
    for k in [k for k in ob.keys() if k.startswith("_puppet") or k.startswith("puppet_pin")]: del ob[k]


if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:]; out = A[0]; G = h59.init("tube", out); steps = build(G)
    print("counts", h59.counts()); print("contacts", [(c["jn"], c["a"], c["b"]) for c in G["E"].list()])
    for f, s in steps: print(f, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in s.items() if k in ("clean", "solved", "ms")})
    if "save" in A:
        sd = HERE; bpy.ops.wm.save_as_mainfile(filepath=os.path.join(sd, "tentacle_wall.blend"), copy=True)
        strip_plain(G["R"].ob); import puppet_window as PW; PW.unregister(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(sd, "tentacle_wall_plain_blender.blend"), copy=True)
