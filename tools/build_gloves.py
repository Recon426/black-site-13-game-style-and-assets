"""Fingerless tactical gloves, fitted over the realistic hand:  python3 tools/build_gloves.py
Writes tools/hands_source/glove.npz (meshes with weights) and glove*.jpg. Hand space: x to the fingers, y to the index finger, z out of the palm; millimetres here.
build_hands.py puts them on the first-person rig and build_operative.py on the full body. SIZE=<texture size> makes faster drafts."""
import os, sys, time, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from soft_kit import *
SRC = HERE + '/hands_source/'; OUT = os.environ.get('OUT') or SRC; SIZE = int(os.environ.get('SIZE', 2048)); t0 = time.time(); say = lambda *a: print(f'{time.time() - t0:5.0f}s', *a, flush=True)
D = np.load(SRC + 'real_hand.npz'); P = D['P'].astype(float) * 1000; T = D['T'].astype(int); UV = D['uv'].astype(float); W = D['W'].astype(float); NAMES = [str(n) for n in D['names']]
FING = ['thumb', 'index', 'middle', 'ring', 'pinky']; J = {g: D['J_' + g].astype(float) * 1000 for g in FING}
NAIL = dict(thumb=(-.07, .97, .23), index=(.77, .01, -.63), middle=(.9, -.07, -.42), ring=(.91, .05, -.41), pinky=(.92, .07, -.38)); LEN = {g: np.linalg.norm(np.diff(J[g], axis=0), axis=1) for g in FING}
CUT = {'thumb': LEN['thumb'][0] + LEN['thumb'][1] * .80, **{g: LEN[g][0] * .96 for g in FING[1:]}}; END = -13.5          # where the glove stops: along each finger, and on the wrist

# ---- per-point finger coordinates
FW = np.stack([W[:, [NAMES.index(f'{g}{k}') for k in (1, 2, 3)]].sum(1) for g in FING], 1); who = FW.argmax(1); isf = FW.max(1)
S = np.zeros(len(P)); ROUND = np.zeros(len(P)); DOR = np.zeros(len(P))
for f, g in enumerate(FING):
    m = np.where((who == f))[0]; best = np.full(len(m), 1e9)
    for k in range(3):
        a, b = J[g][k], J[g][k + 1]; ax = unit(b - a); q = P[m] - a; s = q @ ax; lo = -1e3 if k == 0 else 0; hi = LEN[g][k] if k < 2 else 1e3; c = np.clip(s, lo, hi); r = q - c[:, None] * ax; d = np.linalg.norm(r, axis=1)
        if g == 'thumb': up = np.array(NAIL[g], float)
        else: up = -(unit(J[g][2] - J[g][1]) - ax * (unit(J[g][2] - J[g][1]) @ ax)) + np.array([0, 0, -.35])
        up = unit(up - ax * (up @ ax)); side = np.cross(ax, up); an = np.arctan2(r @ side, r @ up); z = d < best; best[z] = d[z]; S[m[z]] = c[z] + LEN[g][:k].sum(); ROUND[m[z]] = an[z] * 9.; DOR[m[z]] = np.cos(an[z])
A = neighbours(T, len(P))
def soften(a, n):
    for _ in range(n): a = A @ a
    return a
S = np.where(isf > .35, S, 0); edge = np.where(isf > .35, np.array([CUT[g] for g in FING])[who] - S, 60.); edge = np.minimum(edge, P[:, 0] - END)         # mm to the glove's nearest open end
N0 = normals(P, T); dors = soften(-N0[:, 2], 12)                                       # +1 back of the hand, -1 palm
# the glove hides tendons and veins: smooth the hand under it, most away from its ends
g = P.copy(); k = (sst(-1, 9, edge) * (.55 + .25 * sst(-.2, .5, dors)))[:, None]
for i in range(26): g = g + (A @ g - g) * k * (.62 if i % 2 == 0 else -.38)
BASE = g + N0 * np.clip(((P - g) * N0).sum(1), 0, .8)[:, None]

