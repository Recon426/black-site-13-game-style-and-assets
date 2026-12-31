"""Shared tools for the operative's gloves, clothes and gear: fabrics, stitching, relief baking and signed-distance parts.
All lengths here are millimetres. Relief is a height over a dense surface; the game mesh is a reduced copy that keeps the dense surface's texture layout."""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pistol_paint import noise, fbm, pebbles, sst, srgb
f32 = np.float32
def unit(v): v = np.asarray(v, float); return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
def smax(a, b, r): a, b = a + r, b + r; return np.minimum(np.maximum(a, b), 0) + np.sqrt(np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2) - r
def smin(a, b, k): h = np.maximum(k - abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25

# ---- outlines
def rounded(P, n=5, closed=True):
    """(x, y[, radius]) corners -> outline points."""
    out = []; N = len(P)
    for i, p in enumerate(P):
        c = np.array(p[:2], float); r = p[2] if len(p) > 2 else 0
        if not r or (not closed and i in (0, N - 1)): out.append(c); continue
        a, b = np.array(P[i - 1][:2]) - c, np.array(P[(i + 1) % N][:2]) - c; la, lb = np.linalg.norm(a), np.linalg.norm(b); a, b = a / la, b / lb; t = min(r, la * .49, lb * .49)
        for k in range(n + 1): s = k / n; out.append((1 - s) ** 2 * (c + a * t) + 2 * s * (1 - s) * c + s * s * (c + b * t))
    return np.array(out)
def outline(P, x, y, closed=True):
    """signed distance (negative inside; unsigned when open) and length along the outline"""
    P = np.asarray(P, float); x = np.asarray(x, f32); y = np.asarray(y, f32); d = np.full(x.shape, 1e12, f32); along = np.zeros(x.shape, f32); s = np.zeros(x.shape, bool); L0 = 0.
    Q = np.roll(P, -1, 0) if closed else P[1:]
    for a, b in zip(P, Q):
        e = b - a; L = e @ e
        if L < 1e-12: continue
        t = np.clip(((x - a[0]) * e[0] + (y - a[1]) * e[1]) / L, 0, 1); q = (x - a[0] - t * e[0]) ** 2 + (y - a[1] - t * e[1]) ** 2; m = q < d; d = np.where(m, q, d); along = np.where(m, L0 + t * math.sqrt(L), along); L0 += math.sqrt(L)
        if closed and a[1] != b[1]: s ^= ((a[1] > y) != (b[1] > y)) & (x < e[0] * (y - a[1]) / e[1] + a[0])
    return np.where(s, -1, 1) * np.sqrt(d), along
def rect(x, y, x0, x1, y0, y1, r=2.):
    return smax(abs(x - (x0 + x1) / 2) - (x1 - x0) / 2, abs(y - (y0 + y1) / 2) - (y1 - y0) / 2, r)

# ---- relief pieces: every one returns a height in mm
def bump(d, h, edge=.6): return h * sst(edge, -edge, d)                # raised where d < 0, with a soft edge
def stitch(d, along, step=3.1, w=.42, h=.32):
    """a row of thread along d = 0 -> height, colour mask"""
    q = np.abs((along / step) % 1 - .5) * step; dash = sst(step * .42, step * .30, q); prof = np.clip(1 - (d / w) ** 2, 0, 1) ** .5
    return h * prof * dash - .22 * np.exp(-(d / (w * 1.5)) ** 2), sst(.25, .7, prof * dash)
def weave(u, v, t=.55, h=.05): a = np.sin(u * math.pi / t); b = np.sin(v * math.pi / t); return h * (np.maximum(a * (np.cos(v * math.pi / t / 1) > 0), b * (np.cos(u * math.pi / t) > 0)))
def ripstop(u, v, cell=5.2):
    """plain weave crossed by thicker threads -> height"""
    a, b = [np.exp(-(((q / cell) % 1 - .5) * cell / .30) ** 2) + np.exp(-(((q / cell) % 1 - .5) * cell - .75) ** 2 / .09) for q in (u, v)]
    return weave(u, v, .62, .035) + .055 * np.maximum(a, b)
def webbing(u, v, w=.9): r = np.sin(v * 2 * math.pi / w / 1.6); return .10 * np.abs(r) ** .6 + .05 * np.sin(u * 2 * math.pi / 1.4 + np.sign(r) * 1.57)      # ribs run along u
def velcro(p, h=.55): return h * pebbles(p, 1.15) * (.4 + .6 * noise(*(p * 1.7).T))
def leather(p, size=1.25): return .11 * pebbles(p, size) + .05 * noise(*(p * .5).T)
def suede(p): return .05 * noise(*(p * 3.1).T) + .07 * noise(*(p * 1.3).T) + .10 * noise(*(p * .45).T)

# ---- meshes
def clip(T, g, *attrs, corner=()):
    """Cuts a mesh where g = 0 and keeps g > 0. attrs are per vertex, corner is per triangle corner."""
    n = len(g); attrs = [np.asarray(a) for a in attrs]; pos = g > 0; cnt = pos[T].sum(1); outT = [T[cnt == 3]]; outC = [[c[cnt == 3]] for c in corner]; new = {}; src = []
    def vert(a, b):
        k = (min(a, b), max(a, b))
        if k not in new: new[k] = n + len(src); a, b = k; src.append((a, b, g[a] / (g[a] - g[b])))
        return new[k]
    for t in np.where((cnt == 1) | (cnt == 2))[0]:
        v = T[t]; k = int(np.where(pos[v] == (cnt[t] == 1))[0][0]); i, j, l = k, (k + 1) % 3, (k + 2) % 3; a, b, c = v[i], v[j], v[l]; ab, ac = vert(a, b), vert(a, c); tb, tc = g[a] / (g[a] - g[b]), g[a] / (g[a] - g[c]); C = [x[t] for x in corner]
        cab, cac = [x[i] * (1 - tb) + x[j] * tb for x in C], [x[i] * (1 - tc) + x[l] * tc for x in C]
        tris = [((a, ab, ac), [(x[i], p, q) for x, p, q in zip(C, cab, cac)])] if cnt[t] == 1 else [((ab, b, c), [(p, x[j], x[l]) for x, p in zip(C, cab)]), ((ab, c, ac), [(p, x[l], q) for x, p, q in zip(C, cab, cac)])]
        for tr, cs in tris:
            outT.append(np.array([tr]))
            for o, z in zip(outC, cs): o.append(np.array([z]))
    T = np.concatenate(outT); S = np.array(src).reshape(-1, 3); i, j, w = S[:, 0].astype(int), S[:, 1].astype(int), S[:, 2]
    A = [np.concatenate([a, a[i] * (1 - w.reshape(-1, *[1] * (a.ndim - 1))) + a[j] * w.reshape(-1, *[1] * (a.ndim - 1))]) for a in attrs]; used = np.unique(T); m = np.zeros(n + len(S), int); m[used] = np.arange(len(used))
    return m[T], [a[used] for a in A], [np.concatenate(o) for o in outC]
def normals(V, T):
    n = np.zeros_like(V, dtype=float); f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for k in range(3): np.add.at(n, T[:, k], f)
    return unit(n)
def neighbours(T, n):
    from scipy.sparse import coo_matrix; i = np.concatenate([T[:, a] for a in (0, 1, 2, 1, 2, 0)]); j = np.concatenate([T[:, a] for a in (1, 2, 0, 0, 1, 2)]); A = coo_matrix((np.ones(len(i)), (i, j)), (n, n)).tocsr(); A.data[:] = 1
    from scipy.sparse import diags; return diags(1 / np.maximum(1, np.asarray(A.sum(1)).ravel())) @ A

# ---- baking
def raster(uv, n):
    T = np.full((n, n), -1, np.int32); B = np.zeros((n, n, 2), f32); q = uv * n - .5
    for i, (a, b, c) in enumerate(q):
        x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int); x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1; x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, n), min(y1, n); D = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(D) < 1e-9 or x1 <= x0 or y1 <= y0: continue
        X, Y = np.arange(x0, x1)[None], np.arange(y0, y1)[:, None]; s = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / D; t = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / D
        m = (s >= -.002) & (t >= -.002) & (s + t <= 1.002); T[y0:y1, x0:x1][m] = i; B[y0:y1, x0:x1][m] = np.stack([s[m], t[m]], 1)
    return T, B
