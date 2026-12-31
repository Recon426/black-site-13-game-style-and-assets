"""Shapes of the operative's boots, jacket body, vest, pouches, belt, holster, pads, hood and gas mask, as signed distances.
Millimetres; +Z up, facing -Y, wearer's left +X. Every part is f(p, M) -> distance; with M (a dict) it also adds fine relief and records what each point is made of."""
import math
import numpy as np
from soft_kit import *
from operative_fit import dist, J
AR = np.array
def shell(t, a, b, r=3.): return t - b                     # worn layers are solid down to the body; build_gear drops what lies hidden inside it
def frame(o, n, up=(0, 0, 1)): n = unit(n); up = unit(AR(up, float) - n * (AR(up, float) @ n)); return AR(o, float), np.stack([np.cross(up, n), up, n], 1)          # local a: to the viewer's right, b: up, c: outwards
def at_torso(az, z, t, blur=24, oy=-32.):                 # a spot on the torso: az 0 = front, 90 = wearer's left, 180 = back
    d = AR([math.sin(math.radians(az)), -math.cos(math.radians(az)), 0]); o = AR([0, oy, z], float); r = 20.
    for _ in range(120): r += (t - dist((o + d * r)[None], blur)[0]) * .5
    p = o + d * r; g = AR([dist((p + e)[None], blur)[0] - dist((p - e)[None], blur)[0] for e in np.eye(3) * 6]); g[2] *= .5; return p, unit(g)
def mark(M, name, w):
    if M is not None: M[name] = np.maximum(M.get(name, 0), w)
def over(M, w):                                           # a new layer hides the materials under it
    for k in M: M[k] = M[k] * (1 - w)
def union(p, M, items, k=1.5):
    """items: (origin, reach, function(points, masks)); each is only worked out close to it"""
    n = len(p); d = np.full(n, 1e3, f32); own = np.full(n, 1e9, f32); K = {}
    for o, R, f in items:
        e = np.linalg.norm(p - f32(o), axis=1); m = e < R + 45; far = np.maximum(e - R, 25)
        q = far.astype(f32)
        if m.any():
            Mi = {} if M is not None else None; q[m] = f(p[m], Mi)
            if M is not None:
                w = q < d
                for a in K: K[a] = np.where(w, 0, K[a])
                for a, b in Mi.items(): z = np.zeros(n, f32); z[m] = b; K[a] = np.where(w, z, K.get(a, 0))
        d = smin(d, q, k)
    if M is not None: M.update(K)
    return d

# ---- jacket body
ARM = unit(J['forearm.L'] - J['upper_arm.L']); SH = J['upper_arm.L']
def jacket(p, M=None):
    x, y, z = p.T; ax = abs(x); s = (ax - SH[0]) * ARM[0] + (y - SH[1]) * ARM[1] + (z - SH[2]) * ARM[2]; D = dist(p, 9)
    q = p * f32([1, 1, 1]); n1 = noise(*(AR([x * .020 + z * .008, y * .014, z * .016 - ax * .012])).astype(f32) + 7); n2 = noise(*(AR([ax * .03 - z * .025, y * .02, z * .03])).astype(f32) + 31); quiet = 1 - .85 * sst(42, 56, ax) * sst(150, 125, ax) * sst(1300, 1340, z); fold = 5.5 * (1 - abs(2 * n1 - 1)) ** 2 + 3.5 * (1 - abs(2 * n2 - 1)) ** 2
    t = 9.5 + fold * quiet * sst(1500, 1440, z); t = 3.5 + (t - 3.5) * sst(1055, 1092, z); t = np.where(ax > 150, t - 5 * sst(30, 70, s), t); d = D - t
    d = smax(d, np.where(ax > 120, s - 96, -50), 3); d = smax(d, 992 - z, 3); top = 1540 + .12 * (y + 30); col = smax(smax(D - 20, np.maximum(1478 - z, z - top), 4), np.hypot(x, y + 22) - 92, 6); d = smin(smax(d, z - 1520, 4), col, 6)
    if M is not None:
        a, th = stitch(z - top + 6, np.arctan2(x, -y - 20) * 65, 3.4, .5, .35); mark(M, 'thread', th * sst(17, 13, D) * (z > 1500)); h = a * (z > 1500); k = z - (1452 - .1 * ax); m = sst(60, 80, ax) * sst(230, 215, ax); a, th = stitch(k - 3, x, 3.4, .5, .35); h += a * m + .9 * np.exp(-(k / 1.8) ** 2) * m; mark(M, 'thread', th * m); mark(M, 'cloth', np.ones(len(p), f32)); d = d - h - .25 * noise(*(p * .5).T)
    return d

# ---- webbing and pouches
def molle(a, b, rows, x0, x1, step=38., w=12.5, h=1.7):
    """rows of webbing sewn down every 38 mm -> height, webbing mask, thread"""
    H = np.zeros_like(a); W = np.zeros_like(a); T = np.zeros_like(a)
    for r in rows:
        e = np.maximum(abs(b - r) - w, np.maximum(x0 - a, a - x1)); k = sst(.6, -.6, e); f = abs(((a - x0) / step) % 1 - .5) * step; tack = step / 2 - f; arch = np.clip(1 - ((step / 2 - 4 - f) / (step / 2)) ** 2, 0, 1) * 0 + sst(2, 7, tack); H = np.maximum(H, k * (h * (.55 + .45 * arch) + webbing(a, b, 1.3) * 1.3)); W = np.maximum(W, k)
        s, t = stitch(tack - .2, b, 2.2, .55, .5); H = H + s * k; T = np.maximum(T, t * k)
    return H, W, T
