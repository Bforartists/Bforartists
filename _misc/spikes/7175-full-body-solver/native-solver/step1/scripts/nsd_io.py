# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""REVIEW: own reader of the .nsd format (written from the format description, not imported from the builder) and of the review's dump.exe output."""
import struct, numpy as np

DT = {0: np.float64, 1: np.int64, 2: np.uint8}


def read_nsd(path):
    buf = open(path, "rb").read(); pos = 0; out = []
    while pos < len(buf):
        kind, na = struct.unpack_from("<II", buf, pos); pos += 8; d = {}
        for _ in range(na):
            (ln,) = struct.unpack_from("<I", buf, pos); pos += 4
            name = buf[pos:pos + ln].decode(); pos += ln
            code, nd = struct.unpack_from("<II", buf, pos); pos += 8
            shape = struct.unpack_from("<%dQ" % nd, buf, pos) if nd else (); pos += 8 * nd
            cnt = int(np.prod(shape)) if nd else 1; dt = np.dtype(DT[code])
            d[name] = np.frombuffer(buf, dt, cnt, pos).reshape(shape).copy(); pos += cnt * dt.itemsize
        out.append((kind, d))
    return out


def write_nsd(path, recs):
    with open(path, "wb") as f:
        for kind, d in recs:
            f.write(struct.pack("<II", kind, len(d)))
            for k, v in d.items():
                a = np.asarray(v)
                if a.dtype == np.bool_: a = a.astype(np.uint8)
                code = {np.dtype(np.float64): 0, np.dtype(np.int64): 1, np.dtype(np.uint8): 2}[a.dtype]
                a = np.ascontiguousarray(a); nb = k.encode()
                f.write(struct.pack("<I", len(nb))); f.write(nb); f.write(struct.pack("<II", code, a.ndim))
                if a.ndim: f.write(struct.pack("<%dQ" % a.ndim, *a.shape))
                f.write(a.tobytes())


def read_dump(path):
    buf = open(path, "rb").read(); pos = 0; rows = []
    while pos < len(buf):
        idx, st, N, it, rej, nas = struct.unpack_from("<6q", buf, pos); pos += 48
        cost, tmed, tmin = struct.unpack_from("<3d", buf, pos); pos += 24
        r = dict(idx=idx, status=st, N=N, iters=it, rejected=rej, n_as=nas, cost=cost, t_med=tmed, t_min=tmin)
        if N:
            a = np.frombuffer(buf, np.float64, 3 + 3 * N + 3 * N + 9 * N, pos); pos += 8 * a.size
            r["root"] = a[:3]; r["rv"] = a[3:3 + 3 * N].reshape(N, 3); r["P"] = a[3 + 3 * N:3 + 6 * N].reshape(N, 3); r["W"] = a[3 + 6 * N:].reshape(N, 3, 3)
        rows.append(r)
    return rows


def rot_deg(Wa, Wb):
    """angle of Wa^T Wb per joint, degrees (atan2 form, accurate for tiny angles)"""
    R = np.einsum("nji,njk->nik", Wa, Wb)
    w = np.stack([R[:, 2, 1] - R[:, 1, 2], R[:, 0, 2] - R[:, 2, 0], R[:, 1, 0] - R[:, 0, 1]], -1)
    tr = R[:, 0, 0] + R[:, 1, 1] + R[:, 2, 2]
    return np.degrees(np.arctan2(0.5 * np.linalg.norm(w, axis=1), 0.5 * (tr - 1.0)))