class Layout:
    """Which dense triangle covers each texel."""
    def __init__(s, V, T, uv, size, N=None):
        s.n = size; s.V, s.T, s.uv = V, T, uv; s.idx, B = raster(uv, size); s.y, s.x = np.nonzero(s.idx >= 0); s.i = s.idx[s.y, s.x]; b = B[s.y, s.x]; s.w = np.stack([1 - b.sum(1), b[:, 0], b[:, 1]], 1).astype(f32); s.N = normals(V, T) if N is None else N
    def get(s, a): return np.einsum('ij,ij...->i...', s.w, np.asarray(a, f32)[s.T[s.i]])
    def slope(s, h):
        """h per texel (mm) -> outward direction of the raised surface"""
        im = np.zeros((s.n, s.n), f32); im[s.y, s.x] = h; ok = s.idx >= 0; V, T, uv = s.V, s.T, s.uv * s.n; e1, e2 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]; d1, d2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; D = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; D = np.where(abs(D) < 1e-9, 1e-9, D)
        pu = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / D[:, None]; pv = (e2 * d1[:, :1] - e1 * d2[:, :1]) / D[:, None]; g = []
        for ax in (1, 0):
            a, b = np.roll(im, -1, ax), np.roll(im, 1, ax); oa, ob = np.roll(ok, -1, ax), np.roll(ok, 1, ax); a, b = np.where(oa, a, im), np.where(ob, b, im); k = oa.astype(f32) + ob; g.append(((a - b) / np.maximum(k, 1))[s.y, s.x])
        pu, pv = pu[s.i], pv[s.i]; E, F, G = (pu * pu).sum(1), (pu * pv).sum(1), (pv * pv).sum(1); K = np.maximum(E * G - F * F, 1e-9); gr = pu * ((G * g[0] - F * g[1]) / K)[:, None] + pv * ((E * g[1] - F * g[0]) / K)[:, None]
        m = np.linalg.norm(gr, axis=1, keepdims=True); gr = gr * np.minimum(1, 2.5 / np.maximum(m, 1e-6)); N = unit(s.get(s.N)); return unit(N - gr)
    def cavity(s, h, px):
        """how far each texel stands above (+) or below (-) its surroundings, mm"""
        from scipy.ndimage import gaussian_filter; im = np.zeros((s.n, s.n), f32); im[s.y, s.x] = h; k = (s.idx >= 0).astype(f32); return (im - gaussian_filter(im, px) / np.maximum(gaussian_filter(k, px), 1e-3))[s.y, s.x]
