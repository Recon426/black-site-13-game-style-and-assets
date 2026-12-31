"""Blender mesh helpers shared by the hand, glove and clothing builders."""
import bpy, bmesh
def clean(o, scale=1., relax=True):
    """Removes sliver triangles, in space or in the texture layout; they render as black dots. scale: units per metre."""
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); uv = bm.loops.layers.uv.active; small = 2e-9 * scale * scale
    for _ in range(4):
        es = set()
        for f in bm.faces:
            a, b, c = (l[uv].uv for l in f.loops); d1, d2 = b - a, c - a
            if f.calc_area() < small or abs(d1.x * d2.y - d1.y * d2.x) < 2e-9: es.add(min(f.edges, key=lambda e: e.calc_length()))
        if not es: break
        bmesh.ops.collapse(bm, edges=list(es), uvs=True); bmesh.ops.dissolve_degenerate(bm, dist=1e-6 * scale, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(2 if relax else 0):          # folded triangles: relax the spot until its normals agree
        bm.normal_update(); vs = {v for f in bm.faces for v in f.verts if min(a.normal.dot(b.normal) for a in f.verts for b in f.verts) < .1}
        if not vs: break
        vs |= {e.other_vert(v) for v in list(vs) for e in v.link_edges}; bmesh.ops.smooth_vert(bm, verts=list(vs), factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(o.data); bm.free()
