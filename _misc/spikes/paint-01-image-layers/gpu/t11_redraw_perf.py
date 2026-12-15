# Editor redraw time, opacity-change latency, layer drag, GPU memory. 1:1 zoom, region ~1600x900.
# env T11_CONFIGS="size:float:n,size:float:n,..." e.g. 4096:0:5,4096:1:30
import sys, subprocess; sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\gpu")
from harness import *
import statistics
OUT = os.path.join(TMP, os.environ.get("T11_OUT", "t11_out.txt")); S["out"] = OUT
CFG = [tuple(int(v) for v in c.split(":")) for c in os.environ.get("T11_CONFIGS", "4096:0:5").split(",")]

def vram():
    try:
        return int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"]).decode().split()[0])
    except Exception:
        return -1

def sync_handler():
    if S.get("sync"):
        gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, 'FLOAT')

def timed_redraws(n):
    S["sync"] = True
    t = time.perf_counter()
    with ctx():
        bpy.ops.wm.redraw_timer(type='DRAW', iterations=n)
    dt = (time.perf_counter() - t) * 1000 / n
    S["sync"] = False
    return dt

def build(size, flt, n):
    for im in [i for i in bpy.data.images if not i.name.startswith("_")]:
        bpy.data.images.remove(im)
    flat = make_img("pf", size, size, flt)
    if n == 0:
        set_color(flat, [0.5, 0.4, 0.3, 1.0]); return flat   # plain image baseline
    # the flat is only needed as the carrier of the stack; keep it tiny in content (generated, 1 colour)
    grp = {}
    rng = np.random.default_rng(3)
    for i in range(n):
        li = make_img("pf.L%d" % i, size, size, flt)
        a = 1.0 if i == 0 else 0.6
        c = rng.random(3) * (1.0 if not flt else 2.0)
        set_color(li, [c[0] * (a if flt else 1), c[1] * (a if flt else 1), c[2] * (a if flt else 1), a])
        grp["L%03d" % i] = {"image": li, "visible": 1, "opacity": 0.9 if i else 1.0, "blend": 0}
    flat["bfa_paint"] = {"version": 1, "active": n - 1, "count": n, "layers": grp}
    return flat

def run_cfg(size, flt, n):
    tag = "%dK %s %d layers" % (size // 1024, "float" if flt else "byte", n)
    v0 = vram()
    t = time.perf_counter()
    flat = build(size, flt, n)
    log(OUT, tag, "build (CPU) %.1f s" % (time.perf_counter() - t))
    S["flat"] = flat; show(flat)
    with ctx(): bpy.ops.image.view_zoom_ratio(ratio=1.0)
    S["area"].tag_redraw()
    return tag, v0

def measure(tag, v0):
    flat = S["flat"]
    n = flat["bfa_paint"]["count"] if "bfa_paint" in flat else 0
    t = time.perf_counter(); first = timed_redraws(1); 
    log(OUT, tag, "first redraw (texture creation + upload) %.0f ms" % first)
    v1 = vram()
    log(OUT, tag, "VRAM used by process delta (nvidia-smi, whole GPU) %d MiB" % (v1 - v0) if v0 >= 0 else "vram n/a")
    timed_redraws(3)
    runs = [timed_redraws(10) for _ in range(3)]
    log(OUT, tag, "steady redraw per frame ms: %s median %.1f" % ([round(r, 1) for r in runs], statistics.median(runs)))
    if n == 0:
        return
    # opacity change latency: property write + one redraw until the GPU has finished
    lat = []
    for k in range(5):
        flat["bfa_paint"]["layers"]["L%03d" % (n - 1)]["opacity"] = 0.2 + 0.1 * k
        lat.append(timed_redraws(1))
    log(OUT, tag, "opacity change -> visible (write + redraw + GPU wait) ms: %s median %.1f" % ([round(x, 1) for x in lat], statistics.median(lat)))
    # CPU whole image flatten for comparison (output only needed on 4K float 30)
    if size_of(flat) <= 4096 and n in (5, 30):
        t = time.perf_counter(); bpy.ops.image.bfa_layers_flatten(image="pf"); ms = (time.perf_counter() - t) * 1000
        log(OUT, tag, "CPU whole-image flatten (old way of showing an opacity change) %.0f ms" % ms)
    # drag a layer: offset_x changes every redraw (top layer)
    g = flat["bfa_paint"]["layers"]["L%03d" % (n - 1)]
    fr = []
    for k in range(40):
        g["offset_x"] = k * 7; g["offset_y"] = k * 3
        fr.append(timed_redraws(1))
    g["offset_x"] = 0; g["offset_y"] = 0
    log(OUT, tag, "drag top layer (offset every redraw, bilinear path): median %.1f ms p95 %.1f ms max %.1f" % (
        statistics.median(fr), sorted(fr)[int(len(fr) * 0.95) - 1], max(fr)))

def size_of(flat): return flat.size[0]

steps = []
def mk(c):
    def a():
        S["cur"] = run_cfg(c[0], c[1], c[2])
    def b():
        measure(*S["cur"])
    return [a, lambda: None, b]
def s_setup():
    setup_editor('VIEW')
    S["sync_handle"] = bpy.types.SpaceImageEditor.draw_handler_add(sync_handler, (), 'WINDOW', 'POST_PIXEL')
    log(OUT, "gpu", gpu.platform.renderer_get(), gpu.platform.backend_type_get(), gpu.platform.version_get())
steps = [s_setup]
for c in CFG: steps += mk(c)
run_steps(steps, interval=1.0)
