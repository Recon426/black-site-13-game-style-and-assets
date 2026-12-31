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

# 2 and 3. Magazine empty, slide locked back. After the owner's own video the left hand opens under the grip, takes the empty magazine down
# to the belt while the pistol comes back to the middle, and only then brings up the fresh one. BELT_TIME is what that adds before the fresh one.
BELT_TIME = 1.5
def reload_empty(f, k):
    t = f / 30; w, h, o = reload_pose(t, k)
    return dict(o, mag=h if t < 1.1 else w @ T4((0, -.3, -1.5)), mag2=None if t < 1.1 else (w if t >= k['in'] else h), slide=one([(0, SLIDE_LOCK), (k['snap'], SLIDE_LOCK), (k['snap'] + .05, 0)], t))
def put_away_first(k, start):
    """Puts the shared first half in front of a reload whose fresh magazine leaves the belt at `start` seconds."""
    WAIT, WR_ = np.array([.004, -.030, -.004]), np.array([5, 5, 14])
    first = dict(gun=[(0, z3), (.10, (.006, -.01, .015)), (.32, Q), (.46, Q + (0, 0, .004)), (.56, Q + (.002, 0, .012)), (.74, Q + (0, 0, .008)), (1.02, WAIT), (1.24, WAIT + (0, 0, -.003)), (1.42, WAIT)],
        rot=[(0, z3), (.10, (6, 4, 6)), (.32, QR), (.46, QR + (2, 1, 1)), (.56, QR + (4, 2, 2)), (.74, QR + (2, 1, 2)), (1.02, WR_), (1.24, WR_ + (.8, 0, .5)), (1.42, WR_)],
        hold=[(0, z3), (.42, z3), (.52, (0, 0, -.022)), (.64, (0, 0, -.085)), (.72, (-.006, 0, -.128)), (.82, (-.055, .010, -.190)), (1.00, FAR)], tip=[(.70, 0), (.84, 10), (1.00, 30)],
        away=[(0, 0), (.02, 0), (.30, 1)], push=[(0, .058), (.34, .058), (.48, 0)], open=[(0, 0), (.07, .75), (.20, .9), (.38, .9), (.50, 0)], thumb=[(0, 0)], finger=[(0, 0), (.12, 1)])
    out = {a: k[a] + BELT_TIME for a in ('snap', 'in')}
    for a, keys in k.items():
        if a not in out: out[a] = first[a] + [(t + BELT_TIME, v) for t, v in keys if t >= start]
    return out
Q, QR = np.array([.045, -.065, .092]), np.array([40, 22, 42])
SPEED = put_away_first(dict(snap=.96, **{'in': .82},
    gun=[(0, z3), (.10, (.006, -.01, .015)), (.33, Q), (.62, Q + (0, 0, .006)), (.78, Q + (0, 0, .002)), (.86, Q + (-.004, 0, .014)), (.98, Q * .55), (1.14, z3), (1.4, z3)],
    rot=[(0, z3), (.10, (6, 4, 6)), (.33, QR), (.62, QR + (3, 2, 2)), (.78, QR + (2, 2, 1)), (.86, QR + (5, 2, -2)), (.98, QR * .5), (1.14, z3), (1.4, z3)],
    hold=[(.26, FAR), (.52, (-.11, .02, -.19)), (.645, (-.040, .008, -.142)), (.71, (-.001, 0, -.112)), (.75, (0, 0, -.075)), (.82, z3), (.90, z3)],
    tip=[(.26, 30), (.62, 7), (.74, 0), (1, 0)], away=[(0, 0), (.02, 0), (.25, 1), (.90, 1), (1.16, 0)], push=[(.80, 0), (.90, .012), (1.0, .018)],
    open=[(0, 0), (.07, .75), (.16, .5), (.26, 0), (.82, 0), (.95, .6), (1.16, 0)], finger=[(0, 0), (.12, 1), (1.0, 1), (1.2, 0)]), .26)
