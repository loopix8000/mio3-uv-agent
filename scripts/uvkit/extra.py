# SPDX-License-Identifier: GPL-3.0-or-later
"""Tools that Mio3 UV does not have, or that need a mouse there: seams by path, packing, level-seam relaxing."""
import heapq
import bpy
import bmesh
import numpy as np
from .mio3 import host


def _verts(uv, items):
    """Vertex ids, or world points that mean the nearest vertex: [x, y, z], or [x, y, z, nx, ny, nz] for one that faces that way.
    Also a note for each point with nothing near it."""
    M, out, notes = None, [], []
    for p in items:
        if isinstance(p, (int, np.integer)):
            out.append(int(p))
            continue
        M = M or uv.mesh()
        p = np.asarray(p, float)
        d = np.linalg.norm(M.co - p[:3], axis=1)
        if len(p) == 6:
            d = np.where(M.frames()[2] @ (p[3:] / np.linalg.norm(p[3:])) > .3, d, np.inf)
        v = int(np.argmin(d))
        e = M.co[M.ev[(M.ev == v).any(1)]]
        if not np.isfinite(d[v]):
            raise ValueError(f"no vertex faces the way of {p.tolist()}")
        if d[v] > 1.5 * np.linalg.norm(e[:, 0] - e[:, 1], axis=1).max(initial=0):
            notes.append(f"point {p[:3].tolist()} is not on the surface: vertex {v} at {M.co[v].round(3).tolist()} was used, {d[v]:.3g} away")
        out.append(v)
    return out, notes


def _shortest_border(free, src, price):
    """Which faces of the band `free` belong to the side of `src`, so that the border between the sides is as short as
    possible (minimum cut). Running along a seam that exists already costs nothing."""
    order = sorted(free, key=lambda f: f.index)
    no = {f: i + 1 for i, f in enumerate(order)}
    end = len(order) + 1
    to, cap, at = [], [], [[] for _ in range(end + 1)]

    def arc(a, b, c, back):
        at[a].append(len(to)); to.append(b); cap.append(c)
        at[b].append(len(to)); to.append(a); cap.append(back)
    for f in order:
        for e in f.edges:
            if e.seam or len(e.link_faces) != 2:
                continue
            g = e.link_faces[1] if e.link_faces[0] is f else e.link_faces[0]
            c = int(price(e) * 1e6) + 1
            if g in no:
                if no[g] > no[f]:
                    arc(no[f], no[g], c, c)
            elif g in src:
                arc(0, no[f], c, 0)
            else:
                arc(no[f], end, c, 0)
    while True:
        level = [-1] * (end + 1)
        level[0], q = 0, [0]
        for a in q:
            for k in at[a]:
                if cap[k] and level[to[k]] < 0:
                    level[to[k]] = level[a] + 1
                    q.append(to[k])
        if level[end] < 0:
            return {f for f in order if level[no[f]] >= 0}
        it, way, a = [0] * (end + 1), [], 0
        while True:
            if a == end:
                c = min(cap[k] for k in way)
                for k in way:
                    cap[k] -= c
                    cap[k ^ 1] += c
                way, a = [], 0
            elif it[a] < len(at[a]):
                k = at[a][it[a]]
                if cap[k] and level[to[k]] == level[a] + 1:
                    way.append(k)
                    a = to[k]
                else:
                    it[a] += 1
            elif way:
                a = to[way.pop() ^ 1]
                it[a] += 1
            else:
                break


def _between(faces, inside):
    """Edges with one face in `inside` and one out of it, looking only at `faces`."""
    return {e.index for f in faces for e in f.edges if len(e.link_faces) == 2 and (e.link_faces[0] in inside) != (e.link_faces[1] in inside)}


def _pieces(faces):
    """Connected parts of a set of faces; seams separate."""
    left, out = set(faces), []
    for seed in sorted(faces, key=lambda f: f.index):
        st, got = [seed] if seed in left else [], set()
        while st:
            f = st.pop()
            if f in left:
                left.discard(f)
                got.add(f)
                st += [x for e in f.edges if not e.seam for x in e.link_faces if x in left]
        if got:
            out.append(got)
    return out


