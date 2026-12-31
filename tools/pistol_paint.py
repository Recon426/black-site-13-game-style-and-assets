"""Surface detail and colour for the duty pistol, computed at every texture pixel from its true 3D position."""
import numpy as np
import pistol_shapes as P

_rng = np.random.default_rng(13); LAT = _rng.random((64, 64, 64), dtype=np.float32)
def noise(x, y, z):                                      # smooth value noise, 0..1
    i = [np.floor(a).astype(np.int32) for a in (x, y, z)]; f = [(a - b).astype(np.float32) for a, b in zip((x, y, z), i)]; f = [a * a * (3 - 2 * a) for a in f]; r = 0
    for k in range(8):
        o = (k & 1, k >> 1 & 1, k >> 2 & 1); w = 1
        for a, b in zip(f, o): w = w * (a if b else 1 - a)
        r = r + w * LAT[tuple((a + b) & 63 for a, b in zip(i, o))]
    return r
def fbm(p, s, n=3): return sum(noise(*(p * s * 2 ** k + 17.3 * k).T) * .5 ** k for k in range(n)) / sum(.5 ** k for k in range(n))
def pebbles(p, size):                                    # rounded cells, like moulded grip texture
    q = p / size; b = np.floor(q).astype(np.int32); d1 = np.full(len(q), 9., np.float32); d2 = d1.copy()
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            for oz in (-1, 0, 1):
                c = b + (ox, oy, oz); j = np.stack([LAT[(c[:, 0] + 11 * k) & 63, (c[:, 1] + 23 * k) & 63, (c[:, 2] + 37 * k) & 63] for k in range(3)], 1); d = np.sqrt(((q - c - j) ** 2).sum(1)); n = d < d1; d2 = np.where(n, d1, np.minimum(d2, d)); d1 = np.where(n, d, d1)
    return np.clip((d2 - d1) * 2.2, 0, 1)