E3, ER = np.array([.060, -.070, .112]), np.array([50, 24, 50])
STOP = put_away_first(dict(snap=1.14, **{'in': .88},
    gun=[(0, z3), (.09, (.006, -.01, .015)), (.25, Q), (.46, E3), (.70, E3 + (0, 0, .004)), (.84, E3 + (0, 0, 0)), (.92, E3 + (-.004, 0, .014)), (.99, Q + (-.004, 0, -.030)), (1.08, Q + (-.010, 0, -.040)), (1.17, Q * .8 + (-.006, 0, -.042)), (1.25, Q * .3 + (0, 0, -.018)), (1.36, z3), (1.7, z3)],
    rot=[(0, z3), (.09, (6, 4, 6)), (.25, QR), (.46, ER), (.70, ER + (2, 2, 2)), (.84, ER + (1, 2, 0)), (.92, ER + (5, 2, -2)), (.99, QR + (5, 1, 2)), (1.08, QR + (4, 0, 0)), (1.17, QR * .85), (1.25, QR * .3), (1.36, z3), (1.7, z3)],
    hold=[(.28, FAR), (.56, (-.12, .02, -.20)), (.695, (-.042, .008, -.144)), (.76, (-.001, 0, -.112)), (.80, (0, 0, -.078)), (.88, z3), (1.0, z3)],
    tip=[(.28, 30), (.68, 7), (.79, 0), (1, 0)], away=[(0, 0), (.02, 0), (.24, 1), (.97, 1), (1.24, 0)], push=[(.86, 0), (.96, .012), (1.06, .018)],
    open=[(0, 0), (.07, .75), (.16, .5), (.28, 0), (.88, 0), (1.02, .6), (1.24, 0)], thumb=[(.98, 0), (1.10, 1), (1.18, 1), (1.32, 0)], finger=[(0, 0), (.12, 1), (1.2, 1), (1.4, 0)]), .28)


# 4. Looking at the magazine: it comes out, turns its numbered back to the eyes, and goes in again.
X_ = np.array([1., 0, 0]); BK = unit(np.cross(AX, X_)); BK = BK if BK[1] < 0 else -BK                       # towards the back of the magazine
on_mag = lambda s: wp(PS_.MAG_O[0] + s * math.cos(PS_.MAG_T) + PS_.slot(0) * math.sin(PS_.MAG_T), PS_.MAG_O[1] + PS_.slot(0) * math.cos(PS_.MAG_T) - s * math.sin(PS_.MAG_T))
aim = lambda up, front, at: (lambda R: T4(at) @ np.block([[R, np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]]) @ T4(-MB))(_frame(up, front) @ _frame(AX, -BK).T)      # places a magazine by its axis and its front
CHK = dict(
    gun=[(0, z3), (.10, (.006, -.01, .015)), (.32, Q), (.50, Q + (0, 0, .004)), (.86, (.095, -.050, -.020)), (1.95, (.095, -.050, -.024)), (2.22, Q), (2.42, Q + (0, 0, 0)), (2.50, Q + (-.004, 0, .014)), (2.66, Q * .5), (2.90, z3), (3.2, z3)],
    rot=[(0, z3), (.10, (6, 4, 6)), (.32, QR), (.50, QR), (.86, (22, 16, 22)), (1.95, (22, 16, 21)), (2.22, QR), (2.42, QR + (2, 2, 1)), (2.50, QR + (5, 2, -2)), (2.66, QR * .5), (2.90, z3), (3.2, z3)],
    out=[(.34, 0), (.42, .035), (.56, .125), (2.18, .125), (2.30, .070), (2.42, 0)], show=[(.50, 0), (.90, 1), (1.84, 1), (2.22, 0)],
    away=[(0, 0), (.02, 0), (.28, 1), (2.56, 1), (2.84, 0)], push=[(2.40, 0), (2.50, .012), (2.62, .018)], open=[(0, 0), (.07, .75), (.18, .5), (.28, 0), (2.44, 0), (2.62, .6), (2.84, 0)], finger=[(0, 0), (.12, 1), (2.6, 1), (2.86, 0)])