def _around_area(bm, area, slack):
    """Border of a set of faces, free to move `slack` faces in or out to become short and smooth."""
    for fill in (False, True):          # crumbs of the area, then crumbs left out of it, join what surrounds them
        size = lambda q: sum(f.calc_area() for f in q)
        ps = _pieces(set(bm.faces) - area if fill else area)
        big = max(map(size, ps), default=0)
        for q in ps:
            if size(q) < .1 * big and any(x not in q for f in q for e in f.edges if not e.seam for x in e.link_faces):
                area = area | q if fill else area - q
    if not slack:
        return _between(area, area)
    depth, ring = {}, {f for i in _between(area, area) for f in bm.edges[i].link_faces}
    if not ring:
        raise ValueError("the area has no border: it is everything or a separate part")
    for d in range(10 ** 6):
        if not ring:
            break
        depth.update(dict.fromkeys(ring, d))
        ring = {x for f in ring for e in f.edges for x in e.link_faces if x not in depth}
    free = {f for f, d in depth.items() if d < slack}
    todo = set(depth)          # every piece, in or out, keeps its core even when it is thinner than the slack
    while todo:
        st, piece = [next(iter(todo))], set()
        while st:
            f = st.pop()
            if f in todo:
                todo.discard(f)
                piece.add(f)
                st += [x for e in f.edges for x in e.link_faces if x in todo and (x in area) == (f in area)]
        if piece <= free:
            top = max(depth[f] for f in piece)
            free -= {f for f in piece if depth[f] == top}
    core = area - free
    return _between(depth, core | _shortest_border(free, core, lambda e: e.calc_length() * (1 + .5 * (min(depth[f] for f in e.link_faces) / slack) ** 2)))


def _around_limb(bm, v, d, M0):
    """Shortest closed way around a limb near vertex v; d is the way the limb runs. For places where the edge loop does not close."""
    P = {f: M0 @ np.array(f.calc_center_median()) for f in bm.faces}
    o = M0 @ np.array(v.co)
    ln = np.mean([np.linalg.norm(M0 @ np.array(e.other_vert(v).co - v.co)) for e in v.link_edges])

    def slab(w):
        st, got = list(v.link_faces), set()
        while st:
            f = st.pop()
            if f not in got and abs((P[f] - o) @ d) < w:
                got.add(f)
                st += [x for e in f.edges for x in e.link_faces]
        return got
    a = np.array([P[f] for f in slab(1.5 * ln)] or [o])
    a = a - np.outer((a - a.mean(0)) @ d, d)
    s = np.linalg.svd(a - a.mean(0), compute_uv=False) / np.sqrt(len(a))
    w = max(.7 * float(np.sqrt(max(s[0] * s[1], 0))), 1.5 * ln)
    free = slab(w)
    near = {x for f in free for e in f.edges for x in e.link_faces} - free
    src = {f for f in near if (P[f] - o) @ d > 0}
    if not src or src == near:
        raise ValueError("no way around there: the limb ends, or `axis` is not the way it runs")

    def price(e):
        t = (M0 @ np.array((e.verts[0].co + e.verts[1].co) / 2) - o) @ d / w
        return float(np.linalg.norm(M0 @ np.array(e.verts[0].co - e.verts[1].co))) * (1 + .5 * t * t)
    return _between(free, src | _shortest_border(free, src, price))


def _path(bm, a, b):
    """Shortest way along edges that likes to go straight on, which follows edge loops."""
    bm.verts.ensure_lookup_table()
    goal = bm.verts[b]
    heap, seen, n = [(0., 0, bm.verts[a], None, None)], {}, 0
    while heap:
        c, _, v, e, prev = heapq.heappop(heap)
        k = (v.index, e.index if e else -1)
        if k in seen:
            continue
        seen[k] = prev
        if v is goal:
            out = []
            while k and k[1] >= 0:
                out.append(k[1])
                k = seen[k]
            return out
        for e2 in v.link_edges:
            if e2 is e:
                continue
            w = e2.other_vert(v)
            L = e2.calc_length()
            if e:
                turn = (v.co - e.other_vert(v).co).normalized().dot((w.co - v.co).normalized())
                L *= 1 + .6 * (1 - turn)
            n += 1
            heapq.heappush(heap, (c + L, n, w, e2, k))
    raise ValueError(f"vertices {a} and {b} are not connected")


def _loop(bm, a, b):
    """The whole edge loop through edge a-b, straight across four-way vertices."""
    bm.verts.ensure_lookup_table()
    e0 = bm.edges.get((bm.verts[a], bm.verts[b]))
    if e0 is None:
        raise ValueError(f"{a}-{b} is not an edge")
    out = {e0.index}
    for v in e0.verts:
        e = e0
        while len(v.link_edges) == 4:
            fs = set(e.link_faces)
            nx = [x for x in v.link_edges if x is not e and not fs & set(x.link_faces)]
            if len(nx) != 1 or nx[0].index in out:
                break
            e = nx[0]
            out.add(e.index)
            v = e.other_vert(v)
    return list(out)


