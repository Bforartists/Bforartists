import bpy, gpu, sys, traceback, numpy as np
gpu.init()
from mathutils import Matrix, Vector
print("PROBE", gpu.platform.backend_type_get())
areas = [(s.name, a.type, [r.type for r in a.regions]) for s in bpy.data.screens for a in s.areas if a.type == 'VIEW_3D']
print("PROBE areas", areas[:3], "windows", len(bpy.context.window_manager.windows))
scr = bpy.context.window.screen; print("PROBE screen", scr.name)
area = [a for a in scr.areas if a.type == 'VIEW_3D'][0]
region = [r for r in area.regions if r.type == 'WINDOW'][0]
space = area.spaces.active
print("PROBE region size", region.width, region.height, space.type)
hit = []
def cb():
    hit.append(1)
h = bpy.types.SpaceView3D.draw_handler_add(cb, (), 'WINDOW', 'POST_VIEW')
off = gpu.types.GPUOffScreen(640, 400)
view = Matrix.Translation((0, 0, -8))
proj = Matrix.OrthoProjection('XY', 4)  # placeholder; build real below
from mathutils import Matrix
import math
def persp(fov, aspect, n, f):
    t = math.tan(fov / 2)
    return Matrix(((1 / (t * aspect), 0, 0, 0), (0, 1 / t, 0, 0), (0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)), (0, 0, -1, 0)))
proj = persp(0.8, 1.6, 0.1, 100)
try:
    off.draw_view3d(bpy.context.scene, bpy.context.view_layer, space, region, view, proj, do_color_management=False, draw_background=True)
    print("PROBE draw_view3d ok, handler hits:", len(hit))
except Exception as e:
    print("PROBE draw_view3d FAIL", type(e).__name__, e)
bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
print("PROBE removed")