# ---- drawings on the back (d) and the palm (p), as the hand lies flat
KN = np.array([(81, 23), (90.5, 1.5), (87.5, -19), (78, -37)], float)
PAD = rounded([(93, 33, 9), (103, 2, 14), (99, -22, 12), (88, -46, 9), (68, -43, 10), (76, -20, 14), (78, 0, 14), (69, 30, 9)], 7)
BACK = rounded([(63, 17, 7), (67, -2, 9), (62, -24, 7), (36, -21, 7), (34, 11, 7)], 6)
BACKLINE = rounded([(76, 40), (60, 26, 12), (40, 19, 18), (20, 23, 12), (6, 33)], 6, False); BACKLINE2 = rounded([(74, -52), (60, -35, 12), (36, -28, 18), (12, -27, 12), (4, -36)], 6, False)
THENAR = rounded([(17, 2, 8), (26, 25, 12), (48, 37, 12), (66, 32, 8), (62, 17, 9), (50, 2, 12), (34, -5, 10)], 6)
PALMP = rounded([(70, 24, 9), (80, 20, 6), (86, -4, 10), (82, -28, 9), (70, -42, 9), (40, -42, 14), (16, -30, 9), (17, -9, 9), (38, -10, 12), (56, 2, 12)], 6)
PALMCUT = rounded([(76, 24), (62, -8, 20), (64, -46)], 8, False)
S0, S1 = END + 3., 12.5                                                              # wrist strap
def relief(L):
    """-> height (mm), and the masks used for colour"""
    p = L.get(P); x, y, z = p.T; ed, dd, s, rd, dc, fw = (L.get(a) for a in (edge, dors, S, ROUND, DOR, isf)); f = who[L.T[L.i]][:, 0]; back = sst(.05, .35, dd); palm = sst(-.05, -.35, dd); body = np.where(f == 0, sst(LEN['thumb'][0] - 2, LEN['thumb'][0] - 9, s), sst(.75, .35, fw * (s > 12))); notthumb = sst(.45, .15, fw * (f == 0)); M = {}
    cloth = suede(p) * 1.5 + .10 * np.maximum(np.sin(x * 5.2 + 1.2 * np.sin(y * 5.2)), np.sin(y * 5.2)); fold = 1 - abs(2 * noise(*(p * (.11, .06, .06) + 40).T) - 1) * 4.5; cloth = cloth + .34 * np.clip(fold, 0, 1) ** 2 * sst(.5, .8, fbm(p, .05) + .15); h = 1.25 + cloth; thread = np.zeros_like(h)
    def sew(d, al, mask, **k):
        k = dict(step=2.4, w=.30, h=.24) | k
        nonlocal h, thread; a, b = stitch(d, al, **k); h = h + a * mask; thread = np.maximum(thread, b * mask)
    # creases where cloth bunches at the wrist and between the knuckles
    w = fbm(p * (1, .35, .35), .11); h += .9 * (abs(w - .5) * 5).clip(0, 1) * sst(38, 14, x) * sst(8, 16, x) * back - .35 * back * sst(36, 20, x)
    # back panel, and the side seams that run from the knuckles to the wrist
    d, al = outline(BACK, x, y); M['panel'] = sst(.4, -.4, d) * back; h += bump(d, .85, .8) * back; sew(d + 1.7, al, back)
    for ln in (BACKLINE, BACKLINE2):
        d, al = outline(ln, x, y, False); q = back * sst(8, 14, x) * sst(.6, .3, fw * (s > 14)); h += (.75 * np.exp(-(d / 1.0) ** 2) - .5 * np.exp(-((d - 1.7) / .55) ** 2)) * q; sew(d + 2.0, al, q)
    # moulded knuckle guard: a stitched-in rim and four domes that run together
    d, al = outline(PAD, x, y); q = back * sst(-.05, .1, dd) * notthumb; h += bump(d - 2.4, .8, .7) * q; sew(d - 1.2, al, q); inn = -d; dome = np.zeros_like(h)
    for c in KN: r2 = ((x - c[0] + 1.) / 12.5) ** 2 + ((y - c[1]) / 11.4) ** 2; dome = np.maximum(dome, np.clip(1 - r2, 0, 1) ** .5)
    rim = sst(-.1, .8, inn); body_ = sst(1.8, 8, inn); up = rim * 1.5 + (1.5 * body_ + 3.5 * dome * sst(1.4, 5.5, inn)); M['pad'] = sst(-.15, .25, inn) * q; h = h * (1 - M['pad']) + M['pad'] * (1.9 + up + .012 * noise(*(p * 2.2).T))
    h -= .7 * np.exp(-((inn - 1.9) / .5) ** 2) * M['pad']
    # finger panels
    for i, g_ in enumerate(FING):
        q = (f == i) * sst(.4, .7, fw); L0 = LEN[g_][0]; a, b = (L0 + 4, CUT[g_] - 5.5) if i == 0 else (L0 * .56, CUT[g_] - 5.2); d = rect(s, rd, a, b, -5.6 if i else -7, 5.6 if i else 7, 2.4); al = np.where(abs(rd) > 4, s, rd); h += bump(d, .8, .6) * q; sew(d + 1.2, al, q); M['fing'] = np.maximum(M.get('fing', 0), sst(.4, -.4, d) * q)
        if i == 0: d = rect(s, rd, 12, L0 - 1, -8, 9, 5); h += bump(d, .8, .8) * q * sst(.0, .3, dc); sew(d + 1.6, np.where(abs(rd) > 6, s, rd), q * sst(.0, .3, dc)); M['panel'] = np.maximum(M['panel'], sst(.4, -.4, d) * q * sst(0, .3, dc))
    # palm: leather patches with a pebbled grip
    lea = leather(p); d1, a1 = outline(THENAR, x, y); d2, a2 = outline(PALMP, x, y); d = np.minimum(d1, d2); q = sst(.25, -.1, dd) * body; M['grip'] = sst(.3, -.3, d) * q; h += bump(d, .45, .5) * q + (lea * 1.5 - cloth) * M['grip']; sew(d1 + 1.5, a1, q); sew(d2 + 1.5, a2, q)
    d, al = outline(PALMCUT, x, y, False); q = M['grip'] * sst(-.5, -2, d2); h -= .55 * np.exp(-(d / .6) ** 2) * q; sew(d - 1.6, al, q)
    fp = sst(-.1, -.4, dc) * (f > 0) * sst(.5, .8, fw); h += (lea - cloth) * fp; M['grip'] = np.maximum(M['grip'], fp * .8)
    # hems at the finger ends
    al = np.where(fw > .5, rd * 1.0, y); q = sst(.5, .8, fw); h += bump(ed - 4.2, .55, .4) * q; sew(ed - 3.2, abs(al), q, step=2.2)
    # wrist strap: webbing with a stitched edge, a hook-and-loop field, and the pulled-through end
    yz = np.arctan2(y - 1, -(z - 12)); ar = yz * 27.; ds = abs(x - (S0 + S1) / 2) - (S1 - S0) / 2; st = sst(.25, -.25, ds); wb = webbing(ar, x, 1.1); hs = 3.1 + wb + bump(-ds - 2.2, -.35, .3) * -1 * 0
    end = rect(ar, x, -31, 9, S0 + .8, S1 - .8, 3.5); hs += bump(end, 1.35, .35); vf = rect(ar, x, -26, -4, S0 + 3.4, S1 - 3.4, 1.2); vm = sst(.3, -.3, vf); hs = hs * (1 - vm) + vm * (3.1 + 1.2 + velcro(p))
    tab = rect(ar, x, -41, -31.5, S0 + 1, S1 - 1, 2); hs += bump(tab, .9, .3); h = h * (1 - st) + hs * st; sew(abs(ds + 1.5), ar, st * (1 - vm)); sew(end + 1.3, np.where(abs(x) > 8, ar, x), st); M['strap'] = st; M['velcro'] = vm * st
    h -= .55 * sst(1.6, .2, ds) * (1 - st)                                              # cloth dips beside the strap
    k = sst(-.1, -.9, ed)                                       # the open ends turn in to the skin
    M['thread'] = thread * (1 - k); M['hem'] = sst(4.6, 3.8, ed) * sst(.5, .8, fw); return h, M, p, ed, dd

