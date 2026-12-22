# SPDX-License-Identifier: GPL-3.0-or-later
"""Pack a left/right symmetric model so that the whole sheet is an exact mirror image around U = 0.5.

Centre islands sit on the axis, one half of the side islands is packed into the right half, the other half is their
exact reflection. Texture painting tools with symmetry, and hand mirroring, then work pixel for pixel.
"""
import numpy as np
from . import raster
from .check import mirror_loops


def disc(g):
    y, x = np.mgrid[-g:g + 1, -g:g + 1]
    return (x * x + y * y <= g * g + 1).astype("f")


def conv(a, b, mode="full"):
    s = [a.shape[i] + b.shape[i] - 1 for i in (0, 1)]
    r = np.fft.irfft2(np.fft.rfft2(a, s) * np.fft.rfft2(b, s), s)
    if mode == "full":
        return r
    return r[b.shape[0] - 1:a.shape[0], b.shape[1] - 1:a.shape[1]]


def rot(p, deg):
    a = np.radians(deg)
    return p @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])


def fill(P, T, res):
    lo = P.min(0)
    q = (P - lo) * res + 1
    w, h = np.ceil(q.max(0)).astype(int) + 2
    m = np.zeros((h, w), bool)
    for t, x, y, _ in raster.hits(q[T], w, h, -1e-3):
        m[y, x] = True
    x, y = np.round(q).astype(int).T
    m[y, x] = True
    return m, lo - 1 / res