def _reach(bm, v, own, steps, tol):
    """From the end of a path to a seam or open border at most `steps` edges away: the edges in between.
    A path that ends on the mirror plane stays on it, so it never joins just one leg."""
    mid = abs(bm.verts[v].co.x) < tol
    todo, seen = [(bm.verts[v], [])], {v}
    while todo:
        x, way = todo.pop(0)
        if x.is_boundary or any(e.seam and e.index not in own for e in x.link_edges):
            return way
        if len(way) < steps:
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen and e.index not in own and (not mid or abs(y.co.x) < tol):
                    seen.add(y.index)
                    todo.append((y, way + [e.index]))
    return None


def mark_seam(uv, select=None, edges=None, path=None, loop=None, ring=None, axis="Z", around=None, slack=1, sharp=None, material=False, mirror=False, join=2, clear=False):
    """Mark seams by path, edge loop, around an area, by angle or material border, on both sides at once if wanted.

    edges: vertex pairs. path: vertices or points to run through. loop: one edge, its whole loop.
    join: a path that ends this many edges short of a seam or border is run on into it.
    ring: a point (or vertex) on a limb and `axis`, the way the limb runs: the loop around it, or the shortest way around
    where no edge loop closes. around: a selection of faces; its border, free to move `slack` faces to become smooth.
    A point is [x, y, z], or [x, y, z, nx, ny, nz] to pick a vertex that faces that way on thin parts. sharp: degrees."""
    uv.leave()
    pts, notes = _verts(uv, path) if path else ([], [])
    lp, more = _verts(uv, loop) if loop else ([], [])
    notes += more
    rg = None
    if ring is not None:
        (rg,), more = _verts(uv, [ring])
        notes += more
    area = None
    if around is not None:
        mask, kind, el = uv.resolve(around)
        if kind not in (None, "faces"):
            raise ValueError("`around` needs faces: box, facing, faces, islands, match or material")
        area = np.flatnonzero(mask if kind is None else el)
    ends = None
    M0 = np.array(uv.obj.matrix_world)[:3, :3]
    bm = uv.enter()
    bm.edges.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    ids = set()
    for a, b in edges or []:
        e = bm.edges.get((bm.verts[a], bm.verts[b]))
        if e is None:
            raise ValueError(f"{a}-{b} is not an edge")
        ids.add(e.index)
    for a, b in zip(pts, pts[1:]):
        ids |= set(_path(bm, a, b))
    if pts and join and not clear and pts[0] != pts[-1]:
        for v in (pts[0], pts[-1]):
            way = _reach(bm, v, set(ids), join, 1e-3 * max(uv.obj.dimensions))
            if way is None and mirror and abs(bm.verts[v].co.x) < 1e-3 * max(uv.obj.dimensions):
                pass          # meets its own reflection on the mirror plane
            elif way is None:
                notes.append(f"the path ends loose at vertex {v} {[round(x, 3) for x in uv.obj.matrix_world @ bm.verts[v].co]}: fine for a dart, otherwise no island is cut free there")
            else:
                ids |= set(way)
    if rg is not None:
        d = np.eye(3)["XYZ".index(axis)] if isinstance(axis, str) else np.asarray(axis, float) / np.linalg.norm(axis)
        v = bm.verts[rg]
        w = lambda e: M0 @ np.array(e.other_vert(v).co - v.co)
        e = min(v.link_edges, key=lambda e: abs(w(e) @ d) / np.linalg.norm(w(e)))
        got = _loop(bm, v.index, e.other_vert(v).index)
        deg = np.bincount([x.index for i in got for x in bm.edges[i].verts], minlength=len(bm.verts))
        if all(deg[x.index] != 1 or x.is_boundary for i in got for x in bm.edges[i].verts):
            ids |= set(got)
        else:
            ids |= _around_limb(bm, v, d, M0)
            notes.append("no edge loop closes around there; the shortest way around was taken. Look at it")
    if area is not None:
        bm.faces.ensure_lookup_table()
        ids |= _around_area(bm, {bm.faces[i] for i in area}, slack)
    if lp:
        got = _loop(bm, *lp)
        ids |= set(got)
        deg = {}
        for i in got:
            for v in bm.edges[i].verts:
                deg[v.index] = deg.get(v.index, 0) + 1
        ends = [v for v, n in deg.items() if n == 1 and not bm.verts[v].is_boundary]
    if sharp is not None:
        ids |= {e.index for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > np.radians(sharp)}
    if material:
        ids |= {e.index for e in bm.edges if len({f.material_index for f in e.link_faces}) > 1}
    if select not in (None, "all"):
        uv.leave()
        mask, _, _ = uv.resolve(select)
        bm = uv.enter()
        bm.edges.ensure_lookup_table()
        ids = {i for i in ids if any(mask[f.index] for f in bm.edges[i].link_faces)}
    if mirror:
        from mathutils import kdtree, Vector
        kd = kdtree.KDTree(len(bm.verts))
        for v in bm.verts:
            kd.insert(v.co, v.index)
        kd.balance()
        bm.verts.ensure_lookup_table()
        far = 0
        for i in list(ids):
            m = [kd.find(Vector((-v.co.x, v.co.y, v.co.z))) for v in bm.edges[i].verts]
            e = bm.edges.get((bm.verts[m[0][1]], bm.verts[m[1][1]])) if m[0][1] != m[1][1] else None
            if e and max(x[2] for x in m) < 1e-3 * max(uv.obj.dimensions):
                ids.add(e.index)
            else:
                far += 1
        if far:
            print(f"note: {far} edges have no mirror partner")
    n = sum(bm.edges[i].seam == clear for i in ids)
    for i in ids:
        bm.edges[i].seam = not clear
    bmesh.update_edit_mesh(uv.obj.data)
    out = {"seams_changed": n, "ok": bool(ids)}
    if pts or rg is not None:
        out["through"] = [[v, *(round(float(x), 3) for x in uv.obj.matrix_world @ bm.verts[v].co)] for v in (pts or [rg])]
    if ends:
        where = [[round(x, 3) for x in uv.obj.matrix_world @ bm.verts[v].co] for v in ends]
        notes.append(f"the loop is open: it stops at vertices {ends} at {where}, which are not four-way. Close it with path")
    if notes:
        out["notes"] = notes
    return out


