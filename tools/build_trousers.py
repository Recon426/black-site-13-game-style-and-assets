"""The operative's cargo trousers: cut as two panels, simulated on the body, then given pockets, seams and textures.
python3 tools/build_trousers.py -> tools/operative_source/trousers.npz, trousers*.jpg   (SKIP=1 reuses the last simulation)"""
import os, sys, time, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from soft_kit import *
from operative_fit import dist, J, CACHE
import sim_cloth as C
OUT = os.environ.get('OUT') or HERE + '/operative_source/'; SIZE = int(os.environ.get('SIZE', 2048)); TRIS = int(os.environ.get('TRIS', 8600)); t0 = time.time(); say = lambda *a: print(f'{time.time() - t0:5.0f}s', *a, flush=True)
NU, NV = 92, 232; Z0, Z1, WAIST = 232., 866., 1052.; rng = np.random.default_rng(4)        # boot top, crotch, waistband top
NC = int(NV * .735)                                                                       # rows below the crotch
def axis(z): return np.stack([np.interp(z, [70, 500, 530, 700, 866, 920, 1060], [196, 150, 147, 127, 100, 88, 78]), np.interp(z, [70, 400, 530, 700, 836, 1060], [-8, -6, -26, -16, 0, 4])], -1)
def cast(o, a, z, off, blur=9):
    """from the leg's axis outwards to the body's surface plus an offset"""
    d = np.stack([np.cos(a), np.sin(a)], -1); r = np.full(a.shape, 25.); mid = np.where(d[..., 0] < -.02, (o[..., 0] - 1.5) / np.maximum(-d[..., 0], .02), 999.)
    for _ in range(40):
        p = np.concatenate([o + d * r[..., None], z[..., None]], -1).reshape(-1, 3); r = np.clip(r + (off - dist(p, blur, 1).reshape(a.shape)) * .7, 5, np.minimum(mid, 260))
    return np.concatenate([o + d * r[..., None], z[..., None]], -1)
def start():
    """left leg: rows from the boot to the waist, columns inseam - front - outside - back - inseam"""
    u = np.linspace(0, 1, NU + 1); X = np.zeros((NV, NU + 1, 3)); zz = np.concatenate([np.linspace(Z0, Z1 - 4, NC), np.linspace(Z1 + 3, WAIST, NV - NC)]); loose = np.interp(zz, [Z0, Z0 + 60, 430, 530, 700, 836, 960, WAIST - 30, WAIST], [9, 20, 24, 21, 24, 20, 15, 9, 9])
    a = math.pi - u * 2 * math.pi + math.pi * 0; a = math.pi + u * 2 * math.pi          # inside (-x), front (-y), outside, back
    o = np.repeat(axis(zz)[:, None], NU + 1, 1); X[:NC] = cast(o[:NC], np.repeat(a[None], NC, 0), np.repeat(zz[:NC, None], NU + 1, 1), loose[:NC, None])
    # the seat: the edges follow the centre seam under and up, front and back
    r = np.arange(NV - NC); s = (r + .5) / (NV - NC); th = np.linspace(-math.pi / 2, math.pi / 2, 400); prof = []
    for sg in (-1, 1):                                    # centre line of the body: sweep from the crotch up
        y0 = np.linspace(0, sg * 150, 120); low = np.full(120, 900.)
        for _ in range(60): low = low + (20 - dist(np.stack([0 * y0, y0, low], 1), 24, 1)) * -.6
        low = np.maximum(low, Z1 + 2); zs = np.linspace(Z1 + 25, WAIST, 60); ys = np.full(60, sg * 60.)
        for _ in range(60): ys = ys + sg * (np.interp(zs, [Z1, 980, WAIST], [18, 13, 9]) - dist(np.stack([0 * zs, ys, zs], 1), 24, 1)) * .7
        k = (abs(y0) < abs(ys[0]) - 4) & (low < Z1 + 45); P = np.concatenate([np.stack([y0[k], low[k]], 1), np.stack([ys, zs], 1)]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); prof.append(np.stack([np.interp(s * L[-1], L, P[:, 0]), np.interp(s * L[-1], L, P[:, 1])], 1))
    f, b = prof; w = np.clip(1 - np.minimum(u, 1 - u) / .16, 0, 1); w = w * w * (3 - 2 * w); zr = np.where(u[None] < .5, f[:, 1:], b[:, 1:]) * w + zz[NC:, None] * (1 - w)
    # directions: start at the centre seam instead of the inseam
    ax_ = axis(zz[NC:]); af = np.arctan2(f[:, 0] - ax_[:, 1], -ax_[:, 0]) % (2 * math.pi); ab = np.arctan2(b[:, 0] - ax_[:, 1], -ax_[:, 0]) % (2 * math.pi); ab = np.where(ab < af, ab + 2 * math.pi, ab); aa = af[:, None] * (1 - u) + ab[:, None] * u; X[NC:] = cast(o[NC:], aa, zr, loose[NC:, None]); X[NC:, 0] = np.stack([0 * s, f[:, 0], f[:, 1]], 1); X[NC:, -1] = np.stack([0 * s, b[:, 0], b[:, 1]], 1)
    X[..., 0] = np.maximum(X[..., 0], 0); X[:NC, :, 0] = np.maximum(X[:NC, :, 0], 1.5); X[:NC, -1] = X[:NC, 0]; return X, zz
