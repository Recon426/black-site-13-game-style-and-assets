# The reference sheet's hand poses, run by build_hands.py when ARMS is set (arms only, no pistol).
def hm(s, f, c, at):                          # f: where the fingers point, c: where the palm faces
    f = unit(f); c = np.asarray(c, float); c = unit(c - f * f.dot(c)); m = np.eye(4); m[:3, :3] = np.array([f, np.cross(c, f) * (-1 if s == 'R' else 1), c]).T; m[:3, 3] = at; return m
def pose_(th, i, m, r, p): return dict(zip(FING, (th, i, m, r, p)))
FIST = pose_([-14, 22, 38, 42], [2, 62, 66, 34], [0, 62, 62, 34], [-2, 64, 66, 34], [-4, 66, 68, 36]); OPEN_ = pose_([10, -8, -10, -10], [5, -20, -22, -12], [0, -20, -24, -14], [-3, -20, -22, -14], [-7, -18, -20, -12])
HANDS = {  # fingers, then for the right hand: wrist, finger direction, palm direction (x is mirrored for the left)
    'relaxed': (pose_([4, -3, -4, -4], [2, -8, -9, -5], [0, -7, -8, -5], [-1, -6, -7, -4], [-3, -5, -6, -4]), (.17, .33, -.17), (-.12, 1, .16), (-.45, 0, -1)),
    'partly_closed': (pose_([0, 6, 10, 10], [1, 16, 22, 12], [0, 18, 24, 12], [-1, 20, 24, 12], [-2, 22, 24, 12]), (.16, .34, -.16), (-.15, 1, .20), (-.7, 0, -1)),
    'grasp': (pose_([-8, 10, 18, 18], [2, 32, 40, 20], [0, 34, 40, 20], [-1, 36, 40, 20], [-3, 38, 40, 20]), (.14, .37, -.13), (-.15, 1, .28), (-1, 0, -.35)),
    'reach': (pose_([8, -6, -8, -8], [5, -17, -18, -10], [0, -15, -18, -10], [-3, -14, -16, -10], [-7, -12, -14, -8]), (.11, .50, -.10), (-.05, 1, .12), (-.35, 0, -1)),
    'push': (OPEN_, (.14, .45, -.15), (-.08, .22, 1), (-.05, 1, -.2)),
    'fist': (FIST, (.14, .36, -.13), (-.18, 1, .30), (-.55, 0, -1)),
    'point': ({**FIST, 'index': [2, -20, -22, -12], 'thumb': [-10, 14, 24, 24]}, (.12, .43, -.11), (-.08, 1, .10), (-.7, 0, -1))}
def hand_pose(name):
    def at(k):
        P, w, f, c = HANDS[k]; return P, {s: hm(s, np.array(f) * [sg, 1, 1], np.array(c) * [sg, 1, 1], np.array(w) * [sg, 1, 1]) for s, sg in (('R', 1), ('L', -1))}
    def fn(i, n=36):
        u = one([(0, 0), (16, 1), (n, 1)], i); (Pa, Ma), (Pb, Mb) = at('relaxed'), at(name); br = math.sin(i / n * 2 * math.pi) * .0012; P = {g: [a * (1 - u) + b * u for a, b in zip(Pa[g], Pb[g])] for g in FING}; far = T4((0, 0, -3)); up_ = T4((0, 0, br))
        return dict(w=far, hl=up_ @ mix(Ma['L'], Mb['L'], u), pl=P, hr=up_ @ mix_r(Ma['R'], Mb['R'], u), pr=P)
    return fn
FLIP = np.diag([1., -1, 1, 1])
def mix_r(a, b, u): return mix(a @ FLIP, b @ FLIP, u) @ FLIP      # the right hand is a mirrored left one
for k_ in HANDS: clip('pose_' + k_, 36, hand_pose(k_))