def _facets(part, angle, mirrored):
    """Seams between patches that look the same way: within `angle` degrees of the patch's largest face, or, on a mirrored
    mesh, by the main direction of the object's own axes, which gives the same seams left and right."""
    lim, left, owner, k = np.cos(np.radians(angle)), set(part), {}, 0
    if mirrored:
        def way(f):
            a = [abs(x) for x in f.normal]
            i = next(i for i in range(3) if a[i] > max(a) - 1e-3)
            return i, f.normal[i] > 0
        side = {f: way(f) for f in part}
        for seed in sorted(part, key=lambda f: f.index):
            st = [seed] if seed in left else []
            while st:
                f = st.pop()
                if f in left and side[f] == side[seed]:
                    left.discard(f)
                    owner[f] = seed
                    st += [x for e in f.edges if not e.seam for x in e.link_faces if x in left]
    for seed in sorted(part, key=lambda f: (-round(f.calc_area(), 9), f.index)):
        if seed not in left:
            continue
        st = [seed]
        while st:
            f = st.pop()
            if f not in left or f.normal.dot(seed.normal) < lim:
                continue
            left.discard(f)
            owner[f] = seed
            st += [x for e in f.edges if not e.seam for x in e.link_faces if x in left]
    # a sliver left between two patches joins the neighbour it shares most length with
    for _ in range(3):
        size = {}
        for f, o in owner.items():
            size[o] = size.get(o, 0) + f.calc_area()
        small = max(size.values()) * .02
        for f in sorted(owner, key=lambda f: f.index):
            if size[owner[f]] < small:
                near = {}
                for e in f.edges:
                    for x in e.link_faces:
                        if x in owner and owner[x] is not owner[f] and size[owner[x]] >= small:
                            near[owner[x]] = near.get(owner[x], 0) + e.calc_length()
                if near:
                    owner[f] = max(near, key=lambda o: (round(near[o], 7), round(size[o], 7), -o.index))
    for e in {e for f in part for e in f.edges}:
        if len(e.link_faces) == 2 and not e.seam and owner.get(e.link_faces[0]) is not owner.get(e.link_faces[1]):
            e.seam = True
            k += 1
    return k