def pouch(w, h, t, flap=.42, tab=True, bulge=.2, loops=None, cross=False, zipper=False):
    def f(q, M):
        a, b, c = q.T; te = t * (1 - bulge + bulge * np.cos(np.clip(a / w, -.5, .5) * 2.6) * np.cos(np.clip(b / h, -.5, .5) * 2.2)); body = smax(smax(abs(a) - w / 2, abs(b) - h / 2, 8), smax(c - te, -c - 1, 2), 6); d = body; fb = h / 2 - h * flap; ds = None
        if flap:
            lid = smax(smax(abs(a) - w / 2 - 1.6, smax(fb - b, b - h / 2 - 2.5, 4), 5), smax(c - te - 3.2, -c - 1, 2), 5); d = smin(d, lid, 1.)
        if tab: ds = smax(smax(abs(a) - 12.5, smax(fb - h * .16 - b, b - h / 2 - 3.5, 3), 2), smax(c - te - 5.4, -c, 1.5), 1.5); d = smin(d, ds, .8)
        if M is not None:
            H = np.zeros_like(a); T = np.zeros_like(a); onlid = (b > fb - .5) if flap else np.zeros(len(a), bool); e = np.where(onlid, rect(a, b, -w / 2, w / 2, fb, h / 2 + 9, 5), rect(a, b, -w / 2, w / 2, -h / 2, h / 2, 6)); face = sst(te * .45, te * .7, c); al = np.where(abs(a) > w / 2 - 9, b, a); s, th = stitch(e + 5, al, 3.4, .55, .45); H += s * face; T = np.maximum(T, th * face); H += .8 * sst(-6.5, -5.2, e) * face * .6
            sd = (1 - face) * (c > 2); s, th = stitch(c - te * .32, np.where(abs(b) > h / 2 - 3, a, b), 3.4, .5, .4); H += s * sd; T = np.maximum(T, th * sd)
            if flap: H -= .9 * np.exp(-((b - fb + 1.2) / 1.3) ** 2) * face
            if tab:
                k = sst(1.2, .1, ds) * (c > te + 2); H += k * webbing(b, a, 1.3) * 1.2; mark(M, 'web', k); s, th = stitch(abs(a) - 10.3, b, 2.6, .5, .4); H += s * k; T = np.maximum(T, th * k); y0 = fb + h * .06; s, th = stitch(np.maximum(abs(b - y0) - 6, abs(a) - 9), a + b, 2.4, .5, .4); H += s * k; T = np.maximum(T, th * k)
            if loops: k = sst(.6, -.6, rect(a, b, *loops, 2)) * face; H = H * (1 - k) + k * (1. + velcro(q, .9)); mark(M, 'velcro', k)
            if zipper: zz = rect(a, b, -w / 2 + 9, w / 2 - 9, -h / 2 + 9, h / 2 - 9, 14); al = np.arctan2(b, a) * 60; k = sst(4.5, 3.5, abs(zz)) * face; H += k * -.8 + sst(1.6, 1., abs(zz)) * face * (1.4 + .7 * np.sign(np.sin(al * 1.7))); mark(M, 'web', k); mark(M, 'metal', sst(1.6, 1., abs(zz)) * face)
            if cross: k0 = sst(.5, -.5, rect(a, b, -25, 25, -25, 25, 5)) * face; cr = np.minimum(np.maximum(abs(a) - 5.6, abs(b) - 17), np.maximum(abs(b) - 5.6, abs(a) - 17)); H += k0 * 1.; s, th = stitch(rect(a, b, -25, 25, -25, 25, 5) + 2.6, a + b, 3., .5, .4); H += s * k0; mark(M, 'white', sst(.35, -.35, cr) * k0); T = np.maximum(T, th * k0)
            mark(M, 'thread', T); d = d - H - .16 * noise(*(q * .9).T) - .10 * webbing(a, b, .9)
        return d
    return f
def put(fr, f, R): o, A = fr; return o, R, (lambda p, M: f(((p - f32(o)) @ A).astype(f32), M))
def side_release(w=25., L=52.):                           # plastic side-release buckle, lying in the a-b plane, strap along b
    def f(q, M):
        a, b, c = q.T; B = smax(smax(abs(a) - w * .72, abs(b) - L * .5, 5), abs(c - 3.4) - 4.4, 2.2); prong = smax(abs(abs(a) - w * .72) - 3.2, abs(b - 1) - L * .17, 2); B = smax(B, -smax(np.maximum(abs(abs(a) - w * .80) - 3., abs(b - 2) - L * .15), 2 - c, 1), 1); d = smin(B, smax(smax(abs(a) - w * .5, abs(b) - L * .56, 3), abs(c - 3.6) - 3., 2), 2); d = smax(d, -np.maximum(abs(a) - w * .46, abs(abs(b) - L * .40) - 2.6), 1.)
        if M is not None: mark(M, 'plastic', np.ones(len(a), f32)); d = d + .7 * np.exp(-((b - 2 - 3 * np.cos(a * .12)) / .8) ** 2) * (c > 5)
        return d
    return f

