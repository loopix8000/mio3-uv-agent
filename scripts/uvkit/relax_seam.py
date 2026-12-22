# SPDX-License-Identifier: GPL-3.0-or-later
"""Flatten islands again with the least stretch while both banks of a cut stay level.

A sleeve or leg cut lengthwise has two banks. Relaxing it freely lets them drift apart along the cut, and the texture
then jumps across the seam. Here both banks share one unknown along the cut, so the result is level by construction.
The energy (|J|^2 + (det^2 + 1) / 2) / det is regularised near det = 0, which also pulls folded faces open.
Where the outline crosses itself afterwards (finger roots, dart tips), the crossing edges push each other apart.
"""
import numpy as np


def lbfgs(fun, z, iters=1500, m=20, ftol=1e-10, gtol=1e-7):
    f, g = fun(z)
    S, Y, best = [], [], (f, z)
    small = 0
    for it in range(iters):
        q = g.copy()
        al = []
        for s, y, r in zip(reversed(S), reversed(Y), [1 / (s @ y) for s, y in zip(reversed(S), reversed(Y))]):
            a = r * (s @ q)
            al.append((a, r))
            q -= a * y
        q *= (S[-1] @ Y[-1]) / (Y[-1] @ Y[-1]) if S else 1 / max(np.abs(g).max(), 1e-12)
        for (s, y), (a, r) in zip(zip(S, Y), reversed(al)):
            q += s * (a - r * (y @ q))
        d = -q
        gd = g @ d
        if gd >= 0:
            S, Y, d = [], [], -g / max(np.abs(g).max(), 1e-12)
            gd = g @ d
        lo, hi, t = 0., None, 1.
        for _ in range(40):          # weak Wolfe by bisection
            z1 = z + t * d
            f1, g1 = fun(z1)
            if not np.isfinite(f1) or f1 > f + 1e-4 * t * gd:
                hi = t
            elif g1 @ d < .9 * gd:
                lo = t
            else:
                break
            t = (lo + hi) / 2 if hi else 2 * t
        if not np.isfinite(f1) or f1 > f:
            break
        s, y = z1 - z, g1 - g
        if s @ y > 1e-14 * (y @ y):
            S.append(s)
            Y.append(y)
            S, Y = S[-m:], Y[-m:]
        small = small + 1 if f - f1 <= ftol * max(abs(f), 1) else 0
        z, f, g = z1, f1, g1
        if small >= 5 or np.abs(g).max() < gtol:
            break
    return z, f, it + 1


def crossings(X, B0, B1, sg, corner):
    """Where the outline of an island runs over itself: rows (point, edge start, edge end), the point lying inside past that edge.
    corner: (point before, point, point after) of every face corner."""
    turn = lambda a, b, c: (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])
    p, q = X[B0], X[B1]
    lo, hi = np.minimum(p, q), np.maximum(p, q)
    i, j = np.nonzero(np.triu(((lo[:, None] <= hi[None]) & (hi[:, None] >= lo[None])).all(2), 1))
    k = (B0[i] != B0[j]) & (B0[i] != B1[j]) & (B1[i] != B0[j]) & (B1[i] != B1[j])
    i, j = i[k], j[k]
    a, b, c, d = turn(p[i], q[i], p[j]), turn(p[i], q[i], q[j]), turn(p[j], q[j], p[i]), turn(p[j], q[j], q[i])
    k = (a * b < 0) & (c * d < 0)
    i, j, a, b, c, d = i[k], j[k], a[k], b[k], c[k], d[k]
    L = np.linalg.norm(q - p, axis=1)
    pj, dj = np.where(sg * a > 0, B0[j], B1[j]), np.maximum(sg * a, sg * b) / L[i]          # the end of j that lies inside past i
    pi, di = np.where(sg * c > 0, B0[i], B1[i]), np.maximum(sg * c, sg * d) / L[j]
    m = dj < di
    rows = [np.c_[np.where(m, pj, pi), np.where(m, B0[i], B0[j]), np.where(m, B1[i], B1[j])]]
    # the two banks next to a dart tip share the tip, so they overlap without crossing: more than a full turn of faces there
    u, v = X[corner[:, 0]] - X[corner[:, 1]], X[corner[:, 2]] - X[corner[:, 1]]
    an = np.arctan2(sg * (v[:, 0] * u[:, 1] - v[:, 1] * u[:, 0]), (u * v).sum(1)) % (2 * np.pi)
    full = np.flatnonzero(np.bincount(corner[:, 1], an, len(X)) > 2 * np.pi)
    for t in full:
        for e in np.flatnonzero(B0 == t):
            f = np.flatnonzero(B1 == t)
            if len(f) == 1:
                rows.append([[B0[f[0]], t, B1[e]]])
    return np.concatenate(rows).astype(int)