def open_tubes(uv, select="all", hide=(0, 1, 0), holes=.35):
    """Cut every seam-bounded part that cannot lie flat yet (tubes, rings, closed bodies) until it is one open sheet.

    hide: the side of the model where cuts should run if they have a choice, as a world direction (default: the back).
    holes: an opening shorter than this share of the outline, such as an eye, is no tube end and stays.
    """
    uv.leave()
    M = uv.mesh()
    mask, _, _ = uv.resolve(select, M)
    from .check import mirror_loops
    mirrored = bool((mirror_loops(M) >= 0).mean() > .99)
    M0 = np.array(uv.obj.matrix_world)[:3, :3]
    h = np.asarray(hide, float)
    h = h / (np.linalg.norm(h) or 1)
    bm = uv.enter()
    bm.faces.ensure_lookup_table()
    todo = {f for f in bm.faces if mask[f.index]}
    cost = {}

    def price(e):
        if e not in cost:
            n = M0 @ np.array(sum((v.normal for v in e.verts), e.verts[0].normal * 0))
            cost[e] = e.calc_length() * (1.6 - float(n @ h) / (np.linalg.norm(n) or 1))
        return cost[e]

    def border(part):
        """Border edges of the part, grouped into loops by shared vertices."""
        es = [e for f in part for e in f.edges if e.seam or len(e.link_faces) != 2 or not all(x in part for x in e.link_faces)]
        root = {}
        def find(v):
            while root.setdefault(v, v) is not v:
                v = root[v]
            return v
        for e in es:
            a, b = (find(v) for v in e.verts)
            if a is not b:
                root[a] = b
        out, L = {}, {}
        for v in list(root):
            out.setdefault(find(v), set()).add(v)
        for e in es:
            r = find(e.verts[0])
            L[r] = L.get(r, 0) + e.calc_length()
        return [out[r] for r in out if L[r] >= holes * max(L.values())]

    n, cut, notes = 0, 0, []
    while todo:
        part, st = set(), [next(iter(sorted(todo, key=lambda f: f.index)))]
        while st:
            f = st.pop()
            if f in part:
                continue
            part.add(f)
            st += [x for e in f.edges if not e.seam for x in e.link_faces if x not in part]
        todo -= part
        inner = {e for f in part for e in f.edges if not e.seam and len(e.link_faces) == 2}
        loops = border(part)
        if not loops:          # a closed body: one slit would crush it, so split it into faces that look the same way
            k = _facets(part, 60, mirrored)
            n += k
            notes.append(f"the closed body near face {min(f.index for f in part)} was split by direction ({k} seams). Drawing seams by hand gives fewer, better pieces")
            if k:
                todo |= part
            continue
        did = False
        while len(loops) > 1:
            src = max(loops, key=len)
            goal = set().union(*(x for x in loops if x is not src))
            heap, prev, best = [(0., v.index, v, None) for v in src], {}, {}
            heapq.heapify(heap)
            end = None
            while heap:
                c, _, v, e = heapq.heappop(heap)
                if v in prev:
                    continue
                prev[v] = e
                if v in goal:
                    end = v
                    break
                for e2 in v.link_edges:
                    w = e2.other_vert(v)
                    if e2 in inner and w not in prev:
                        d = c + price(e2)
                        if d < best.get(w, 1e30):
                            best[w] = d
                            heapq.heappush(heap, (d, w.index, w, e2))
            if end is None:
                notes.append(f"a part near face {min(f.index for f in part)} could not be opened")
                break
            v = end
            while prev[v] is not None:
                e = prev[v]
                e.seam = True
                n += 1
                v = e.other_vert(v)
            did = True
            loops = border(part)
        cut += did
        chi = len({v for f in part for v in f.verts}) - len({e for f in part for e in f.edges}) + len(part)
        if chi < 0:
            notes.append(f"the part near face {min(f.index for f in part)} has a handle; it may need another cut by hand")
    bmesh.update_edit_mesh(uv.obj.data)
    return {"parts_opened": cut, "seams_changed": n, "notes": notes}


def clear_seam(uv, select=None, **kw):
    """Clear seams of the selection, or along the same path/loop/edges options as mark_seam."""
    if kw:
        return mark_seam(uv, select, clear=True, **kw)
    mask, _, _ = uv.resolve(select)
    bm = uv.enter()
    n = 0
    for e in bm.edges:
        if e.seam and any(mask[f.index] for f in e.link_faces):
            e.seam = False
            n += 1
    bmesh.update_edit_mesh(uv.obj.data)
    return {"seams_changed": n}


