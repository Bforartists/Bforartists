"""review pictures (evaluated rig mesh from capx.py). ghost = start, solid blue = end, red = faces more than hot_mm from the compared pose, dark lines = the solver's puppet joints
(where they do not lie on the mesh the rig did not follow), yellow x = last mouse target, magenta circles = pinned joints. Uses v5_3/scripts/drawr.py."""
import sys, os, json, textwrap
sys.dont_write_bytecode = True
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/scripts"))
import numpy as np
import drawr as D
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/cloudrig/review/")
D.PIC = RV + "pictures/"; os.makedirs(D.PIC, exist_ok=True)
Z = {}
def z(n):
    if n not in Z: Z[n] = np.load(RV + "out/cap_%s.npz" % n)
    return Z[n]
def col(n, sc, k, head, txt, cmp=None, hot=30.0):
    a = z(n); key = "%s_%d" % (sc, k); info = json.loads(str(a[key + "|info"]))
    c = dict(F=a["FACES"], par=a["parent"], X0=a[sc + "|X0"].astype(float), X1=a[key + "|X1"].astype(float), P1=a[key + "|P1"].astype(float), tgt=a[key + "|target"].astype(float), head=head, hot_mm=hot,
             cap=textwrap.fill(txt + "  [mouse miss %.0f mm, rig vs solver %.0f mm, read-back %.0f mm, pin slip %.1f mm]" % (info["miss_mm"], info["gap_max_mm"], info["readback_mm"], info["slip_max_mm"]), 46),
             pins=[a[key + "|Prig"][int(j)] for j in a[key + "|pins"]])
    if cmp is not None: c["Xcmp"] = z(cmp[0])["%s_%d|X1" % (cmp[1], cmp[2])].astype(float)
    return c
_panel = D.panel
def panel(fig, x, w, c, views, lim):
    _panel(fig, x, w, c, views, lim)
    for ax, view in zip(fig.axes[-len(views):], views):
        for q in c.get("pins", []):
            xy = D.proj(np.asarray(q)[None], view)[0]; ax.plot([xy[0]], [xy[1]], marker="o", mfc="none", mec="#c2185b", ms=8, mew=1.6, zorder=5)
D.panel = panel
which = sys.argv[1].split(",") if len(sys.argv) > 1 else ["1", "2", "3", "4", "5"]
if "1" in which:
    D.sheet("rv1_chest_pull_share_rule.png", "Chest pulled, kit as frozen vs the share-rule patch (stored IK state, map LIKORc + read Hips)", [
        col("st_stock", "SH1", 0, "frozen kit: chest 100 mm fwd, hips pinned", "The chest does not move: hold of the dragged chest + share rule allow no bend", cmp=("st_patch", "SH1", 0)),
        col("st_patch", "SH1", 0, "patched: same drag", "The waist bends, both spine joints alike (red = differs from the frozen kit by > 30 mm)", cmp=("st_stock", "SH1", 0)),
        col("st_stock", "SH3", 2, "frozen kit: chest back, side, fwd (feet)", "Upright block over bent knees, spine straight", cmp=("st_patch", "SH3", 2)),
        col("st_patch", "SH3", 2, "patched: same three drags", "The spine leans with the drag", cmp=("st_stock", "SH3", 2))],
        "Ghost = start, blue = end, red = > 30 mm from the other column of the pair, dark lines = solver joints, x = mouse, circles = pins.", group=2)
if "2" in which:
    D.sheet("rv2_ordinary_twist_readback.png", "Ordinary torso twists: map as given (LIKOR) vs LIKORc (read: Chest), stored IK state", [
        col("st_LIKOR", "TW3", 1, "LIKOR: L hand across, then R hand back", "Second drag: the rig's left arm and the solver disagree by 150 mm (dark lines off the mesh)", cmp=("st_LIKORc", "TW3", 1)),
        col("st_LIKORc", "TW3", 1, "LIKORc: same", "Rig and solver agree within 1 mm", cmp=("st_LIKOR", "TW3", 1)),
        col("st_LIKOR", "TW1", 2, "LIKOR: shoulder back, look, shoulder fwd", "Hips pinned: after three ordinary drags the solver's pose is 160 mm from the rig", cmp=("st_LIKORc", "TW1", 2)),
        col("st_LIKORc", "TW1", 2, "LIKORc: same", "", cmp=("st_LIKOR", "TW1", 2))],
        "Red = > 30 mm from the other map's result. Dark lines = the solver's joints: where they leave the mesh, the next press starts from a wrong pose.", group=2)
