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
def reload_pose(t, k):
    w = tf(WP + curve(k['gun'], t), WR + curve(k['rot'], t)); h = off_mag(w @ SL(curve(k['hold'], t)), one(k['tip'], t))      # h: the magazine in the left hand
    u = one(k['away'], t); push = one(k['push'], t); op = one(k['open'], t)           # push: the palm drives the magazine home, then lets go below it
    grab = h @ SL((0, 0, -push)) @ GM
    pl = blend((PS, (1 - u) * (1 - op)), (PM, u * (1 - op)), (OPENP, op + 1e-6))
    pr = PR if 'thumb' not in k else {**PR, 'thumb': [a + (b - a) * one(k['thumb'], t) for a, b in zip(PR['thumb'], PT)]}
    pr = {**pr, 'index': [a + (b - a) * one(k['finger'], t) for a, b in zip(PR['index'], PI)]}      # finger off the trigger, straight along the frame
    swing = w[:3, :3] @ np.array([-.030, .004, -.012]) * 4 * u * (1 - u)       # the left hand comes and goes round the side of the trigger guard, not through it
    return w, h, dict(w=w, hl=T4(swing) @ mix(w @ GS, grab, u), pl=pl, pr=pr)

# 1. Magazine still has rounds, after the second reference: the left hand brings the fresh magazine lying across its fingers, pinches the used one
# with thumb and index finger and pulls it out, turns so the fresh one points into the grip, drives it home with the palm, and leaves with the
# used one. The pistol then rolls over for a glance at its other side. Reference time is clip time + 0.8 s.
from mathutils import Quaternion
RV = lambda R: np.array(Matrix((R @ tf(z3, WR)[:3, :3].T).tolist()).to_quaternion().to_exponential_map())
LOOK = tf(z3, (44, -30, 20))[:3, :3]; EV = lambda e, n, a: EX * e + EN * n + AX * a     # across the view, towards the player, along the magazine
TP = np.array([.046, -.115, .098]); LP = np.array([-.004, -.10, .020])
TAC = dict(
    gun=[(0, z3), (.07, (.004, -.02, .010)), (.24, TP + (-.006, 0, .006)), (.40, TP), (.56, TP), (.64, TP + (.004, 0, .010)), (.76, TP), (1.10, TP + (-.004, 0, 0)), (1.34, TP + (.002, 0, .003)), (1.52, TP + (-.004, 0, -.002)), (1.66, TP + (-.002, 0, .016)), (1.80, TP + (-.004, 0, .010)), (2.08, LP), (2.26, LP + (-.004, 0, -.004)), (2.40, LP), (2.62, LP * .45), (2.84, z3), (3.2, z3)],
    rot=[(0, z3), (.07, RV(RT) * .32), (.24, RV(RT) * .97), (.40, RV(RT)), (.56, RV(RT)), (.64, RV(R4((0, 1, 0), -3)[:3, :3] @ RT)), (.76, RV(RT)), (1.10, RV(R4((0, 1, 0), 4)[:3, :3] @ RT)), (1.52, RV(R4((0, 1, 0), 3)[:3, :3] @ RT)), (1.66, RV(R4((0, 1, 0), 6)[:3, :3] @ RT)), (1.80, RV(R4((0, 1, 0), 8)[:3, :3] @ RT)), (2.08, RV(LOOK)), (2.26, RV(LOOK) * 1.05), (2.40, RV(LOOK)), (2.62, RV(LOOK) * .45), (2.84, z3), (3.2, z3)],
    # base of the fresh magazine, which is the corner of the L; zero is where it is when the used one is still seated
    at=[(.30, EV(-.10, .02, -.30)), (.44, EV(-.035, .015, -.075)), (.54, z3), (.60, z3), (.68, EV(0, 0, -.040)), (.80, EV(-.016, .006, -.112)), (.94, EV(-.022, .006, -.108))],
    turn=[(.72, 0), (.80, .20), (.94, .58), (1.06, .72), (1.18, .70), (1.33, .34), (1.47, .16), (1.60, .08), (1.78, .10), (1.92, .35)],
    over=[(.88, z3), (1.02, EV(0, -.014, -.006)), (1.12, EV(-.006, -.024, -.024)), (1.22, EV(-.018, -.016, -.056)), (1.36, EV(-.036, .038, -.062)), (1.52, EV(-.039, .039, -.036)), (1.62, EV(-.039, .039, -.032)), (1.70, EV(-.041, .044, -.034)), (1.80, EV(-.050, .056, -.042))],
    seat=[(.94, -.135), (1.04, -.112), (1.16, -.092), (1.26, -.080), (1.40, -.050), (1.52, -.020), (1.62, 0)],
    leave=[(1.76, z3), (1.86, EV(-.050, .010, -.050)), (1.98, EV(-.11, .02, -.24))],
    away=[(0, 0), (.02, 0), (.26, 1), (2.36, 1), (2.76, 0)], open=[(0, 0), (.07, .75), (.20, .4), (.30, 0), (2.36, 0), (2.56, .6), (2.78, 0)],
    pinch=[(.30, .45), (.46, .45), (.58, 0)], flat=[(1.22, 0), (1.42, .55), (1.68, .55), (1.80, 0)], finger=[(0, 0), (.12, 1), (2.52, 1), (2.80, 0)])
def reload_tactical(f):
    t = f / 30; k = TAC; e = curve(k['rot'], t); w = T4(WP + curve(k['gun'], t)); w[:3, :3] = np.array(Quaternion(e.tolist()).to_matrix()) @ tf(z3, WR)[:3, :3] if np.linalg.norm(e) > 1e-6 else tf(z3, WR)[:3, :3]
    seat = MB + AX * one(k['seat'], t); v = float(np.clip((t - .84) / .20, 0, 1)); v = v * v * (3 - 2 * v)      # the corner of the L goes from the used magazine's path to the fresh one's
    corner = (LB + curve(k['at'], t)) * (1 - v) + (seat - AX * .004 * one(k['flat'], t)) * v + curve(k['leave'], t) + curve(k['over'], t); LOW = AX * .008; M = w @ T4(corner - LOW) @ R4(EN, QN * one(k['turn'], t)) @ T4(-LB)
    u = one(k['away'], t); op = one(k['open'], t); pi, fl = one(k['pinch'], t), one(k['flat'], t); L = {g: [a + (b - a) * (pi if g in ('thumb', 'index') else fl) for a, b in zip(PL[g], OPENP[g])] for g in FING}
    swing = w[:3, :3] @ np.array([-.030, .004, -.012]) * 4 * u * (1 - u)
    old = w if t < .60 else M @ T4(LOW); new = None if t < .24 else mix(M @ LM, w @ T4(seat - MB), float(np.clip((t - .90) / .18, 0, 1)))
    if t > 2.02: old = new = None                            # put away; from here the one in the grip is the pistol's own again
    if .60 <= t < .68: old = w @ T4(curve(k['at'], t))
    return dict(w=w, hl=T4(swing) @ mix(w @ GS, M @ GL, u), pl=blend((PS, (1 - u) * (1 - op)), (L, u * (1 - op)), (OPENP, op + 1e-6)), pr={**PR, 'index': [a + (b - a) * one(k['finger'], t) for a, b in zip(PR['index'], PI)]}, mag=old, mag2=new)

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