# ---- vest
PF = rounded([(-134, 1086, 16), (134, 1086, 16), (146, 1235, 30), (132, 1330, 50), (118, 1428, 12), (54, 1428, 10), (38, 1392, 18), (-38, 1392, 18), (-54, 1428, 10), (-118, 1428, 12), (-132, 1330, 50), (-146, 1235, 30)], 6); PB = rounded([(-134, 1090, 16), (134, 1090, 16), (146, 1250, 30), (134, 1360, 40), (116, 1440, 14), (-116, 1440, 14), (-134, 1360, 40), (-146, 1250, 30)], 6)
def vest(p, M=None):
    x, y, z = p.T; t = dist(p, 24); az = np.degrees(np.arctan2(x, -(y + 32))); fr = y < -32; ef, lf = outline(PF, x, z); eb, lb = outline(PB, x, z); fro = smax(smax(shell(t, 7, 34, 5), ef, 9), y + 32, 4); bak = smax(smax(shell(t, 7, 33, 5), eb, 9), -32 - y, 4)
    cum = smax(shell(t, 7, 19, 4), abs(z - 1160) - 60, 5); cum = smax(cum, 100 - abs(x), 3); st = smax(smax(shell(np.minimum(t, dist(p, 9)), 8, 23, 4), abs(abs(x) - 88) - 29, 6), 1395 - z, 4); d = smin(smin(fro, bak, 2), smin(cum, st, 3), 3); hb = smax(smax(smax(t - 47, 40 - t, 3), abs(x) - 34, 4), abs(z - 1398) - 11, 4); he = smax(smax(shell(t, 28, 46, 3), abs(abs(x) - 32) - 9, 4), abs(z - 1398) - 11, 4); d = smin(d, smax(smin(hb, he, 2), -y, 2), 1.5)
    if M is not None:
        H = np.zeros_like(x); T = np.zeros_like(x); W = np.zeros_like(x); m = fr & (fro < 2); pl = sst(22, 27, t); a = x
        h1, w1, t1 = molle(a, z, [1112 + 38 * k for k in range(5)], -114, 114); k = m * pl; H += h1 * k; W = np.maximum(W, w1 * k); T = np.maximum(T, t1 * k)
        m2 = (~fr) & (bak < 2); h1, w1, t1 = molle(a, z, [1118 + 38 * k for k in range(7)], -114, 114); k = m2 * pl; H += h1 * k; W = np.maximum(W, w1 * k); T = np.maximum(T, t1 * k)
        e = np.where(fr, ef, eb); l = np.where(fr, lf, lb); k = (m | m2) * pl; H += .9 * sst(-13, -11.6, e) * k; s, th = stitch(e + 10.5, l, 3.6, .55, .45); H += s * k; T = np.maximum(T, th * k); s, th = stitch(e + 3, l, 3.6, .55, .45); H += s * k; T = np.maximum(T, th * k); mark(M, 'web', sst(-13, -11.6, e) * k * .8)
        kc = (cum < 1.5) & ~m & ~m2; arc = np.radians(az) * 150; h1, w1, t1 = molle(arc, z, [1122, 1160, 1198], -400, 400); H += h1 * kc; W = np.maximum(W, w1 * kc); T = np.maximum(T, t1 * kc)
        ks = (st < 1.5) & ~m & ~m2; s, th = stitch(abs(abs(x) - 88) - 24, y + z, 3.6, .55, .45); H += s * ks; T = np.maximum(T, th * ks); wb = sst(.6, -.6, abs(abs(x) - 88) - 12.5) * ks; H += wb * (1.6 + webbing(y + z, x, 1.3)); W = np.maximum(W, wb); mark(M, 'web', W); mark(M, 'thread', T); d = d - H - .16 * noise(*(p * .9).T)
    return d
F_ = {'mag%d' % k: at_torso(az, 1150, 33) for k, az in enumerate((-52, -17.5, 17.5, 52))}
def mag_frames(): return [frame((x, dist_y(x, 1150, 33), 1150), n) for x, n in ((-100, (-.42, -1, 0)), (-34, (-.10, -1, 0)), (34, (.10, -1, 0)), (100, (.42, -1, 0)))]
def dist_y(x, z, t, back=False, blur=24):
    y = -32.; s = 1 if back else -1; y += s * 40
    for _ in range(150): y += s * (t - dist(AR([[x, y, z]]), blur)[0]) * .5
    return y
MAGS_ = mag_frames(); SIDES = [frame(*at_torso(s * 82, 1150, 18)) for s in (-1, 1)]; ADMIN = frame((0, dist_y(0, 1322, 32), 1322), (0, -1, .10), (0, .1, 1)); RAD = frame((112, dist_y(112, 1362, 36) - 1, 1362), (.42, -1, .05), (.13, .10, 1))
def pouches(p, M=None):
    m = pouch(62, 136, 35); s = pouch(84, 132, 42, .36); r = pouch(64, 74, 40, 0, False, .1); return union(p, M, [put(f, m, 82) for f in MAGS_] + [put(f, s, 88) for f in SIDES] + [put(ADMIN, pouch(146, 82, 17, .40, False, .12, loops=(-52, 52, -32, 4)), 90), put((RAD[0] - RAD[1][:, 1] * 22, RAD[1]), r, 58)])
def straps(p, M=None):                                    # shoulder buckles
    it = []
    for s in (-1, 1): x = s * 88; o = AR([x, dist_y(x, 1446, 20), 1446.]); n = unit(AR([dist((o + e)[None], 24)[0] - dist((o - e)[None], 24)[0] for e in np.eye(3) * 6])); it.append(put(frame(o, n), side_release(27, 56), 40))
    return union(p, M, it)
def radio(p, M=None):
    o, A = RAD
    def f(q, M):
        a, b, c = q.T; c = c - 19; d = smax(smax(abs(a) - 27.5, abs(b) - 52, 6), abs(c) - 15.5, 5); d = smin(d, smax(smax(abs(a) - 24, abs(b - 20) - 26, 4), abs(c - 14) - 4, 2), 1); an = np.hypot(a - 15, c); L = np.clip(b, 50, 196); r = np.interp(b, [50, 74, 78, 196], [7.5, 7., 5.2, 3.6]); d = np.minimum(d, np.hypot(np.maximum(an - r, -9), np.maximum(b - 196, 0)) * np.where((an < r) & (b < 196) & (b > 50), 0, 1) + np.where((an < r) & (b < 196), np.maximum(an - r, b - 196), 0) + np.where(b < 48, 60, 0)); k = np.maximum(np.hypot(a + 13, c) - 6.5, np.maximum(b - 64, 48 - b)); d = np.minimum(d, k)
        if M is not None:
            mark(M, 'plastic', np.ones(len(a), f32)); fr = c > 12; sc = rect(a, b, -15, 15, 24, 38, 2); d = d + (.9 * sst(.4, -.4, sc) + 1.1 * sst(.4, -.4, np.maximum(abs(((b - 2) / 5) % 1 - .5) * 5 - 1.1, np.maximum(abs(a) - 16, abs(b - 6) - 12)))) * fr; mark(M, 'glass', sst(.4, -.4, sc) * fr); d = d + .5 * sst(.3, -.3, abs(((b / 2.6) % 1) - .5) * 2.6 - .6) * (b > 80) * .6 + .4 * (np.sin(np.arctan2(c, a + 13) * 14) > 0) * (b > 53) * (abs(a + 13) < 8)
        return d
    return union(p, M, [put((o, A), f, 240)])

