# Time and memory of the layer operators and their undo/redo at 4K. env FLOAT=0|1, SIZE=4096, LIMIT_MB (undo memory limit, 0=off)
import bpy, numpy as np, os, time, ctypes, ctypes.wintypes as wt
FLT = os.environ.get("FLOAT", "0") == "1"
SIZE = int(os.environ.get("SIZE", "4096"))
LIMIT = int(os.environ.get("LIMIT_MB", "0"))
TAG = os.environ.get("TAG", "m_%s" % ("float" if FLT else "byte"))
D = r"D:\bfa_wt\paint-spike2\tmp"
OUT = os.path.join(D, "measure_%s.txt" % TAG); open(OUT, "w").close()
os.environ["BFA_LAYERS_LOG"] = os.path.join(D, "oplog_%s.txt" % TAG)
if os.path.exists(os.environ["BFA_LAYERS_LOG"]): os.remove(os.environ["BFA_LAYERS_LOG"])
def log(*a):
    s = " ".join(str(x) for x in a); print("RESULT", s, flush=True)
    with open(OUT, "a") as f: f.write(s + "\n")
class PMC(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
_k32 = ctypes.WinDLL("kernel32", use_last_error=True); _ps = ctypes.WinDLL("psapi", use_last_error=True)
_k32.GetCurrentProcess.restype = ctypes.c_void_p
_ps.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.DWORD]
def rss_mb():
    c = PMC(); c.cb = ctypes.sizeof(c)
    _ps.GetProcessMemoryInfo(_k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.WorkingSetSize / 2**20
S = {"i": 0}
def ctx(): return bpy.context.temp_override(window=S["win"], area=S["area"], region=S["region"])
def op(name, **kw):
    with ctx(): return getattr(bpy.ops.image, name)(image="flat", **kw)
def dense(name, seed, alpha=0.7):
    im = bpy.data.images.new(name, SIZE, SIZE, alpha=True, float_buffer=FLT)
    rng = np.random.default_rng(seed)
    a = np.full((SIZE, SIZE, 1), alpha, np.float32)
    px = np.concatenate([rng.random((SIZE, SIZE, 3), dtype=np.float32) * (a if FLT else 1), a], -1)
    im.pixels.foreach_set(px.ravel()); return im
def timed(label, f, undo_bytes_from_log=True):
    r0 = rss_mb(); t = time.perf_counter(); f(); dt = (time.perf_counter() - t) * 1000
    r1 = rss_mb()
    with ctx():
        t = time.perf_counter(); bpy.ops.ed.undo(); tu = (time.perf_counter() - t) * 1000
        t = time.perf_counter(); bpy.ops.ed.redo(); tr = (time.perf_counter() - t) * 1000
    ub = 0
    try:
        ub = int([l for l in open(os.environ["BFA_LAYERS_LOG"]) if l.startswith("OPSTAT")][-1].split("undo_bytes=")[1])
    except Exception: pass
    log("%-22s op %8.0f ms | undo %8.0f ms | redo %8.0f ms | undo step data %8.1f MB | RSS %+8.0f MB" % (label, dt, tu, tr, ub / 2**20, r1 - r0))
def run():
    ts = bpy.context.scene.tool_settings; ts.image_paint.mode = 'IMAGE'
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D'); area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    S.update(win=win, area=area, region=next(r for r in area.regions if r.type == 'WINDOW'))
    bpy.context.preferences.edit.undo_steps = 64
    bpy.context.preferences.edit.undo_memory_limit = LIMIT
    flat = dense("flat", 1, 1.0); sp.image = flat
    src = dense("src_img", 2, 0.6)
    log("setup float=%s size=%d undo_memory_limit=%d MB; RSS %.0f MB; one layer = %.0f MB" % (FLT, SIZE, LIMIT, rss_mb(), SIZE * SIZE * (16 if FLT else 4) / 2**20))
    with ctx(): bpy.ops.ed.undo_push(message="s0")
    timed("make_layered", lambda: op("bfa_make_layered"))
    timed("layer_new", lambda: op("bfa_layer_new"))
    timed("new_from_image (dense)", lambda: op("bfa_layer_new_from_image", source="src_img"))
    timed("duplicate (dense)", lambda: op("bfa_layer_duplicate"))
    timed("set opacity", lambda: op("bfa_layer_set", opacity=0.5))
    timed("move", lambda: op("bfa_layer_move", direction=-1))
    timed("move back", lambda: op("bfa_layer_move", direction=1))
    timed("merge_down (dense)", lambda: op("bfa_layer_merge_down"))
    timed("delete (dense)", lambda: op("bfa_layer_delete", index=1))
    # file size
    f = bpy.data.images["flat"]; n = f["bfa_paint"]["count"]
    t = time.perf_counter(); op("bfa_layers_pack"); tp = (time.perf_counter() - t) * 1000
    p = os.path.join(D, "m_%s.blend" % TAG)
    t = time.perf_counter()
    with ctx(): bpy.ops.wm.save_as_mainfile(filepath=p)
    ts_ = (time.perf_counter() - t) * 1000
    log("pack %d layers+flat: %.0f ms; save %.0f ms; file %.1f MB" % (n, tp, ts_, os.path.getsize(p) / 2**20))
    with ctx():
        bpy.ops.wm.save_as_mainfile(filepath=p)  # re-save after pack
    # undo memory behaviour: many dense duplicates
    n0 = 0
    for i in range(8):
        op("bfa_layer_duplicate")
    with ctx(): bpy.ops.image.bfa_undo_dump(tag="after8dups")
    lines = open(os.environ["BFA_LAYERS_LOG"]).read().split("UNDODUMP after8dups")[1].splitlines()
    steps = [l for l in lines if l.startswith("UNDOSTEP")]
    tot = sum(int(l.split("bytes=")[1].split()[0]) for l in steps)
    log("after 8 dense duplicates: %d undo steps in stack, sum of step data %.0f MB, RSS %.0f MB" % (len(steps), tot / 2**20, rss_mb()))
def phase():
    try: run()
    except Exception as e:
        import traceback; log("EXCEPTION", repr(e), traceback.format_exc().replace("\n", " | "))
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(phase, first_interval=1.0)
