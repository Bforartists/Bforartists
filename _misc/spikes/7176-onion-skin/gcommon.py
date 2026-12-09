"""Drawing helpers for spike 7176 (gpu module). Not run directly."""
import zlib, struct, math
import numpy as np
import gpu
from mathutils import Matrix

W, H = 1280, 800

def save_png(path, rgba):
    h, w, _ = rgba.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), rgba.reshape(h, w * 4)], 1).tobytes()
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))

def load_png(path):
    """Only reads PNGs written by save_png (filter 0, RGBA8)."""
    d = open(path, "rb").read(); p = 8; idat = b""
    while p < len(d):
        n = struct.unpack(">I", d[p:p + 4])[0]; t = d[p + 4:p + 8]; body = d[p + 8:p + 8 + n]
        if t == b"IHDR": w, h = struct.unpack(">II", body[:8])
        if t == b"IDAT": idat += body
        p += 12 + n
    raw = np.frombuffer(zlib.decompress(idat), np.uint8).reshape(h, w * 4 + 1)
    assert (raw[:, 0] == 0).all()
    return raw[:, 1:].reshape(h, w, 4)

def look_at(eye, target, up=(0, 0, 1)):
    eye = np.array(eye, float); target = np.array(target, float); up = np.array(up, float)
    f = target - eye; f /= np.linalg.norm(f)
    s = np.cross(f, up); s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4); m[0, :3] = s; m[1, :3] = u; m[2, :3] = -f
    m[:3, 3] = -m[:3, :3] @ eye
    return Matrix(m.tolist())

def persp(fov, aspect, n=0.1, f=100.0):
    t = math.tan(fov / 2)
    return Matrix(((1 / (t * aspect), 0, 0, 0), (0, 1 / t, 0, 0), (0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)), (0, 0, -1, 0)))

def read_rgba(fb, w=W, h=H):
    buf = fb.read_color(0, 0, w, h, 4, 0, 'UBYTE')
    a = np.array(buf, dtype=np.uint8).reshape(h, w, 4)
    return a[::-1].copy()

def make_vbo(pos, color=None):
    fmt = gpu.types.GPUVertFormat()
    fmt.attr_add(id="pos", comp_type='F32', len=3, fetch_mode='FLOAT')
    if color is not None: fmt.attr_add(id="color", comp_type='F32', len=4, fetch_mode='FLOAT')
    vbo = gpu.types.GPUVertBuf(fmt, len=len(pos))
    vbo.attr_fill(id="pos", data=pos)
    if color is not None: vbo.attr_fill(id="color", data=color)
    return vbo

def tri_batch(vbo, tris):
    ibo = gpu.types.GPUIndexBuf(type='TRIS', seq=tris)
    return gpu.types.GPUBatch(type='TRIS', buf=vbo, elem=ibo)

def line_batch(vbo, segs):
    ibo = gpu.types.GPUIndexBuf(type='LINES', seq=segs)
    return gpu.types.GPUBatch(type='LINES', buf=vbo, elem=ibo)

def vertex_shading(pos, tris, light=(0.4, -0.5, 0.75), base=(0.72, 0.72, 0.76)):
    v0, v1, v2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(pos)
    for k in range(3):
        for c in range(3):
            vn[:, c] += np.bincount(tris[:, k], weights=fn[:, c], minlength=len(pos)).astype(np.float32)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    l = np.array(light, np.float32); l /= np.linalg.norm(l)
    d = np.clip(vn @ l, 0, 1)
    c = np.empty((len(pos), 4), np.float32)
    c[:, :3] = np.array(base, np.float32)[None] * (0.3 + 0.7 * d[:, None]); c[:, 3] = 1
    return c

def silhouette_edges(pos, tris, eye, adj):
    """adj = (ea, eb, fa, fb, bnd_a, bnd_b) precomputed. Returns (n,2) int32 vertex pairs to draw."""
    ea, eb, fa, fb, ba, bb = adj
    v0, v1, v2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    front = ((np.array(eye, np.float32)[None] - v0) * fn).sum(1) > 0
    sel = front[fa] != front[fb]
    return np.concatenate([np.stack([ea[sel], eb[sel]], 1), np.stack([ba, bb], 1)]).astype(np.int32)

def edge_adjacency(tris):
    t = tris
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    f = np.tile(np.arange(len(t)), 3)
    lo = e.min(1).astype(np.int64); hi = e.max(1).astype(np.int64)
    key = lo * (int(e.max()) + 1) + hi
    o = np.argsort(key, kind="stable"); ks = key[o]
    same = ks[1:] == ks[:-1]
    i = np.where(same)[0]
    ea = lo[o][i].astype(np.int32); eb = hi[o][i].astype(np.int32); fa = f[o][i]; fb = f[o][i + 1]
    single = np.ones(len(ks), bool); single[i] = False; single[i + 1] = False
    return ea, eb, fa, fb, lo[o][single].astype(np.int32), hi[o][single].astype(np.int32)
