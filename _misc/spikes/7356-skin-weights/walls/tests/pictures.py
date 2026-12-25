# What it is: posed pictures of the wall variants from the stored bench weights (issue #7356). Numpy drawing only.
# Must never: save .blend files.
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "..", "bench"))
import draw
from benchlib import cases as C, poses as PS, metrics as M

COLUMNS = [("native_auto", "today"), ("w_touch", "first core"), ("v_core", "core"),
           ("v_surf", "core walls")]
# case -> list of (pose, coloured bone, view)
WANT = {
    "hand_closed": [("only_middle", "DEF-f_middle.01.L", "top"), ("stress_fist", "DEF-f_middle.01.L", "front")],
    "biped_heavy_dressed": [("fingers90", "DEF-f_middle.01.L", "front"), ("stress_crouch", "DEF-thigh.L", "front")],
    "female_legs_touch": [("hip90", "DEF-thigh.L", "front")],
    "heavy_arm_touch": [("arm_up90", "DEF-upper_arm.L", "front")],
    "body_male_shell_joined": [("stress_kick", "DEF-upper_arm.L", "front")],
    "wing_bird": [("stress_fold", "DEF-wing.01.L", "top")],
}


def main():
    for name, shots in WANT.items():
        case = C.load(name)
        co = np.vstack([p.co for p in case["pieces"]])
        tris, base = [], 0
        for p in case["pieces"]:
            tris += [(f[0] + base, f[i] + base, f[i + 1] + base) for f in p.faces for i in range(1, len(f) - 1)]
            base += len(p.co)
        tris = np.array(tris)
        names = [b["name"] for b in case["bones"]]
        poses = PS.usable(PS.poses_for(case["kind"]), case["bones"])
        for pose, bone, view in shots:
            if pose not in poses or bone not in names:
                print("skip", name, pose, bone, list(poses)[:40])
                continue
            mats = PS.transforms(case["bones"], poses[pose], case["extra"].get("scale", 1.0), case["extra"].get("frame"))
            imgs = []
            for method, label in COLUMNS:
                path = os.path.join(ROOT, "..", "bench", "results", method, name + ".npz")
                if not os.path.exists(path):
                    continue
                z = np.load(path)
                w = M.dense((z["vi"].astype(np.int64), z["bi"].astype(np.int64), z["w"].astype(np.float64)),
                            len(co), len(names))
                wn = w / np.maximum(w.sum(1, keepdims=True), 1e-20)
                posed = PS.skin(co, (z["vi"], z["bi"], z["w"].astype(np.float64)), mats)
                img = draw.render(posed, tris, draw.heat(wn[:, names.index(bone)]), view, 420)
                img = np.pad(img, ((22, 0), (0, max(0, 130 - img.shape[1])), (0, 0)), constant_values=255)
                draw.text(img, 4, 4, label)
                imgs.append(img)
            if imgs:
                draw.png(os.path.join(ROOT, "pics", "%s__%s.png" % (name, pose)), draw.side_by_side(*imgs))
                print("made", name, pose)


main()
