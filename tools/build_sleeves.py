"""First-person jacket sleeves: simulated cloth, then relief and textures:  python3 tools/build_sleeves.py [R|L]
Writes tools/hands_source/sleeve_<side>.npz and sleeve_<side>*.jpg. Space: the wrist is the origin, the arm runs along -Y, the back of the hand is up (+Z), metres; both sides are drawn as a left arm (the outer side is -X) and the right one is mirrored."""
import os, sys, time, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from soft_kit import *
SRC = HERE + '/hands_source/'; OUT = os.environ.get('OUT') or SRC; SIZE = int(os.environ.get('SIZE', 2048)); SIDE = (sys.argv[1:] or ['L'])[0]; t0 = time.time(); say = lambda *a: print(f'{time.time() - t0:5.0f}s', SIDE, *a, flush=True)
D0, D1 = .0235, .553; ELB = .265; CUFF = .046; NU, NV = 112, 230; TRIS = int(os.environ.get('TRIS', 4600))          # start and end behind the wrist, elbow, cuff width
import sim_cloth as C
t = np.linspace(0, 1, NV); d = D0 + (D1 - D0) * t; th = np.arange(NU) / NU * 2 * math.pi; rng = np.random.default_rng(5 if SIDE == 'L' else 11)
def lerp(x, xs, ys): return np.interp(x, xs, ys)
def ringpts(d, r, off=0): return np.stack([np.cos(th)[None] * (r * 1.08)[:, None], np.repeat(-d[:, None], NU, 1), np.sin(th)[None] * (r * .95)[:, None] - off], 2)
rad = lerp(d, [D0, D0 + CUFF, D0 + CUFF + .035, .15, .27, .40, D1], [.0348, .0362, .049, .057, .062, .066, .072])
def sim():
    arm = lambda y: np.interp(-y, [-.01, .02, .09, .17, .26, .30, .42, .6], [.026, .0265, .036, .042, .040, .042, .050, .055]).astype(f32)
    free = np.clip((d - D0 - CUFF) / .02, 0, 1) * np.clip((D1 - d) / .03, 0, 1); X = ringpts(d, rad); amp = np.zeros((NV, NU)); wl = 2 * math.pi / .043
    for _ in range(14): f, ph, m = wl * rng.uniform(.7, 1.5), rng.uniform(0, 6.28), rng.integers(-3, 4); amp += rng.uniform(.3, 1) * np.sin(d[:, None] * f + ph + m * th[None]) * np.clip(np.sin(th[None] + rng.uniform(0, 6.28)) + .5, 0, 1)
    X[..., 0] += np.cos(th)[None] * amp * .0016 * free[:, None]; X[..., 2] += np.sin(th)[None] * amp * .0016 * free[:, None]
    # cut length: longer than the arm, most of all behind the cuff and around the elbow
    E0, E1, E2, WD, PR, GR, AIR = map(float, os.environ.get('K', '.055,.09,.06,.05,2e-5,0,.0085').split(',')); ex = 1 + E0 * free + E1 * np.exp(-((d - ELB) / .07) ** 2) + E2 * np.exp(-((d - .10) / .04) ** 2) + .03 * np.exp(-((d - .45) / .05) ** 2); wide = rad * (1 + WD * free)
    R0 = ringpts(np.zeros(NV), wide); dl = np.concatenate([[0], np.cumsum(np.diff(d) * (ex[1:] + ex[:-1]) / 2)]); R0[..., 1] = -(D0 + dl)[:, None]; seg = np.linalg.norm(np.roll(R0, -1, 1) - R0, axis=2); arc = np.concatenate([np.zeros((NV, 1)), np.cumsum(seg, 1)], 1); per = arc[:, -1:]
    def rest(P):                                         # lengths on the flat cut piece
        j0, i0 = np.divmod(P[:, 0], NU); j1, i1 = np.divmod(P[:, 1], NU); di = np.abs(i1 - i0); di = np.minimum(di, NU - di); du = di / NU * (per[j0, 0] + per[j1, 0]) / 2; return np.hypot(du, dl[j1] - dl[j0])
    c = C.Cloth(X.reshape(-1, 3)); G = lambda su, sv: C.grid_links(NU, NV, su, sv)
    for (su, sv), k, lo, hi in (((1, 0), 1, 1, 1), ((0, 1), 1, 1, 1), ((1, 1), .5, .96, 1.03), ((-1, 1), .5, .96, 1.03), ((0, 3), .35, .955, 1.2), ((3, 0), .25, .95, 1.2), ((0, 6), .16, .86, 1.2)): P_ = G(su % NU, sv); c.link(P_, rest(P_), k, lo, hi)
    deg = np.degrees(th); dv = dl * 1000 + D0 * 0                        # pocket and patches: doubled cloth, too stiff to crumple
    def stiff(ang, v0, v1, half):
        near = (np.abs((deg[None] - ang + 180) % 360 - 180) * math.pi / 180 * (per / (2 * math.pi) * 1000) < half) & (dv[:, None] > v0) & (dv[:, None] < v1); near = near.ravel()
        for su, sv in ((2, 0), (0, 2), (5, 0), (0, 5), (12, 0), (0, 14)): P_ = G(su, sv); P_ = P_[near[P_].all(1)]; c.link(P_, rest(P_), .6, .985 if su else .975, 1.02)
    if SIDE == 'L': stiff(128, 90, 198, 50)
    c.free = np.where((d < D0 + CUFF) | (d > D1 - .012), 0, 1)[:, None].repeat(NU, 1).ravel().astype(f32)
    def hit(X): r = np.hypot(X[:, 0] / 1.06, (X[:, 2]) / .95); a = arm(X[:, 1]) - AIR; k = np.maximum(a / np.maximum(r, 1e-6) - 1, 0); return np.stack([X[:, 0] * k, 0 * k, X[:, 2] * k], 1) * .9
    quads = C.tube(NU, NV); tr = np.concatenate([quads[:, :3], quads[:, [0, 2, 3]]]); side = [1.]
    # uneven pull while it settles, as when an arm is pushed into a sleeve: the folds end up crossing and irregular
    pull = [(rng.uniform(.06, .52), rng.uniform(0, 6.28), rng.uniform(.02, .045), rng.uniform(-1, 1), rng.integers(0, 150), rng.uniform(-1, 1)) for _ in range(34)]
    def tick(q, X):
        N = normals(X, tr).astype(f32); 
        if q == 0: side[0] = np.sign((N[:, 0] * X[:, 0] + N[:, 2] * X[:, 2]).sum())
        X += N * side[0] * PR * c.free[:, None] * (1 if q < 200 else .4); ang = np.arctan2(X[:, 2], X[:, 0])
        for dd_, a_, w_, k_, q_, tw_ in pull:
            if 0 <= q - q_ < 70: g = np.exp(-((X[:, 1] + dd_) / w_) ** 2 - (((ang - a_ + math.pi) % (2 * math.pi) - math.pi) / .7) ** 2); turn = np.stack([-np.sin(ang), 0 * ang, np.cos(ang)], 1).astype(f32); X += (N * side[0] * -abs(k_) * 1.6e-4 + np.array([0, k_ * 1.2e-4, 0], f32) + turn * (1.8e-4 * tw_)) * (g * c.free)[:, None]
    k = (d < D0 + CUFF)[:, None] * np.sin((d - D0) / CUFF * math.pi)[:, None]; q_ = .0009 * np.sin(2 * th[None] + 1) + .0007 * np.sin(5 * th[None] + 40 * d[:, None]) + .0005 * np.sin(9 * th[None] - 70 * d[:, None] + 2); Y = c.X.reshape(NV, NU, 3); Y[..., 0] += np.cos(th)[None] * q_ * (k + .3 * (k > 0)); Y[..., 2] += np.sin(th)[None] * q_ * (k + .3 * (k > 0)); c.X = Y.reshape(-1, 3)
    X = c.run(int(os.environ.get('FRAMES', 300)), hit, force=(0, 0, -GR), tick=tick).reshape(NV, NU, 3).astype(float); say('cloth', np.abs(X).max(axis=(0, 1)).round(3), len(c.sets), 'link groups')
    np.savez_compressed(OUT + f'sleeve_sim_{SIDE}.npz', X=X.astype(f32), dl=dl, per=per[:, 0], arc=arc)
