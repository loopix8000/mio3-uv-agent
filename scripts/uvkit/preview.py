# SPDX-License-Identifier: GPL-3.0-or-later
"""One picture to judge a layout by eye: the UV sheet with island numbers, next to the model in the same colours."""
import colorsys
import numpy as np
from . import raster

DIGIT = dict(zip("0123456789", ("75557", "26227", "71747", "71717", "55711", "74717", "74757", "71122", "75757", "75717")))
VIEWS = {"front": (0, 0), "back": (180, 0), "right": (90, 0), "left": (-90, 0), "top": (0, 89.9), "bottom": (0, -89.9)}


def tone(n):
    return np.array([[int(255 * c) for c in colorsys.hls_to_rgb((i * .381966) % 1, (.74, .64, .82)[i % 3], .52)] for i in range(max(n, 1))], float)


def text(img, s, x, y, k=2, col=(20, 22, 30), back=(255, 255, 255)):
    h, w = img.shape[:2]
    W = (4 * len(s) - 1) * k
    x, y = int(np.clip(x - W / 2, k, max(w - W - k, k))), int(np.clip(y - 2.5 * k, k, max(h - 6 * k, k)))
    img[y - k:y + 6 * k, x - k:x + W + k] = back
    for n, c in enumerate(s):
        for r, bits in enumerate(DIGIT[c]):
            for b in range(3):
                if int(bits) >> (2 - b) & 1:
                    img[y + r * k:y + (r + 1) * k, x + (4 * n + b) * k:x + (4 * n + b + 1) * k] = col


def lines(img, A, B, col, width=1):
    n = np.maximum(np.abs(A - B).max(1).astype(int) + 1, 1)
    ok = np.isfinite(A).all(1) & np.isfinite(B).all(1) & (n < 20000)
    A, B, n = A[ok], B[ok], n[ok]
    i = np.repeat(np.arange(len(n)), n)
    t = (np.arange(len(i)) - np.repeat(np.r_[0, np.cumsum(n)[:-1]], n)) / np.repeat(np.maximum(n - 1, 1), n)
    P = np.round(A[i] + (B[i] - A[i]) * t[:, None]).astype(int)
    h, w = img.shape[:2]
    for dy in range(width):
        for dx in range(width):
            x, y = P[:, 0] + dx, P[:, 1] + dy
            m = (x >= 0) & (y >= 0) & (x < w) & (y < h)
            img[y[m], x[m]] = col


