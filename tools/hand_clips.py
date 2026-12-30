# The animation clips, run by build_hands.py. Reload timings (in seconds) follow the reference footage.
WP = np.array([.050, .37, -.168]); WR = np.array([1., 0, 2.5]); z3 = np.zeros(3)
SLIDE_LOCK = .032
wave = lambda f, n, k=1, p=0: math.sin(2 * math.pi * (k * f / n) + p)
def both(p=z3, r=z3, **kw):
    w = tf(WP + np.array(p), WR + np.array(r)); return dict(w=w, hl=w @ GS, pl=PS, **kw)
def idle(f, n=90): a, b = wave(f, n), wave(f, n, 1, 1.2); return both((.001*b, 0, .003*a), (.5*a, 0, .2*b))
def walk(f, n=30): a, b = wave(f, n), wave(f, n, 2); return both((.007*a, 0, .006*b), (.6*b, a, .6*a))
def sprint(f, n=20): a, b = wave(f, n), wave(f, n, 2); return both((-.02 + .02*a, -.05 + .015*a, -.055 + .014*b), (-24 + 3*b, 10, 26 + 3*a))
def draw(f, n=16):
    u = one([(0, 1), (n, 0)], f); v = one([(0, 1), (5, 1), (14, 0)], f); w = tf(WP + np.array([.05, -.1, -.3]) * u, WR + np.array([-50, 0, 0]) * u)
    return dict(w=w, hl=mix(w @ GS, w @ T4((-.10, -.08, -.10)) @ GS, v), pl=blend((PS, 1 - v), (OPENP, v)))
def fire(f, n=10):
    k = [0, 1, .8, .55, .36, .22, .12, .06, .02, 0, 0][f]; sl = [0, .036, .034, .012] + [0] * 7; tr = [8, 14, 12, 8, 4] + [0] * 6
    return both(np.array([.002, -.032, .014]) * k, np.array([8.5, -1.5, .8]) * k, slide=sl[f], trig=-tr[f], pr={**PR, 'index': [PR['index'][0]] + [a + tr[f] * c for a, c in zip(PR['index'][1:], (.15, .35, .2))]})

FAR = np.array([-.20, -.13, -.36])           # a magazine down by the belt, seen from the pistol
SL = lambda v: T4(np.array([v[0], v[1], 0]) + AX * v[2])       # sideways, forward, along the magazine
def off_mag(m, a):                            # tips a carried magazine about its base; it straightens as it nears the grip
    return m @ T4(MB) @ R4((0, 1, 0), a) @ R4((1, 0, 0), -.6 * a) @ T4(-MB)
def reload_pose(t, k, w=None, h=None):
    if w is None: w = tf(WP + curve(k['gun'], t), WR + curve(k['rot'], t)); h = off_mag(w @ SL(curve(k['hold'], t)), one(k['tip'], t))      # h: the magazine in the left hand
    u = one(k['away'], t); push = one(k['push'], t)           # push: the palm drives the magazine home, then lets go below it
    grab = h @ SL((0, 0, -push)) @ (mix(GM, GM2, one(k['two'], t)) if 'two' in k else GM)
    op = one(k['open'], t); g2 = one(k['two'], t) if 'two' in k else 0
    pl = blend((PS, (1 - u) * (1 - op)), (PM, u * (1 - op) * (1 - g2)), (PM2, u * (1 - op) * g2), (OPENP, op + 1e-6))
    pr = PR if 'thumb' not in k else {**PR, 'thumb': [a + (b - a) * one(k['thumb'], t) for a, b in zip(PR['thumb'], PT)]}
    pr = {**pr, 'index': [a + (b - a) * one(k['finger'], t) for a, b in zip(PR['index'], PI)]}      # finger off the trigger, straight along the frame
    swing = w[:3, :3] @ np.array([-.030, .004, -.012]) * 4 * u * (1 - u)       # the left hand comes and goes round the side of the trigger guard, not through it
    return w, h, dict(w=w, hl=T4(swing) @ mix(w @ GS, grab, u), pl=pl, pr=pr)