FABRIC = dict(cell=6.4)
def cloth_relief(a, v):                                  # charcoal ripstop, woven
    return ripstop(a, v, FABRIC['cell']) * 1.25
def cloth_paint(p, a, v, h, cav, wide, thread, n):
    """colour, roughness and occlusion for worn charcoal ripstop. cav, wide: how far it stands out of its surroundings, near and far (mm)"""
    n1, n2, n3 = n; tone = lambda *c: srgb(*c)[None]; mixin = lambda c, k, d: c * (1 - k[:, None]) + d * k[:, None]
    yarn = .5 + .5 * np.sin(a * 2.9 + 2 * n3) * np.sin(v * 2.9 + 2 * n2); c = tone(54, 53, 52) * (.50 + .52 * n1 + .34 * n2 + .34 * (yarn - .5) + .30 * (n3 - .5))[:, None]
    c = mixin(c, np.clip(sst(.05, .5, cav) * sst(.3, .7, n2) * .55 + sst(.8, 4., wide) * .30, 0, 1), tone(92, 91, 90)); occ = np.clip(1 + np.minimum(cav, 0) * .8 + np.minimum(wide, 0) * .11, .22, 1); c = c * (.45 + .55 * occ)[:, None]
    c = mixin(c, thread * .7, tone(80, 79, 77) * (.6 + .7 * n3)[:, None]); return c, np.clip(.90 + .07 * (n3 - .5) - .04 * sst(1, 4, wide), .5, 1), occ