def shrink(img, k=2):
    h, w = img.shape[0] // k * k, img.shape[1] // k * k
    return img[:h, :w].reshape(h // k, k, w // k, k, 3).mean((1, 3))


def sheet(M, N=1000, ids=True, wire=True, uv=None):
    uv = M.uv if uv is None else uv
    K = 2 * N
    img = np.full((K, K, 3), 250.)
    T = tone(M.n_islands)
    P = uv * [K, -K] + [0, K]
    ti = M.isl[M.tf]
    cnt = np.zeros(K * K, int)
    for t, x, y, _ in raster.hits(P[M.lt] - .5, K, K):
        img[y, x] = T[ti[t]]
        cnt += np.bincount(y * K + x, minlength=K * K)
    img[(cnt > 1).reshape(K, K)] = (235, 40, 40)          # overlaps in red
    if wire:
        lines(img, P[np.arange(len(M.lv))], P[M.nxt], (88, 92, 102))
    img = shrink(img)
    if ids:
        li = M.isl[M.lf]
        A = np.bincount(ti, np.abs(np.linalg.det(np.stack([P[M.lt][:, 1] - P[M.lt][:, 0], P[M.lt][:, 2] - P[M.lt][:, 0]], 1))), M.n_islands)
        for i in np.argsort(A):
            q = P[li == i] / 2
            c = q.mean(0)
            text(img, str(i), *q[np.argmin(((q - c) ** 2).sum(1))] if not M.n_islands > 400 else c, k=2 if N >= 900 else 1)
    return img


def view(M, name="front", N=700, checker=24, ids=True, center=None, span=None, uv=None):
    """checker: squares across the UV square; 0 = island colours only. Red lines are island borders."""
    uv = M.uv if uv is None else uv
    az, el = VIEWS[name] if isinstance(name, str) else name
    a, e = np.radians([az, el])
    d = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    r = np.cross([0, 0, 1.], d)
    r /= np.linalg.norm(r)
    u = np.cross(d, r)
    c = (M.co.min(0) + M.co.max(0)) / 2 if center is None else np.asarray(center, float)
    q = np.c_[(M.co - c) @ r, -(M.co - c) @ u, (M.co - c) @ d]
    span = span or 1.06 * np.abs(q[:, :2]).max() * 2
    K = 2 * N
    q[:, :2] = q[:, :2] * K / span + K / 2
    img, Z = np.full((K, K, 3), 238.), np.full(K * K, -np.inf)
    P = M.co[M.lv[M.lt]]
    nn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-20
    L = M.lv[M.lt]
    front = np.flatnonzero(nn @ d > 0)
    T, ti, own = tone(M.n_islands), M.isl[M.tf], np.full(K * K, -1)
    for t, x, y, b in raster.hits(q[L[front]][:, :, :2] - .5, K, K, -1e-4):
        t = front[t]
        z = (q[L[t], 2] * b).sum(1)
        p = y * K + x
        o = np.argsort(z, kind="stable")          # the nearest is written last and stays
        t, p, z, b = t[o], p[o], z[o], b[o]
        k = z > Z[p]
        t, p, z, b = t[k], p[k], z[k], b[k]
        Z[p] = z
        col = T[ti[t]] * (.6 + .4 * np.clip(nn[t] @ d, 0, 1))[:, None]
        if checker:
            g = (uv[M.lt[t]] * b[:, :, None]).sum(1) * checker
            col = np.where((np.floor(g).astype(int).sum(1) % 2)[:, None] == 1, col * .62, col)
        img.reshape(-1, 3)[p] = col
        own[p] = ti[t]
    cut = np.ones(len(M.ev), bool)
    cut[M.le[M.pair[M.joined, 0]]] = False
    E = M.ev[cut]
    n = 24
    s = np.linspace(0, 1, n)[None, :, None]
    S = (q[E[:, 0]][:, None] * (1 - s) + q[E[:, 1]][:, None] * s).reshape(-1, 3)
    x, y = np.round(S[:, 0]).astype(int), np.round(S[:, 1]).astype(int)
    m = (x >= 1) & (y >= 1) & (x < K - 1) & (y < K - 1)
    x, y, z = x[m], y[m], S[m, 2]
    m = z > Z[y * K + x] - .012 * span
    for dx in (0, 1):
        for dy in (0, 1):
            img[y[m] + dy, x[m] + dx] = (214, 32, 40)
    img = shrink(img)
    if ids:
        p = np.flatnonzero(own >= 0)
        for i in np.unique(own[p]):
            w = p[own[p] == i]
            if len(w) < 60:
                continue
            xy = np.c_[w % K, w // K] / 2
            c_ = np.median(xy, axis=0)
            text(img, str(i), *xy[np.argmin(((xy - c_) ** 2).sum(1))], k=2 if N >= 600 else 1)
    return img


def save(M, path, views=("front", "back"), N=1000, checker=24, ids=True, wire=True, uv=None):
    ims = [sheet(M, N, ids, wire, uv)] + [view(M, v, N, checker, ids, uv=uv) for v in views]
    gap = np.full((N, 8, 3), 255.)
    row = []
    for im in ims:
        row += [im[:N, :N], gap]
    raster.png(path, np.clip(np.concatenate(row[:-1], 1), 0, 255).astype(np.uint8))
    return path
