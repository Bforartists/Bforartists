# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Helper of the undo tests: a painting made by hand (opaque base + a top layer with a transform)."""
from pcommon import *


def hand_stack(tag, fw, fh, tw, th, tf=None, seed=5):
    """flat `tag` with an opaque base and a top layer (tw x th) with alpha pattern and transform tf."""
    flat = make_img(tag, fw, fh)
    set_pix(flat, np.zeros((fh, fw, 4), np.float32))
    base = make_img(".%s.base" % tag, fw, fh)
    top = make_img(".%s.top" % tag, tw, th)
    rng = np.random.default_rng(seed)
    b = np.round(rng.random((fh, fw, 4)) * 255) / 255
    b[..., 3] = 1
    set_pix(base, b.astype(np.float32))
    yy, xx = np.mgrid[0:th, 0:tw]
    t = np.zeros((th, tw, 4), np.float32)
    t[..., 0] = xx / tw
    t[..., 1] = yy / th
    t[..., 2] = 0.5
    t[..., 3] = 1
    t[: th // 3, : tw // 3, 3] = 0.0
    if FLT:
        t[..., :3] *= t[..., 3:4]
    set_pix(top, t)
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    g = {"image": top, "name": "top", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}
    g.update(tf or {})
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
        "L001": g}}
    flat.use_fake_user = True
    bpy.ops.image.bfa_layers_flatten(image=tag)
    return flat
