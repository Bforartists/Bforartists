"""V61w (item 3): the prepared scenes made again with the v6.1 code (Live: no layer, only the animator's keys and the contact keys). Old text: make the two prepared scenes again with the code in PUPPET_CODE (the builder's recipes: scenes/tentacle_wall.py build(), tests/p60/tB.py's sequence), saved to review/work/<name>.blend.
-- <tentacle|steps> <out file>. The builder's modules are imported read-only; the code under test is imported first so they use it."""
import sys, os
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/code")); sys.path.insert(0, CODE)
import puppet, puppet_window, puppet_v57, puppet_v60, puppet_v60_layer, puppet_v60_build, puppet_v60_ik, automap
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4")
sys.path.append(W + "/tests/p60"); sys.path.append(W + "/scenes")
import numpy as np, bpy, h60
assert os.path.dirname(puppet_window.__file__).replace("\\", "/").lower() == CODE.replace("\\", "/").lower(), puppet_window.__file__
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUTF = A[1], A[2]; out = os.path.dirname(OUTF)
if KIND == "tentacle":
    import tentacle_wall as TW
    G = h60.init("tube", out); TW.build(G)
else:
    from h60 import at
    G = h60.init("plain", out); C, R = G["C"], G["R"]; V60 = puppet_v60; sc = h60.sc(); sc.frame_start = 1; sc.frame_end = 32; h60.autokey(True)
    J = dict(foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot", hand_R="mixamorig:RightHand"); BODY = "mixamorig:Hips"; SPINE = "mixamorig:Spine"
    fwd = lambda d: np.array(R.fwd, float) * d
    def key_body(f, dx):
        at(f); h60.move_ctrl(BODY, fwd(dx)); h60.key_bone(BODY, f); h60.drag(SPINE, (0, 0.004, 0))
    def press(jn, f): at(f); return C.toggle(jn, "PIN_LOC")
    at(1); h60.move_ctrl(BODY, -np.array(R.up, float) * 0.10)
    for f in (1, 12, 22, 32): at(f); h60.key_all(f)
    at(1); press(J["foot_L"], 1)
    at(5); target = h60.Pw()[h60.jidx(J["hand_R"])] + fwd(0.28) + np.array(R.up, float) * 0.12; h60.drag_to(J["hand_R"], target); press(J["hand_R"], 5)
    key_body(10, 0.10); press(J["foot_R"], 10); key_body(12, 0.14); press(J["foot_L"], 12); key_body(18, 0.22); press(J["hand_R"], 18); key_body(22, 0.30); press(J["foot_R"], 22); key_body(32, 0.40)
h60.at(1); bpy.ops.wm.save_as_mainfile(filepath=OUTF, copy=True); print("RV MKSCENE saved", OUTF, [(c["jn"], c["a"], c["b"]) for c in G["E"].read()])

if KIND == "tentacle":   # the plain-Blender copy: the tool's ID properties stripped, the keys kept
    import tentacle_wall as TW, puppet_window as PW
    TW.strip_plain(G["R"].ob); PW.unregister(); bpy.ops.wm.save_as_mainfile(filepath=OUTF.replace("tentacle_wall.blend", "tentacle_wall_plain_blender.blend"), copy=True)