# 1. Magazine still has rounds: the fresh one comes up beside the grip, the old one drops out next to it, they trade places in the
# hand, the fresh one goes in and the old one stays in the hand and is put away. Both are side by side as the player sees them.
EV = lambda e, n, a: EX * e + EN * n + AX * a      # across the view, towards the player, up along the magazine; zero is seated in the grip
TILT, TROT = np.array([.040, -.070, .098]), np.array([47, 20, 45]); FARV = np.array([FAR[0], FAR[1], 0]) + AX * FAR[2]
TOUT, TIN = 1.04, 1.76                              # the old magazine lets go; the fresh one clicks in (sounds in player.gd and game.js)
TAC = dict(
    gun=[(0, z3), (.10, (.004, -.01, .012)), (.34, TILT + (0, .004, -.012)), (.55, TILT), (.84, TILT + (-.003, 0, .004)), (1.04, TILT), (1.12, TILT + (0, 0, .007)), (1.30, TILT), (1.62, TILT + (.004, 0, .004)), (1.76, TILT + (-.002, 0, .014)), (1.86, TILT + (0, 0, .002)), (2.45, TILT), (2.72, TILT * .5 + (0, 0, -.004)), (2.90, z3), (3.2, z3)],
    rot=[(0, z3), (.10, (5, 2, 5)), (.34, TROT * .94), (.55, TROT), (.84, TROT + (1, 2, 1)), (1.04, TROT), (1.12, TROT + (-2, 2, 2)), (1.30, TROT), (1.62, TROT + (1, 2, 1)), (1.76, TROT + (5, 3, -2)), (1.88, TROT + (1, 1, 0)), (2.45, TROT), (2.72, TROT * .5), (2.90, z3), (3.2, z3)],
    # where the first of the hand's two places is
    hand=[(.36, FARV), (.66, EV(-.075, .020, -.120)), (.82, EV(-.054, .022, -.050)), (1.02, EV(-.052, .022, -.046)), (1.14, EV(-.046, .010, -.092)), (1.28, EV(-.041, 0, -.158)), (1.36, EV(-.041, 0, -.170)), (1.50, EV(-.041, 0, -.160)), (1.60, EV(-.042, .004, -.116)), (1.70, EV(-.050, .020, -.062)), (1.78, EV(-.056, .026, -.048)), (1.98, EV(-.064, .026, -.052)), (2.36, FARV)],
    tip=[(.36, 28), (.80, 4), (1.0, 0), (1.80, 0), (2.02, 5), (2.32, 26)],
    away=[(0, 0), (.02, 0), (.32, 1), (2.48, 1), (2.88, 0)], open=[(0, 0), (.08, .75), (.24, .5), (.34, 0), (1.12, 0), (1.20, .22), (1.28, 0), (1.32, 0), (1.40, .20), (1.48, 0), (1.62, 0), (1.70, .15), (1.78, 0), (2.50, 0), (2.68, .6), (2.88, 0)],
    two=[(1.12, 0), (1.26, 1), (1.60, 1), (1.72, 0)], finger=[(0, 0), (.15, 1), (2.68, 1), (2.93, 0)],
    turn=[(1.29, 0), (1.49, 1)], out=[(TOUT, z3), (1.12, EV(0, 0, -.022)), (1.28, EV(0, 0, -.158))], home=[(1.50, EV(0, 0, -.160)), (1.60, EV(0, 0, -.116)), (1.70, EV(0, 0, -.030)), (TIN, z3)])
def reload_tactical(f):
    t = f / 30; k = dict(TAC, hold=[(0, z3)], push=[(0, 0)]); p = curve(k['hand'], t); w = tf(WP + curve(k['gun'], t), WR + curve(k['rot'], t)); h = off_mag(w @ T4(p), one(k['tip'], t))
    _, _, o = reload_pose(t, k, w, h); a = one(k['turn'], t) * 180; c = MB + D2 / 2; swap = lambda s: w @ T4(p + D2 / 2 + (R4(AX, -a) @ np.array([*(D2 / 2 * s), 1]))[:3])
    fresh = None if t < .28 else h if t < 1.29 else swap(-1) if t < 1.50 else w @ T4(curve(k['home'], t))
    old = w @ T4(curve(k['out'], t)) if t < 1.29 else swap(1) if t < 1.50 else h
    return dict(o, mag=old, mag2=fresh)

