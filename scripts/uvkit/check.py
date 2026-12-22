# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure a layout: overlaps, folds, gaps, stretch, pixel density, seam alignment, left/right symmetry."""
import numpy as np
from . import raster


def coverage(M, R, uv=None):
    """Owner island per pixel (-1 empty) and how many faces cover each pixel. Row 0 is V = 0."""
    uv = M.uv if uv is None else uv
    cnt, own = np.zeros(R * R, np.int32), np.full(R * R, -1, np.int32)
    ti = M.isl[M.tf]
    for t, x, y, _ in raster.hits(uv[M.lt] * R - .5, R, R):
        p = y * R + x
        cnt += np.bincount(p, minlength=R * R).astype(np.int32)
        own[p] = ti[t]
    return own.reshape(R, R), cnt.reshape(R, R)


def gaps(own):
    """Smallest pixel distance from each island to any other."""
    n = own.max() + 1
    g = np.full(n, np.inf)
    if n < 2:
        return g
    sy, sx = raster.nearest(own >= 0)
    lab = own[sy, sx]
    for a, b in (((slice(None), slice(1, None)), (slice(None), slice(None, -1))), ((slice(1, None), slice(None)), (slice(None, -1), slice(None)))):
        m = lab[a] != lab[b]
        d = np.hypot(sy[a][m] - sy[b][m], sx[a][m] - sx[b][m])
        np.minimum.at(g, lab[a][m], d)
        np.minimum.at(g, lab[b][m], d)
    return g


def mirror_loops(M, axis=0, tol=None):
    """For every face corner, the matching corner on the other side of X (or Y, Z), -1 when there is none."""
    from mathutils import kdtree
    co = M.local
    tol = tol or 1e-4 * max(float(np.ptp(co, axis=0).max()), 1e-9)
    kd = kdtree.KDTree(len(co))
    for i, c in enumerate(co):
        kd.insert(c, i)
    kd.balance()
    f = co.copy()
    f[:, axis] *= -1
    mv = np.array([(lambda r: r[1] if r[2] <= tol else -1)(kd.find(c)) for c in f])
    face = {tuple(sorted(M.lv[s:s + n].tolist())): i for i, (s, n) in enumerate(zip(M.fs, M.fn))}
    out = np.full(len(M.lv), -1)
    for i, (s, n) in enumerate(zip(M.fs, M.fn)):
        vs = mv[M.lv[s:s + n]]
        j = face.get(tuple(sorted(vs.tolist())), -1)
        if j >= 0 and vs.min() >= 0:
            where = {int(v): k for k, v in enumerate(M.lv[M.fs[j]:M.fs[j] + M.fn[j]])}
            out[s:s + n] = [M.fs[j] + where[int(v)] for v in vs]
    return out


def cuts(M):
    """The cut that opens each island lengthwise, as a list of indices into M.pair: the longest one with both ends at the
    island border. Shorter ones (shoulder tops) and darts, whose banks meet at a tip, are meant to swing apart."""
    from .data import union
    a = M.pair[:, 0]
    fa, fb = M.isl[M.lf[a]], M.isl[M.lf[M.pair[:, 1]]]
    k = np.flatnonzero(~M.joined & (fa == fb))
    if not len(k):
        return []
    v = M.lv[M.pa[k]]
    ids, w = np.unique(np.stack([v, np.c_[fa[k], fa[k]]], 2).reshape(-1, 2), axis=0, return_inverse=True)
    w = w.reshape(-1, 2)
    comp = union(len(ids), w.tolist())[w[:, 0]]
    tip = (M.weld[M.pa[k]] == M.weld[M.pb[k]]).any(1)
    best = {}
    for c in np.unique(comp):
        q = comp == c
        L = np.linalg.norm(M.co[v[q, 0]] - M.co[v[q, 1]], axis=1).sum()
        i = int(fa[k[q][0]])
        if not tip[q].any() and L > best.get(i, (0,))[0]:
            best[i] = (L, k[q])
    return [b for _, b in best.values()]


def seam_offsets(M, uv=None):
    """Sleeves and legs cut open along themselves: how far apart the two banks sit along the cut.
    [(island, mean, max, axis, mean and max at the best turn within 45 degrees)]: what is left there no turning can mend."""
    uv = M.uv if uv is None else uv
    out = []
    for k in cuts(M):
        A, B = uv[M.pa[k]], uv[M.pb[k]]
        run, off = np.abs(A[:, 0] - A[:, 1]).sum(0), np.abs(A - B).mean((0, 1))
        ax = int(np.argmax(run))
        if run.min() > .5 * run.max():          # a slanting cut: level along either axis is level
            ax = int(np.argmin(off))
        d = np.abs(A - B)[..., ax]
        t = np.radians(90 * ax + np.arange(-45, 45.1, .25))
        e = np.abs((A - B).reshape(-1, 2) @ np.array([np.cos(t), np.sin(t)]))
        b = int(np.argmin(e.mean(0)))
        turn = (e[:, b].mean(), e[:, b].max()) if e[:, b].mean() < d.mean() else (d.mean(), d.max())
        out.append((int(M.isl[M.lf[M.pair[k[0], 0]]]), float(d.mean()), float(d.max()), "UV"[ax], float(turn[0]), float(turn[1])))
    return sorted(out, key=lambda x: -x[2])


def wq(v, w, p):
    o = np.argsort(v)
    c = np.cumsum(w[o])
    return float(v[o][min(np.searchsorted(c, p * c[-1]), len(v) - 1)])


