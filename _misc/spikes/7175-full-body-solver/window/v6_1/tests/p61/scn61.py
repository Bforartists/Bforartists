"""V61w (item 3): the four scenes the Live tests use. open_scene(kind) -> G (rv.init done, the animation and the contacts made as an animator does: puppet drags and P with Auto key; kinds: tentacle, steps (prepared files), blind_plain, blind_rigify (fresh)"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv


def jname(S, suffix):
    names = {"hips": ("Hips", "hips", "torso", "spine"), "chest": ("Spine2", "chest", "spine.003", "Spine1"), "head": ("Head", "head"), "lhand": ("LeftHand", "hand.L", "hand_L"), "rhand": ("RightHand", "hand.R", "hand_R"),
             "lfoot": ("LeftFoot", "foot.L", "foot_L"), "rfoot": ("RightFoot", "foot.R", "foot_R")}[suffix]
    for n in names:
        for s in S.names:
            if s.split(":")[-1] == n or s == n: return s
    for n in names:
        for s in S.names:
            if n.lower() in s.lower() and not s.endswith(".tip"): return s
    raise KeyError((suffix, list(S.names)))


def open_scene(kind, out):
    G = rv.init({"tentacle": "tentacle", "steps": "steps", "blind_plain": "plain", "blind_rigify": "rigify", "sparse_plain": "plain"}[kind], out)
    if kind in ("tentacle", "steps"): return G
    C, R, S, E = G["C"], G["R"], G["S"], G["E"]; sc = rv.sc(); sc.frame_start = 1; sc.frame_end = 40
    if kind == "sparse_plain":   # only the hips are keyed (frames 1 and 20): the legs have NO f-curves; the left foot is held from 5 to 14 (contact keys written directly, nothing else keyed)
        import puppet_v60 as V60
        up = np.array(R.up, float); fwd = np.array(R.fwd, float); H = R.height_world; hips = jname(S, "hips"); lf = jname(S, "lfoot"); sc.frame_end = 24
        rv.at(1); rv.move_ctrl(hips, -up * 0.03 * H); rv.key_bone(hips, 1); rv.at(20); rv.move_ctrl(hips, fwd * 0.04 * H); rv.key_bone(hips, 20)
        V60.key_prop(C, lf, "loc", 5, True); V60.key_prop(C, lf, "loc", 15, False); rv.at(1); return G
    up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); H = R.height_world; JN = {k: jname(S, k) for k in ("hips", "chest", "lfoot", "rfoot", "rhand")}
    rv.autokey(True)
    def pose(f, jn, d): rv.at(f); rv.drag(jn, d)
    def sw(f, jn): rv.at(f); rv.toggle(jn, "PIN_LOC")
    for f in (1, 40): rv.at(f); rv.key_all(f)
    if kind == "blind_plain":   # two feet overlapping (the review's "overlap")
        sw(1, JN["lfoot"]); pose(5, JN["hips"], fwd * 0.04 * H); sw(8, JN["rfoot"]); pose(11, JN["hips"], fwd * 0.04 * H); sw(14, JN["lfoot"]); pose(17, JN["lfoot"], (fwd * 0.5 + up) * 0.05 * H)
        pose(19, JN["hips"], fwd * 0.04 * H); sw(22, JN["rfoot"]); pose(26, JN["chest"], lat * 0.03 * H)
    else:                       # two contacts in a row on one foot (the review's "row")
        pose(1, JN["hips"], -up * 0.05 * H); sw(3, JN["lfoot"]); pose(6, JN["hips"], fwd * 0.04 * H); sw(9, JN["lfoot"]); pose(10, JN["lfoot"], (fwd + up) * 0.05 * H)
        sw(12, JN["lfoot"]); pose(15, JN["hips"], fwd * 0.05 * H); sw(18, JN["lfoot"]); pose(22, JN["chest"], fwd * 0.03 * H)
    rv.at(1); return G