def finish():
    import bpy; from scipy.ndimage import gaussian_filter; bpy.ops.wm.read_factory_settings(use_empty=True); from soft_mesh import clean
    q = np.load(OUT + f'sleeve_sim_{SIDE}.npz'); X, dl, arc, per = [q[k].astype(float) for k in ('X', 'dl', 'arc', 'per')]; s0 = int(round(315 / 360 * NU)); X = np.concatenate([X[:, s0:], X[:, :s0 + 1]], 1); ang = np.degrees(np.concatenate([th[s0:] - 2 * math.pi, th[:s0 + 1]]))           # opened along the inside seam
    # texture layout: the forearm, which the player sees, gets most of it
    vt = np.interp(d, [D0, .30, D1], [.012, .70, .997]); ut = np.linspace(.004, .996, NU + 1); nu = NU + 1
    rows = [ringin(X[0], .0022, 0), ringin(X[0], .0045, .012), ringin(X[0], .0065, .034)]; X = np.concatenate([np.stack(rows[::-1]), X]); vt = np.concatenate([[.002, .006, .009], vt]); dd = np.concatenate([[-34, -12, -2.5], dl * 1000]); R = np.concatenate([per[:1]] * 3 + [per]) / (2 * math.pi) * 1000
    V = X.reshape(-1, 3) * 1000; n = NV + 3; jj, ii = np.meshgrid(np.arange(n - 1), np.arange(NU), indexing='ij'); a = (jj * nu + ii).ravel(); Q = np.stack([a, a + 1, a + nu + 1, a + nu], 1); T = np.concatenate([Q[:, :3], Q[:, [0, 2, 3]]]); UVv = np.stack([np.tile(ut, n), np.repeat(vt, nu)], 1); N = normals(V, T)
    w = N.reshape(n, nu, 3).copy(); e = unit(w[:, 0] + w[:, -1]); w[:, 0] = w[:, -1] = e; N = w.reshape(-1, 3)
    if (N * (V - [0, 0, 0]))[:, [0, 2]].sum() < 0: T = T[:, ::-1]; N = -N
    L = Layout(V, T, UVv[T], SIZE, N); g = lambda z: L.get(z); AN = g(np.tile(ang, n)); v = g(np.repeat(dd, nu)); rr = g(np.repeat(R, nu)); p = g(V); at = lambda c: ((AN - c + 180) % 360 - 180) * math.pi / 180 * rr
    a0 = AN * math.pi / 180 * rr; base = cloth_relief(a0, v); h = base.copy(); thread = np.zeros_like(h); vel = np.zeros_like(h); flat = np.zeros_like(h)
    def sew(dist, al, mask=1.):
        nonlocal h, thread; x, y = stitch(dist, al, step=2.7, w=.36, h=.26); h = h + x * mask; thread = np.maximum(thread, y * mask)
    def patch(a, v, x0, x1, y0, y1, up, r=3, rows=(1.8,)):
        nonlocal h; k = rect(a, v, x0, x1, y0, y1, r); h = h + bump(k, up, .7) - .35 * np.exp(-((k - 1.2) / .9) ** 2)
        al = np.where(np.minimum(abs(a - x0), abs(a - x1)) < np.minimum(abs(v - y0), abs(v - y1)), v, a)
        for o in rows: sew(k + o, al, sst(4, 1, abs(k + o)))
        return k
    def loops(a, v, x0, x1, y0, y1): nonlocal h, vel; k = rect(a, v, x0, x1, y0, y1, 1.5); m = sst(.4, -.4, k); h = h * (1 - m) + m * (h - base + .7 + velcro(np.stack([a, v, 0 * a], 1), .75)); vel = np.maximum(vel, m); sew(k + 1.3, np.where(abs(a - x0) + abs(a - x1) > (x1 - x0) + 1e9, a, a + v), m * 0)
    C_ = CUFF * 1000; h += bump(v - C_, 1.0, .5) - .5 * np.exp(-((v - C_ - 1.6) / 1.1) ** 2); [sew(v - x, a0) for x in (3.2, C_ - 2.4, C_ - 6.0)]
    b = at(100); patch(b, v, -30, 34, 9, 37, 1.5, 4); loops(b, v, -24, 2, 13.5, 32.5)                                        # cuff tab
    b = at(296); f_ = (v > C_ + 4); h += (.8 * np.exp(-(b / 1.6) ** 2)) * f_; sew(b - 2.6, v, f_); sew(b + 2.6, v, f_)            # long seam under the arm
    if SIDE == 'L':
        b = at(128); patch(b, v, -48, 46, 92, 196, 1.6, 6, (1.8, 5.)); patch(b, v, -40, 30, 100, 188, 1.5, 5); patch(b, v, -40, 30, 100, 122, .9, 4); loops(b, v, -30, 21, 128, 180)              # sleeve pocket and its patch
    else: b = at(60); y = v - 120 - b * .55; h += .9 * np.exp(-(y / 1.5) ** 2) * sst(90, 84, abs(b)); sew(y - 2.6, b, sst(90, 84, abs(b)))
    ve = float(np.interp(ELB, d, dl)) * 1000; b = at(232); E_ = np.sqrt((b / 58) ** 2 + ((v - ve) / 74) ** 2); k = (E_ - 1) * 62; al = np.arctan2(v - ve, b) * 65; h += bump(k, 1.1, .8) - .35 * np.exp(-((k - 1.2) / .9) ** 2); sew(k + 1.8, al); sew(k + 5.2, al)    # elbow panel
    b = at(180); patch(b, v, -52, 52, ve + 95, ve + 205, 1.6, 6); loops(b, v, -40, 40, ve + 112, ve + 170)
    h = np.where(v < -.5, -.4, h); N_ = L.slope(h); im = np.zeros((SIZE, SIZE, 3), f32); im[L.y, L.x] = N_; im = spread(im, L.idx >= 0)
    ns = fbm(p, .02), fbm(p, .22), noise(*(p * 1.9).T); r_ = np.hypot(V[:, 0], V[:, 2]).reshape(n, nu); per_ = np.concatenate([r_[:, -30:-1], r_, r_[:, 1:30]], 1); wd = (per_ - gaussian_filter(per_, (5, 5)))[:, 29:-29]; wide = g(wd.ravel()); cav = L.cavity(h, 7)
    c, ro, occ = cloth_paint(p, a0, v, h, cav, wide, thread, ns); vv = vel[:, None]; c = c * (1 - vv) + vv * srgb(30, 30, 31) * (.5 + .9 * ns[2])[:, None]; ro = ro * (1 - vel) + .96 * vel; c = c * np.where(v < -.5, .35, 1)[:, None]
    # the raised cloth, reduced to the game mesh
    hv = np.zeros((SIZE, SIZE), f32); hv[L.y, L.x] = h; hv = gaussian_filter(spread(hv, L.idx >= 0), 2.5); u_ = np.clip((UVv * SIZE).astype(int), 0, SIZE - 1); V2 = V + N * hv[u_[:, 1], u_[:, 0]][:, None]; V2 = V2.reshape(n, nu, 3); V2[:, 0] = V2[:, -1] = (V2[:, 0] + V2[:, -1]) / 2; V2 = V2.reshape(-1, 3)
    # points along the seam are welded for the mesh; the texture layout keeps its cut
    ids = np.arange(n * nu).reshape(n, nu); ids[:, -1] = ids[:, 0]; ids = ids.ravel(); me = bpy.data.meshes.new('S'); keep = np.unique(ids); m = np.zeros(n * nu, int); m[keep] = np.arange(len(keep)); F = m[ids[T]]; me.from_pydata(V2[keep].tolist(), [], F.tolist()); me.uv_layers.new(name='UVMap').data.foreach_set('uv', UVv[T].astype(f32).ravel())
    o = bpy.data.objects.new('S', me); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; k = o.modifiers.new('d', 'DECIMATE'); k.ratio = TRIS / len(F); k.use_collapse_triangulate = True;
    bpy.ops.object.modifier_apply(modifier='d'); clean(o, 1000., False); o.data.shade_smooth(); ts = tangent(o, im, SIZE)[L.y, L.x]; A_ = Atlas(SIZE); A_.put(L.y, L.x, c, ts, occ, ro, 0.); A_.save(OUT + f'sleeve_{SIDE}')
    me = o.data; z = np.empty(len(me.vertices) * 3, f32); me.vertices.foreach_get('co', z); F = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', F); u = np.empty(len(me.loops) * 2, f32); me.uv_layers.active.data.foreach_get('uv', u); np.savez_compressed(OUT + f'sleeve_{SIDE}.npz', V=z.reshape(-1, 3) / 1000, T=F.reshape(-1, 3), uv=u.reshape(-1, 3, 2)); say('sleeve', len(F) // 3, 'triangles')
def ringin(r, inn, back): c = r.mean(0); q = r - c; l = np.linalg.norm(q, axis=1, keepdims=True); q = q * (1 - inn / l); q[:, 1] -= back; return q + c
if __name__ == '__main__':
    if not os.environ.get('SKIP'): sim()
    finish()
