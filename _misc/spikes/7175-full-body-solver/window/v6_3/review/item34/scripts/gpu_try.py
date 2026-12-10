import sys, traceback
print("GPU_TRY start", flush=True)
import gpu
print('GPU_TRY has init', hasattr(gpu,'init'), flush=True)
try:
    gpu.init(); print('GPU_TRY init ok', flush=True)
except Exception as e: print('GPU_TRY init fail', repr(e), flush=True)
try:
    import gpu
    print("GPU_TRY backend:", gpu.platform.backend_type_get(), flush=True)
except Exception as e: print("GPU_TRY platform fail", repr(e), flush=True)
try:
    off = gpu.types.GPUOffScreen(64, 64); print("GPU_TRY offscreen created", flush=True)
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=(1, 0, 0, 1)); buf = fb.read_color(0, 0, 4, 4, 4, 0, 'UBYTE'); print("GPU_TRY read", list(buf.to_list()[0][0]) if hasattr(buf, 'to_list') else buf, flush=True)
    off.free()
except Exception as e: print("GPU_TRY offscreen fail", repr(e), flush=True); traceback.print_exc()
print("GPU_TRY done", flush=True)
