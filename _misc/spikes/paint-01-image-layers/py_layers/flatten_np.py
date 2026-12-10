# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Part B: numpy flatten baseline for the FORMAT.md layer stack.

Run (correctness + timings): bforartists.exe --factory-startup -b --python flatten_np.py [-- quick]

Blend maths live in bfa_paint_layers_spike/blend_np.py (see its header). Alpha follows the buffer
type: float premultiplied, byte straight (FORMAT.md); `premul=True` selects the float convention.
IMB_BLEND_ADD / IMB_BLEND_MUL in imbuf may differ in detail on alpha < 1: the C++ spike must be
compared against this on semi transparent pixels.
"""
import sys, time, statistics
import numpy as np

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bfa_paint_layers_spike.blend_np import MIX, ADD, MUL, blend_into, flatten as _flatten, premultiply


def flatten(layers, shape, rect=None, premul=False):
    return _flatten(layers, shape, rect, premul)


# ------------------------------------------------------------------ correctness
def px(r, g, b, a, h=2, w=2):
    p = np.empty((h, w, 4), np.float32)
    p[:] = (r, g, b, a)
    return p


def close(x, y, tol=1e-5):
    return np.allclose(np.asarray(x, np.float32), np.asarray(y, np.float32), atol=tol)


def correctness():
    res = []

    def chk(name, got, exp):
        ok = close(got, exp)
        res.append(ok)
        print(("PASS " if ok else "FAIL ") + name, "got", np.round(np.asarray(got).ravel()[:4], 5), "expected", exp)

    S = (2, 2)
    # 1. single opaque mix
    chk("opaque mix over transparent", flatten([{"px": px(1, 0, 0, 1)}], S)[0, 0], (1, 0, 0, 1))
    # 2. 50% opacity mix over transparent keeps colour, alpha 0.5 (straight)
    chk("50% mix over transparent", flatten([{"px": px(1, 0, 0, 1), "opacity": .5}], S)[0, 0], (1, 0, 0, .5))
    # 3. blue opaque over red opaque 25% opacity -> (0.75, 0, 0.25, 1)
    chk("25% blue over opaque red", flatten([{"px": px(1, 0, 0, 1)}, {"px": px(0, 0, 1, 1), "opacity": .25}], S)[0, 0], (.75, 0, .25, 1))
    # 4. half-alpha blue over opaque red at opacity 1 -> (0.5,0,0.5,1)
    chk("alpha .5 blue over red", flatten([{"px": px(1, 0, 0, 1)}, {"px": px(0, 0, 1, .5)}], S)[0, 0], (.5, 0, .5, 1))
    # 5. half-alpha red over half-alpha green: ao = .5+.5*.5=.75 ; premult = .5*red + .5*.5*green = (.5,.25,0) -> straight (.6667,.3333,0)
    chk("alpha .5 red over alpha .5 green", flatten([{"px": px(0, 1, 0, .5)}, {"px": px(1, 0, 0, .5)}], S)[0, 0], (2 / 3, 1 / 3, 0, .75))
    # 6. add: opaque (0.2,0.3,0.4) + opaque (0.5,0.5,0.5) at 1.0 -> (.7,.8,.9,1)
    chk("add opaque", flatten([{"px": px(.2, .3, .4, 1)}, {"px": px(.5, .5, .5, 1), "blend": ADD}], S)[0, 0], (.7, .8, .9, 1))
    # 7. add at 50% opacity -> .2+.25 = .45
    chk("add 50%", flatten([{"px": px(.2, .3, .4, 1)}, {"px": px(.5, .5, .5, 1), "blend": ADD, "opacity": .5}], S)[0, 0], (.45, .55, .65, 1))
    # 8. multiply opaque: (.5,.5,.5)*(.4,.8,1) = (.2,.4,.5)
    chk("multiply opaque", flatten([{"px": px(.4, .8, 1, 1)}, {"px": px(.5, .5, .5, 1), "blend": MUL}], S)[0, 0], (.2, .4, .5, 1))
    # 9. multiply 50% -> lerp(.4,.2,.5)=.3 ; .8->.6 ; 1->.75
    chk("multiply 50%", flatten([{"px": px(.4, .8, 1, 1)}, {"px": px(.5, .5, .5, 1), "blend": MUL, "opacity": .5}], S)[0, 0], (.3, .6, .75, 1))
    # 10. multiply over transparent backdrop -> just the source (ab=0)
    chk("multiply over transparent", flatten([{"px": px(.5, .5, .5, 1), "blend": MUL}], S)[0, 0], (.5, .5, .5, 1))
    # 11. hidden skipped, reference skipped
    chk("hidden layer skipped", flatten([{"px": px(1, 0, 0, 1)}, {"px": px(0, 0, 1, 1), "visible": 0}], S)[0, 0], (1, 0, 0, 1))
    chk("reference layer skipped", flatten([{"px": px(1, 0, 0, 1), "reference": 1}, {"px": px(0, 1, 0, 1)}], S)[0, 0], (0, 1, 0, 1))
    chk("only reference -> transparent", flatten([{"px": px(1, 0, 0, 1), "reference": 1}], S)[0, 0], (0, 0, 0, 0))
    # float / premultiplied convention: 50% blue stored as (0,0,.25,.5) over opaque red -> (.5,0,.25,1)
    chk("PREMUL float: 50% blue over red", flatten([{"px": px(1, 0, 0, 1)}, {"px": px(0, 0, .25, .5)}], S, premul=True)[0, 0], (.5, 0, .25, 1))
    chk("PREMUL float: opacity .5 on opaque blue over red", flatten([{"px": px(1, 0, 0, 1)}, {"px": px(0, 0, 1, 1), "opacity": .5}], S, premul=True)[0, 0], (.5, 0, .5, 1))
    chk("PREMUL float: premult red a.5 over premult green a.5", flatten([{"px": px(0, .5, 0, .5)}, {"px": px(.5, 0, 0, .5)}], S, premul=True)[0, 0], (.5, .25, 0, .75))
    chk("PREMUL float: add of half alpha (premult .25 grey) onto opaque .2", flatten([{"px": px(.2, .2, .2, 1)}, {"px": px(.25, .25, .25, .5), "blend": ADD}], S, premul=True)[0, 0], (.45, .45, .45, 1))
    # 12. rectangle equals crop of whole
    rng = np.random.default_rng(3)
    Ls = [{"px": rng.random((64, 64, 4), dtype=np.float32), "opacity": float(rng.random()), "blend": int(rng.integers(0, 3))} for _ in range(6)]
    whole = flatten(Ls, (64, 64))
    rect = flatten(Ls, (64, 64), (10, 20, 40, 50))
    ok = close(rect, whole[20:50, 10:40])
    res.append(ok)
    print(("PASS " if ok else "FAIL ") + "rect equals crop of whole (random 6 layers, mixed modes)")
    return all(res)


# ------------------------------------------------------------------ timings
def med(f, n):
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        f()
        ts.append(time.perf_counter() - t)
    return statistics.median(ts)


def timings(quick=False):
    import bpy
    sizes = [2048, 4096] if quick else [2048, 4096, 8192]
    print("\nsize  layers  region      blend_ms   (blend only, layers already numpy float32)")
    rows = []
    for S in sizes:
        pool_n = 4 if S >= 8192 else 6
        rng = np.random.default_rng(0)
        pool = [rng.random((S, S, 4), dtype=np.float32) for _ in range(pool_n)]
        for nl in (5, 30):
            for label, modes in (("mix-only", False), ("mixed", True)):
                layers = [{"px": pool[i % pool_n], "opacity": 0.8,
                           "blend": ((MUL if i % 5 == 4 else ADD if i % 7 == 6 else MIX) if modes else MIX)} for i in range(nl)]
                rw = 5 if S <= 2048 else 3 if S <= 4096 else (3 if nl == 5 and not modes else 1)
                tw = med(lambda: flatten(layers, (S, S)), rw)
                tr = med(lambda: flatten(layers, (S, S), (512, 512, 768, 768)), 9)
                rows.append((S, nl, label, tw * 1e3, tr * 1e3))
                print(f"BLEND {S:5d} {nl:3d} {label:8s} whole {tw * 1e3:10.1f} ms (median of {rw})   256x256 {tr * 1e3:8.2f} ms (median of 9)", flush=True)
        del pool
    # --- foreach_get / foreach_set, per image
    print("\nsize  type    get_ms   set_ms   pixel_slice_rect_read_ms(256 rows x 256px)")
    for S in sizes:
        for isfloat in (False, True):
            if isfloat and S >= 8192:
                pass  # 1 GB buffer, still ok on this box
            im = bpy.data.images.new("t%d%d" % (S, isfloat), S, S, alpha=True, float_buffer=isfloat)
            buf = np.empty(S * S * 4, np.float32)
            src = np.random.default_rng(1).random(S * S * 4, dtype=np.float32)
            im.pixels.foreach_set(src)
            reps = 5 if S <= 4096 else 3
            tg = med(lambda: im.pixels.foreach_get(buf), reps)
            ts = med(lambda: im.pixels.foreach_set(src), reps)
            # reading a rectangle through slices (no foreach offset exists)
            def rect_read():
                rows_ = []
                for y in range(512, 768):
                    o = (y * S + 512) * 4
                    rows_.append(np.array(im.pixels[o:o + 256 * 4], np.float32))
                return rows_
            tsl = med(rect_read, 1) if (S <= 4096 and not isfloat) else float("nan")
            print(f"{S:5d} {'float' if isfloat else 'byte ':5s} {tg * 1e3:8.1f} {ts * 1e3:8.1f} {tsl * 1e3:10.1f}", flush=True)
            # update() cost (GPU re-upload flag etc. headless: just marks)
            bpy.data.images.remove(im)


if __name__ == "__main__":
    ok = correctness()
    print("CORRECTNESS", "ALL PASS" if ok else "FAILURES")
    if "bpy" in sys.modules or True:
        try:
            timings(quick="quick" in sys.argv)
        except ImportError:
            print("no bpy: timings of foreach skipped")