# ---- belt, holster
MED = frame(*at_torso(180, 1008, 20, 9)); HIP = frame(*at_torso(68, 1004, 20, 9)); HIP2 = frame(*at_torso(-36, 1006, 20, 9)); BKL = frame(*at_torso(0, 1030, 17, 9))
def belt(p, M=None):
    x, y, z = p.T; t = dist(p, 9); az = np.arctan2(x, -(y + 25)); zc = 1030.; d = smax(shell(t, 9, 17.5, 2), abs(z - zc) - 22, 3); arc = az * 140
    if M is not None: k = sst(12, 15, t); H = webbing(arc, z, 1.5) * 1.6 * k; s, th = stitch(abs(abs(z - zc) - 11) - 7, arc, 3.4, .55, .45); H += s * k; mark(M, 'web', np.ones(len(x), f32)); mark(M, 'thread', th * k); d = d - H
    def buckle(q, M):
        a, b, c = q.T; d = smax(smax(abs(a) - 33, abs(b) - 23, 7), abs(c - 3) - 6, 2.5); d = smax(d, -smax(np.maximum(abs(abs(a) - 27) - 2.2, abs(b) - 17), 1 - c, 1), 1)
        if M is not None: mark(M, 'metal', np.ones(len(a), f32) * .999); d = d + .9 * np.exp(-((abs(a) - 14) / 1.1) ** 2) * (c > 5) + .5 * sst(.5, -.5, rect(a, b, -9, 9, -13, 13, 3)) * (c > 5)
        return d
    Mb = {} if M is not None else None; e = union(p, Mb, [put(BKL, buckle, 44), put(MED, pouch(168, 112, 54, 0, False, .16, cross=True, zipper=True), 112), put(HIP, pouch(82, 104, 38), 72), put(HIP2, pouch(58, 78, 26), 54)])
    if M is not None:
        w = e < d
        for a in set(M) | set(Mb): M[a] = np.where(w, Mb.get(a, 0), M.get(a, 0))
    return smin(d, e, 1.5)
def leg(x, z): return np.interp(z, [70, 500, 530, 700, 866, 1000], [196, 150, 147, 127, 104, 96])
def leg_spot(z, t, blur=9, side=-1, ang=0.):
    d = AR([math.cos(math.radians(ang)) * side, math.sin(math.radians(ang)), 0]); o = AR([side * leg(0, z), -8., z]); r = 30.
    for _ in range(120): r += (t - dist((o + d * r)[None], blur)[0]) * .5
    return o + d * r
HO = leg_spot(800, 30.); HN = AR([-1., .06, .06]); HOL = frame(HO, HN); GUN = (HOL[0] + HOL[1] @ AR([-14., 38., 25.]), HOL[1])        # where the pistol sits: barrel down, sights forward
HSH = rounded([(56, -84, 14), (60, 40, 6), (22, 52, 10), (-24, 44, 12), (-46, 26, 10), (-48, -16, 14), (-34, -40, 10), (-30, -84, 12)], 5)
def holster(p, M=None):
    x, y, z = p.T; t = dist(p, 9); out = np.degrees(np.arctan2(y + 8, -(x + leg(0, z)))) ; right = x < -4; H = 0
    def f(q, M):
        a, b, c = q.T; e, l = outline(HSH, a, b); d = smax(e, abs(c - 24) - 23, 9); lip = smax(e - 2.5, abs(c - 24) - 25.5, 9); d = smin(d, smax(lip, abs(b - 34 - .1 * a) - 5, 2), 2); pl = smax(rect(a, b, -52, 52, -104, 92, 14), abs(c + 2.5) - 4.5, 2); d = smin(d, pl, 2)
        if M is not None:
            k = sst(8, 12, c); s, th = stitch(e + 7, l, 3.6, .55, .45); pe = rect(a, b, -52, 52, -104, 92, 14); s2, t2 = stitch(pe + 5, np.where(abs(a) > 45, b, a), 3.6, .55, .45); k2 = (c < 6) & (c > 0); mark(M, 'plastic', sst(0, 3, c)); d = d - s * 0 - s2 * k2 + .9 * np.exp(-((e + 9) / 1.6) ** 2) * (c > 38); mark(M, 'thread', t2 * k2)
            for r in ((-42, -92), (42, -92), (-42, 78), (42, 78)): h = np.hypot(a - r[0], b - r[1]); d = d - 1.8 * sst(5.5, 4.2, h) * k2 + 1. * sst(2, 1.4, h) * k2; mark(M, 'metal', sst(5.5, 4.5, h) * k2)
        return d
    d = union(p, M, [put(HOL, f, 125)]); s1 = np.full(len(p), 1e3, f32); ws = np.zeros(len(p))
    for zc in (842, 742): s1 = np.minimum(s1, smax(smax(shell(t, 13, 25, 2), abs(z - zc) - 13, 3), x + 4, 2))
    dr = smax(smax(shell(t, 24, 32, 2), abs(y + 8) - 20, 3), np.maximum(870 - z, z - 1040), 2); s1 = np.minimum(s1, smax(dr, x + 60, 2))
    if M is not None:
        w = s1 < d
        for a in M: M[a] = np.where(w, 0, M[a])
        mark(M, 'web', w.astype(f32)); arc = np.radians(out) * 95; vert = z > 868; h = np.where(vert, webbing(z, y, 1.5), webbing(arc, z, 1.5)) * 1.5; e = np.where(vert, abs(y + 8) - 16.5, np.minimum(abs(z - 842), abs(z - 742)) - 10); s, th = stitch(e, np.where(vert, z, arc), 3.4, .5, .4); mark(M, 'thread', th * w); s1 = s1 - h - s
    return smin(d, s1, 1.5)

