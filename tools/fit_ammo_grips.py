"""Fits the hands for handling ammunition and saves tools/hands_source/ammo_grips.npz. Run by:  FIT=1 python3 tools/build_hands.py  (FIT=ammo does only these)
 wrap   left hand round the upper magazine: web on its back, thumb on one side, fingers on the other, front left open for the next round
 pinch  right hand on a round: thumb pad on top of the case, index finger beside it, ready to push it back under the feed lips
 rack   left hand level across the slide from the side, wrist straight: palm over the rear serrations, fingers down the right side, thumb nearest the player
"""
exec(open(ROOT + 'tools/fit_tools.py').read())
import time; T0 = time.time(); FM = field(mv, mf)
on = lambda s, t, w=0: wp(PS_.MAG_O[0] + s * math.cos(PS_.MAG_T) + t * math.sin(PS_.MAG_T), PS_.MAG_O[1] + t * math.cos(PS_.MAG_T) - s * math.sin(PS_.MAG_T), w)
BK = unit(on(1, 0) - on(0, 0)); X_ = np.array([1., 0, 0])                                  # towards the back of the magazine
def start(f, c, side, point, at):
    f = unit(f); c = np.asarray(c, float); c = unit(c - f * f.dot(c)); q = np.cross(f, c) if side == 'R' else np.cross(c, f); m = np.eye(4); m[:3, :3] = np.array([f, q, c]).T; m[:3, 3] = point - m[:3, :3] @ np.array(at); return m
SAVE = {}
def keep(n, r): SAVE['G' + n] = r[0]; SAVE['P' + n] = [r[1][g] for g in FING]
# ---- wrap
def wrap(m, pose, X, J, F):
    t, i = J['thumb'], J['index']; c = dict(web=.05 * mm(ap(m, (.074, .024, .017)), on(30, 44, 4)) ** 2, thumb=.04 * mm(ap(m @ X['thumb3'], padof('thumb')), on(-12, 40, 22)) ** 2, index=.03 * mm(ap(m @ X['index3'], padof('index')), on(-20, 50, -22)) ** 2)
    tip = np.concatenate([j[1:] for j in J.values()]); c['front open'] = 2 * (np.maximum(0, (tip - on(-33, 0)) @ -BK * 1000 - 8) ** 2).mean() * .1; c['below lips'] = .4 * (np.maximum(0, (tip - on(0, 34)) @ AX * 1000) ** 2).mean(); return c
keep('W', fit('wrap', FM, start(-BK * .95 + X_ * .15, X_, 'L', on(10, 70, -24), (.075, 0, .012)), {**{g: [0, 18, 28, 14] for g in FING[1:]}, 'thumb': [5, -5, 0, 0]}, wrap, touch=dict(index=1, middle=1, ring=1, pinky=.6), palm=.4))
# ---- pinch
R0 = on(-4, PS_.slot(0)); top = R0 + AX * .0049; low = on(-24, PS_.slot(0)); NOSE = on(-40, PS_.slot(0))
def pinch(m, pose, X, J, F):
    c = dict(thumb=.10 * mm(ap(m @ X['thumb3'], padof('thumb')), top + BK * .004) ** 2, index=.06 * mm(ap(m @ X['index3'], padof('index')), on(-36, PS_.slot(0), -8)) ** 2)
    t = J['thumb']; c['flat'] = 25 * (1 - unit(t[3] - t[2]).dot(unit(BK + X_ * -.35 - AX * .15))); f = m[:3, 0]; c['wrist'] = 30 * (1 - f.dot(unit(BK * .55 - X_ * .75 - AX * .1))); c['others'] = .02 * sum((pose[g][1] - 45) ** 2 + (pose[g][2] - 55) ** 2 for g in ('middle', 'ring', 'pinky')) / 6; return c
keep('N', fit('pinch', FM, start(BK * .55 - X_ * .75, -X_ * .3 - AX * .3 + BK * .6, 'R', R0, (.085, .045, .035)), {'thumb': [0, 5, 5, 5], 'index': [0, 30, 35, 20], **{g: [0, 45, 55, 30] for g in FING[2:]}}, pinch, touch={}, palm=0))
# ---- rack (after the owner's own video)
TOP = wp(372, 82, 0); RH = skin_hand(PR, GR); T_ = HT[:, ::-1] if np.einsum('ij,ij->', RH[HT[:, 0]] - RH.mean(0), np.cross(RH[HT[:, 1]] - RH[HT[:, 0]], RH[HT[:, 2]] - RH[HT[:, 0]])) < 0 else HT
FG = field(gv, gf); FG = np.minimum(FG, np.minimum(field(RH, T_), field(RH + [0, .037, 0], T_)))      # the slide carries the hand back over the firing hand, so it has to clear that at both ends
LEVEL = unit((.93, .10, .24)); OVER = unit((.22, .05, -.97))
def rack(m, pose, X, J, F):
    c = dict(at=.03 * mm(ap(m, (.060, .000, .022)), TOP) ** 2, across=160 * (1 - m[:3, 0].dot(LEVEL)), over=60 * (1 - m[:3, 2].dot(OVER))); t = J['thumb']; c['thumb'] = .01 * mm(ap(m @ X['thumb3'], padof('thumb')), wp(396, 58, 12)) ** 2
    c['down'] = 25 * sum(1 - unit(J[g][3] - J[g][2]).dot(unit((-.10, 0, -1))) for g in FING[1:]) / 4; return c
keep('O', fit('rack', FG, start(LEVEL, OVER, 'L', TOP, (.060, .000, .024)), {**{g: [0, 45, 40, 15] for g in FING[1:]}, 'thumb': [10, 0, 0, 0]}, rack, touch=dict(index=1, middle=1, ring=1, pinky=.6), palm=.6))
np.savez(SRC + 'ammo_grips.npz', **SAVE); print('ammo grips fitted in', round(time.time() - T0), 's')