def smooth(v): v = float(np.clip(v, 0, 1)); return v * v * (3 - 2 * v)
def mag_check(f):
    t = f / 30; k = CHK; w = tf(WP + curve(k['gun'], t), WR + curve(k['rot'], t)); a = t * 2.6
    face = aim((-.07, -.16, .98), (-.03, .98, .16), (-.010 + .001 * math.sin(a), .165, -.100 + .0015 * math.sin(a * 1.3)))
    m = mix(w @ SL((0, 0, -one(k['out'], t))), face, one(k['show'], t)); u = one(k['away'], t); op = one(k['open'], t); grab = m @ SL((0, 0, -one(k['push'], t))) @ GM
    return dict(w=w, mag=m, hl=T4(w[:3, :3] @ np.array([-.030, .004, -.012]) * 4 * u * (1 - u)) @ mix(w @ GS, grab, u), pl=blend((PS, (1 - u) * (1 - op)), (PM, u * (1 - op)), (OPENP, op + 1e-6)), pr={**PR, 'index': [a + (b - a) * one(k['finger'], t) for a, b in zip(PR['index'], PI)]})

# 5. Pressing loose rounds into a magazine, after the owner's own recording: left hand wrapped round it with the open end up and its front to
# the right; the right thumb lays a round on top, presses it down and slides it back under the feed lips.
LOADM = aim((.06, -.60, .80), (1, .10, .02), (-.022, .262, -.176)); HOLST = tf(WP + (.12, -.16, -.42), WR + (-55, 0, -10)); BELT = T4((-.16, -.10, -.34)); POCKET = T4((.13, -.12, -.26))
SEATED = LOADM @ GN; RELAX = {g: [a + (b - a) * .5 for a, b in zip(PN[g], OPENP[g])] for g in FING}
def loading(t, press=0): return T4((.0015 * math.sin(t * 5), 0, .001 * math.sin(t * 7))) @ LOADM @ T4(AX * -.005 * press)
def load_in(f):
    t = f / 30; d = smooth(t / .42); w = mix(tf(WP, WR), HOLST, d); u = smooth(t / .22); r = smooth((t - .34) / .46); m = mix(BELT @ LOADM, loading(0), r)
    hl = mix(w @ GS, BELT @ LOADM @ GW, smooth(t / .36)) if t < .36 else m @ GW; k = smooth((t - .44) / .2)
    return dict(w=w, hl=hl, pl=blend((PS, 1 - u), (OPENP, u * (1 - r) + 1e-6), (PW, u * r)), mag2=m if t >= .34 else None, hr=mix(w @ GR, POCKET @ SEATED, k), pr=blend((PR, 1 - k), (PN, k + 1e-6)))
LR = dict(off=[(.30, -BK * .030 + AX * .013), (.36, -BK * .027 + AX * .010), (.50, -BK * .022 + AX * .0015), (.74, z3), (1, z3)], tilt=[(.30, 16), (.40, 12), (.52, 2), (.60, 0)])
def load_round(f):
    t = f / 30; press = one([(.34, 0), (.50, 1), (.74, .7), (.84, 0)], t); m = loading(0, press); o = curve(LR['off'], t)
    r = T4(o) @ about(on_mag(-4), X_, one(LR['tilt'], t)); lag = -BK * .009 * smooth((t - .52) / .2)                       # the thumb finishes the push, so the hand stops short
    came = smooth(t / .30); hand = mix(POCKET @ SEATED, m @ r @ GN, came) if t < .30 else m @ T4(lag) @ r @ GN; gone = smooth((t - .78) / .20)
    if gone > 0: hand = T4(np.array([0, -.01, .03]) * 4 * gone * (1 - gone)) @ mix(m @ T4(lag) @ GN, POCKET @ SEATED, gone)
    loose = mix(POCKET @ LOADM, m @ r, came) if t < .30 else m @ r; op = one([(.50, 0), (.72, 1), (.86, 1), (.98, 0)], t)
    return dict(w=HOLST, hl=m @ GW, pl=PW, mag2=m, hr=hand, pr={g: [a + (b - a) * op * (0 if g == 'thumb' else 1) for a, b in zip(PN[g], RELAX[g])] for g in FING}, loose=loose, stack=one([(.36, 0), (.50, .95), (.60, 1), (1, 1)], t))
def load_next(f):                                         # puts the full magazine away and brings up another; the game changes the count half way
    t = f / 30; d = smooth(t / .38) if t < .45 else 1 - smooth((t - .50) / .38); m = mix(loading(0), BELT @ LOADM, d); return dict(w=HOLST, hl=m @ GW, pl=PW, mag2=m, hr=POCKET @ SEATED, pr=PN)
