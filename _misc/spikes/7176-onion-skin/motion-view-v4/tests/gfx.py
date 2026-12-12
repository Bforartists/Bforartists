"""offscreen drawing helpers for the headless tests (the add-on's own draw code, drawn into a GPUOffScreen)"""
import zlib, struct, math
import numpy as np
import gpu
from mathutils import Matrix


def save_png(path, rgba):
    h, w, _ = rgba.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), rgba.reshape(h, w * 4)], 1).tobytes()
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def look_at(eye, target, up=(0, 0, 1)):
    eye = np.array(eye, float); target = np.array(target, float); up = np.array(up, float)
    f = target - eye; f /= np.linalg.norm(f)
    s = np.cross(f, up); s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4); m[0, :3] = s; m[1, :3] = u; m[2, :3] = -f
    m[:3, 3] = -m[:3, :3] @ eye
    return Matrix(m.tolist())


def persp(fov, aspect, n=0.05, f=100.0):
    t = math.tan(fov / 2)
    return Matrix(((1 / (t * aspect), 0, 0, 0), (0, 1 / t, 0, 0), (0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)), (0, 0, -1, 0)))


class Offscreen:
    def __init__(self, w=1280, h=720):
        self.w, self.h = w, h
        try:
            gpu.init()
        except Exception:
            pass
        self.off = gpu.types.GPUOffScreen(w, h)

    def frame(self, view, proj, bg=(0.23, 0.23, 0.25, 1.0)):
        """context manager style: returns a bound offscreen with matrices loaded"""
        return _Bound(self, view, proj, bg)

    def read(self):
        fb = gpu.state.active_framebuffer_get()
        buf = fb.read_color(0, 0, self.w, self.h, 4, 0, 'UBYTE')
        a = np.array(buf, dtype=np.uint8).reshape(self.h, self.w, 4)
        return a[::-1].copy()


class _Bound:
    def __init__(self, o, view, proj, bg):
        self.o, self.view, self.proj, self.bg = o, view, proj, bg

    def __enter__(self):
        self.ctx = self.o.off.bind()
        self.ctx.__enter__()
        fb = gpu.state.active_framebuffer_get()
        fb.clear(color=self.bg, depth=1.0)
        gpu.matrix.push(); gpu.matrix.push_projection()
        gpu.matrix.load_matrix(self.view); gpu.matrix.load_projection_matrix(self.proj)
        return self.o

    def __exit__(self, *a):
        gpu.matrix.pop(); gpu.matrix.pop_projection()
        self.ctx.__exit__(*a)