# ---- pads (left side; the right is mirrored)
KN = AR([147., 0, 535.])
def kneepad(p, M=None):
    x, y, z = p.T; a, b = x - np.interp(z, [440, 535, 620], [155, 147, 139]), z - 535; t = dist(p, 9); fr = y + 34; base = smax(smax(shell(t, 12, 27, 5), rect(a, b, -60, 60, -96, 84, 30), 8), fr, 5); u = (a / 47) ** 2 + ((b + 4) / 64) ** 2; cap = smax(smax(shell(t, 18, 40 - 6 * u, 3), rect(a, b, -47, 47, -68, 60, 30), 6), fr, 4); rim = smax(smax(shell(t, 18, 30.5, 3), rect(a, b, -51, 51, -72, 64, 32), 3), fr, 4)
    s = np.minimum(smax(shell(t, 12, 21, 2), abs(b + 80) - 14, 3), smax(shell(t, 12, 21, 2), abs(b - 59) - 14, 3)); d = smin(smin(base, s, 2), smin(cap, rim, 2), 1.5)
    if M is not None:
        hard = np.minimum(cap, rim) < np.minimum(base, s) - .1; web = (s < base) & ~hard; H = np.zeros_like(x); mark(M, 'plastic', hard.astype(f32)); mark(M, 'web', web.astype(f32)); arc = np.arctan2(a, -y - 26) * 70; H += web * webbing(arc, b, 1.5) * 1.5; k = rect(a, b, -60, 60, -96, 84, 30); al = np.arctan2(b, a) * 75; q = ~hard & ~web & (y < -36); st, th = stitch(k + 7, al, 3.6, .55, .45); H += st * q; mark(M, 'thread', th * q)
        for sx in (-1, 1):
            for bz in (-52, 44): r = np.hypot(a - sx * 34, b - bz); H += (2.0 * sst(6.5, 5., r) - 1.1 * sst(3, 2.2, r)) * hard; mark(M, 'metal', sst(6.5, 5.5, r) * hard)
        k = rect(a, b, -47, 47, -68, 60, 30); H -= .8 * np.exp(-((k + 6) / 1.3) ** 2) * hard; d = d - H - .12 * noise(*(p * 1.).T) * ~hard
    return d
ONSLEEVE = ('elbowpad', 'armpatch', 'watch')               # drawn around the straight left sleeve, not the body
_R = None
def around(p):
    """distance above the sleeve's own (smoothed) surface, for things worn over it; angle 0 = back of the hand side (+Z), 90 = elbow side (-X)"""
    global _R
    if _R is None:
        import os; from scipy.ndimage import gaussian_filter; R = np.zeros((72, 140)); C = np.zeros_like(R)
        for f, sx in (('L', 1), ('R', -1)):
            q = np.load(os.path.dirname(os.path.abspath(__file__)) + f'/hands_source/sleeve_{f}.npz')['V'] * 1000.; a = np.degrees(np.arctan2(-q[:, 0] * sx, q[:, 2])) % 360; np.add.at(R, ((a / 5).astype(int) % 72, np.clip((-q[:, 1] / 4).astype(int), 0, 139)), np.hypot(q[:, 0], q[:, 2])); np.add.at(C, ((a / 5).astype(int) % 72, np.clip((-q[:, 1] / 4).astype(int), 0, 139)), 1)
        m = ('wrap', 'nearest'); _R = (gaussian_filter(R, (1.6, 2.6), mode=m) / np.maximum(gaussian_filter(C, (1.6, 2.6), mode=m), 1e-4)).astype(f32)
    from scipy.ndimage import map_coordinates; a = np.degrees(np.arctan2(-p[:, 0], p[:, 2])) % 360; return np.hypot(p[:, 0], p[:, 2]) - map_coordinates(_R, [a / 5 - .5, -p[:, 1] / 4 - .5], order=1, mode='grid-wrap'), a
def armpatch(p, M=None):
    t, a = around(p); u = ((a + 180) % 360 - 180 - 28) * 1.25; b = p[:, 1] + 412; d = smax(t - 5.5, rect(u, b, -36, 36, -46, 46, 7), 3)
    if M is not None: q = np.stack([-u, b, t], 1); k = rect(u, b, -36, 36, -46, 46, 7); s, th = stitch(k + 4.5, np.where(abs(u) > 31, b, u), 3.6, .55, .45); v = sst(.6, -.6, rect(u, b, -26, 26, -36, 36, 3)); f = t > 3; s = s * f; mark(M, 'velcro', v * f); mark(M, 'cloth', 1 - v * f); mark(M, 'thread', th * f); d = d - s - v * f * (1.2 + velcro(p, .9)) - .12 * webbing(u, b, .9)
    return d
def watch(p, M=None):
    t, a = around(p); u = ((a + 180) % 360 - 180) * .68; b = p[:, 1] + 58; h = p[:, 2] - 40; band = smax(t - 4.5 + .0, abs(b) - 10.5, 2); r = np.hypot(p[:, 0], b); case = smax(r - 20.5, abs(h - 6) - 7, 2.5); lug = smax(smax(abs(p[:, 0]) - 25, abs(b) - 11, 3), abs(h - 1) - 5, 2); crown = smax(np.hypot(b, h - 6) - 3, abs(p[:, 0] - 22) - 3.5, .8); d = np.minimum(np.minimum(band, smin(case, lug, 2)), crown)
    if M is not None:
        top = (d > band - .01); face = (h > 10) & (r < 21); an = np.arctan2(p[:, 0], b); tick = sst(.25, -.25, abs(((an / (math.pi / 6)) + .5) % 1 - .5) * r * math.pi / 6 - .55) * (r > 10.5) * (r < 14); hand = np.maximum(sst(.3, -.3, np.maximum(abs(p[:, 0]) - .5, abs(b - 5) - 5.5)), sst(.3, -.3, np.maximum(abs(b - p[:, 0] * .3) - .7, abs(p[:, 0] - 3.5) - 3.8)))
        mark(M, 'web', top.astype(f32)); mark(M, 'plastic', ((~top) & (r >= 15)).astype(f32)); mark(M, 'glass', face * (r < 15) * 1.); mark(M, 'white', face * np.maximum(tick, hand) * .8); d = d - top * webbing(u, b, 1.4) * 1.2 + face * (.9 * sst(15.6, 15, r) - .7 * sst(17.6, 18, r) * (np.sin(an * 24) > 0))
    return d