def blender_unwrap(uv, select="all", method="ANGLE_BASED", margin=.005, fill_holes=True, correct_aspect=True):
    """Blender's own unwrap for whole islands. This is the first step after marking seams."""
    uv.select(select or "all")
    host.CURRENT["ctx"] = None
    host.uvops.unwrap(method=method, margin=margin, fill_holes=fill_holes, correct_aspect=correct_aspect, use_subsurf_data=False)
    return {}


def average_scale(uv, select="all"):
    """Give every island the same pixels per surface area."""
    uv.select(select or "all")
    host.CURRENT["ctx"] = None
    host.uvops.average_islands_scale()
    return {}


def pack(uv, select="all", margin=.005, rotate="CARDINAL", scale=True, shape="CONCAVE", pin=False):
    """Blender's own island packing into 0..1.

    rotate: ANY, CARDINAL (quarter turns), AXIS_ALIGNED or None."""
    if scale and not pin:          # bring the islands near their final size, so that a fixed margin comes out right.
        M = uv.mesh()              # Blender's own way to an exact share of the sheet packs again and again: ten times slower
        mask, _, _ = uv.resolve(select or "all", M)
        t = mask[M.tf]
        area = float(np.abs(M.stretch()[2] * M.stretch()[3])[t].sum())
        if area > 0:
            uv.put(np.where(mask[M.lf][:, None], M.uv * np.sqrt(.7 / area), M.uv))
    uv.select(select or "all")
    host.CURRENT["ctx"] = None
    host.uvops.pack_islands(rotate=bool(rotate), rotate_method=rotate or "ANY", scale=scale, margin=margin, margin_method="ADD", shape_method=shape, pin=pin)
    return {}


def pack_mirror(uv, select=None, **kw):
    """Pack a symmetric model into an exact mirror image around U = 0.5.

    groups: lists of island ids, or selections such as {"match": {...}}, that move as one block. rotate: degrees it may turn islands by to fill better, such as [0, 90, -90, 180]; by default all stay upright. margin: gap as a share of the sheet.
    keep_scale: False evens out the density first."""
    from . import pack_mirror as pm
    if select not in (None, "all"):
        raise ValueError("pack_mirror lays out the whole sheet; use groups=[[...]] to keep islands together")
    M = uv.mesh()
    kw["groups"] = [g if isinstance(g, list) else np.unique(M.isl[uv.resolve(g, M)[0]]).tolist() for g in kw.get("groups", ())]
    new, info = pm.pack(M, **kw)
    uv.put(new)
    return info


def relax_seam(uv, select="all", axis="auto", tie=True, iters=1500):
    """Flatten islands with the least stretch, keeping both banks of a lengthwise cut level. Opens folded faces too."""
    from . import relax_seam as rs
    M = uv.mesh()
    mask, _, _ = uv.resolve(select, M)
    new = M.uv.copy()
    log = []
    for i in np.unique(M.isl[mask]):
        lp, q, info = rs.solve(M, i, axis, tie, iters)
        new[lp] = q
        log.append(info)
    uv.put(new)
    return {"solved": log}


def _shift(uv, select, fun):
    M = uv.mesh()
    mask, _, _ = uv.resolve(select, M)
    new, m = M.uv.copy(), mask[M.lf]
    new[m] = fun(new[m])
    uv.put(new)
    return {}


def move(uv, select="all", by=(0, 0)):
    """Shift by (u, v)."""
    return _shift(uv, select, lambda q: q + np.asarray(by, float))


def scale(uv, select="all", by=1., center=None):
    """Scale by a number or (u, v), around the selection's middle or `center`."""
    def f(q):
        c = (q.min(0) + q.max(0)) / 2 if center is None else np.asarray(center, float)
        return (q - c) * np.asarray(by, float) + c
    return _shift(uv, select, f)


TOOLS = {f.__name__: f for f in (mark_seam, clear_seam, open_tubes, blender_unwrap, average_scale, pack, pack_mirror, relax_seam, move, scale)}


def run(uv, tool, select, **opt):
    before = uv.get()
    r = TOOLS[tool](uv, select, **opt) if select is not None else TOOLS[tool](uv, **opt)
    out = {"tool": tool, "ok": r.pop("ok", True), "messages": r.pop("notes", []), "moved_corners": int((np.abs(uv.get() - before).max(1) > 1e-7).sum())}
    out.update(r)
    return out
