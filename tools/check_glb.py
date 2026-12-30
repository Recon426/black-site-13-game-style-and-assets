"""Reports triangles and vertices that make a renderer output black or invalid pixels:  python3 tools/check_glb.py file.glb"""
import json, struct, sys
import numpy as np
b = open(sys.argv[1], 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); B = b[28 + n:]
def acc(i):
    a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; c = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
    t = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}[a['componentType']]
    return np.frombuffer(B, t, a['count'] * c, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c).astype(float if a['componentType'] == 5126 else int)
bad = 0
for m in j['meshes']:
    for p in m['primitives']:
        A = p['attributes']; P, N, I = acc(A['POSITION']), acc(A['NORMAL']), acc(p['indices']).reshape(-1, 3); r = {}
        r['zero-area triangles'] = np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1) < 1e-11
        r['bad normals'] = abs(np.linalg.norm(N, axis=1) - 1) > .02
        r['opposed normals in a triangle'] = np.min([(N[I[:, a]] * N[I[:, c]]).sum(1) for a, c in ((0, 1), (1, 2), (0, 2))], 0) < -.6
        if 'TEXCOORD_0' in A:
            U = acc(A['TEXCOORD_0']); e, f = U[I[:, 1]] - U[I[:, 0]], U[I[:, 2]] - U[I[:, 0]]; r['zero-area texture triangles'] = abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) < 1e-11
        if 'TANGENT' in A:
            T = acc(A['TANGENT']); r['bad tangents'] = ~(abs(np.linalg.norm(T[:, :3], axis=1) - 1) < .02) | (abs((T[:, :3] * N).sum(1)) > .98)
            r['opposed tangents in a triangle'] = np.min([(T[I[:, a], :3] * T[I[:, c], :3]).sum(1) for a, c in ((0, 1), (1, 2), (0, 2))], 0) < -.6
        s = {k: int(v.sum()) for k, v in r.items() if v.any()}; bad += sum(s.values()); print(m['name'], len(P), 'vertices', len(I), 'triangles', s or 'clean')
sys.exit(bool(bad))