def elbowpad(p, M=None):
    """drawn on the straight left sleeve: arm along -Y, elbow at y = -265, its outer side towards -X"""
    x, y, z = p.T; a = np.arctan2(-z, -x) * 68; b = y + 268; t = around(p)[0] + 1; base = smax(shell(t, 1, 12, 4), rect(a, b, -50, 50, -70, 70, 28), 6); u = (a / 36) ** 2 + (b / 50) ** 2; cap = smax(shell(t, 6, 23 - 5 * u, 3), rect(a, b, -36, 36, -50, 50, 26), 5); s = np.minimum(smax(shell(t, 0, 7, 2), abs(b + 50) - 11, 3), smax(shell(t, 0, 7, 2), abs(b - 50) - 11, 3)); d = smin(smin(base, s, 2), cap, 1.5)
    if M is not None:
        hard = cap < np.minimum(base, s) - .1; web = (s < base) & ~hard; mark(M, 'plastic', hard.astype(f32)); mark(M, 'web', web.astype(f32)); H = web * webbing(a, b, 1.5) * 1.5; k = rect(a, b, -50, 50, -70, 70, 28); q = ~hard & ~web; st, th = stitch(k + 6, np.arctan2(b, a) * 60, 3.6, .55, .45); H += st * q; mark(M, 'thread', th * q); k = rect(a, b, -36, 36, -50, 50, 26); H -= .8 * np.exp(-((k + 5) / 1.2) ** 2) * hard
        for sb in (-1, 1): r_ = np.hypot(a, b - sb * 38); H += (1.8 * sst(5.5, 4.4, r_) - 1. * sst(2.6, 2, r_)) * hard; mark(M, 'metal', sst(5.5, 4.6, r_) * hard)
        d = d - H
    return d