def sst(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def grip_mask(p):
    u, v, w = p.T; side = sst(1.2, 2.2, -P.polyd(P.fillet(P.PANEL, soft=True), u, v)) * (abs(w) > 14); s, t = P.mag_coords(u, v)
    return np.maximum(side, sst(33, 36, s) * sst(191, 194, v) * sst(294, 291, v) * sst(21, 18, abs(w)) * (P.polyd(P.fillet(P.FRAME_GRIP, soft=True), u, v) > -9))

def height(name, p):                                     # fine relief, in drawing units
    if name == 'frame':
        m = grip_mask(p); return m * .36 * pebbles(p, 2.1) + (1 - m) * (.05 * noise(*(p * 1.25).T) + .03 * noise(*(p * 2.6).T))
    if name in ('slide', 'slide_bits', 'controls', 'trigger'): return .020 * noise(*(p * 1.9).T) + .010 * noise(*(p * 3.7).T)
    if name == 'barrel': return .012 * noise(*(p * (2.5, .25, 2.5)).T)
    if name == 'magazine': return .024 * noise(*(p * 1.7).T)
    if name == 'light': return .022 * noise(*(p * 2.1).T)
    return np.zeros(len(p), np.float32)

def sample(a):
    """position and outward direction (N,3) -> normal, edge (+ convex, - crease), openness, exact position"""
    P.COARSE = False; name, p, way = a; fn = P.PARTS[name][0]; F = lambda q: fn(q[:, 0], q[:, 1], q[:, 2]); e = .16; p = p.astype(np.float32); K = np.array([(1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)], np.float32)
    if way is not None:                                  # look along the mesh normal for the exact surface, from just outside it
        way = way.astype(np.float32); off = np.full(len(p), .9, np.float32); off[F(p + way * .9) < 0] = .25; q = p + way * off[:, None]; gone = np.zeros(len(p), np.float32)
        for _ in range(9): st = np.clip(F(q), -.4, .6) * .92; st[gone > 2.6] = 0; q = q - way * st[:, None]; gone += st
        ok = abs(F(q)) < .25; p = np.where(ok[:, None], q, p)
    n = sum(k * F(p + k * .08)[:, None] for k in K); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    g = sum(k * height(name, p + k * e)[:, None] for k in K) / (4 * e); g -= (g * n).sum(1, keepdims=True) * n; m = n - g; m /= np.linalg.norm(m, axis=1, keepdims=True)
    t = np.cross(n, np.where(abs(n[:, :1]) < .7, [(1, 0, 0)], [(0, 1, 0)])); t /= np.linalg.norm(t, axis=1, keepdims=True); b = np.cross(n, t); r = 1.1
    ed = sum(F(p + d * r) for d in (t, -t, b, -b)) / (4 * r); ao = sum(np.clip((d - F(p + n * d)) / d, 0, 1) * k for d, k in ((1.5, .3), (4, .35), (9, .35)))
    return m.astype(np.float32), ed.astype(np.float32), (1 - ao).astype(np.float32), p

def digits():                                            # 2 to 7 as one strip of 60 x 90 pixel cells
    from PIL import Image, ImageDraw, ImageFont; im = Image.new('L', (60 * 8, 90)); d = ImageDraw.Draw(im); f = ImageFont.load_default(96)
    for k in range(2, 8): b = d.textbbox((0, 0), str(k), font=f); d.text((60 * k + 30 - (b[0] + b[2]) / 2, 45 - (b[1] + b[3]) / 2), str(k), font=f, fill=255)
    return np.asarray(im, np.float32) / 255
def numbers(s, t, w):                                    # white figures beside the counting holes
    k = np.rint((t - P.slot(0)) / P.PITCH).astype(int); x = (w - 7.8) / 8.2 + .5; y = (t - P.slot(k)) / 12.3 + .5; ok = (s > 27) & (k >= 1) & (k < P.SLOTS) & (x > 0) & (x < 1) & (y > 0) & (y < 1)
    im = digits(); out = np.zeros(len(s), np.float32); out[ok] = im[(y[ok] * 89).astype(int), ((np.clip(k[ok], 0, 6) + 1 + x[ok] * .999) * 60).astype(int)]; return out

def srgb(*c): c = np.array(c) / 255.; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
STEEL, POLYMER, ALU, MAGS = srgb(55, 56, 58), srgb(43, 44, 46), srgb(34, 35, 38), srgb(47, 47, 49)
def paint(name, p, ed, ao):
    """-> linear colour, roughness, metalness"""
    N = len(p); u, v, w = p.T; big = fbm(p, .035); mid = fbm(p, .16); fine = fbm(p, 1.1, 2); one = np.ones(N)
    scr = sst(.80, .90, noise(u * .05 + 3, v * 2.6 + .5 * u * .1, w * 2.6)) * sst(.45, .7, mid); smear = fbm(p * (.4, 1, 1), .09)
    conv = sst(.10, .32, ed) * sst(.46, .74, .55 * mid + .45 * fine); crease = sst(-.05, -.3, ed)
    def coat(c, rough, bare, br, wear, chips=0.):
        k = np.clip(conv * wear + scr * wear * .10 + chips, 0, 1)[:, None]; col = c * (.86 + .28 * big + .10 * (fine - .5))[:, None]; col = col * (1 - .45 * crease[:, None]); col = col * (1 - k) + np.array(bare) * k
        ro = rough + .16 * (smear - .5) + .05 * (fine - .5) + .10 * crease; return col, ro * (1 - k[:, 0]) + br * k[:, 0], k[:, 0]
    if name in ('slide', 'slide_bits', 'controls'):
        c, r, k = coat(STEEL * (1 if name != 'controls' else .88), .40, (.30, .30, .31), .30, .42); return c, r, .35 + .6 * k
    if name == 'barrel':
        c, r, k = coat(srgb(52, 52, 54), .30, (.36, .36, .37), .24, .55); bore = np.sqrt((v - 100.8) ** 2 + w * w) < 10; soot = sst(90, 78, u) * .35; c = c * (1 - soot * mid)[:, None]; c[bore] *= .3; return c, np.where(bore, .55, r), .5 + .45 * k
    if name == 'trigger': c, r, k = coat(srgb(50, 51, 53), .42, (.12, .12, .125), .34, .4); return c, r, 0 * one
    if name == 'frame':
        m = grip_mask(p); c, r, k = coat(POLYMER, .60, (.075, .076, .08), .46, .55); pb = pebbles(p, 2.1); c = c * (1 - m * .30 * (1 - pb))[:, None]; dust = sst(.55, .8, mid) * crease * .35
        r = r + m * (.10 - .16 * pb * sst(.35, .65, big)); c = c * (1 - dust[:, None]) + srgb(92, 88, 80) * dust[:, None]; return c, r, 0 * one
    if name == 'light':
        chips = sst(.87, .90, noise(*(p * .8).T)) * sst(.6, .8, mid) * .6; c, r, k = coat(ALU, .40, (.42, .42, .43), .34, .50, chips); return c, r, .25 + .7 * k
    if name == 'magazine':
        base = P.mag_coords(u, v)[1] * 0 + (v > 315.8) * 1.; rub = sst(.6, .85, noise(u * .4, v * .035, w * .4)) * .10 * (1 - base); c, r, k = coat(MAGS, .44, (.34, .34, .35), .32, .55, rub * sst(.4, .7, fine)); c2, r2, _ = coat(POLYMER, .58, (.075, .076, .08), .46, .5); b = base[:, None]; c = c * (1 - b) + c2 * b; r = r * (1 - base) + r2 * base; m = (.4 + .55 * k) * (1 - base)
        s, t = P.mag_coords(u, v); n = numbers(s, t, w) * (.80 + .2 * mid); c = c * (1 - n[:, None]) + srgb(214, 214, 206) * n[:, None]; r = r * (1 - n) + .6 * n; m = m * (1 - n); deep = sst(26.5, 23, s) * (np.sqrt((t - P.slot(np.rint((t - P.slot(0)) / P.PITCH))) ** 2 + (w - P.HOLE_W) ** 2) < 4.8); c = c * (1 - .85 * deep)[:, None]; return c, r, m
    if name == 'follower': c, r, _ = coat(srgb(206, 84, 24), .52, (.75, .28, .09), .42, .3); return c, r, 0 * one
    if name == 'cartridge':
        t = u > 36.1; tarn = fbm(p, .22)[:, None]; brass = np.array([.72, .50, .20]) * (.72 + .5 * tarn); cop = np.array([.70, .34, .20]) * (.75 + .45 * tarn); c = np.where(t[:, None], cop, brass); pr = (np.sqrt(v * v + w * w) < 4.4) & (u < 3); c[pr] = np.array([.62, .52, .36]); c = c * (1 - .5 * crease[:, None]); return c, .24 + .22 * smear + .1 * scr, one
    if name == 'reflector': return np.tile([.82, .81, .66], (N, 1)) * (.95 + .05 * fine)[:, None], .13 + .08 * mid, one
    if name == 'led': return np.tile([.85, .72, .30], (N, 1)), .5 * one, 0 * one
    if name == 'sight_dots': return np.tile([.78, .80, .62], (N, 1)), .35 * one, 0 * one
    return np.tile([.9, .92, .9], (N, 1)), .05 * one, 0 * one
