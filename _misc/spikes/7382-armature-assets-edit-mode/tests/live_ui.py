# SPDX-License-Identifier: GPL-2.0-or-later
"""Finds a button of the tool settings bar on the screen: the header is laid out by Blender and Python cannot ask where a button is, so a small picture of the button's text
(tests/ui/*.png, cut from an earlier screenshot of the same theme and size) is looked for in the header row of a fresh screenshot. -> window coordinates (y up) or None."""
import os
import numpy as np
import live_lib as L


def find(name, row=(78, 112), limit=18.0):
    tmpl = L._load_rgb(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", name + ".png"))
    img = L._load_rgb(L.screenshot("find_" + name))
    h, w, _ = tmpl.shape
    band = img[row[0]:row[1]]
    best = (1e9, None)
    for y in range(band.shape[0] - h + 1):
        win = np.lib.stride_tricks.sliding_window_view(band[y:y + h], w, axis=1)          # (h, x, 3, w)
        d = np.abs(win - tmpl.transpose(0, 2, 1)[:, None]).mean(axis=(0, 2, 3))
        x = int(d.argmin())
        if d[x] < best[0]:
            best = (float(d[x]), (x + w // 2, row[0] + y + h // 2))
    if best[0] > limit:
        L.log("button not found", name, "best difference", round(best[0], 1))
        return None
    return best[1][0], img.shape[0] - best[1][1]