def triangles(M, faces, P):
    """Quads count both ways of splitting them (half weight each) so the result does not lean to one diagonal."""
    T, w = [], []
    for f in faces:
        s, n = M.fs[f], M.fn[f]
        if n == 4:
            q = P[M.lv[s:s + 4]]
            ok = [c for c in (((0, 1, 2), (0, 2, 3)), ((0, 1, 3), (1, 2, 3))) if np.cross(q[c[0][1]] - q[c[0][0]], q[c[0][2]] - q[c[0][0]]) @ np.cross(q[c[1][1]] - q[c[1][0]], q[c[1][2]] - q[c[1][0]]) > 0]
            if ok:
                for c in ok:
                    for t in c:
                        T.append([s + k for k in t])
                        w.append(1 / len(ok))
                continue
        for t in M.face_tris(f):
            T.append(list(t))
            w.append(1.)
    return np.array(T), np.array(w)


def solve(M, isl, axis="auto", tie=True, iters=1500, eps=None):
    """Returns (corner indices, new UV, info) for one island."""
    faces = np.flatnonzero(M.isl == isl)
    lp = np.flatnonzero(M.isl[M.lf] == isl)
    ids, W = np.unique(M.weld[lp], return_inverse=True)
    N = len(ids)
    at = np.full(len(M.lv), -1)
    at[lp] = W
    cnt = np.bincount(W, minlength=N)
    R = 1 / max(np.ptp(M.uv[lp], axis=0).max(), 1e-9) * 1000
    X0 = np.stack([np.bincount(W, M.uv[lp, k] * R, N) / cnt for k in (0, 1)], 1)
    from .check import cuts
    k = np.zeros(len(M.pair), bool)
    for c in cuts(M):          # only the main lengthwise cut; the banks of darts have to swing open
        k[c] = M.isl[M.lf[M.pair[c[0], 0]]] == isl
    pa, pb = at[M.pa[k]].reshape(-1), at[M.pb[k]].reshape(-1)
    if axis == "auto":
        d = np.abs(X0[at[M.pa[k]][:, 0]] - X0[at[M.pa[k]][:, 1]]).sum(0) if k.any() else np.array([0, 1])
        ax = int(np.argmax(d))
    else:
        ax = "UV".index(axis.upper())
    lab = np.arange(N)
    if tie and k.any():
        from .data import union
        lab = union(N, zip(pa.tolist(), pb.tolist()))
    nt = int(lab.max()) + 1
    T, wt = triangles(M, faces, M.co)
    I = at[T]
    Q = M.co[M.lv[T]]
    cr = lambda X: (X[I[:, 1]] - X[I[:, 0]])[:, 0] * (X[I[:, 2]] - X[I[:, 0]])[:, 1] - (X[I[:, 1]] - X[I[:, 0]])[:, 1] * (X[I[:, 2]] - X[I[:, 0]])[:, 0]
    a3 = np.linalg.norm(np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]), axis=1)
    c0 = cr(X0)
    sg = np.sign((c0 * wt).sum()) or 1.
    P = Q * np.sqrt(max((sg * c0 * wt).sum(), 1e-9) / max((a3 * wt).sum(), 1e-18))
    a, b = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    x = np.maximum(np.linalg.norm(a, axis=1), 1e-6)
    bx = (b * a).sum(1) / x
    by = np.linalg.norm(b - a * (bx / x)[:, None], axis=1)
    med = np.median(x)
    w = (x * by / 2 + .01 * med * med) * wt
    w /= w.sum()
    by = np.maximum(by, .02 * med)
    Bi = np.zeros((len(T), 2, 2))
    Bi[:, 0, 0], Bi[:, 0, 1], Bi[:, 1, 1] = 1 / x, -bx / (x * by), 1 / by
    fr = 1 - ax

    def unpack(z):
        X = np.empty((N, 2))
        X[:, fr], X[:, ax] = z[:N], z[N:][lab]
        return X

    def en(z, e):
        X = unpack(z)
        D = np.stack([X[I[:, 1]] - X[I[:, 0]], X[I[:, 2]] - X[I[:, 0]]], 2)
        J = D @ Bi
        dt = sg * (J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0])
        r = np.sqrt(e * e + dt * dt)
        ch, dch = (dt + r) / 2, (1 + dt / r) / 2
        num = (J * J).sum((1, 2)) + .5 * (dt * dt + 1)
        co = sg * np.stack([np.stack([J[:, 1, 1], -J[:, 1, 0]], 1), np.stack([-J[:, 0, 1], J[:, 0, 0]], 1)], 1)
        gJ = w[:, None, None] * (2 * J / ch[:, None, None] + co * (dt / ch - num / ch ** 2 * dch)[:, None, None])
        gD = gJ @ Bi.transpose(0, 2, 1)
        g = np.stack([np.bincount(I[:, 1], gD[:, q, 0], N) + np.bincount(I[:, 2], gD[:, q, 1], N) - np.bincount(I[:, 0], gD[:, q].sum(1), N) for q in (0, 1)], 1)
        return float((w * num / ch).sum()), np.r_[g[:, fr], np.bincount(lab, g[:, ax], nt)]

    z = np.r_[X0[:, fr], np.bincount(lab, X0[:, ax], nt) / np.bincount(lab, minlength=nt)]
    h = np.random.default_rng(0).normal(size=len(z)) * med * .01
    gc = (en(z + 1e-4 * h, .1)[0] - en(z - 1e-4 * h, .1)[0]) / 2e-4 / ((en(z, .1)[1] @ h) or 1)
    tot = 0
    for e in eps or ((.03, .01, .003, .001) if N < 300 else (.05, .005)):          # a gentler start folds small islands
        z, f, n = lbfgs(lambda q: en(q, e), z, iters)
        tot += n
    # push crossing outlines apart, a little firmer each round
    inside = np.zeros(len(M.lv), bool)
    inside[M.pair[M.joined].ravel()] = True
    b = lp[~inside[lp]]
    B0, B1 = at[b], at[M.nxt[b]]
    prev = np.empty(len(M.lv), int)
    prev[M.nxt] = np.arange(len(M.lv))
    corner = np.c_[at[prev[lp]], W, at[M.nxt[lp]]]
    gap, K, C, first = .02 * med, 20 * w.max() / med ** 2, np.empty((0, 3), int), 0

    def pushed(q, C, K):
        f, g = en(q, e)
        X = unpack(q)
        d = X[C[:, 2]] - X[C[:, 1]]
        L = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
        n = sg * np.c_[d[:, 1], -d[:, 0]] / L[:, None]
        r = X[C[:, 0]] - X[C[:, 1]]
        t = (r * d).sum(1) / L ** 2
        s = np.maximum(gap - (r * n).sum(1), 0)
        G = np.zeros((N, 2))
        h = (-2 * K * s)[:, None] * n
        for c, k in ((0, 1.), (1, t - 1), (2, -t)):
            np.add.at(G, C[:, c], h * np.reshape(k, (-1, 1)) if c else h)
        return f + K * float(s @ s), g + np.r_[G[:, fr], np.bincount(lab, G[:, ax], nt)]
    for n_push in range(14):
        X = unpack(z)
        new = crossings(X, B0, B1, sg, corner)
        first = first or len(new)
        if not len(new):
            break
        d = X[C[:, 2]] - X[C[:, 1]]
        t = ((X[C[:, 0]] - X[C[:, 1]]) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12)
        C = np.unique(np.r_[C[(t > -.3) & (t < 1.3)], new], axis=0)
        z, f, n = lbfgs(lambda q: pushed(q, C, K), z, 250)
        tot += n
        K *= 2.5
    X = unpack(z)
    X += X0.mean(0) - X.mean(0)
    info = {"island": int(isl), "points": N, "tied": N - nt, "along": "UV"[ax], "steps": tot, "folded": int((sg * cr(X) <= 0).sum()), "gradient_check": round(float(gc), 4)}
    if first:
        info["crossings"] = [first, len(crossings(X, B0, B1, sg, corner))]          # before and after pushing apart
    return lp, X[W] / R, info