def pack(M, groups=(), rotate=(0,), margin=.005, grid=384, keep_scale=True, tries=8):
    """groups: lists of island ids that move as one block (either side may be named). Returns new UVs and a report."""
    ML = mirror_loops(M)
    if (ML < 0).any():
        raise ValueError(f"{int((ML < 0).sum())} face corners have no partner across X = 0. Mirror the mesh first, or use pack")
    li = M.isl[M.lf]
    mate = np.array([li[ML[np.flatnonzero(li == i)[0]]] for i in range(M.n_islands)])
    uv = M.uv.copy()
    if not keep_scale:
        s1, s2, dt, A = M.stretch()
        ti = M.isl[M.tf]
        k = np.sqrt(np.bincount(ti, np.abs(dt) * A, M.n_islands) / np.maximum(np.bincount(ti, A, M.n_islands), 1e-15))
        uv = uv / np.maximum(k, 1e-12)[li][:, None] * np.median(k)
    side = np.array([M.local[M.lv[li == i], 0].mean() for i in range(M.n_islands)])
    centre = [i for i in range(M.n_islands) if mate[i] == i]
    lead = [i for i in range(M.n_islands) if mate[i] != i and (side[i] > side[mate[i]] or (side[i] == side[mate[i]] and i < mate[i]))]
    notes, P, tri = [], {}, {}
    for i in centre + lead:
        ix = np.flatnonzero(li == i)
        P[i] = uv[ix]
        inv = np.full(len(li), -1)
        inv[ix] = np.arange(len(ix))
        tri[i] = inv[M.lt[M.isl[M.tf] == i]]
        if mate[i] == i:
            m = inv[ML[ix]]
            d = P[i] - P[i][m]          # partners lie straight across the mirror axis: turn that direction level
            a = np.degrees(np.arctan2(2 * (d[:, 0] * d[:, 1]).sum(), (d[:, 0] ** 2 - d[:, 1] ** 2).sum()) / 2)
            p = rot(P[i], -a)
            c = (p + p[m])[:, 0].mean() / 2
            q = np.c_[2 * c - p[m, 0], p[m, 1]]
            P[i] = (p + q) / 2 - [c, 0]
            rel = np.abs(q - p).max() / max(np.ptp(P[i], axis=0).max(), 1e-9)
            if rel > .01:
                notes.append(f"island {i} was not symmetric (off by {100 * rel:.1f}% of its size) and has been averaged; look at it")
    used, blocks = set(), []
    for g in groups:
        g = [i if i in lead else int(mate[i]) for i in g]
        g = [i for i in dict.fromkeys(g) if i in lead and i not in used]
        if g:
            blocks.append(g)
            used |= set(g)
    blocks += [[i] for i in lead if i not in used]
    size = lambda g: sum(np.ptp(P[i], axis=0).prod() for i in g)
    blocks.sort(key=size, reverse=True)
    centre.sort(key=lambda i: -np.ptp(P[i], axis=0).prod())
    area = sum(size([i]) for i in centre) + 2 * sum(size(g) for g in blocks)

    def attempt(W, N):
        res = 2 * N / W          # the right half is N wide and 2N high
        g = max(1, int(np.ceil(margin * 2 * N)))
        ball = disc(g)
        occ = np.zeros((2 * N, N), bool)
        put = {}
        top = 2 * N - g
        for i in centre:
            a, lo = fill(P[i], tri[i], res)
            c = int(round(-lo[0] * res))
            half = a[:, c:]
            h, w = half.shape
            y = top - h
            if y < g or w + g > N:
                return None
            occ[y:y + h, :w] |= half
            put[i] = (0, np.array([0, y / res - lo[1]]))
            top = y - g
        edge = np.zeros((2 * N, N), bool)          # keeps side islands off the axis and the border
        edge[:, 0] = edge[:, -1] = edge[0] = edge[-1] = True
        for b in blocks:
            best = None
            for deg in rotate:
                Q = [rot(P[i], deg) for i in b]
                lo = np.min([q.min(0) for q in Q], 0)
                hi = np.max([q.max(0) for q in Q], 0)
                w, h = (np.ceil((hi - lo) * res).astype(int) + 3)
                if h + 2 * g > 2 * N or w + 2 * g > N:
                    continue
                a = np.zeros((h, w), bool)
                for q, i in zip(Q, b):
                    m, l2 = fill(q, tri[i], res)
                    oy, ox = np.round((l2 - lo) * res).astype(int)[::-1] + 1
                    sy, sx = max(oy, 0), max(ox, 0)
                    m = m[sy - oy:, sx - ox:][:h - sy, :w - sx]
                    a[sy:sy + m.shape[0], sx:sx + m.shape[1]] |= m
                fat = conv(np.pad(a, g).astype("f"), ball)[g:-g, g:-g] > .5
                hit = conv((occ | edge).astype("f"), fat[::-1, ::-1].astype("f"), "valid") > .5
                if hit.all():
                    continue
                ring = (conv(np.pad(fat, 3).astype("f"), disc(3))[3:-3, 3:-3] > .5) & ~np.pad(fat, 3)
                sc = conv(np.pad(occ, 3, constant_values=True).astype("f"), ring[::-1, ::-1].astype("f"), "valid")[:hit.shape[0], :hit.shape[1]] / ring.sum()
                sc[hit] = -1          # most contact with what is already there
                y, x = np.unravel_index(sc.argmax(), sc.shape)
                if best is None or sc[y, x] > best[0]:
                    best = (sc[y, x], deg, y, x, fat, lo)
            if best is None:
                return None
            _, deg, y, x, fat, lo = best
            occ[y:y + fat.shape[0], x:x + fat.shape[1]] |= fat
            for i in b:
                put[i] = (deg, np.array([(x + g + 1) / res, (y + g + 1) / res]) - lo)
        return put, float(occ.mean())

    # find the size on a coarse grid, then settle it on the fine one
    lo_, hi_ = np.sqrt(area) * .55, np.sqrt(area) * 1.1
    while not attempt(hi_, grid // 3):
        lo_, hi_ = hi_, hi_ * 1.25
    for _ in range(tries):
        W = (lo_ + hi_) / 2
        if attempt(W, grid // 3):
            hi_ = W
        else:
            lo_ = W
    W, best = hi_, None
    while best is None:
        r = attempt(W, grid)
        if r:
            best = (W, r)
        else:
            W *= 1.01
    for f in (.98, .96, .94):
        r = attempt(W * f, grid)
        if not r:
            break
        best = (W * f, r)
    W, (put, used_) = best
    out = np.zeros_like(uv)
    for i, (deg, off) in put.items():
        ix = np.flatnonzero(li == i)
        out[ix] = (rot(P[i], deg) + off) / W + [.5, 0]
        if mate[i] != i:
            out[ML[ix]] = out[ix] * [-1, 1] + [1, 0]
    return out, {"centre_islands": [int(i) for i in centre], "blocks": [[int(i) for i in b] for b in blocks], "scale": round(float(1 / W), 5), "notes": notes}
