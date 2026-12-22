# SPDX-License-Identifier: GPL-3.0-or-later
"""Triangle filling, nearest-pixel fill and PNG writing with numpy alone (Blender ships neither scipy nor PIL)."""
import struct
import zlib
import numpy as np


def hits(P, w, h, eps=1e-6):
    """P: (n, 3, 2) pixel coordinates. Yields (triangle, x, y, barycentric) in batches grouped by triangle size."""
    lo = np.clip(np.ceil(P.min(1)).astype(int), 0, None)
    hi = np.minimum(np.floor(P.max(1)).astype(int), [w - 1, h - 1])
    d = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1])
    size = (hi - lo).max(1) + 1
    ok = (hi >= lo).all(1) & (np.abs(d) > 1e-9)
    k = 1
    while ok.any() and k < 2 * max(w, h):
        idx = np.flatnonzero(ok & (size <= k) & (size > k // 2))
        step = max(1, 3_000_000 // (k * k))
        gy, gx = [a.ravel() for a in np.mgrid[0:k, 0:k]]
        for s in range(0, len(idx), step):
            t = idx[s:s + step]
            x, y = lo[t, 0:1] + gx, lo[t, 1:2] + gy
            a, b, c = P[t, 0], P[t, 1], P[t, 2]
            dx, dy = x - a[:, 0:1], y - a[:, 1:2]
            v = (dx * (c[:, 1:2] - a[:, 1:2]) - (c[:, 0:1] - a[:, 0:1]) * dy) / d[t, None]
            u = ((b[:, 0:1] - a[:, 0:1]) * dy - dx * (b[:, 1:2] - a[:, 1:2])) / d[t, None]
            m = (np.minimum(np.minimum(v, u), 1 - v - u) > eps) & (x <= hi[t, 0:1]) & (y <= hi[t, 1:2])
            r, q = np.nonzero(m)
            v, u = v[r, q], u[r, q]
            yield t[r], x[r, q], y[r, q], np.c_[1 - v - u, v, u]
        k *= 2


def nearest(seed):
    """Jump flooding. seed: bool (h, w). Returns the (y, x) of the nearest seed pixel for every pixel."""
    h, w = seed.shape
    Y, X = np.mgrid[0:h, 0:w].astype(np.int32)
    sy, sx = np.where(seed, Y, -99999).astype(np.int32), np.where(seed, X, -99999).astype(np.int32)
    best = (sy - Y).astype(np.int64) ** 2 + (sx - X).astype(np.int64) ** 2
    step = max(h, w) // 2
    seq = []
    while step:
        seq.append(step)
        step //= 2
    for s in seq + [1]:
        py, px = sy.copy(), sx.copy()
        for dy in (-s, 0, s):
            for dx in (-s, 0, s):
                if not (dy or dx):
                    continue
                a = (slice(max(dy, 0), h + min(dy, 0)), slice(max(dx, 0), w + min(dx, 0)))
                b = (slice(max(-dy, 0), h + min(-dy, 0)), slice(max(-dx, 0), w + min(-dx, 0)))
                cy, cx = py[b], px[b]
                dd = (cy - Y[a]).astype(np.int64) ** 2 + (cx - X[a]).astype(np.int64) ** 2
                m = dd < best[a]
                best[a] = np.where(m, dd, best[a])
                sy[a] = np.where(m, cy, sy[a])
                sx[a] = np.where(m, cx, sx[a])
    return sy, sx


def png(path, img):
    """img: (h, w, 3) uint8 or uint16, first row on top."""
    h, w, _ = img.shape
    deep = img.dtype == np.uint16
    raw = np.frombuffer(img.astype(">u2" if deep else np.uint8).tobytes(), np.uint8).reshape(h, -1)
    out = np.empty((h, raw.shape[1] + 1), np.uint8)
    n = 6 if deep else 3
    out[:, 0], out[:, 1:1 + n] = 1, raw[:, :n]
    out[:, 1 + n:] = raw[:, n:] - raw[:, :-n]
    ch = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 16 if deep else 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(out.tobytes(), 4)) + ch(b"IEND", b""))