if "3" in which:
    D.sheet("rv3_handmade_start.png", "Hand-made start (chest 35, hips -20, head 30 deg), stored IK", [
        col("st_LIKORc", "HP", 0, "LIKORc: R hand forward, hips pinned", "Hips twist unread: both feet pins are 16 mm off the rig's feet and pull them; IK elbow 56 mm off the solver", cmp=("st_stock", "HP", 0), hot=8.0),
        col("st_stock", "HP", 0, "LIKORc + read: Hips", "Feet stay (0.0 mm); the IK elbow is still 56 mm off the solver during the drag", cmp=("st_LIKORc", "HP", 0), hot=8.0)],
        "Red = > 8 mm from the other column. Dark lines = solver joints.", size=(9, 11), group=2)
if "4" in which:
    D.sheet("rv4_weak_map_T_stored.png", "Weak map T in the stored state (FK-Spine / FK-Chest overridden, nothing writes the spine) vs LIKORc + read Hips", [
        col("st_weak", "TW3", 1, "T: hand across, then back", "Hands end 47-51 mm from the mouse, the solver's arm 146 mm from the rig", cmp=("st_ch_hd", "TW3", 1)),
        col("st_ch_hd", "TW3", 1, "LIKORc+Hips: same", "", cmp=("st_weak", "TW3", 1)),
        col("st_weak", "HD", 0, "T: head down, hips pinned", "Head stops 176 mm from the mouse; only a red line after release says so", cmp=("st_ch_hd", "HD", 0)),
        col("st_ch_hd", "HD", 0, "LIKORc+Hips: same", "", cmp=("st_weak", "HD", 0))],
        "Red = > 30 mm from the other map. x = mouse.", group=2)
if "5" in which:
    D.sheet("rv5_fk_spine_compression.png", "FK state: the CloudRig FK spine shortens when it bends (the pivot of FK-Spine sits mid-bone); stored IK state for comparison (patched kit, LIKORc + read Hips)", [
        col("fk_patch", "SH1", 0, "FK: chest 100 mm fwd, hips pinned", "Rig 18 mm off the solver (= segment shortening), miss 37 mm", cmp=("st_patch", "SH1", 0), hot=10.0),
        col("st_patch", "SH1", 0, "stored IK: same", "6 mm, miss 23 mm", cmp=("fk_patch", "SH1", 0), hot=10.0),
        col("fk_patch", "HD", 1, "FK: head down then aside", "17 mm off the solver", hot=10.0, cmp=("st_ch_hd", "HD", 1)),
        col("st_ch_hd", "HD", 1, "stored IK: same", "3 mm", hot=10.0, cmp=("fk_patch", "HD", 1))],
        "Red = > 10 mm from the other state.", group=2)
if "6" in which:
    D.sheet("rv6_handmade_twist40_snap.png", "Chest twisted 40 deg by hand, then a hand drag (stored IK)", [
        col("h40_ch", "H40", 0, "LIKORc + read Hips (spine2 twist +-0.45 rad)", "The read pose is clamped to 25.8 deg: the first move snaps the body (mesh jump 269 mm), the hand ends 182 mm from the mouse", cmp=("h40_tw", "H40", 0)),
        col("h40_tw", "H40", 0, "same + spine2 twist +-1.0 rad", "No snap (0.1 mm), hand 10 mm from the mouse", cmp=("h40_ch", "H40", 0))],
        "Ghost = the pose made by hand, blue = after the drag, red = > 30 mm from the other column, dark lines = solver joints, x = mouse.", size=(9, 11), group=2)
