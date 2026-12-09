"""Line width claim: plain width vs builtin polyline vs custom plain-line shader, on one backend. Run ... --python g2_lines.py -- <backend>"""
import sys, os, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu; gpu.init()
from common import *
from gcommon import *
backend = args()[0]
LW, LH = 640, 400
sh_u = gpu.shader.from_builtin('UNIFORM_COLOR'); sh_l = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR'); sh_f = gpu.shader.from_builtin('FLAT_COLOR')
info = gpu.types.GPUShaderCreateInfo()
info.vertex_in(0, 'VEC3', "pos"); info.push_constant('VEC4', "color"); info.fragment_out(0, 'VEC4', "fragColor")
info.vertex_source("void main() { gl_Position = vec4(pos, 1.0); }")
info.fragment_source("void main() { fragColor = color; }")
sh_c = gpu.shader.create_from_info(info)
off = gpu.types.GPUOffScreen(LW, LH)
widths = [1, 4, 8, 16]
res = {"backend": backend, "reported": gpu.platform.backend_type_get()}
def run(name, drawfn, x0, x1):
    pass
def measure(img, x):
    col = img[:, x, 0] > 128; runs = []; i = 0
    while i < len(col):
        if col[i]:
            j = i
            while j < len(col) and col[j]: j += 1
            runs.append(j - i); i = j
        else: i += 1
    return runs[::-1]
with warnings.catch_warnings(record=True) as wl:
    warnings.simplefilter("always")
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=(0, 0, 0, 1))
        gpu.matrix.push(); gpu.matrix.push_projection(); gpu.matrix.load_identity(); gpu.matrix.load_projection_matrix(Matrix.Identity(4))
        gpu.state.depth_test_set('NONE'); gpu.state.blend_set('NONE')
        ys = [-0.75, -0.25, 0.25, 0.75]
        # three columns of lines: plain builtin, polyline builtin, custom plain shader
        cols = [(-0.95, -0.6), (-0.3, 0.3), (0.6, 0.95)]
        for i, w in enumerate(widths):
            gpu.state.line_width_set(float(w))
            vb = make_vbo(np.array([[cols[0][0], ys[i], 0], [cols[0][1], ys[i], 0]], np.float32))
            bt = gpu.types.GPUBatch(type='LINES', buf=vb); sh_u.bind(); sh_u.uniform_float("color", (1, 1, 1, 1)); bt.draw(sh_u)
            vb = make_vbo(np.array([[cols[2][0], ys[i], 0], [cols[2][1], ys[i], 0]], np.float32))
            bt = gpu.types.GPUBatch(type='LINES', buf=vb); sh_c.bind(); sh_c.uniform_float("color", (1, 1, 1, 1)); bt.draw(sh_c)
            gpu.state.line_width_set(1.0)
            vb = make_vbo(np.array([[cols[1][0], ys[i], 0], [cols[1][1], ys[i], 0]], np.float32))
            bt = gpu.types.GPUBatch(type='LINES', buf=vb); sh_l.bind(); sh_l.uniform_float("viewportSize", (LW, LH)); sh_l.uniform_float("lineWidth", float(w)); sh_l.uniform_float("color", (1, 1, 1, 1)); bt.draw(sh_l)
        buf = fb.read_color(0, 0, LW, LH, 4, 0, 'UBYTE')
        gpu.matrix.pop(); gpu.matrix.pop_projection()
        img = np.array(buf, dtype=np.uint8).reshape(LH, LW, 4)[::-1].copy()
res["requested_px"] = widths
# columns at x = pixel of centre of each column
xs = [int((np.mean(c) * 0.5 + 0.5) * LW) for c in cols]
res["plain_builtin_UNIFORM_COLOR_measured_px"] = measure(img, xs[0])
res["builtin_POLYLINE_UNIFORM_COLOR_measured_px"] = measure(img, xs[1])
res["custom_plain_shader_measured_px"] = measure(img, xs[2])
res["warnings"] = sorted(set(str(w.message)[:160] for w in wl))
save_png(os.path.join(HERE, "img", "%s_linewidth3.png" % backend), img)
save_result("g2_lines_" + backend, res); print("G2", json.dumps(res, indent=1))