def load_out(f):
    t = f / 30; d = smooth(t / .36); m = mix(loading(0), BELT @ LOADM, d); w = mix(HOLST, tf(WP, WR), smooth((t - .24) / .46)); k = smooth(t / .22); b = smooth((t - .40) / .46)
    return dict(w=w, hl=m @ GW if t < .40 else mix(BELT @ LOADM @ GW, w @ GS, b), pl=blend((PW, 1 - k), (OPENP, k * (1 - b) + 1e-6), (PS, b)), mag2=m if t < .38 else None, hr=mix(POCKET @ SEATED, w @ GR, k), pr=blend((PN, 1 - k), (PR, k + 1e-6)))

# 6. Racking the slide, after the owner's own video: the left hand lets go, comes up on the left and lies level across the slide, thumb nearest
# the player; it pulls straight back, lets the slide go, then opens and circles down the left side into the two-handed hold.
KQ, KR = np.array([.004, -.040, .034]), np.array([5, 2, 7])
RCK = dict(gun=[(0, z3), (.34, KQ), (.54, KQ), (.70, KQ + (.012, -.022, .012)), (.79, KQ + (.012, -.024, .012)), (.86, KQ + (.003, .002, .002)), (1.02, KQ), (1.40, z3), (1.6, z3)],
    rot=[(0, z3), (.34, KR), (.54, KR), (.70, KR + (3, 3, 2)), (.79, KR + (3, 3, 2)), (.86, KR + (-3, 0, 0)), (1.02, KR), (1.40, z3), (1.6, z3)],
    on=[(0, 0), (.03, 0), (.36, 1), (.86, 1), (1.24, 0)], slide=[(.54, 0), (.70, .037), (.785, .037), (.825, 0)], follow=[(.54, 0), (.70, .037), (.785, .037), (.92, .046), (1.2, .02)],
    off=[(0, z3), (.12, (-.075, -.015, -.010)), (.25, (-.080, -.010, .060)), (.36, (-.014, 0, .032)), (.44, z3), (.79, z3), (.90, (-.022, 0, .026)), (1.02, (-.080, 0, .012)), (1.16, (-.085, .005, -.015)), (1.28, (-.045, .005, -.010)), (1.42, z3)],
    open=[(0, 0), (.08, .7), (.26, .55), (.44, 0), (.785, 0), (.86, .5), (1.05, .9), (1.24, .7), (1.44, 0)], finger=[(0, 0), (.12, 1), (1.30, 1), (1.50, 0)])
def rack(f):
    t = f / 30; k = RCK; w = tf(WP + curve(k['gun'], t), WR + curve(k['rot'], t)); u = one(k['on'], t); op = one(k['open'], t)
    return dict(w=w, out=1, slide=one(k['slide'], t), hl=w @ T4(curve(k['off'], t)) @ mix(GS, T4((0, -one(k['follow'], t), 0)) @ GO, u), pl=blend((PS, (1 - u) * (1 - op)), (PO, u * (1 - op)), (OPENP, op + 1e-6)), pr={**PR, 'index': [a + (b - a) * one(k['finger'], t) for a, b in zip(PR['index'], PI)]})
def dry(f, n=8):
    k = [0, .5, 1, .9, .6, .3, .1, 0, 0][f]; return both(np.array([0, 0, -.0012]) * k, np.array([-.35, .1, 0]) * k, trig=-14 * k, pr={**PR, 'index': [PR['index'][0]] + [a + 14 * k * c for a, c in zip(PR['index'][1:], (.15, .35, .2))]})

for name, n, fn in [('idle', 90, idle), ('walk', 30, walk), ('sprint', 20, sprint), ('draw', 16, draw), ('fire', 10, fire), ('reload_tactical', 88, reload_tactical), ('reload_speed', 87, lambda f: reload_empty(f, SPEED)), ('reload_slide_stop', 96, lambda f: reload_empty(f, STOP)),
                    ('mag_check', 88, mag_check), ('load_in', 25, load_in), ('load_round', 30, load_round), ('load_next', 28, load_next), ('load_out', 27, load_out), ('rack', 46, rack), ('dry', 8, dry)]:
    clip(name, n, fn)