def ids():
    """grid point -> welded point, for both legs"""
    n = NV * (NU + 1); I = np.arange(2 * n).reshape(2, NV, NU + 1); I[:, :NC, -1] = I[:, :NC, 0]; I[1, NC:, 0] = I[0, NC:, 0]; I[1, NC:, -1] = I[0, NC:, -1]; return I
def sim():
    X, zz = start(); XX = np.stack([X, X * [-1, 1, 1]]); I = ids(); keep, inv = np.unique(I, return_inverse=True); inv = inv.reshape(I.shape); P0 = XX.reshape(-1, 3)[keep]
    # cut lengths: the flat distance between points, with spare length where trousers crease
    du = np.linalg.norm(np.diff(X, axis=1), axis=2); du = np.stack([(du + np.flip(du, 1)) / 2] * 2)[0]; dv = np.linalg.norm(np.diff(X, axis=0), axis=2); zm = (zz[1:] + zz[:-1]) / 2; g = lambda c, w: np.exp(-((zm - c) / w) ** 2)
    ex = 1 + .045 + .16 * g(275, 45) + .085 * g(520, 70) + .05 * g(400, 60) + .075 * g(815, 55) + .035 * g(690, 60); ex = np.where(zm > 960, 1.01, ex); ex = np.where(zm < Z0 + 12, 1, ex); sv = np.concatenate([np.zeros((1, NU + 1)), np.cumsum(dv * ex[:, None], 0)]); sv0 = np.concatenate([np.zeros((1, NU + 1)), np.cumsum(dv, 0)]); wid = np.interp(zz, [Z0, 300, 900, 1000], [1., 1.025, 1.02, 1.]); su = np.concatenate([np.zeros((NV, 1)), np.cumsum(np.linalg.norm(np.diff(X, axis=1), axis=2), 1)], 1) * wid[:, None]
    links = []
    def grid(a, b, k, lo, hi, mask=None):
        j, i = np.meshgrid(np.arange(NV - b), np.arange(max(0, -a), NU + 1 - max(0, a)), indexing='ij'); j, i = j.ravel(), i.ravel(); c_ = np.linalg.norm(X[j + b, i + a] - X[j, i], axis=1); fh = (wid[j] + wid[j + b]) / 2; fv = (sv[j + b, i] - sv[j, i]) / np.maximum(sv0[j + b, i] - sv0[j, i], 1e-6) if b else 1.; q_ = (abs(a) * 8. / max(abs(a) * 8. + b * 3.6, 1e-6)); L = c_ * (fh * q_ + fv * (1 - q_))
        if mask is not None: q = mask[j, i] & mask[j + b, i + a]; j, i, L = j[q], i[q], L[q]
        for s in (0, 1): p = np.stack([inv[s, j, i], inv[s, j + b, i + a]], 1); ok = p[:, 0] != p[:, 1]; links.append((p[ok], L[ok], k, lo, hi))
    def wrapped(a, k, lo, hi):                            # across the inseam
        j, i = np.meshgrid(np.arange(NC), np.arange(a), indexing='ij'); j, i = j.ravel(), i.ravel(); i0 = NU - a + i + 1; i1 = i + 1; L = su[j, -1] - su[j, i0] + su[j, i1]
        for s in (0, 1): links.append((np.stack([inv[s, j, i0], inv[s, j, i1]], 1), L, k, lo, hi))
    grid(1, 0, 1, 1, 1); grid(0, 1, 1, 1, 1); grid(1, 1, .5, .96, 1.03); grid(-1, 1, .5, .96, 1.03); grid(0, 3, .35, .955, 1.2); grid(3, 0, .25, .95, 1.2); grid(0, 6, .16, .86, 1.2); wrapped(2, .3, .95, 1.1)
    uu = np.linspace(0, 1, NU + 1)[None]; pocket = (abs(uu - .53) < .125) & (zz[:, None] > 610) & (zz[:, None] < 800); [grid(a, b, .6, .985, 1.02, pocket) for a, b in ((5, 0), (0, 5), (0, 12), (10, 0))]
    c = C.Cloth(P0); import collections; pack = collections.defaultdict(list)
    for p, L, *k in links: pack[tuple(k)].append((p, L))
    for k, v in pack.items(): c.link(np.concatenate([x[0] for x in v]), np.concatenate([x[1] for x in v]), *k)
    row = np.zeros(len(keep), int); row[inv.ravel()] = np.tile(np.repeat(np.arange(NV), NU + 1), 2); z_ = zz[row]; c.free = np.where((row < 3) | (z_ > WAIST - 34), 0, 1).astype(f32); seam = np.zeros(len(keep), bool); seam[inv[0, NC:, 0]] = seam[inv[0, NC:, -1]] = True; say('links', len(c.sets))
    bands = [(516 - 62, 9, 13.), (516 + 66, 9, 14.)]        # knee pad straps hold the cloth in
    def hit(X):
        X = X.astype(f32); d = dist(X, 9, 1); e = 3.; g_ = np.stack([dist(X + v, 9, 1) - d for v in np.eye(3, dtype=f32) * e], 1) / e; g_ /= np.maximum(np.linalg.norm(g_, axis=1, keepdims=True), .3); push = np.maximum(3.0 - d, 0)
        for z0, w, lim in bands: k = np.exp(-((X[:, 2] - z0) / w) ** 4); push -= np.maximum(d - lim, 0) * k * .5
        out = g_ * push[:, None]; out[seam, 0] -= X[seam, 0]; return out
    X_ = c.X; X_ += (np.stack([fbm(X_ + 100 * k, .012) for k in range(3)], 1) - .5) * 5 * c.free[:, None]; pull = [(rng.uniform(260, 960), rng.uniform(0, 6.28), rng.uniform(18, 40), rng.uniform(-1, 1), rng.integers(0, 90), rng.choice([-1, 1])) for _ in range(60)]
    def tick(q, X):
        for z0, a0, w, k, q0, s in pull:
            if 0 <= q - q0 < 45:
                m = (np.abs(X[:, 2] - z0) < 2 * w) & (X[:, 0] * s > 0); Y = X[m]; ax_ = axis(Y[:, 2]) * [s, 1]; e = Y[:, :2] - ax_; an = np.arctan2(e[:, 1], e[:, 0]); r = np.exp(-((Y[:, 2] - z0) / w) ** 2 - (((an - a0 + math.pi) % (2 * math.pi) - math.pi) / .6) ** 2) * c.free[m]; e /= np.linalg.norm(e, axis=1, keepdims=True) + 1e-6; Y[:, :2] += (e * (-abs(k) * .24) * r[:, None]).astype(f32); Y[:, 2] += (k * .20 * r).astype(f32); X[m] = Y
    np.save(CACHE + 'trousers_start.npy', XX)
    n = int(os.environ.get('FRAMES', 170)); X_ = c.run(n, hit, force=(0, 0, -.010), tick=tick, damp=.92); say('simulated'); np.savez_compressed(CACHE + 'trousers_sim.npz', X=X_[inv].astype(f32), zz=zz, su=su, sv=sv)