# 2 and 3. Magazine empty, slide locked back: the old magazine drops free on its own.
def reload_empty(f, k):
    t = f / 30; w, h, o = reload_pose(t, k); d = max(0, t - k['drop']); fall = min(1.6, 6.5 * d * d + .25 * d)
    old = w @ SL((0, 0, -fall)) @ T4(MB) @ R4((1, 0, 0), -min(40, 90 * max(0, d - .12))) @ T4(-MB)
    return dict(o, empty=True, mag=old, mag2=None if t < .20 else (w if t >= k['in'] else h), slide=one([(0, SLIDE_LOCK), (k['snap'], SLIDE_LOCK), (k['snap'] + .05, 0)], t))
Q, QR = np.array([.045, -.065, .092]), np.array([40, 22, 42])
SPEED = dict(drop=.30, snap=.96, **{'in': .82},
    gun=[(0, z3), (.10, (.006, -.01, .015)), (.33, Q), (.62, Q + (0, 0, .006)), (.78, Q + (0, 0, .002)), (.86, Q + (-.004, 0, .014)), (.98, Q * .55), (1.14, z3), (1.4, z3)],
    rot=[(0, z3), (.10, (6, 4, 6)), (.33, QR), (.62, QR + (3, 2, 2)), (.78, QR + (2, 2, 1)), (.86, QR + (5, 2, -2)), (.98, QR * .5), (1.14, z3), (1.4, z3)],
    hold=[(.26, FAR), (.52, (-.11, .02, -.19)), (.645, (-.040, .008, -.142)), (.71, (-.001, 0, -.112)), (.75, (0, 0, -.075)), (.82, z3), (.90, z3)],
    tip=[(.26, 30), (.62, 7), (.74, 0), (1, 0)], away=[(0, 0), (.02, 0), (.25, 1), (.90, 1), (1.16, 0)], push=[(.80, 0), (.90, .012), (1.0, .018)],
    open=[(0, 0), (.07, .75), (.16, .5), (.26, 0), (.82, 0), (.95, .6), (1.16, 0)], finger=[(0, 0), (.12, 1), (1.0, 1), (1.2, 0)])
E3, ER = np.array([.060, -.070, .112]), np.array([50, 24, 50])
STOP = dict(drop=.24, snap=1.14, **{'in': .88},
    gun=[(0, z3), (.09, (.006, -.01, .015)), (.25, Q), (.46, E3), (.70, E3 + (0, 0, .004)), (.84, E3 + (0, 0, 0)), (.92, E3 + (-.004, 0, .014)), (.99, Q + (-.004, 0, -.030)), (1.08, Q + (-.010, 0, -.040)), (1.17, Q * .8 + (-.006, 0, -.042)), (1.25, Q * .3 + (0, 0, -.018)), (1.36, z3), (1.7, z3)],
    rot=[(0, z3), (.09, (6, 4, 6)), (.25, QR), (.46, ER), (.70, ER + (2, 2, 2)), (.84, ER + (1, 2, 0)), (.92, ER + (5, 2, -2)), (.99, QR + (5, 1, 2)), (1.08, QR + (4, 0, 0)), (1.17, QR * .85), (1.25, QR * .3), (1.36, z3), (1.7, z3)],
    hold=[(.28, FAR), (.56, (-.12, .02, -.20)), (.695, (-.042, .008, -.144)), (.76, (-.001, 0, -.112)), (.80, (0, 0, -.078)), (.88, z3), (1.0, z3)],
    tip=[(.28, 30), (.68, 7), (.79, 0), (1, 0)], away=[(0, 0), (.02, 0), (.24, 1), (.97, 1), (1.24, 0)], push=[(.86, 0), (.96, .012), (1.06, .018)],
    open=[(0, 0), (.07, .75), (.16, .5), (.28, 0), (.88, 0), (1.02, .6), (1.24, 0)], thumb=[(.98, 0), (1.10, 1), (1.18, 1), (1.32, 0)], finger=[(0, 0), (.12, 1), (1.2, 1), (1.4, 0)])

for name, n, fn in [('idle', 90, idle), ('walk', 30, walk), ('sprint', 20, sprint), ('draw', 16, draw), ('fire', 10, fire), ('reload_tactical', 88, reload_tactical), ('reload_speed', 42, lambda f: reload_empty(f, SPEED)), ('reload_slide_stop', 51, lambda f: reload_empty(f, STOP))]:
    clip(name, n, fn)
