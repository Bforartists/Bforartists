# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""helpers: .nsd record -> arguments of puppet_native (shared by the replay and the robustness tests)"""
import numpy as np

SKEL_KEYS = ["N", "parent", "P0", "Q", "kind", "hinge_axis_loc", "lo", "hi", "hlo", "hhi", "anc", "rules_j", "rules_A", "rules_lo", "rules_hi", "rules_act"]


ARR_SET = {"pos_spring", "k_all", "kcol", "twist_k", "orient_joints", "hold_joints", "tw_joints", "share_groups_flat", "share_groups_off", "swivel_chains"}


def item(a): return a.item() if isinstance(a, np.ndarray) and a.size == 1 and a.ndim <= 1 else a


def spec_from(rec_skel, d, hdr):
    sk = {k: (item(rec_skel[k]) if k == "N" else rec_skel[k]) for k in SKEL_KEYS}; sk["off"] = d["off"]; sk["rest_len"] = d["rest_len"]
    st = {k[2:]: (v if k[2:] in ARR_SET else item(v)) for k, v in d.items() if k.startswith("s.")}
    st["swivel_chains"] = np.asarray(d["s.swivel_chains"]).reshape(-1, 3)
    gl = {k[2:]: item(v) for k, v in hdr.items() if k.startswith("g.")}
    return sk, st, gl


def args_from(d):
    pins = []
    for i in range(int(d["n_pins"])):
        pins.append((int(d["pins_j"][i]), d["pins_xyz"][i], (int(d["pins_c"][i][0]), float(d["pins_c"][i][1])) if d["pins_hasc"][i] else None))
    drag = None
    if d["has_drag"]: drag = (int(d["drag_j"]), d["drag_xyz"]) + ((d["drag_grab"],) if d["has_grab"] else ())
    kw = dict(pin_rot=[int(x) for x in d["pin_rot"]], pin_rot_w={int(j): d["prw_W"][i] for i, j in enumerate(d["prw_j"])} or None, frozen=[int(x) for x in d["frozen"]], frozen_root=bool(d["frozen_root"]), carry=bool(d["carry"]),
              tol=(d["tol"].item() if d["has_tol"] else None), lam0=(d["lam0"].item() if d["has_lam0"] else None), max_iter=(int(d["max_iter_arg"]) if d["has_max_iter"] else None), stop_rel=(d["stop_rel"].item() if d["has_stop_rel"] else None),
              dcost=(d["dcost"].item() if d["has_dcost"] else None), kscale=(d["kscale"] if d["has_kscale"] else None), root_k=d["root_k"].item(), frame_carry=({int(j): int(d["fc_c"][i]) for i, j in enumerate(d["fc_j"])} or None),
              carry_mode={0: "rigid", 1: "hang", 2: "room"}[int(d["carry_mode"])], arm_roots=[int(x) for x in d["arm_roots"]],
              soft_pins=[(int(j), d["sp_pt"][i], ((int(d["sp_c"][i][0]), float(d["sp_c"][i][1])) if d["sp_hasc"][i] else None), float(d["sp_s"][i])) for i, j in enumerate(d["sp_j"])],
              soft_rot={int(j): (d["sr_W"][i], float(d["sr_s"][i])) for i, j in enumerate(d["sr_j"])} or None, bend_k=(d["bend_k"] if d["has_bend_k"] else None), no_share=bool(d["no_share"]), chest_free=bool(d["chest_free"]))
    if d["deadline_given"] and bool(d["o.deadline_hit"]): kw["budget"] = int(d["o.iters"])
    return (d["root"], d["rv"], d["ref_rv"], d["ref_W"], d["ref_P"], pins, drag), kw


