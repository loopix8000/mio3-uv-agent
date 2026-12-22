# SPDX-License-Identifier: GPL-3.0-or-later
"""Plain arrays of a mesh and its UVs (numpy only)."""
import numpy as np


def union(n, pairs):
    p = list(range(n))
    def root(x):
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x
    for a, b in pairs:
        a, b = root(a), root(b)
        if a != b:
            p[max(a, b)] = min(a, b)
    r = np.array([root(i) for i in range(n)])
    return np.unique(r, return_inverse=True)[1]


class Mesh:
    def __init__(self, m, matrix, uv_map):
        g = lambda c, k, n, t: (lambda a: (c.foreach_get(k, a), a.reshape(-1, n) if n > 1 else a)[1])(np.empty(len(c) * n, t))
        co = g(m.vertices, "co", 3, "f").astype(float)
        W = np.array(matrix)
        self.co = co @ W[:3, :3].T + W[:3, 3]
        self.local = co
        self.lv = g(m.loops, "vertex_index", 1, "i")
        self.le = g(m.loops, "edge_index", 1, "i")
        self.ev = g(m.edges, "vertices", 2, "i")
        self.seam = g(m.edges, "use_seam", 1, bool)
        self.fs = g(m.polygons, "loop_start", 1, "i")
        self.fn = g(m.polygons, "loop_total", 1, "i")
        self.mat = g(m.polygons, "material_index", 1, "i")
        self.lf = np.repeat(np.arange(len(self.fs)), self.fn)
        nxt = np.arange(len(self.lv)) + 1
        nxt[self.fs + self.fn - 1] = self.fs
        self.nxt = nxt
        m.calc_loop_triangles()
        self.lt = g(m.loop_triangles, "loops", 3, "i")
        self.tf = g(m.loop_triangles, "polygon_index", 1, "i")
        self.uv = g(m.uv_layers[uv_map].data, "uv", 2, "f").astype(float)
        self._islands()

    def _islands(self):
        o = np.argsort(self.le, kind="stable")
        e = self.le[o]
        first = np.r_[True, e[1:] != e[:-1]]
        cnt = np.bincount(self.le, minlength=len(self.ev))
        st = np.flatnonzero(first)
        two = cnt[e[st]] == 2
        a, b = o[st[two]], o[st[two] + 1]
        self.pair = np.c_[a, b]
        same = self.lv[a] == self.lv[b]
        b0 = np.where(same, b, self.nxt[b])
        b1 = np.where(same, self.nxt[b], b)
        self.pa, self.pb = np.c_[a, self.nxt[a]], np.c_[b0, b1]
        near = (np.abs(self.uv[self.pa] - self.uv[self.pb]).max((1, 2)) < 1e-6)
        self.joined = near & ~self.seam[self.le[a]]
        j = self.joined
        self.isl = union(len(self.fs), zip(self.lf[a[j]].tolist(), self.lf[b[j]].tolist()))
        self.n_islands = int(self.isl.max()) + 1 if len(self.isl) else 0
        self.weld = union(len(self.lv), np.r_[np.c_[self.pa[j, 0], self.pb[j, 0]], np.c_[self.pa[j, 1], self.pb[j, 1]]].tolist())          # one id per UV point

    def face_tris(self, f):
        if not hasattr(self, "_ft"):
            o = np.argsort(self.tf, kind="stable")
            self._ft = (o, np.searchsorted(self.tf[o], np.arange(len(self.fs) + 1)))
        o, s = self._ft
        return self.lt[o[s[f]:s[f + 1]]]

    def frames(self):
        """Centre and unit normal of every face, unit normal of every vertex."""
        if not hasattr(self, "_fr"):
            p, q = self.co[self.lv], self.co[self.lv[self.nxt]]
            c = np.stack([np.bincount(self.lf, p[:, k], len(self.fs)) for k in range(3)], 1) / self.fn[:, None]
            n = np.stack([np.bincount(self.lf, x, len(self.fs)) for x in np.cross(p, q).T], 1)
            v = np.stack([np.bincount(self.lv, x, len(self.co)) for x in n[self.lf].T], 1)
            u = lambda a: a / np.maximum(np.linalg.norm(a, axis=1), 1e-20)[:, None]
            self._fr = c, u(n), u(v)
        return self._fr

    def rims(self):
        """Lengths in 3D of the border loops of each island, longest first. One loop: a sheet. Two alike: a tube."""
        inside = np.zeros(len(self.lv), bool)
        inside[self.pair[self.joined].ravel()] = True
        b = np.flatnonzero(~inside)
        out = [[] for _ in range(self.n_islands)]
        if len(b):
            ids, w = np.unique(np.c_[self.weld[b], self.weld[self.nxt[b]]], return_inverse=True)
            comp = union(len(ids), w.reshape(-1, 2).tolist())[w.reshape(-1, 2)[:, 0]]
            L = np.linalg.norm(self.co[self.lv[b]] - self.co[self.lv[self.nxt[b]]], axis=1)
            for k in range(comp.max() + 1):
                q = comp == k
                out[self.isl[self.lf[b[q][0]]]].append(float(L[q].sum()))
        return [sorted(x, reverse=True) for x in out]

    def edge_ids(self, loops):
        """One id per UV edge: joined faces share it, the two banks of a seam do not."""
        if not hasattr(self, "_eid"):
            self._eid = np.arange(len(self.lv))
            p = self.pair[self.joined]
            self._eid[p[:, 1]] = p[:, 0]
        return self._eid[loops]

    # singular values of the UV map per triangle, in UV units per world unit
    def stretch(self, uv=None):
        uv = self.uv if uv is None else uv
        P = self.co[self.lv[self.lt]]
        a, b = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
        x = np.maximum(np.linalg.norm(a, axis=1), 1e-12)
        bx = (b * a).sum(1) / x
        by = np.maximum(np.linalg.norm(b - a * (bx / x)[:, None], axis=1), 1e-12)
        q = uv[self.lt]
        da, db = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
        J = np.empty((len(q), 2, 2))
        J[:, :, 0] = da / x[:, None]
        J[:, :, 1] = (db - J[:, :, 0] * bx[:, None]) / by[:, None]
        s = np.linalg.svd(J, compute_uv=False)
        return s[:, 0], s[:, 1], np.linalg.det(J), x * by / 2

    def seam_edges(self, which, mask):
        """'inner': seams with the same island on both sides (an arm's long cut). 'border': against another island or open."""
        a, b = self.pair[:, 0], self.pair[:, 1]
        fa, fb = self.lf[a], self.lf[b]
        cut = ~self.joined
        inner = cut & (self.isl[fa] == self.isl[fb]) & mask[fa]
        if which == "inner":
            ids = self.le[a[inner]]
        elif which in ("border", "all"):
            use = np.zeros(len(self.ev), bool)
            use[self.le[mask[self.lf]]] = True
            free = np.ones(len(self.ev), bool)
            free[self.le[a[self.joined]]] = False
            if which == "border":
                free[self.le[a[inner]]] = False
            ids = np.flatnonzero(use & free)
        else:
            raise ValueError("seams must be 'inner', 'border' or 'all'")
        return {tuple(sorted(map(int, self.ev[i]))) for i in ids}

    def island_table(self):
        s1, s2, dt, A = self.stretch()
        out = []
        tisl, lisl = self.isl[self.tf], self.isl[self.lf]
        for i in range(self.n_islands):
            t, l = tisl == i, lisl == i
            c = self.co[self.lv[l]]
            q = self.uv[l]
            ar = A[t].sum()
            out.append(dict(id=i, faces=int((self.isl == i).sum()), center=[round(float(x), 4) for x in (c.min(0) + c.max(0)) / 2], size=[round(float(x), 4) for x in np.ptp(c, axis=0)], uv_min=[round(float(x), 4) for x in q.min(0)], uv_max=[round(float(x), 4) for x in q.max(0)], uv_per_unit=round(float(np.sqrt(abs(dt[t] * A[t]).sum() / max(ar, 1e-12))), 4)))
        return out

    def match(self, rule):
        """Island ids by place and size: x, y, z = [low, high] of the island centre; faces = [low, high]; side = '+X'/'-X'."""
        bad = set(rule) - {"x", "y", "z", "faces", "side"}
        if bad:
            raise ValueError(f"unknown match keys {sorted(bad)}")
        ids = []
        for r in self.island_table():
            v = dict(zip("xyz", r["center"]), faces=r["faces"])
            ok = all((lo is None or v[k] >= lo) and (hi is None or v[k] <= hi) for k, (lo, hi) in ((k, rule[k]) for k in rule if k != "side"))
            if "side" in rule:
                sg = 1 if rule["side"][0] == "+" else -1
                ok &= sg * v[rule["side"][1].lower()] > 1e-4 * max(r["size"])
            if ok:
                ids.append(r["id"])
        return ids
