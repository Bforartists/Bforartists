import bpy, gpu, sys, traceback
print("PROBE gpu attrs", dir(gpu))
gpu.init() if hasattr(gpu, "init") else print("PROBE no gpu.init")
print("PROBE backend:", gpu.platform.backend_type_get(), gpu.platform.renderer_get(), gpu.platform.vendor_get(), gpu.platform.version_get())
print("PROBE builtins:", [n for n in dir(gpu.shader) ])
try:
    print("PROBE shader names:", gpu.shader.from_builtin)
    for n in ("UNIFORM_COLOR","POLYLINE_UNIFORM_COLOR","POLYLINE_FLAT_COLOR","FLAT_COLOR","SMOOTH_COLOR","3D_UNIFORM_COLOR","3D_POLYLINE_UNIFORM_COLOR","3D_FLAT_COLOR"):
        try:
            s = gpu.shader.from_builtin(n); print("PROBE shader ok", n)
        except Exception as e: print("PROBE shader FAIL", n, type(e).__name__, str(e)[:100])
except Exception as e: print("PROBE", e)
try:
    off = gpu.types.GPUOffScreen(256, 256)
    print("PROBE offscreen ok")
    with off.bind():
        fb = gpu.state.active_framebuffer_get()
        fb.clear(color=(1, 0, 0, 1))
        buf = fb.read_color(0, 0, 4, 4, 4, 0, 'UBYTE')
        print("PROBE read", list(buf.to_list()[0][0]) if hasattr(buf,'to_list') else buf)
    off.free()
except Exception as e:
    print("PROBE offscreen FAIL", type(e).__name__, e)
