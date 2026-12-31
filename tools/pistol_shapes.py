"""Shapes of the duty pistol, its light, magazine and cartridge, as signed distance fields.
Units are pixels of the reference drawing (1 unit = 0.53 mm): u = muzzle to rear, v = down, w = right side of the gun."""
import math
import numpy as np

SCALE = .00053
f32 = np.float32

def fillet(pts, n=6, soft=False):
    """Polygon from (u, v[, radius]) corners. Corners with a radius become arcs; with soft, the others blend into one smooth curve."""
    out = []; P = [(p[0], p[1], p[2] if len(p) > 2 else -1 if soft else 0) for p in pts]
    for i, (x, y, r) in enumerate(P):
        c = np.array([x, y], float)
        if not r: out.append(c); continue
        a, b = np.array(P[i - 1][:2]) - c, np.array(P[(i + 1) % len(P)][:2]) - c; la, lb = np.linalg.norm(a), np.linalg.norm(b); a, b = a / la, b / lb
        if r < 0:
            for k in range(n + 1):
                q = k / n; out.append((1 - q) ** 2 * (c + a * la * .5) + 2 * q * (1 - q) * c + q * q * (c + b * lb * .5))
            continue
        t = min(r / math.tan(max(1e-3, math.acos(np.clip(a @ b, -1, 1)) / 2)), la * .49, lb * .49)
        for k in range(n + 1):
            s = k / n; out.append((1 - s) ** 2 * (c + a * t) + 2 * s * (1 - s) * c + s * s * (c + b * t))
    return np.array(out)

def curve(pts, n=8):
    """Closed Catmull-Rom curve through the points."""
    P = np.array(pts, float); N = len(P); out = []
    for i in range(N):
        a, b, c, d = P[i - 1], P[i], P[(i + 1) % N], P[(i + 2) % N]
        for k in range(n):
            t = k / n; out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)

def polyd(P, x, y):
    x, y = np.broadcast_arrays(np.asarray(x, f32), np.asarray(y, f32)); d = np.full(x.shape, 1e9, f32); s = np.zeros(x.shape, bool)
    for a, b in zip(P, np.roll(P, -1, 0)):
        e = b - a; L = e @ e
        if L < 1e-9: continue
        t = np.clip(((x - a[0]) * e[0] + (y - a[1]) * e[1]) / L, 0, 1); d = np.minimum(d, (x - a[0] - t * e[0]) ** 2 + (y - a[1] - t * e[1]) ** 2)
        if a[1] != b[1]: s ^= ((a[1] > y) != (b[1] > y)) & (x < e[0] * (y - a[1]) / e[1] + a[0])
    return np.where(s, -1, 1) * np.sqrt(d)

def rmax(a, b, r=.9):                                  # intersection with a rounded edge
    a, b = a + r, b + r; return np.minimum(np.maximum(a, b), 0) + np.sqrt(np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2) - r
