# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 7 bisect, plain bpy: which image setting makes a global undo drop the pixels of an unpacked generated image.
# Result: only writing colorspace_settings.name (even the same value). Run in Bforartists or vanilla Blender.
import numpy as np, bpy
N=16
def pat(s):
    a=np.random.default_rng(s).random((N,N,4),dtype=np.float32); a[...,3]=1; return a
def gp(im):
    b=np.empty(N*N*4,np.float32); im.pixels.foreach_get(b); return b.reshape(N,N,4)
def run(name, setup):
    bpy.ops.wm.read_homefile(use_empty=True)
    h=bpy.data.images.new("holder",4,4); h.use_fake_user=True
    im=bpy.data.images.new("t",N,N,alpha=True)
    h["r"]=im
    setup(im)
    a=pat(1); im.pixels.foreach_set(a.ravel()); im.update()
    bpy.ops.ed.undo_push(message="base")
    bpy.data.images.new("u",4,4)
    bpy.ops.ed.undo_push(message="x")
    bpy.ops.ed.undo()
    print("BIS>", name, "kept" if np.allclose(gp(bpy.data.images["t"]),a,atol=3e-3) else "LOST", flush=True)
run("plain", lambda im: None)
run("colorspace set", lambda im: setattr(im.colorspace_settings,"name","sRGB"))
run("alpha_mode set STRAIGHT", lambda im: setattr(im,"alpha_mode","STRAIGHT"))
def z(im):
    im.pixels.foreach_set(np.zeros(N*N*4,np.float32)); im.update()
run("pixels set twice", z)
def rd(im):
    gp(im)
run("pixels read before", rd)
run("update() only", lambda im: im.update())