def flat_or_not(M):
    """Islands that cannot lie flat (closed bodies, tubes, handles) and islands that merely have small holes such as eyes."""
    bad, holes = [], []
    rims = M.rims()
    for i in range(M.n_islands):
        li = np.flatnonzero(M.isl[M.lf] == i)
        chi = len(np.unique(M.weld[li])) - len(np.unique(M.edge_ids(li))) + int((M.isl == i).sum())
        if chi == 1:
            continue
        r = rims[i]
        (holes if len(r) > 1 and r[1] < .35 * r[0] and chi == 2 - len(r) else bad).append(i)
    return bad, holes


def report(M, size=4096, R=2048):
    uv, k = M.uv, size / R
    out = {"islands": M.n_islands, "faces": len(M.fs), "texture": size}
    q = uv[M.lt]
    ar = np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1]))
    if ar.max(initial=0) < 1e-12:
        return {"faces": len(M.fs), "seams": int(M.seam.sum()), "warnings": ["no UVs yet: every point sits in one spot. Mark seams, then blender_unwrap"]}
    own, cnt = coverage(M, R)
    out["coverage_percent"] = round(100 * float((cnt > 0).mean()), 1)
    out["overlap_px"] = int(round((cnt > 1).sum() * k * k))
    if out["overlap_px"]:
        t0 = np.zeros(R * R, bool)
        t0[(cnt > 1).ravel()] = True
        who = np.zeros(M.n_islands)
        for t, x, y, _ in raster.hits(uv[M.lt] * R - .5, R, R):
            who += np.bincount(M.isl[M.tf[t]], t0[y * R + x], M.n_islands)
        out["overlap_islands"] = [int(i) for i in np.argsort(-who) if who[i] > 0][:20]
    q = uv[M.lt]
    ar = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1])
    ti = M.isl[M.tf]
    sg = np.sign(np.bincount(ti, ar, M.n_islands))
    fold = ar * sg[ti] <= 0
    out["folded_triangles"] = int(fold.sum())
    if fold.any():
        out["folded_faces"] = sorted({int(f) for f in M.tf[fold]})[:20]
    out["mirrored_islands"] = [int(i) for i in np.flatnonzero(sg < 0)][:50]
    bad, holes = flat_or_not(M)
    if bad:
        out["not_one_open_sheet"] = bad[:20]
    if holes:
        out["with_small_holes"] = holes[:20]
    g = gaps(own) * k
    if np.isfinite(g).any():
        out["gap_px_min"] = round(float(g.min()), 1)
        out["gap_px_tightest"] = [[int(i), round(float(g[i]), 1)] for i in np.argsort(g)[:5]]
    out["border_px"] = round(float(min(uv.min(), 1 - uv.max()) * size), 1)
    s1, s2, dt, A = M.stretch()
    an = s1 / np.maximum(s2, 1e-9)
    px = np.sqrt(np.abs(dt)) * size
    w = np.maximum(A, 1e-15)
    out["stretch_mean"] = round(float((np.minimum(an, 100) * w).sum() / w.sum()), 3)
    out["stretch_95"] = round(wq(an, w, .95), 3)
    out["px_per_unit"] = {"5%": round(wq(px, w, .05), 1), "50%": round(wq(px, w, .5), 1), "95%": round(wq(px, w, .95), 1)}
    per = np.bincount(ti, np.minimum(an, 100) * w, M.n_islands) / np.maximum(np.bincount(ti, w, M.n_islands), 1e-15)
    out["stretch_worst_islands"] = [[int(i), round(float(per[i]), 3)] for i in np.argsort(-per)[:5]]
    so = seam_offsets(M)
    if so:
        out["cut_bank_offset_px"] = [{"island": i, "mean": round(a * size, 1), "max": round(b * size, 1), "along": c, "if_turned": [round(e * size, 1), round(f * size, 1)]} for i, a, b, c, e, f in so[:12]]
    ML = mirror_loops(M)
    has = ML >= 0
    out["mirror_match_percent"] = round(100 * float(has.mean()), 1)
    if has.mean() > .5:
        e1 = np.abs(uv[ML[has]] * [-1, 1] + [1, 0] - uv[has]).max()
        e2 = np.abs(uv[ML[has]] - uv[has]).max()
        out["mirror_error_px"] = {"mirrored_around_U_0.5": round(float(e1 * size), 2), "stacked": round(float(e2 * size), 2)}
        s = np.zeros(len(M.lv), bool)          # a seam on one side only is easy to miss and ruins the symmetry
        s[:] = M.seam[M.le]
        ed = {tuple(sorted(e)): i for i, e in enumerate(M.ev.tolist())}
        one = set()
        for l in np.flatnonzero(has & s):
            a, b = M.lv[ML[l]], M.lv[ML[M.nxt[l]]]
            i = ed.get((min(a, b), max(a, b)))
            if i is not None and not M.seam[i]:
                one.add(int(M.le[l]))
        if one:
            out["seams_on_one_side"] = {"edges": len(one), "near": [[round(float(x), 3) for x in M.co[M.ev[i]].mean(0)] for i in sorted(one)[:6]]}
    warn = []
    if out.get("seams_on_one_side"):
        warn.append("some seams have no counterpart on the mirrored side")
    if out["overlap_px"]:
        warn.append("islands overlap (fine only when stacking on purpose)")
    if fold.any():
        warn.append("some faces fold over inside their island")
    if bad:
        warn.append("some islands are rings or closed shapes and cannot lie flat; cut them (open_tubes)")
    if out["border_px"] < 0:
        warn.append("UVs leave the 0..1 square")
    if out.get("gap_px_min", 99) < size / 512:
        warn.append("islands are closer than mip levels tolerate; bleeding will show")
    if out["mirrored_islands"]:
        warn.append("whole islands are mirrored; text and some tangent-space tools read them backwards")
    out["warnings"] = warn
    return out