class Atlas:
    def __init__(s, size): s.n = size; s.col = np.zeros((size, size, 3), f32); s.nrm = np.zeros_like(s.col); s.nrm[:] = (.5, .5, 1); s.orm = np.zeros_like(s.col); s.done = np.zeros((size, size), bool)
    def put(s, y, x, col, ts, occ, rough, metal): s.col[y, x] = col; s.nrm[y, x] = ts * .5 + .5; s.orm[y, x] = np.stack([occ, rough, np.broadcast_to(metal, rough.shape)], 1); s.done[y, x] = True
    def save(s, stem, only=None, q=92):
        from PIL import Image; from scipy.ndimage import distance_transform_edt
        idx = distance_transform_edt(~s.done, return_distances=False, return_indices=True); c = np.clip(s.col, 0, 1); c = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
        for a, im in (('', c), ('_n', s.nrm), ('_orm', s.orm)): Image.fromarray((np.clip(im[idx[0], idx[1]][::-1], 0, 1) * 255 + .5).astype(np.uint8)).save(f'{stem}{a}.jpg', quality=q, subsampling=0)
def tangent(o, world_n, size, atlas=None):
    """Rasters a Blender game mesh and turns directions (a size x size x 3 image, in the mesh's own space) into its tangent space."""
    me = o.data; me.calc_tangents(); L = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', L); n = len(L)
    def q(a, d): z = np.empty(n * d, f32); me.loops.foreach_get(a, z); return z.reshape(-1, 3, d)
    uv = np.empty(n * 2, f32); me.uv_layers.active.data.foreach_get('uv', uv); T, B = raster(uv.reshape(-1, 3, 2), size); y, x = np.nonzero(T >= 0); i = T[y, x]; b = B[y, x]; W = np.stack([1 - b.sum(1), b[:, 0], b[:, 1]], 1)[:, :, None]
    t, nn = (q('tangent', 3)[i] * W).sum(1), (q('normal', 3)[i] * W).sum(1); bt = np.cross(nn, t) * q('bitangent_sign', 1)[i][:, 0]; wn = world_n[y, x]; ts = np.linalg.solve(np.stack([t, bt, nn], 2) + np.eye(3) * 1e-7, wn[:, :, None])[:, :, 0]; ts = unit(ts); ts[ts[:, 2] < .12] = (0, 0, 1); out = np.zeros((size, size, 3), f32); out[:] = (0, 0, 1); out[y, x] = ts; return out
def spread(im, ok):
    from scipy.ndimage import distance_transform_edt; i = distance_transform_edt(~ok, return_distances=False, return_indices=True); return im[i[0], i[1]]