if __name__ == '__main__':
    import bpy
    EDGE0 = edge
    # dense glove surface: 1.6 mm past each opening, so the turned-in edge has its own texture
    T1, at, (UV1,) = clip(T, edge + 1.6, P, BASE, edge, dors, S, ROUND, DOR, isf, who.astype(float), W, corner=(UV,)); P, BASE, edge, dors, S, ROUND, DOR, isf, who, W1 = at; who = np.rint(who).astype(int); T = T1; say('glove surface', len(T))
    L = Layout(BASE, T, UV1, SIZE); h, M, p, ed, dd = relief(L); say('texels', len(h)); N = L.slope(h); im = np.zeros((SIZE, SIZE, 3), f32); im[L.y, L.x] = N; im = spread(im, L.idx >= 0)
    # colours: charcoal suede, darker leather, black rubber
    n1, n2, n3 = fbm(p, .045), fbm(p, .4), noise(*(p * 2.7).T); cav = L.cavity(h, SIZE / 300); wide = L.cavity(h, SIZE / 70); wear = sst(.10, .55, cav) * sst(.35, .7, .6 * n2 + .4 * n3)
    mixin = lambda c, k, d: c * (1 - k[:, None]) + d * k[:, None]; tone = lambda *c: srgb(*c)[None]
    nap = noise(*(p * 4.1).T); c = tone(54, 53, 52) * (.62 + .5 * n1 + .30 * (n3 - .5) + .40 * (nap - .5) + .25 * n2)[:, None]; r = .90 + .06 * (n3 - .5)
    c = mixin(c, np.maximum(M['panel'], M['fing']) * .9, tone(46, 45, 44) * (.65 + .5 * n2 + .3 * nap)[:, None]); g_ = M['grip']; c = mixin(c, g_, tone(43, 42, 41) * (.72 + .56 * n2)[:, None]); r = r * (1 - g_) + g_ * (.66 + .14 * n2)
    s_ = M['strap']; c = mixin(c, s_, tone(42, 42, 43) * (.8 + .4 * n2)[:, None]); r = r * (1 - s_) + s_ * .82; v_ = M['velcro']; c = mixin(c, v_, tone(34, 34, 35) * (.6 + .8 * n3)[:, None]); r = r * (1 - v_) + v_ * .95
    c = mixin(c, wear * .55 * (1 - M['pad']), tone(112, 110, 106)); q = M['pad']; scuff = sst(.62, .82, fbm(p * (1, .5, 1), .5)) * sst(.0, .5, wide) * .5; c = mixin(c, q, tone(31, 31, 32) * (.86 + .28 * n2)[:, None]); c = mixin(c, q * scuff, tone(96, 95, 93)); r = r * (1 - q) + q * (.50 + .12 * n2 + .14 * scuff)
    c = mixin(c, M['thread'] * .8, tone(84, 82, 79) * (.6 + .7 * n3)[:, None]); r = np.maximum(r, M['thread'] * .85)
    occ = np.clip(1 + np.minimum(cav, 0) * .75 + np.minimum(wide, 0) * .22, .25, 1); c = c * (.55 + .45 * occ)[:, None]; dust = sst(.5, .8, n1) * (1 - occ) * .5; c = mixin(c, dust, tone(92, 86, 78))
    c = mixin(c, sst(-.1, -.9, ed), tone(16, 16, 16))
    # game mesh: the raised surface, reduced
    hv = np.zeros((SIZE, SIZE), f32); hv[L.y, L.x] = h
    from scipy.ndimage import gaussian_filter; hv = gaussian_filter(spread(hv, L.idx >= 0), SIZE / 1400)
    acc = np.zeros(len(P)); cnt = np.zeros(len(P)); q = np.clip((UV1 * SIZE).astype(int), 0, SIZE - 1); val = hv[q[..., 1], q[..., 0]]
    for k in range(3): np.add.at(acc, T[:, k], val[:, k]); np.add.at(cnt, T[:, k], 1)
    X = BASE + normals(BASE, T) * (acc / np.maximum(cnt, 1))[:, None]
    A_ = Atlas(SIZE); A_.put(L.y, L.x, c, np.zeros((len(h), 3), f32) + (0, 0, 1), occ, np.clip(r, .05, 1), 0.)
    def obj(name, V, F, uv, W=None):
        me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V).tolist(), [], np.asarray(F).tolist()); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, f32).reshape(-1)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
        if W is not None:
            for i, n in enumerate(NAMES):
                v = o.vertex_groups.new(name=n)
                for j in np.where(W[:, i] > .004)[0]: v.add([int(j)], float(W[j, i]), 'REPLACE')
        return o
    def reduce(o, n, **k): bpy.context.view_layer.objects.active = o; d = o.modifiers.new('d', 'DECIMATE'); d.ratio = n / len(o.data.polygons); d.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d'); return o
    def turn_in(o, X, T, UV, edge):
        import bmesh; from scipy.spatial import cKDTree; bm = bmesh.new(); bm.from_mesh(o.data); uv = bm.loops.layers.uv.active; dl = bm.verts.layers.deform.active; Nn = normals(X, T); vu = np.zeros((len(X), 2)); vu[T.ravel()] = UV.reshape(-1, 2); q = np.where(edge < -.9)[0]; tree = cKDTree(BASE[q]); bn = normals(BASE, T); mk = {}
        for _ in range(4):                               # even out the open ends
            mv = {v: sum((e.other_vert(v).co for e in v.link_edges if e.is_boundary), v.co * 0) / 2 for v in bm.verts if sum(e.is_boundary for e in v.link_edges) == 2}
            for v, c_ in mv.items(): v.co = v.co * .5 + c_ * .5
        for e in [e for e in bm.edges if e.is_boundary]:
            f = e.link_faces[0]; lp = [l for l in f.loops if l.edge == e][0]; a, b = lp.vert, lp.link_loop_next.vert; ua, ub = lp[uv].uv.copy(), lp.link_loop_next[uv].uv.copy(); out = []
            for v in (a, b):
                if v not in mk:
                    k = q[tree.query(np.array(v.co))[1]]; n = bm.verts.new((np.array(v.co) - bn[k] * 6.).tolist())
                    for g_, w_ in v[dl].items(): n[dl][g_] = w_
                    mk[v] = (n, vu[k])
                out.append(mk[v])
            (na, ta), (nb, tb) = out; nf = bm.faces.new((b, a, na, nb)); nf.smooth = True
            for l, u_ in zip(nf.loops, (ub, ua, ta if np.hypot(*(ta - ua)) < .03 else ua, tb if np.hypot(*(tb - ub)) < .03 else ub)): l[uv].uv = u_
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3]); bm.to_mesh(o.data); bm.free()
    def arrays(o):
        me = o.data; n = len(me.vertices); V = np.empty(n * 3, f32); me.vertices.foreach_get('co', V); F = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', F); u = np.empty(len(me.loops) * 2, f32); me.uv_layers.active.data.foreach_get('uv', u); w = np.zeros((n, len(NAMES)), f32)
        for v in me.vertices:
            for q in v.groups: w[v.index, q.group] = q.weight
        return V.reshape(-1, 3), F.reshape(-1, 3), u.reshape(-1, 3, 2), w / np.maximum(w.sum(1, keepdims=True), 1e-6)
    bpy.ops.wm.read_factory_settings(use_empty=True); from soft_mesh import clean; TRIS = int(os.environ.get('TRIS', 4500))
    # reduce the glove up to its open ends, then turn a lip in to the skin
    T2, (X2, W2), (UV2,) = clip(T, edge - .15, X, W1, corner=(UV1,)); o = reduce(obj('Glove', X2, T2, UV2, W2), TRIS); clean(o, 1000.); turn_in(o, X, T, UV1, edge); o.data.shade_smooth(); wn = tangent(o, im, SIZE); say('glove', len(o.data.polygons), 'triangles')
    V, F, u, w = arrays(o); pads = np.zeros((SIZE, SIZE), f32); pads[L.y, L.x] = M['pad']; mu = np.clip((u.mean(1) * SIZE).astype(int), 0, SIZE - 1); ispad = pads[mu[:, 1], mu[:, 0]] > .5
    A_.nrm[L.y, L.x] = wn[L.y, L.x] * .5 + .5
    # buckle: a square metal ring that the strap runs through, bent to the wrist
    from skimage.measure import marching_cubes
    R = 29.; CX = (S0 + S1) / 2
    def ring(a, b, c):                                       # a: round the wrist, b: along the arm, c: up from the skin
        q = np.maximum(abs(a) - 6.6, abs(b) - 15.4); o_ = smax(abs(a) - 6.8, abs(b) - 14.6, 2.2); i_ = smax(abs(a) - 3.4, abs(b) - 11.0, 1.); r_ = smax(o_, -i_, .6); return smax(r_, abs(c - 5.2) - 1.25, .8)
    H = .4; ax = [np.arange(-9, 9, H), np.arange(-17, 17, H), np.arange(2, 8.4, H)]; g_ = ring(*np.meshgrid(*ax, indexing='ij')); v, f, _, _ = marching_cubes(g_, 0, spacing=(H,) * 3); v = v + [a[0] for a in ax]; b = reduce(obj('Buckle', v, f, np.zeros((len(f), 3, 2))), 520); bpy.ops.object.select_all(action='DESELECT'); b.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.01); bpy.ops.object.mode_set(mode='OBJECT'); bv, bf, bu, _ = arrays(b); vol = np.einsum('ij,ij->', bv[bf[:, 0]], np.cross(bv[bf[:, 1]], bv[bf[:, 2]]))
    if vol < 0: bf, bu = bf[:, ::-1], bu[:, ::-1]
    bu = bu * .115 + .875; wrap = lambda q, extra=0.: (lambda an, rr: np.stack([q[:, 1] + CX, 1 + np.sin(an) * rr, 12 - np.cos(an) * rr], 1))((q[:, 0] + 14.5) / 27., (R + q[:, 2] - 3) * 1.)
    # sit on the real strap: the wrist is not round, so measure it
    probe = lambda ang: (lambda d_: X[(abs(X[:, 0] - CX) < 5) & (abs(((np.arctan2(X[:, 1] - 1, -(X[:, 2] - 12)) - ang + math.pi) % (2 * math.pi)) - math.pi) < .06)])(0); an = 14.5 / 27.; qs = probe(an); R = np.percentile(np.hypot(qs[:, 1] - 1, qs[:, 2] - 12), 80) - 1.2; B0 = wrap(bv)
    if np.einsum('ij,ij->', (B0 - B0.mean(0))[bf[:, 0]], np.cross((B0 - B0.mean(0))[bf[:, 1]], (B0 - B0.mean(0))[bf[:, 2]])) < 0: bf, bu = bf[:, ::-1], bu[:, ::-1]
    # its texture: worn black metal
    LB = Layout(bv, bf, bu, SIZE); q = LB.get(bv); e = .4; G = [ring(*(q + d).T) - ring(*(q - d).T) for d in np.eye(3) * e]; n_ = unit(np.stack(G, 1)); ed_ = sum(ring(*(q + s * d).T) for d in np.eye(3) * 1.1 for s in (1, -1)) - 6 * ring(*q.T); wr = sst(.8, 2.0, ed_) * sst(.35, .65, fbm(q, .5)); c_ = tone(40, 41, 43) * (.85 + .3 * noise(*(q * 1.4).T))[:, None]; c_ = c_ * (1 - wr[:, None]) + tone(150, 150, 152) * wr[:, None]
    def bent(n, q): h_ = .05; a_, b_ = wrap(q - n * h_), wrap(q + n * h_); return unit(b_ - a_)
    bw = np.zeros((SIZE, SIZE, 3), f32); bw[LB.y, LB.x] = bent(n_, q); bw = spread(bw, LB.idx >= 0); bo = obj('B2', B0, bf, bu); bo.data.shade_smooth(); ts = tangent(bo, bw, SIZE)[LB.y, LB.x]; A_.put(LB.y, LB.x, c_, ts, np.ones(len(q)), .42 - .12 * wr, .45 + .5 * wr)
    # one rigid weight for the whole ring
    k = np.argmin(np.linalg.norm(V - B0.mean(0), axis=1)); bwgt = np.repeat(w[k:k + 1], len(B0), 0); n = len(V)
    V, F, u, w = np.concatenate([V, B0]), np.concatenate([F, bf + n]), np.concatenate([u, bu]), np.concatenate([w, bwgt]); mat = np.concatenate([ispad, np.ones(len(bf), bool)]).astype(np.int8)
    np.savez_compressed(OUT + 'glove.npz', V=(V / 1000).astype(f32), T=F.astype(np.int32), uv=u.astype(f32), W=w.astype(f32), mat=mat, names=np.array(NAMES), edge=np.concatenate([edge * 0]).astype(f32)[:0]); A_.save(OUT + 'glove')
    # the skin that still shows: fingers and wrist, plus a little under the glove
    D_ = np.load(SRC + 'real_hand.npz'); np.savez_compressed(OUT + 'glove_skin.npz', keep=(EDGE0 < 6.5), edge=EDGE0.astype(np.float32)); say('saved', len(F), 'triangles')