def rmin(a, b, r=.9): return -rmax(-a, -b, r)          # union with a filleted corner
def smin(a, b, k):
    h = np.maximum(k - abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25
def cut(d, c, r=.5): return rmax(d, -c, r)
def inset(d, d0, region, depth, r=.35): return rmax(d, -np.maximum(region, -d0 - depth), r)      # sinks a region into the surface
COARSE = False                                        # True while making the game mesh: hairline seams then live in the textures only
def line(d, d0, region, depth=.9, width=.42): return d if COARSE else inset(d, d0, abs(region) - width * 1.25, depth, .2)
def cyl(a, b, r): return np.sqrt(a * a + b * b) - r
def box(a, ha): return abs(a) - ha
def rect(x, x0, x1): return np.maximum(x0 - x, x - x1)

FRAME_GRIP = [(300, 209, 1), (307, 214), (312, 222), (318, 240), (326, 263), (332, 281), (336, 299), (335, 314, 2), (361, 314, 1), (366, 304, 3), (408, 303.5, 3), (414, 314, 1), (424, 315, 3), (437, 307, 2), (436, 290), (431, 265), (422, 243), (410, 220), (401, 200), (396.5, 184), (396, 171), (399, 161), (404, 140, 1), (300, 140, 1)]
FRAME_TOP = [(180, 100, 1), (410, 100, 1), (410, 121), (413, 128), (418, 134), (424, 137.5), (433, 139, 1), (437.5, 141, 2), (434, 145, 2), (422, 148), (410, 152.5), (402, 158), (380, 172), (330, 170), (286, 160), (200, 160, 1), (190, 156, 1)]
GUARD = [(186, 150, 1), (194, 158), (199.5, 170), (201, 190), (199, 211, 4), (203, 214, 3), (262, 216.8), (277, 214), (290, 208.5), (303, 209), (314, 222), (330, 224, 1), (330, 200, 1), (330, 150, 1)]
GUARD_HOLE = [(225, 160), (211, 160), (209, 178), (210, 195), (214, 207), (240, 208), (266, 209), (284, 206), (298, 194), (296.5, 176), (291, 160), (270, 160)]
PANEL = [(331, 202, 6), (376, 189.5, 7), (383, 210), (393, 232), (404, 256), (414, 294.5, 9), (357, 296, 8), (345, 254)]
MAGR = [(302.5, 200, 3), (311, 188.5, 3), (317, 188.5, 3), (321, 203, 3), (316, 206, 3), (304, 204, 3)]
MAG_T = math.radians(16.7); MAG_O = (331.5, 128.)       # magazine axis: top centre, leaning with the grip
def mag_coords(u, v):
    a, b = u - MAG_O[0], v - MAG_O[1]; c, s = math.cos(MAG_T), math.sin(MAG_T); return a * c - b * s, a * s + b * c      # s: rearwards, t: down the magazine

def serration(u, v, starts, v0, v1, slope=.29, w=3.05):
    s = u - slope * (v - v0); d = np.full(np.broadcast(u, v).shape, 1e9, f32)
    for c in starts: d = np.minimum(d, abs(s - c - w) - w)
    return np.maximum(d / math.hypot(1, slope), rect(v, v0, v1))

def slide(u, v, w):
    aw = abs(w)
    side = polyd(fillet([(82, 79.8, 4), (399.5, 79.8, 1.5), (403, 88), (410.5, 121.3, .6), (82, 121.3, .6)]), u, v)
    rear = polyd(fillet([(-16.5, 79.5, 3), (16.5, 79.5, 3), (25.2, 91, 3), (25.2, 130), (-25.2, 130), (-25.2, 91, 3)]), w, v)
    front = polyd(fillet([(-16.5, 79.5, 3), (16.5, 79.5, 3), (22.3, 88, 1.5), (22.3, 105, 1.2), (25.2, 109, 1.2), (25.2, 130), (-25.2, 130), (-25.2, 109, 1.2), (-22.3, 105, 1.2), (-22.3, 88, 1.5)]), w, v)
    d = rmax(side, rear, .7); d = rmax(d, np.minimum(front, 274 - u - (25.2 - aw) * 2.4), .5)
    d = rmax(d, (aw - 21 - (u - 81.5) * .33) * .95, .8); d0 = d
    # lobe around the recoil spring guide
    lobe = np.maximum(polyd(fillet([(-15, 110), (15, 110), (15, 145.5, 14), (-15, 145.5, 14)], 10), w, v), rect(u, 82, 100)); d = rmin(d, rmax(lobe, 82.6 - u, .7), .4)
    d = inset(d, d0, np.maximum(serration(u, v, [107, 117, 127, 137, 146.6, 156.2], 86, 104.5), 12 - aw), 1.35)
    d = inset(d, d0, np.maximum(serration(u, v, [113, 123, 133, 143, 153, 163], 107, 122), 12 - aw), 1.35)
    d = inset(d, d0, np.maximum(serration(u, v, [315, 325.3, 335.6, 345.8, 356, 366.2, 376.4], 88.5, 123), 12 - aw), 1.5)
    # ejection port: open across the top, deep on the right; hood gap shows
    port = np.minimum(np.maximum(polyd(fillet([(214.8, 60), (269, 60), (269, 104.5, 3), (214.8, 104.5, 4)]), u, v), 2 - w), np.maximum(rect(u, 214.8, 270.5), v - 86)); d = cut(d, np.maximum(port, -30 - w), .5)
    d = cut(d, np.maximum(polyd(fillet([(266, 90.8, 2), (307, 90.8, 4), (307, 103, 4), (266, 103, 2)]), u, v), 17.5 - w), .5)           # extractor slot
    d = cut(d, np.maximum(cyl(v - 100.8, w, 14.4), u - 272), .5)                                                                       # barrel tunnel
    d = cut(d, np.maximum(np.maximum(box(w, 19.4), rect(v, 114.5, 124)), rect(u, 101, 397)), .4)                                             # underside
    d = cut(d, np.maximum(polyd(fillet([(224, 124), (229, 117, 1), (253, 117, 1), (253, 124)]), u, v), w + 18), .4)                    # takedown notch
    d = inset(d, d0, np.maximum(cyl((u - 142) * .75, v - 125, 8.2), w), 2.2)
    # optic plate, its screws, and sight dovetails
    top = v - 86; low = v - 82.4; plate = np.maximum(rect(u, 290.5, 372), top); d = line(d, d0, plate, 1.1, .4)
    for sw in (-15.5, 15.5):
        c = cyl(u - 338.5, w - sw, 5.6); d = cut(d, np.maximum(c, v - 86.5), .3)
    d = line(d, d0, np.maximum(rect(u, 91, 103), low), .9, .35); d = line(d, d0, np.maximum(rect(u, 379, 397), low), .9, .35)
    # striker plate on the rear face
    bk = polyd(fillet([(-12.6, 87, 5), (12.6, 87, 5), (12.6, 124), (-12.6, 124)]), w, v); d = line(d, d0, np.maximum(bk, 398 - u), 1.1, .45)
    d = line(d, d0, np.maximum(cyl(w, v - 97.5, 4), 398 - u), 1.0, .5)
    return d

def slide_bits(u, v, w):                                 # sights, plate screws, extractor: fixed to the slide
    aw = abs(w)
    fs = rmax(polyd(fillet([(87.5, 81), (89.5, 74.5, 3), (94, 71.3, 2), (107.5, 70.4, 1), (110.5, 81)]), u, v), aw - 4.1, .7)
    fs = np.minimum(fs, rmax(np.maximum(rect(v, 78.5, 81), rect(u, 91, 104)), aw - 7.5, .5))
    rs = rmax(polyd(fillet([(377, 81.5), (380, 71, 1.5), (393.5, 69.2, 1.2), (397, 81.5)]), u, v), aw - 15.6 + np.maximum(0, 78 - v) * .35, .9)
    rs = cut(rs, np.maximum(aw - 4.6, v - 76.3), .4); rs = cut(rs, np.maximum(np.maximum(aw - 9, rect(u, 383.5, 388.5)), v - 76.3), .5)
    rs = cut(rs, np.maximum(cyl(aw - 8.2, v - 73.4, 2.1), 391.4 - u), .15)
    fs = cut(fs, np.maximum(cyl(w, v - 74.6, 2), 105 - u), .15)
    d = np.minimum(fs, rs)
    for sw in (-15.5, 15.5):
        r = np.sqrt((u - 338.5) ** 2 + (w - sw) ** 2); a = np.arctan2(w - sw, u - 338.5); s = rmax(r - 4.8, np.maximum(81.1 - v, v - 88), .7); d = np.minimum(d, cut(s, np.maximum(r - 2.3 - .45 * np.cos(6 * a), v - 83), .15))
    ex = rmax(polyd(fillet([(270, 92.2, .8), (300, 92.2, 2), (300, 101.6, 2), (270, 101.6, .8)]), u, v), rect(w, 16, 24.3), .7); ex = cut(ex, np.maximum(rect(u, 281.5, 283), 22.6 - w), .2)
    return np.minimum(d, ex)

def sight_dots(u, v, w):
    aw = abs(w); return np.minimum(rmax(cyl(aw - 8.2, v - 73.4, 1.75), rect(u, 389.5, 394), .4), rmax(cyl(w, v - 74.6, 1.65), rect(u, 103, 107.2), .4))

def barrel(u, v, w):
    r = np.sqrt((v - 100.8) ** 2 + w * w); d = rmax(r - 13.5, rect(u, 78.6, 230), 1.3)
    top = v - 82.6 + (u - 215) * .047; hood = rmax(rmax(polyd(fillet([(-15.5, 60), (15.5, 60), (21.8, 90, 2), (21.8, 118), (-18, 118), (-18, 90, 2)]), w, v), -top, .8), rect(u, 215.6, 268.2), .5)
    hood = cut(hood, np.maximum(np.maximum(abs(w) - 17, rect(u, 258, 270)), 95 - v), .3)
    d = np.minimum(d, hood); d = np.minimum(d, np.maximum(rmax(box(w, 7.5), rect(u, 262, 275.5), .4), rect(v, 82, 92)))
    d = cut(d, np.maximum(r - 9.3, u - 262), .9)
    rod = np.sqrt((v - 131) ** 2 + w * w); g = rmax(rod - 7.6, rect(u, 80.6, 86), .7); return np.minimum(d, np.minimum(g, rmax(rod - 6, rect(u, 85, 205), .5)))

def frame(u, v, w):
    aw = abs(w)
    gp = polyd(fillet(FRAME_GRIP, soft=True), u, v); wide = 27 - 1.0 * np.exp(-((v - 225) / 30) ** 2)
    grip = rmax(gp, (aw - wide), 13.5); grip = rmax(grip, v - 314.8, .9)
    # rounding must not eat the bottom: rebuild the lower rim straight
    tp = polyd(fillet(FRAME_TOP, soft=True), u, v); top = rmax(tp, aw - 25.8, 8); tail = np.sqrt(np.maximum(u - 412, 0) ** 2 + aw * aw * .97) - 25.4; top = rmax(top, tail, 1.5)
    g = rmax(polyd(fillet(GUARD, soft=True), u, v), aw - 12.5 - np.maximum(0, 170 - v) * .5, 3.2)
    d = smin(smin(grip, top, 9), g, 7)
    hole = polyd(fillet(GUARD_HOLE, soft=True), u, v); d = rmax(d, -hole, 2.6)
    # dust cover with accessory rail
    sec = polyd(fillet([(-25.4, 100), (25.4, 100), (25.4, 136.5, 1), (18.5, 139.5, .8), (18.5, 143, .8), (22, 144.5, .8), (22, 150.5, 1), (17, 155.5, 1), (-17, 155.5, 1), (-22, 150.5, 1), (-22, 144.5, .8), (-18.5, 143, .8), (-18.5, 139.5, .8), (-25.4, 136.5, 1)]), w, v)
    du = polyd(fillet([(83, 100), (83, 141, 3), (87, 151, 3), (94, 158), (205, 158), (196, 100)]), u, v); dc = rmax(sec, du, .8); dc = rmax(dc, (aw - 20.8 - (u - 81.5) * .36) * .94, .8)
    for c in (107, 126, 145, 164): dc = cut(dc, np.maximum(rect(u, c, c + 8), 151 - v), .5)
    step = u - 181.5 - (v - 122) * .32                                    # slanted front edge of the main body
    d = np.minimum(rmax(d, np.where(v < 158, -step, -1e3) * .95, .9), rmax(dc, step - 9, .3))
    d0 = d = rmax(d, 122.4 - v, .5)
    # thumb rest: a scoop above the grip
    sc = curve([(302, 160), (330, 157), (357, 160), (366, 172), (350, 180), (326, 185), (311, 180)]); s = polyd(sc, u, v); shade = np.clip(-s / 9, 0, 1); shade = shade * shade * (3 - 2 * shade)
    d = d + shade * 3.4 * np.clip((aw - 12) / 8, 0, 1); d0 = d
    # grip panels, back strap, front strap
    p = polyd(fillet(PANEL, soft=True), u, v); side = 14 - aw
    d = line(d, d0, np.maximum(p, side), 1.0, .5); d = inset(d, d0, np.maximum(p + .6, side), .35, .2)
    bs = gp + 9.5; s, t = mag_coords(u, v); back = np.maximum(np.maximum(-bs, 31 - s), np.maximum(189 - v, v - 296)); d = line(d, d0, np.maximum(back, 0 * w - 50), .7, .4)
    fr = np.maximum(np.maximum(aw - 18.5, s + 35), np.maximum(224 - v, v - 298)); d = inset(d, d0, np.maximum(fr, np.abs((t - 100) % 5.6 - 2.8) - 1.25), 1.1, .5)
    d = inset(d, d0, np.maximum(np.maximum(aw - 10, u - 206), np.maximum(rect(v, 172, 208), abs((v - 172) % 4.2 - 2.1) - .9)), .9, .4)
    # controls sit in shallow pockets
    td = polyd(fillet(TAKEDOWN), u, v); d = inset(d, d0, np.maximum(td - 1.6, w), .9, .4); d = line(d, d0, np.maximum(polyd(fillet(MAGR), u, v) - .8, side), 1.3, .5)
    fence = np.maximum(polyd(fillet([(301.5, 131, 1), (306, 134, 2), (311, 137.5, 2), (330, 137.5, 2), (334, 134, 2), (339, 131, 1), (337, 141, 3), (329, 143, 3), (311, 143, 3), (304, 141, 3)]), u, v), w); d = np.minimum(d, rmax(np.maximum(fence, -28.4 - w), aw - 28.4, .9))
    d = inset(d, d0, np.maximum(polyd(fillet([(307.5, 118), (332.5, 118), (332.5, 136, 2), (307.5, 136, 2)]), u, v), w), 1.4, .4)
    for pu, pv, pr in ((209.5, 147, 2.7), (264.5, 146, 3.3), (382, 155, 2.2)): d = line(d, d0, np.maximum(cyl(u - pu, v - pv, pr), side), 1.0, .42)
    d = cut(d, np.maximum(cyl(u - 421.5, v - 297, 2.2), 8 - aw), .3); d = cut(d, np.maximum(cyl(w, v - 293, 4.6), 424 - u), .4)
    d = line(d, d0, np.maximum(cyl(u - 230, v - 137, 7.6), -side * 0 + 14 - w), 1.1, .5)
    # inside: slide channel, spring tunnel, trigger opening, magazine well
    d = cut(d, np.maximum(np.maximum(aw - 16, v - 148), rect(u, 100, 398)), .4); lobe = polyd(fillet([(-15.9, 100), (15.9, 100), (15.9, 146.4, 14.6), (-15.9, 146.4, 14.6)], 10), w, v); d = cut(d, np.maximum(lobe, u - 104), .4)
    d = np.minimum(d, rmax(np.maximum(rect(u, 104, 398), rect(v, 115.6, 126)), rect(aw, 15.6, 18.7), .4))          # slide rails
    d = np.minimum(d, rmax(np.maximum(rect(u, 388, 395), rect(v, 115.6, 126)), aw - 18.7, .4))
    d = cut(d, np.maximum(np.maximum(aw - 7, rect(u, 254, 292)), rect(v, 140, 164)), .4); d = cut(d, magbody(u, v, w, True) - .9, .5)
    return d

TAKEDOWN = [(216, 123.6, 2), (264, 123.6, 1.5), (265.5, 137.5, 2), (243, 138, 3), (237, 146.5, 5), (227, 146.5, 5)]
def controls(u, v, w):                                   # takedown lever, slide stop, safety levers, magazine catch
    td = polyd(fillet(TAKEDOWN), u, v); r = np.maximum(abs((v - 124.6) % 3.3 - 1.65) - .5, rect(u, 239.5, 280)); a = rmax(td, rect(w, -30.4, -20), 1); a = cut(a, np.maximum(np.maximum(r, rect(v, 125, 136.5)), 0 * w + (w + 29.4)), .3)
    tv = polyd(fillet([(309, 121, 1), (331.5, 121, 1), (331.5, 134.4, 1.5), (310, 134.4, 1.5)]), u, v); b = rmax(tv, rect(w, -30.8 + np.maximum(0, 127 - v) * .1, -20), 1); b = cut(b, np.maximum(np.maximum(abs((v - 122.6) % 3.2 - 1.6) - .5, rect(v, 122.6, 133)), w + 29.8), .3)
    aw = abs(w); sp = polyd(curve([(349.5, 126), (357, 121.5), (368, 119.6), (380, 120.6), (386.5, 123), (385.5, 132), (381, 139.5), (375, 138.5), (367, 132.8), (356, 130.6)]), u, v); s = rmax(sp, np.maximum(aw - 29, 20 - aw), 1)
    low = polyd(curve([(349.5, 126.5), (354, 124.8), (365, 126.5), (376, 131), (380, 137), (375, 138.4), (367, 132.8), (356, 130.6)]), u, v); s = smin(s, rmax(low, np.maximum(aw - 34.5 + np.maximum(0, u - 360) * .18, 22 - aw), 2), 2.5)
    m = polyd(fillet(MAGR), u, v); q = rmax(m, rect(w, -30.2, -18), 1.6); q = cut(q, np.maximum(np.maximum(abs((u - .28 * (v - 190) - 300) % 2.9 - 1.45) - .5, m + 1.2), w + 29.4), .3); q = np.minimum(q, rmax(m, rect(w, 18, 26.6), .9))
    return np.minimum(np.minimum(a, b), np.minimum(s, q))

def trigger(u, v, w):
    aw = abs(w); m = polyd(fillet([(259, 152), (262.3, 168, 6), (263, 179, 6), (259.5, 190, 6), (251, 201, 1), (252.5, 204, 1.2), (259, 203, 4), (268, 195, 6), (274, 183, 3), (276, 180, 1.5), (285.5, 177.5, .8), (284, 173.5, .8), (289, 166, 3), (288, 152)]), u, v)
    d = rmax(m, aw - 6.2, 1.8); d = cut(d, np.maximum(aw - 2.7, u - 266), .3)
    b = polyd(fillet([(258.5, 156), (261, 168, 6), (261.3, 178, 6), (256, 188.5, 6), (246.5, 197, 1.2), (248, 200, 1), (254, 200.4, 1), (268, 186, 4), (268, 156)]), u, v); d = np.minimum(d, rmax(b, aw - 2.2, .9))
    for pu, pv in ((269, 167.5), (267.5, 181)): d = line(d, d, np.maximum(cyl(u - pu, v - pv, 1.7), 4 - aw), .7, .35)
    return d

LV = 186.6
def light(u, v, w):
    aw = abs(w); y = v - LV; r = np.sqrt(y * y + w * w); a = np.arctan2(w, y)
    crown = 44.2 - .7 * np.cos(6 * a) * np.clip((r - 17) / 6, 0, 1); d = rmax(r - 25.8, np.maximum(crown - u, u - 87), 2)
    ang = (a + math.pi / 6) % (math.pi / 3) - math.pi / 6; d = rmax(d, np.where((u > 70.5) & (u < 86), r * np.cos(ang) - 24.4, -1), .4)
    d = inset(d, d, abs(u - 69) - .5, .8, .2); d = np.minimum(d, rmax(r - 23.4, rect(u, 84, 95), .4)); d = inset(d, d, abs(u - 88.6) - .5, 1, .2)
    neck = rmax(r - 25.2, np.maximum(rect(u, 90.2, 112), (y - 25.2 + np.maximum(0, u - 104) * .7)), 1.2)
    cells = rmax(polyd(fillet([(-34.6, LV - 16.8, 16), (34.6, LV - 16.8, 16), (34.6, LV + 18.8, 17), (-34.6, LV + 18.8, 17)], 12), w, v), rect(u, 106, 183), 1.6)
    # body lobes start behind a scooped shoulder
    d2 = smin(neck, cells, 2.5)
    mp = polyd(fillet([(91.5, 168), (102, 148, 1.5), (156, 148, 1.5), (162.5, 160, 2), (174, 160.5, 4), (183, 165, 2), (183, 192), (91.5, 192)]), u, v); block = rmax(mp, aw - 27 , 1); d2 = rmin(d2, block, 2.2)
    d2 = cut(d2, np.maximum(aw - 22.8, rect(v, 100, 157)), .5); lip = rmax(np.maximum(rect(u, 103, 156), rect(v, 148.6, 152)), abs(aw - 22.5) - 3.4, .6); d2 = np.minimum(d2, lip); d2 = cut(d2, np.maximum(rect(u, 124, 134), np.maximum(aw - 18, v - 160)), .4)
    d2 = inset(d2, d2, abs(u - 178.8) - .45, .8, .2); d2 = cut(d2, np.maximum(cyl(u - 173, v - 164.6, 1.3), 22 - aw), .2); d = np.minimum(d, d2)
    d = np.minimum(d, rmax(polyd(fillet([(156, 200), (158, 206, 2), (169, 216.4, 2), (183, 216.4, 2), (186, 208, 1), (183, 200)]), u, v), aw - 12, 1))
    d = np.minimum(d, rmax(polyd(fillet([(182, 164.5, 2), (193, 164.5, 5), (199, 172, 4), (199, 201, 5), (194, 205.5, 3), (182, 205.5)]), u, v), aw - 22, 2))                                    # tail housing
    pad = rmax(polyd(fillet([(184, 181, 1), (202, 182.5, 3), (204.4, 187, 3), (203, 193, 3), (184, 195, 1)]), u, v), aw - 32 + np.maximum(0, u - 187) * .3, 1.4); pad = cut(pad, np.maximum(abs((v - 181) % 3.2 - 1.6) - .45, np.maximum(rect(v, 182.5, 194), 188 - u)) - .0 * w, .2) ; d = np.minimum(d, pad)
    # clamp screw (left) and nut (right)
    for sgn, rad, out in ((-1, 11.6, 32.6), (1, 10.6, 31.5)):
        q = cyl(u - 128.5, v - 163.6, 0); s = rmax(q - rad, np.maximum(w * sgn - out, 20 - w * sgn), 1.1); x, z = u - 128.5, v - 163.6
        sl = np.minimum(np.maximum(abs(x) - 1.9, 0 * z), np.maximum(abs(z) - 1.9, 0 * x)) if sgn < 0 else abs(x * .5 + z * .866) - 1.9
        s = cut(s, np.maximum(np.maximum(sl if sgn > 0 else np.minimum(abs(x) - 1.9, abs(z) - 1.9), q - rad + 1.2), out - 2.4 - w * sgn), .3); d = np.minimum(inset(d, d, np.maximum(q - rad - .7, 10 - w * sgn), .8, .3), s)
    return cut(d, np.maximum(r - 20.6, u - 72), .5)

def reflector(u, v, w):
    r = np.sqrt((v - LV) ** 2 + w * w); par = r - 4 - 16.2 * np.sqrt(np.clip((68 - u) / 20, 0, 1)); d = np.maximum(r - 21, rect(u, 48.3, 71)); return cut(d, np.maximum(par, u - 68), .2)
def led(u, v, w): return rmax(cyl(v - LV, w, 4.4), rect(u, 65.5, 70), .8)
def lens(u, v, w): return rmax(cyl(v - LV, w, 20.8), rect(u, 47.4, 49), .3)

def magbody(u, v, w, well=False):
    s, t = mag_coords(u, v); aw = abs(w); hw = 21 - 9.5 * np.clip((44 - t) / 26, 0, 1) if not well else 21.3
    d = rmax(rmax(s - 28.5, -s - 33.5, .1), (aw - hw) * (.95), 5.5)
    if well: return np.maximum(np.maximum(d, -t), 0 * u - 1)
    return np.maximum(d, np.maximum(-t, v - 319))
PITCH, SLOTS, HOLE_W = 18.5, 7, -4.5                      # distance between rounds, how many there are, and where the counting holes sit
def slot(k): return 13.5 + PITCH * k                    # how far down the magazine round k lies; 0 is the top one
def follower(u, v, w):                                   # the orange block under the rounds, drawn where it sits in an empty magazine
    s, t = mag_coords(u, v); aw = abs(w); d = rmax(rmax(rect(s, -29.5, 24.5), rect(t + aw * .10, 6, 25), 1.4), aw - 8.6, 1.4)
    return cut(d, np.maximum(rect(s, -10, 8), 9.5 - t), .5)
def magazine(u, v, w):
    s, t = mag_coords(u, v); aw = abs(w); d = magbody(u, v, w); d = rmax(d, np.maximum(8 - t + np.clip((6 - s) * .35, 0, 9), -100), .5); d0 = d
    # pressed panels down each side, pointed at the top
    ch = np.maximum(abs(s - 1) - np.clip((t - 48) * .33, 0, 9.5), t - 168); d = inset(d, d0, np.maximum(ch, 12 - aw), 1.3, .8); d = inset(d, d0, np.maximum(np.maximum(abs(s - 18.5) - 1.6, rect(t, 58, 168)), 12 - aw), .9, .5)
    # hollow top with feed lips, front cut-away
    ins = rmax(rmax(s - 26.6, -s - 31.6, .1), aw - (19 - 9.5 * np.clip((44 - t) / 26, 0, 1)), 4.5); d = cut(d, np.maximum(ins, t - 40), .3); lip = np.maximum(aw - 7.6, t - 16); d = cut(d, np.maximum(lip, s - 24), .3)
    d = cut(d, np.maximum(np.maximum(-s - 40, s + 14 - (22 - t) * .5), t - 23), .5)
    d = cut(d, np.maximum(np.maximum(abs(t - 71) - 3.4, abs(s + 27) - 6), 13 - aw), .4); d = cut(d, np.maximum(cyl(t - 47, w, 2.4), s + 26), .3)
    k = (t - 88) % 7.4 - 3.7; d = cut(d, np.maximum(np.maximum(cyl(k * 1., s + 21.5, 1.5), rect(t, 88, 176)), w + 12), .25)
    for k in range(1, SLOTS): d = cut(d, np.maximum(cyl(t - slot(k), w - HOLE_W, 4.4), 6 - s), .5)      # counting holes down the back; each shows the brass of its round
    base = polyd(fillet([(334.5, 317, 3), (337, 316.3, 1), (414, 316.3, 1), (417.5, 326, 2.5), (415, 329, 2), (337, 329, 2.5), (334.5, 326, 2)]), u, v); r0 = np.sqrt(np.maximum(353 - u, 0) ** 2 + np.maximum(aw - 8, 0) ** 2)
    b = rmax(rmax(base, aw - 27, 1.6), np.where(u < 353, r0 - 19.3, -5), .8)
    b = cut(b, np.maximum(np.maximum(aw - 21, rect(v, 318.5, 326)), 413.5 - u), .4)
    return np.minimum(d, b)

def cartridge(x, y, z):                                  # x: base to tip, in mm/0.53 units; bullet from 36.1
    r = np.sqrt(y * y + z * z); P = [(0, 0), (0, 8.6), (.7, 9.25), (2.2, 9.25), (2.6, 8.2), (4.2, 8.2), (5.6, 9.3), (36, 9.0), (36.2, 8.5)]
    k = np.linspace(0, 1, 14); og = [(36.2 + 19.9 * q, 8.45 * (1 - q ** 2.35) ** .62) for q in k]; d = polyd(np.array(P + og), x, r)
    d = np.maximum(d, -np.maximum(abs(r - 4.6) - .28, x - .45)); return d

PARTS = {   # function, bounds (u, v, w), triangles, texture set
    'slide': (slide, (79, 414, 76, 149, -28, 28), 18000, 'slide'), 'slide_bits': (slide_bits, (85, 400, 67, 105, -20, 27), 3600, 'slide'), 'sight_dots': (sight_dots, (102, 396, 69, 79, -12, 12), 300, 'slide'),
    'barrel': (barrel, (76, 279, 78, 141, -25, 25), 4200, 'slide'), 'trigger': (trigger, (243, 292, 150, 207, -9, 9), 2000, 'slide'), 'controls': (controls, (212, 390, 116, 209, -38, 38), 6500, 'slide'),
    'frame': (frame, (80, 441, 119, 319, -31, 31), 24000, 'frame'), 'light': (light, (40, 208, 145, 219, -37, 37), 14000, 'light'),
    'reflector': (reflector, (46, 73, 163, 211, -23, 23), 1400, 'light'), 'led': (led, (63, 72, 180, 193, -6, 6), 200, 'light'), 'lens': (lens, (45, 51, 164, 209, -23, 23), 300, 'light'),
    'magazine': (magazine, (300, 421, 126, 332, -29, 29), 14000, 'magazine'), 'follower': (follower, (298, 372, 120, 176, -10, 10), 500, 'magazine'), 'cartridge': (cartridge, (-2, 58, -11, 11, -11, 11), 1100, 'magazine')}

def grid(name, h):
    fn, b, _, _ = PARTS[name]; ax = [np.arange(b[2 * i], b[2 * i + 1] + h, h, dtype=f32) for i in range(3)]
    out = np.empty([len(a) for a in ax], f32); step = 64                     # in slabs, to keep memory low
    for k in range(0, len(ax[2]), step):
        w = ax[2][None, None, k:k + step]; out[:, :, k:k + step] = fn(ax[0][:, None, None], ax[1][None, :, None], w)
    return ax, out
