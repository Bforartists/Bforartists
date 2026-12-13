# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round 8, item 7 (from the reviewer's s9): several layers with the pivot Individual Origins (not tested by the author): rotate and scale each layer about its own
centre. Also: selection keys survive save + reopen of the .blend (checked in s9b, background)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv8 import *

T = Test("fix8_individual_origins")


def centre(v):
    lw, lh = v["size"]
    return (lw / 2 + v["ox"], lh / 2 + v["oy"])


def gen():
    setup_editor('VIEW')
    yield 0.5
    fresh(4)
    setl(1, offset_x=10.0, offset_y=-5.0, rotation=0.3, scale=0.7)
    setl(2, offset_x=-12.0, offset_y=6.0, rotation=-0.5, scale=0.9)
    setl(3, offset_x=3.0, offset_y=8.0, rotation=0.3, scale=0.5)
    sel([1, 2, 3], active=3)
    S["space"].pivot_point = 'INDIVIDUAL_ORIGINS'
    yield 0.3
    before = [vals(i) for i in (1, 2, 3)]
    r, m = xf(bpy.ops.transform.rotate, value=0.4, orient_axis='Z')
    yield 0.4
    after = [vals(i) for i in (1, 2, 3)]
    for b, a, i in zip(before, after, (1, 2, 3)):
        cb, ca = centre(b), centre(a)
        T.check("Individual Origins rotate: layer %d centre stays (%.3f,%.3f)->(%.3f,%.3f), rotation changed by 0.4 in magnitude" % (i, cb[0], cb[1], ca[0], ca[1]),
                abs(cb[0] - ca[0]) < 1e-3 and abs(cb[1] - ca[1]) < 1e-3 and abs(abs(a["r"] - b["r"]) - 0.4) < 1e-4, (b, a, r, m))
    def setup():
        fresh(4)
        setl(1, offset_x=10.0, offset_y=-5.0, rotation=0.3, scale=0.7)
        setl(2, offset_x=-12.0, offset_y=6.0, rotation=-0.5, scale=0.9)
        setl(3, offset_x=3.0, offset_y=8.0, rotation=0.3, scale=0.5)
        sel([1, 2, 3], active=3)
    setup()
    yield 0.3
    before = [vals(i) for i in (1, 2, 3)]
    r, m = xf(bpy.ops.transform.resize, value=(1.5, 1.5, 1.5))
    yield 0.4
    after = [vals(i) for i in (1, 2, 3)]
    for b, a, i in zip(before, after, (1, 2, 3)):
        cb, ca = centre(b), centre(a)
        T.check("Individual Origins scale: layer %d centre stays, scale x1.5" % i,
                abs(cb[0] - ca[0]) < 1e-3 and abs(cb[1] - ca[1]) < 1e-3 and abs(a["s"] - b["s"] * 1.5) < 1e-4, (b, a))
    # gizmo pivot for Individual Origins: what does layer_gizmo2d_pivot use? (only reported)
    setup()
    S["space"].pivot_point = 'MEDIAN_POINT'
    yield 0.3
    before = [vals(i) for i in (1, 2, 3)]
    r, m = xf(bpy.ops.transform.resize, value=(2.0, 2.0, 2.0))
    yield 0.4
    after = [vals(i) for i in (1, 2, 3)]
    mc = [sum(centre(b)[k] for b in before) / 3 for k in (0, 1)]
    ok = True
    det = []
    for b, a in zip(before, after):
        cb, ca = centre(b), centre(a)
        ex = (mc[0] + (cb[0] - mc[0]) * 2, mc[1] + (cb[1] - mc[1]) * 2)
        det.append((round(ca[0], 3), round(ca[1], 3), round(ex[0], 3), round(ex[1], 3)))
        ok = ok and abs(ca[0] - ex[0]) < 1e-2 and abs(ca[1] - ex[1]) < 1e-2
    T.check("Median pivot scale x2 about the mean of the layer centres", ok, det)
    # Individual Origins with the single cage tool: one layer is not affected (centre stays too)
    setup()
    S["space"].pivot_point = 'INDIVIDUAL_ORIGINS'
    yield 0.3
    before = [vals(i) for i in (1, 2, 3)]
    r, m = xf(bpy.ops.transform.rotate, value=-0.9, orient_axis='Z')
    yield 0.4
    after = [vals(i) for i in (1, 2, 3)]
    T.check("Individual Origins rotate by -0.9: every centre stays",
            all(abs(centre(b)[0] - centre(a)[0]) < 1e-3 and abs(centre(b)[1] - centre(a)[1]) < 1e-3 for b, a in zip(before, after)), (before, after))
    S["space"].pivot_point = 'BOUNDING_BOX_CENTER'
    setup()
    yield 0.3
    before = [vals(i) for i in (1, 2, 3)]
    r, m = xf(bpy.ops.transform.rotate, value=0.4, orient_axis='Z')
    yield 0.4
    after = [vals(i) for i in (1, 2, 3)]
    T.check("control: with the bounding box pivot the layers DO orbit (centres move)",
            any(abs(centre(b)[0] - centre(a)[0]) > 1e-2 for b, a in zip(before, after)), (before, after))
    S["space"].pivot_point = 'BOUNDING_BOX_CENTER'


run_gen(T, gen)