def squeeze(X):
    """presses the cloth flat under the knee pads and the holster's thigh straps"""
    P = X.reshape(-1, 3).copy(); E = np.eye(3) * 3
    for _ in range(4):
        x, y, z = P.T; d = dist(P, 9); a, b = abs(x) - np.interp(z, [440, 535, 620], [155, 147, 139]), z - 535; k = sst(16, -10, rect(a, b, -62, 62, -98, 100, 30)) * sst(-18, -36, y); k = np.maximum(k, np.maximum(sst(26, 12, abs(z - 455)), sst(26, 12, abs(z - 594)))); lim = np.full(len(d), 15.); t = np.maximum(sst(30, 13, abs(z - 842)), sst(30, 13, abs(z - 742))) * sst(6, -6, x); k = np.maximum(k, t)
        g = unit(np.stack([dist(P + e, 9) - dist(P - e, 9) for e in E], 1)); P -= g * (np.maximum(d - lim, 0) * k)[:, None]
    return P.reshape(X.shape)
def finish():
    import bpy; from scipy.ndimage import gaussian_filter; from build_sleeves import cloth_relief, cloth_paint, ringin; from soft_mesh import clean; bpy.ops.wm.read_factory_settings(use_empty=True)
    q = np.load(CACHE + 'trousers_sim.npz'); XX = q['X'].astype(float); zz = q['zz']; n, nu = NV, NU + 1; A_ = Atlas(SIZE); Vs, Ts, Us, Hs, Ws = [], [], [], [], []; u = np.linspace(0, 1, nu); img = np.zeros((SIZE, SIZE, 3), f32); keepL = []
    for s in (0, 1):
        X = squeeze(XX[s]); V = X.reshape(-1, 3); jj, ii = np.meshgrid(np.arange(n - 1), np.arange(NU), indexing='ij'); a = (jj * nu + ii).ravel(); Q = np.stack([a, a + 1, a + nu + 1, a + nu], 1); T = np.concatenate([Q[:, :3], Q[:, [0, 2, 3]]]); T = T if s == 0 else T[:, ::-1]
        w0 = np.linalg.norm(np.diff(X, axis=1), axis=2).sum(1); w0 = gaussian_filter(w0, 4); UVv = np.stack([np.repeat((s * .5 + .25 + (u - .5)[None] * .482), n, 0).ravel(), np.repeat(np.linspace(.003, .997, n), nu)], 1); N = normals(V, T); N3 = N.reshape(n, nu, 3); e = unit(N3[:NC, 0] + N3[:NC, -1]); N3[:NC, 0] = N3[:NC, -1] = e; N3[NC:, 0] = unit(N3[NC:, 0] * [0, 1, 1]); N3[NC:, -1] = unit(N3[NC:, -1] * [0, 1, 1]); N = N3.reshape(-1, 3)
        L = Layout(V, T, UVv[T], SIZE, N); g = L.get; a = g(((u - .5)[None] * w0[:, None]).ravel()); uu = g(np.tile(u, n)); v = g(np.repeat(zz, nu)); W_ = g(np.repeat(w0, nu)); p = g(V); base = cloth_relief(a, v); h = base.copy(); thread = np.zeros_like(h); front = (uu < .5)
        def sew(d, al, mask=1.):
            nonlocal h, thread; x, y = stitch(d, al, step=3.6, w=.55, h=.35); h = h + x * mask; thread = np.maximum(thread, y * mask)
        def patch(a, v, x0, x1, y0, y1, up, r=4, rows=(2.2,), edge=1.):
            nonlocal h; k = rect(a, v, x0, x1, y0, y1, r); h = h + bump(k, up, edge) - .5 * np.exp(-((k - 1.6) / 1.2) ** 2); al = np.where(np.minimum(abs(a - x0), abs(a - x1)) < np.minimum(abs(v - y0), abs(v - y1)), v, a); [sew(k + o, al, sst(4, 1, abs(k + o))) for o in rows]; return k
        cg = rect(a, v, -78, 78, 628, 806, 6); q = sst(0, 6, cg)                              # clear of the cargo pocket
        h += 1.1 * np.exp(-(a / 1.8) ** 2) * q; sew(a - 3.2, v, q); sew(a - 7.5, v, q); e = np.minimum(uu, 1 - uu) * W_; h += .9 * np.exp(-(e / 1.8) ** 2); sew(e - 3.2, v)
        # cargo pocket: a box on the thigh with folded sides and a flap held by two tabs
        patch(a, v, -70, 70, 634, 782, 6.5, 7, (3., 8.), 2.4); h += 1.6 * np.exp(-((abs(a) - 13) / 2.) ** 2) * sst(2, -2, rect(a, v, -64, 64, 640, 756, 3)); k = patch(a, v, -75, 75, 742, 800, 3.2, 5, (2.6, 7.), 1.); [patch(a, v, c - 15, c + 15, 732, 768, 1.5, 3, (2.4,)) for c in (-42, 42)]
        # front pocket mouths, seat pockets, fly, knee panel
        t = np.clip((1012 - v) / 130, 0, 1); d = a - (-62 + 44 * t ** 1.6); m = front * sst(1016, 1008, v) * sst(878, 884, v); h += (1.3 * sst(1.2, -1.2, d) * sst(-40, -26, d)) * m; sew(d + 3, v, m); sew(d + 9, v, m)
        k = patch(a, v, 88, 200, 936, 992, 1.7, 6, (2.4,)) if 1 else 0; patch(a, v, 90, 198, 850, 990, .7, 8, (2.4,))
        if s == 0: d, al = outline(rounded([(38, 1015), (38, 925, 26), (0, 900)], 8, False), uu * W_, v, False); sew(d, al, front * (v > 895)); sew(d - 4, al, front * (v > 895))
        for y0 in (446, 612): k = v - y0 - 10 * np.cos(a / 70); m = front * sst(6, 0, abs(a) - W_ * .27 - 20) * (uu < .5); h += .8 * np.exp(-(k / 1.6) ** 2) * m; sew(k - 3, a, m)
        h += bump(WAIST - 38 - v, 1.4, .8); sew(v - WAIST + 34, a); sew(v - WAIST + 4, a)
        ns = fbm(p, .012), fbm(p, .16), noise(*(p * 1.1).T); off = dist(V, 9, 1).reshape(n, nu); wide = g((off - gaussian_filter(off, (6, 5), mode=('nearest', 'nearest'))).ravel()) * .75; cav = L.cavity(h, 5); c, ro, occ = cloth_paint(p, a * .6, v * .6, h, cav, wide, thread, ns)
        dirt = sst(520, 250, v) * sst(.35, .7, ns[0]) * .35 + np.exp(-((v - 535) / 60) ** 2) * front * .15; c = c * (1 - dirt[:, None]) + srgb(88, 82, 74) * dirt[:, None]
        img[L.y, L.x] = L.slope(h); A_.put(L.y, L.x, c, np.zeros((len(h), 3), f32) + (0, 0, 1), occ, ro, 0.); keepL.append(L); im = np.zeros((SIZE, SIZE), f32); im[L.y, L.x] = h; im = gaussian_filter(spread(im, L.idx >= 0), 1.6); k = np.clip((UVv * SIZE).astype(int), 0, SIZE - 1); Vs.append(V + N * im[k[:, 1], k[:, 0]][:, None]); Ts.append(T + s * n * nu); Us.append(UVv[T]); say('leg', s)
    I = ids(); V = np.concatenate(Vs); T = np.concatenate(Ts); U = np.concatenate(Us); keep, inv = np.unique(I, return_inverse=True); inv = inv.ravel(); P = np.zeros((len(keep), 3)); cn = np.zeros(len(keep)); np.add.at(P, inv, V); np.add.at(cn, inv, 1); P /= cn[:, None]; F = inv[T]
    me = bpy.data.meshes.new('T'); me.from_pydata(P.tolist(), [], F.tolist()); me.uv_layers.new(name='UVMap').data.foreach_set('uv', U.astype(f32).ravel()); o = bpy.data.objects.new('T', me); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; k = o.modifiers.new('d', 'DECIMATE'); k.ratio = TRIS / len(F); k.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d'); clean(o, 1000., False); o.data.shade_smooth(); img = spread(img, A_.done); ts = tangent(o, img, SIZE); A_.nrm[A_.done] = ts[A_.done] * .5 + .5; A_.save(OUT + 'trousers')
    me = o.data; z = np.empty(len(me.vertices) * 3, f32); me.vertices.foreach_get('co', z); F = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', F); u_ = np.empty(len(me.loops) * 2, f32); me.uv_layers.active.data.foreach_get('uv', u_); np.savez_compressed(OUT + 'trousers.npz', V=z.reshape(-1, 3) / 1000, T=F.reshape(-1, 3), uv=u_.reshape(-1, 3, 2)); say('trousers', len(F) // 3, 'triangles')
if __name__ == '__main__':
    if not os.environ.get('SKIP'): sim()
    finish()
