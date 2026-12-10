"""Neutral dump format (.nsd) of solver problem instances, readable from Python and C++.
File = sequence of records. Record = u32 kind (0 header, 1 skeleton, 2 call), u32 n_arrays, then n_arrays x
  [u32 name_len][name bytes][u32 dtype 0=f64 1=i64 2=u8][u32 ndim][u64 shape x ndim][raw little endian data].
Everything is numeric; strings are mapped to small integers by the writer."""
import struct, numpy as np
DT = {0: np.float64, 1: np.int64, 2: np.uint8}


def _arr(v):
    a = np.asarray(v)
    if a.dtype == np.bool_: a = a.astype(np.uint8)
    elif np.issubdtype(a.dtype, np.integer): a = a.astype(np.int64)
    elif np.issubdtype(a.dtype, np.floating): a = a.astype(np.float64)
    else: raise TypeError(a.dtype)
    return np.ascontiguousarray(a)


def write_record(f, kind, d):
    f.write(struct.pack("<II", kind, len(d)))
    for k, v in d.items():
        a = _arr(v); nb = k.encode(); code = {np.dtype(np.float64): 0, np.dtype(np.int64): 1, np.dtype(np.uint8): 2}[a.dtype]
        f.write(struct.pack("<I", len(nb))); f.write(nb); f.write(struct.pack("<II", code, a.ndim)); f.write(struct.pack("<%dQ" % a.ndim, *a.shape) if a.ndim else b""); f.write(a.tobytes())


def read_records(path):
    buf = open(path, "rb").read(); pos = 0; n = len(buf)
    while pos < n:
        kind, na = struct.unpack_from("<II", buf, pos); pos += 8; d = {}
        for _ in range(na):
            (ln,) = struct.unpack_from("<I", buf, pos); pos += 4; name = buf[pos:pos + ln].decode(); pos += ln
            code, nd = struct.unpack_from("<II", buf, pos); pos += 8
            shape = struct.unpack_from("<%dQ" % nd, buf, pos) if nd else (); pos += 8 * nd
            dt = DT[code]; cnt = int(np.prod(shape)) if nd else 1; nb = cnt * np.dtype(dt).itemsize
            d[name] = np.frombuffer(buf, dt, cnt, pos).reshape(shape).copy(); pos += nb
        yield kind, d