# ---- boots (left)
def sole2(x, y):
    c = [(203, 24, 38), (205, -20, 35), (207, -70, 37), (205, -130, 49), (207, -176, 45)]; d = None
    for (x0, y0, r0), (x1, y1, r1) in zip(c, c[1:]): u = np.clip(((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1); e = np.hypot(x - x0 - u * (x1 - x0), y - y0 - u * (y1 - y0)) - r0 - u * (r1 - r0); d = e if d is None else smin(d, e, 14)
    return d
def boot(p, M=None):
    x, y, z = p.T; D = dist(p, 9); s2 = sole2(x, y); up = D - 10; up = smax(up, s2 - 1.5 - 14 * sst(60, 110, z), 6); toe = (np.sqrt(((x - 206) / 47) ** 2 + ((y + 172) / 54) ** 2 + (z / 53) ** 2) - 1) * 48; u = np.clip((z - 80) / 170, 0, 1); shaft = np.hypot(x - 197 + 18 * u, (y + 6 - 2 * u) * .93) - np.interp(z, [80, 130, 250], [47, 48, 60]); shaft = smax(shaft, 62 - z, 10)
    d = smin(smin(up, toe, 16), shaft, 22); col = smax(shaft - 5, abs(z - 238) - 13, 6); d = smin(d, col, 4); d = smax(d, z - 251, 3); d = smax(d, -z - 2, 1)
    so = smax(s2 - 4, np.maximum(z - 7, -30 - z), 2.5); welt = smax(s2 - 7.5, abs(z - 2) - 4.5, 2); heel = np.maximum(abs(y + 44) - 20, z + 18); so = smax(so, -heel, 3); ch = y + .30 * abs(x - 205); gr = np.minimum(abs((ch / 21) % 1 - .5) * 21 - 2.6, abs(x - 205) - 2.6); so = smax(so, -np.maximum(gr, z + 21), 1.2) if M is not None else so; d = smin(d, smin(so, welt, 1.5), 1.2)
    if M is not None:
        rub = sst(5.5, 7.5, z) < .5; H = np.zeros_like(x); T = np.zeros_like(x); ax_ = np.interp(z, [40, 80, 250], [206, 200, 179]); a = x - ax_; ay = np.interp(z, [60, 100, 250], [-60, -25, -8]); fr = (y < ay) & (z > 58) & ~rub; st_ = lambda e, l, m, **k: (lambda q: (q[0] * m, q[1] * m))(stitch(e, l, 3.4, .55, .5))
        k = fr * sst(56, 64, z); H -= 1.6 * sst(14, 12.5, abs(a)) * k; H += 1.3 * sst(30, 28.5, abs(a)) * sst(12.5, 14, abs(a)) * k; q = st_(abs(a) - 26, z, k); H += q[0]; T = np.maximum(T, q[1]); lace = np.full(len(x), 99., f32)
        for i in range(9):
            z0 = 70 + 20.5 * i; r = np.hypot(abs(a) - 20, z - z0); H += (1.3 * sst(4.6, 3.6, r)) * k; mark(M, 'metal', sst(4.6, 3.9, r) * k)
            if i < 8:
                for sg in (-1, 1): e = np.clip((a * sg + 19) / 38, 0, 1); lace = np.minimum(lace, np.hypot(a * sg - (-19 + 38 * e), z - (z0 + 20.5 * e)))
            lace = np.minimum(lace, np.hypot(np.maximum(abs(a) - 18, 0), z - z0) + (99 if i % 8 else 0))
        L = np.sqrt(np.clip(1 - (lace / 2.9) ** 2, 0, 1)); H += 4.2 * L * k; mark(M, 'lace', sst(.05, .3, L) * k)
        th = abs(np.arctan2(x - ax_, y + 10)); side = ~fr & (z > 58) & ~rub; e = z - (104 + 26 * np.cos(th * 1.4)); q = st_(e, x + y, side * 1.); H += q[0] + 1.1 * sst(.8, -.8, e) * side; T = np.maximum(T, q[1]); q = st_(e + 4.5, x + y, side * 1.); H += q[0]; T = np.maximum(T, q[1]); mark(M, 'canvas', sst(-.5, .5, e) * side * sst(228, 224, z)); q = st_(z - 196, x + y, (~rub) * 1.); H += q[0]; T = np.maximum(T, q[1])
        tc = ~rub & (z < 70); e = y + 142 + .0022 * (x - 206) ** 2 * 1.; q = st_(e, x, tc * 1.); H += q[0] + 1. * sst(1, -1, e) * tc; T = np.maximum(T, q[1]); q = st_(e - 0 + 4, x, tc * 1.); H += q[0]; T = np.maximum(T, q[1]); e = y - 4 + 0 * x; q = st_(e, z, tc * 1.); H += q[0]; T = np.maximum(T, q[1]); q = st_(s2 - 4.6, x + y, (abs(z - 6.5) < 1.6) * 1.); H += q[0]; T = np.maximum(T, q[1])
        wv = noise(*(p * .035).T) * 26; H -= 2.4 * np.exp(-((z - 112) / 26) ** 2) * (~rub) * (1 - .6 * fr) * abs(np.sin((z + wv) * .17)) ** 4; H += .7 * (noise(*(p * .02).T) - .5) * ~rub; cr = np.exp(-((y + 112) / 16) ** 2) * (z > 30) * ~rub; H -= 1.6 * cr * abs(np.sin(y * .22 + noise(*(p * .03).T) * 5)) ** 3; mark(M, 'rubber', rub.astype(f32)); mark(M, 'leather', (~rub).astype(f32)); mark(M, 'thread', T); d = d - H - .10 * noise(*(p * 1.1).T)
    return d

# ---- head
def brim(y): return 1744 - (y + 145) * .56
def hood(p, M=None):
    x, y, z = p.T; t = dist(p, 24); D = dist(p, 9); n = noise(x * .012, y * .012, z * .055 + .6 * noise(*(p * .02).T)); wr = 5 * (1 - abs(2 * n - 1)) ** 2 * sst(1625, 1585, z); face = t - 6; neck = np.minimum(D - 9, t - 12 * sst(1625, 1590, z) - 5) - wr + 25 * sst(1585, 1640, z); d = smin(face, neck, 6); cap = z - brim(y); d = d - 6 * sst(-1.5, 1.5, cap); d = smax(d, 1498 - z + .18 * (y + 30), 3); d = smax(d, np.hypot(x, y + 24) - 82 - 60 * sst(1530, 1580, z), 5)
    if M is not None:
        c = sst(-1.5, 1.5, cap); H = np.zeros_like(x); T = np.zeros_like(x); s, th = stitch(cap - 5, np.arctan2(x, y + 55) * 85, 3.4, .55, .5); H += s; T = np.maximum(T, th); b = sst(13, 11.5, cap) * c; H += .8 * b
        for e, m in ((abs(x) - 34, 1), (cap - 38 - 0 * x, 1)): k = sst(.6, -.6, abs(e) - 10) * c * m * sst(12, 14, cap); H += k * (2. + webbing(y + z, x, 1.4)); mark(M, 'web', k); s, th = stitch(abs(e) - 7.6, y + z if e is not None else x, 3.2, .5, .45); H += s * k; T = np.maximum(T, th * k)
        s, th = stitch(x, y + z, 3.4, .5, .4); H += s * c * .6; mark(M, 'cloth', 1 - c); mark(M, 'thread', T); d = d - H - .2 * noise(*(p * .7).T) - .10 * webbing(x, y + z, .9)
    return d
FACE = rounded([(-66, 1758, 22), (-86, 1704, 26), (-78, 1640, 24), (-48, 1572, 20), (48, 1572, 20), (78, 1640, 24), (86, 1704, 26), (66, 1758, 22)], 6)
VIS = rounded([(-62, 1748, 22), (-77, 1706, 20), (-69, 1660, 17), (-34, 1645, 18), (0, 1674, 16), (34, 1645, 18), (69, 1660, 17), (77, 1706, 20), (62, 1748, 22)], 7)
FC, FN = AR([84., -137., 1598.]), unit([.74, -.62, -.26])
def lensy(x, z): return -173 + .0094 * x * x + .0040 * (z - 1700) ** 2 * (z > 1700) + .0010 * (z - 1700) ** 2
def mask(p, M=None):
    x, y, z = p.T; t = dist(p, 24); ax = abs(x); e, _ = outline(FACE, x, z); v, lv = outline(VIS, x, z); w = lensy(x, z) - y; seal = smax(smax(shell(t, 2, 15, 4), e, 8), y + 74, 4); fill = smax(smax(v - 5, w + 3.5, 1), y + 74, 4); fr = smax(abs(v - 1) - 7.5, abs(w - 1.5) - 9.5, 4); seal = smax(seal, -v - 2, 3); d = np.minimum(smin(seal, fr, 9), fill)
    sn = (np.sqrt((x / 40) ** 2 + ((y + 158) / 48) ** 2 + ((z - 1612) / 46) ** 2) - 1) * 40; vb = smax(rect(x, z, -25, 25, 1578, 1643, 15), abs(y + 198 + .22 * (z - 1612)) - 13, 4); d = smin(d, smin(sn, vb, 8), 16); q = np.stack([ax, y, z], 1) - f32(FC); c = q @ FN; r = np.linalg.norm(q - c[:, None] * FN, axis=1); pipe = smax(r - 24, abs(c + 22) - 22, 5); d = smin(d, pipe, 10); can = smax(r - 37, abs(c - 9) - 14.5, 3.5); lid = smax(r - 33, abs(c - 24) - 3, 2); can = smin(can, lid, 1); d = np.minimum(d, can)
    # harness: two bands round the back of the head, with buckles at the temples and jaw
    h1 = z - (1702 - .10 * (y + 90)); h2 = z - (1632 - .02 * (y + 90)); st = np.minimum(smax(shell(t, 9, 20.5, 1.5), abs(h1) - 9.5, 2), smax(shell(t, 8, 15.5, 1.5), abs(h2) - 9.5, 2)); st = smax(st, -86 - y, 3); bk = np.minimum(smax(smax(shell(t, 10, 25, 2), abs(h1) - 14, 3), abs(y + 62) - 11, 3), smax(smax(shell(t, 9, 20, 2), abs(h2) - 14, 3), abs(y + 60) - 11, 3)); rb = smax(smax(shell(t, 10, 22, 2), abs(z - 1660) - 46, 6), np.maximum(ax - 22, -y), 5); d = np.minimum(d, np.minimum(st, np.minimum(bk, 1e3 + rb)))
    if M is not None:
        H = np.zeros_like(x); on = np.minimum(st, bk) <= d + .02; web = (st < bk) & on; mark(M, 'rubber', (~on).astype(f32)); mark(M, 'web', web.astype(f32)); mark(M, 'metal', (on & ~web).astype(f32)); arc = np.arctan2(x, -(y + 55)) * 85; H += web * webbing(arc, z, 1.4) * 1.4; H -= (on & ~web) * 1.4 * sst(.5, -.5, np.maximum(abs(abs(y + 61) - 5) - 1.6, np.minimum(abs(h1), abs(h2)) - 10))
        cn = (can <= d + .02); mark(M, 'plastic', cn.astype(f32)); f_ = cn & (c > 20); H += f_ * (1.2 * np.sin(np.clip(r - 8, 0, 25) * .9) * (r < 31) * (r > 9) - 1.1 * sst(8, 7, r)); an = np.arctan2(q @ np.cross(FN, AR([0, 0, 1.])), q @ np.cross(np.cross(FN, AR([0, 0, 1.])), FN)); H += (cn & (r > 34) & (abs(c - 9) < 10)) * .9 * np.clip(np.sin(an * 26) * 2, -1, 1)
        g = rect(x, z, -18.5, 18.5, 1584.5, 1636.5, 10); fr_ = (vb < sn + 4) & ~cn & (y < -185); hx = np.minimum(abs(((x / 6.2) + .5 * (np.floor(z / 5.4) % 2)) % 1 - .5) * 6.2, 9); hz = abs((z / 5.4) % 1 - .5) * 5.4; hole = np.hypot(hx, hz) - 1.75; H += fr_ * (1.2 * np.exp(-((g - 2.5) / 1.3) ** 2) - 2.4 * sst(.35, -.35, hole) * sst(.5, -.5, g + 1)); k = (abs(v) < 8) & (w > 2) & ~cn & ~on; H -= k * .8 * np.exp(-((v - 2.5) / .9) ** 2); q_ = (seal < 1.) & (v > 9) & ~cn & ~on; H += q_ * (.9 * np.exp(-((e + 13) / 2) ** 2)); d = d - H - .06 * noise(*(p * 1.3).T)
    return d
def visor(p, M=None):
    x, y, z = p.T; v, _ = outline(VIS, x, z); w = lensy(x, z) - y; d = smax(v + 4.5, abs(w - 1.2) - 2.2, 1)
    if M is not None: mark(M, 'glass', np.ones(len(x), f32))
    return d
def headstrap(p, M=None):                                 # adjuster at the back of the cap
    y = -40.
    o = AR([0., dist_y(0, 1652, 18, True), 1652.]); return union(p, M, [put(frame(o, (0, 1, -.1)), lambda q, M: side_release(24, 50)(q[:, [1, 0, 2]], M), 40)])

# name: shape, lowest corner, highest corner, triangles, texture sheet, grid step, mirrored copy
PARTS = {
    'jacket': (jacket, (-300, -215, 985), (300, 165, 1560), 4000, 'cloth', 2.6, False), 'hood': (hood, (-105, -175, 1470), (105, 75, 1830), 2800, 'cloth', 1.9, False),
    'vest': (vest, (-215, -215, 1075), (215, 150, 1590), 6000, 'vest', 2.6, False), 'pouches': (pouches, (-235, -250, 1060), (235, 90, 1385), 6300, 'vest', 1.7, False), 'straps': (straps, (-130, -190, 1400), (130, -30, 1500), 900, 'hard', .9, False),
    'belt': (belt, (-215, -205, 935), (215, 190, 1075), 3900, 'vest', 1.7, False), 'holster': (holster, (-300, -170, 680), (0, 110, 1045), 3000, 'vest', 1.7, False),
    'radio': (radio, (50, -250, 1290), (230, -60, 1590), 1700, 'hard', 1.0, False), 'kneepad': (kneepad, (60, -150, 430), (250, 95, 632), 2400, 'hard', 1.5, True), 'elbowpad': (elbowpad, (-120, -350, -100), (105, -185, 100), 1400, 'hard', 1.3, True), 'armpatch': (armpatch, (-90, -470, -20), (75, -355, 100), 260, 'vest', 1.3, True), 'watch': (watch, (-50, -75, -50), (50, -40, 58), 900, 'hard', .8, False),
    'boot': (boot, (98, -245, -34), (275, 80, 256), 3400, 'hard', 1.5, True), 'mask': (mask, (-145, -232, 1540), (145, 65, 1785), 5900, 'hard', 1.45, False), 'visor': (visor, (-84, -186, 1636), (84, -90, 1756), 500, 'hard', 1.0, False), 'headstrap': (headstrap, (-45, 25, 1615), (45, 85, 1690), 500, 'hard', .8, False)}
del F_
