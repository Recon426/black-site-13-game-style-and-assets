"""Give every model and decal the game uses a full PBR set: colour, normal, ambient occlusion, roughness, metalness.

    python3 tools/build_pbr.py            # everything that is not done yet
    python3 tools/build_pbr.py ghoul bed  # only names that contain these words

Where the artist's own maps exist (assets/materials, Poly Haven *_arm) they are connected. Where a model came with colour only,
the missing maps are worked out here: occlusion is baked from the model's shape with Blender, roughness and metalness are painted
per kind of surface found in the colour map, and relief comes from the colour map's fine detail.
Finished materials are marked, so running it again changes nothing. To redo one, restore its file from git first.
Needs bpy, numpy, scipy and pillow. The hands and pistol are made by build_hands.py and build_pistol.py instead.
"""
import io, json, os, pathlib, struct, sys, tempfile
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter as blur, distance_transform_edt, binary_erosion

A = pathlib.Path(__file__).resolve().parent.parent / 'assets'
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
mix = lambda a, b, t: a + (b - a) * t


# ---------------------------------------------------------------- glb files
class Glb:
    def __init__(s, p):
        b = p.read_bytes(); n = struct.unpack('<I', b[12:16])[0]; s.p = p; s.j = json.loads(b[20:20 + n]); s.b = b[28 + n:]; s.new = {}
    def view(s, i): v = s.j['bufferViews'][i]; o = v.get('byteOffset', 0); return s.b[o:o + v['byteLength']]
    def image(s, tex, size=None, mode='RGB'):
        im = Image.open(io.BytesIO(s.view(s.j['images'][s.j['textures'][tex['index']]['source']]['bufferView']))).convert(mode)
        return np.asarray(im.resize((size, size), Image.LANCZOS) if size else im).astype(np.float32) / 255
    def add(s, name, a):
        f = io.BytesIO(); Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(f, 'JPEG', quality=94, subsampling=0)
        j = s.j; j.setdefault('images', []).append(dict(name=name, mimeType='image/jpeg', _data=f.getvalue())); j.setdefault('samplers', [{'magFilter': 9729, 'minFilter': 9987}])
        j.setdefault('textures', []).append(dict(sampler=0, source=len(j['images']) - 1)); return dict(index=len(j['textures']) - 1)
    def save(s):
        j = s.j; tx = []
        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k.endswith('Texture') and isinstance(v, dict): tx.append(v)
                    else: walk(v)
            elif isinstance(o, list): [walk(v) for v in o]
        walk(j['materials']); T = sorted({t['index'] for t in tx}); tm = {t: i for i, t in enumerate(T)}
        for t in tx: t['index'] = tm[t['index']] if not t.get('_') else t['index']
        tex = [j['textures'][t] for t in T]; I = sorted({t['source'] for t in tex}); im = {t: i for i, t in enumerate(I)}; imgs = [j['images'][i] for i in I]
        for i, t in enumerate(tex): tex[i] = dict(t, source=im[t['source']])
        out = bytearray(); views = []
        def put(data, v):
            out.extend(b'\0' * (-len(out) % 4)); views.append(dict({k: x for k, x in v.items() if k not in ('byteOffset', 'byteLength', 'buffer')}, buffer=0, byteOffset=len(out), byteLength=len(data))); out.extend(data); return len(views) - 1
        vm = {}
        for a in j['accessors']:
            if 'bufferView' in a:
                i = a['bufferView']
                if i not in vm: vm[i] = put(s.view(i), j['bufferViews'][i])
                a['bufferView'] = vm[i]
        for i, m in enumerate(imgs):
            m = dict(m); d = m.pop('_data', None) or s.view(m['bufferView']); m['bufferView'] = put(d, {}); imgs[i] = m
        out.extend(b'\0' * (-len(out) % 4)); j.update(textures=tex, images=imgs, bufferViews=views, buffers=[dict(byteLength=len(out))])
        h = json.dumps(j, separators=(',', ':')).encode(); h += b' ' * (-len(h) % 4)
        s.p.write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(h) + len(out)) + struct.pack('<I4s', len(h), b'JSON') + h + struct.pack('<I4s', len(out), b'BIN\0') + bytes(out))


# ---------------------------------------------------------------- making maps
def bake(path, size=1024, reach=.35):
    """Occlusion from the model's own shape, one picture per material."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=str(path)); sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48; sc.world = bpy.data.worlds.new('w')
    for o in [o for o in bpy.data.objects if o.type == 'MESH' and not o.material_slots]: bpy.data.objects.remove(o)      # helper shapes the importer adds for bones
    O = [o for o in bpy.data.objects if o.type == 'MESH']; P = np.array([o.matrix_world @ v.co for o in O for v in o.data.vertices]); sc.world.light_settings.distance = reach * float(np.ptp(P, 0).max()) / 2
    pic = {}
    for m in {s.material for o in O for s in o.material_slots}:
        i = bpy.data.images.new(m.name, size, size); i.generated_color = (1, 1, 1, 1); n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = i; m.node_tree.nodes.active = n; pic[m.name] = i
    for o in O:
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.bake(type='AO', margin=12, use_clear=False)
    return {k: blur(np.array(i.pixels[:]).reshape(size, size, 4)[::-1, :, 0], .8) for k, i in pic.items()}

def relief(h, k):
    """Normal map (green up) from a height map; k is steepness."""
    gx = np.roll(h, -1, 1) - np.roll(h, 1, 1); gy = np.roll(h, 1, 0) - np.roll(h, -1, 0); n = np.stack([-gx * k, -gy * k, np.ones_like(h)], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5

def crease(n):
    """Hollows of a normal map: 1 on open surface, lower in grooves."""
    x, y = n[..., 0] * 2 - 1, n[..., 1] * 2 - 1; d = np.gradient(x, axis=1) - np.gradient(y, axis=0); return np.clip(1 - 2.2 * np.clip(blur(d, 1.5), 0, None), .45, 1)      # surface turning towards itself

flipg = lambda n: np.stack([n[..., 0], 1 - n[..., 1], n[..., 2]], -1)
def look(c):
    """Colour picked apart: lightness, colourfulness, hue 0-1, fine detail (-1 to 1)."""
    hsv = np.asarray(Image.fromarray((c * 255).astype(np.uint8)).convert('HSV')).astype(np.float32) / 255; l = c @ np.array([.3, .59, .11], np.float32); return l, hsv[..., 1], hsv[..., 0], l - blur(l, 6)
def noise(shape, s, seed=1): a = blur(np.random.default_rng(seed).standard_normal(shape), s, mode='wrap'); return a / a.std()
def orm(ao, r, m, wear=.05): r = np.broadcast_to(r, ao.shape) + noise(ao.shape, 14) * wear * .6 + noise(ao.shape, 2, 2) * wear * .35; return np.stack([ao, np.clip(r, .06, 1), np.broadcast_to(m, ao.shape)], -1)      # grime makes no surface evenly shiny


# ---------------------------------------------------------------- what each surface is made of. Each gets colour, normal and occlusion; returns new maps
def ghoul(c, n, ao):
    l, s, h, d = look(c); r, g, b = c[..., 0], c[..., 1], c[..., 2]
    star = sm(.004, .035, np.minimum(g, b) - r) * sm(.08, .2, l); star = np.clip(blur(star, 4) * 3.5, 0, 1)      # highlights painted into the skin: light belongs to the engine, not the colour map
    k = 1 - star; w = blur(k, 14) + 1e-3; fill = np.stack([blur(c[..., i] * k, 14) / w for i in range(3)], -1); c = mix(c, fill, star[..., None])
    skin = binary_erosion(blur(c.sum(-1), 1) > .03, iterations=4); c2 = c[tuple(distance_transform_edt(~skin, return_distances=False, return_indices=True))]      # carry the skin past its cut edges, or every seam gets a raised rim
    l, s, h, d = look(c2); hgt = (l - blur(l, 2.5)) * .5 + (blur(l, 1.5) - blur(l, 9)) * 1.3 + noise(l.shape, 1.2) * .004; n = relief(blur(hgt, 1.1), 4.5)
    wet = sm(.28, .5, s) * sm(.02, .10, c2[..., 0] - c2[..., 1]); return dict(c=c, n=n, orm=orm(ao * mix(1, crease(n), .6), mix(.56, .27, wet) + np.clip(-d, 0, .2) * .6, 0., .07))

def bed(c, n, ao):
    H, W = c.shape[:2]; y, x = np.mgrid[0:H, 0:W] / H; l, s, h, d = look(c); cloth = ((x < .6) & (y < .86)) | ((x > .6) & (x < .77) & (y > .67)); base = (x > .775) & (y > .56); black = (x < .5) & (y > .85)
    weave = np.sin(np.arange(W) * np.pi / 1.5)[None] * np.sin(np.arange(H) * np.pi / 1.5)[:, None]; hgt = np.where(cloth, (blur(l, 2) - blur(l, 24)) * 1.4 + weave * .0025, (l - blur(l, 5)) * .25); n = relief(hgt, 9)
    r = np.where(cloth, .92, np.where(base, .75, np.where(black, .7, .34))); return dict(n=n, orm=orm(ao * crease(n), r, np.where(base & (s > .3), .0, 0.), .05))

def control(c, n, ao):
    l, s, h, d = look(c); plate = sm(.30, .22, blur(l, 5)); worn = sm(.07, .16, d) * (1 - plate)
    return dict(orm=orm(ao * crease(n), mix(mix(.46, .40, plate), .3, worn), np.clip(plate * .75 + worn * .7, 0, 1), .07))

def sphere(c, n, ao):
    l, s, h, d = look(c); red = sm(.35, .5, s); dark = sm(.35, .25, blur(l, 2)) * (1 - red); steel = (1 - red) * (1 - dark); n = np.clip(n + (relief(d * steel, 2.5) - [.5, .5, 1]) * steel[..., None], 0, 1)
    return dict(n=n, orm=orm(ao * crease(n), steel * (.36 - d * 1.5) + red * .42 + dark * .72, steel * .9 + dark * .35, .06))

def tank(c, n, ao):
    l, s, h, d = look(c); bs, bl = blur(s, 2), blur(l, 2); warm = (h < .14) | (h > .95); paint = ((h > .35) & (h < .58) & (bs > .18)).astype(float); red = (warm & (bs > .48) & (bl > .45)).astype(float); rust = (warm & (bs > .35) & (bl <= .45)).astype(float); cream = (warm & (bs > .2) & (bs <= .48) & (bl > .45)).astype(float)
    paint, red, rust, cream = (blur(q, 1.2) for q in (paint, red, rust, cream)); t = np.maximum(paint + red + rust + cream, 1e-3); bare = np.clip(1 - t, 0, 1); q = np.maximum(t, 1); sp = sm(.03, .10, -d) * cream
    return dict(orm=orm(ao * crease(n), (paint * .5 + red * .42 + rust * .86 + cream * .55) / q + bare * .42 + sp * .25, np.clip(bare * .85 + rust / q * .15, 0, 1), .07))

def locker(c, n, ao):
    n = flipg(n); l, s, h, d = look(c); red = sm(.55, .75, s); black = sm(.30, .22, blur(l, 3)) * (1 - red) * sm(.3, .2, s); steel = sm(.5, .6, blur(l, 3)) * sm(.15, .08, blur(s, 3)); worn = sm(.05, .12, d) * (1 - red)
    paint = np.clip(1 - black - steel, 0, 1); return dict(n=n, orm=orm(ao * crease(n), paint * mix(.40, .34, red) + black * .6 + steel * .38 - worn * .1, np.clip(steel * .85 + worn * .6, 0, 1), .07))

def keypad(c, n, ao):
    n = flipg(n); H, W = c.shape[:2]; y, x = np.mgrid[0:H, 0:W] / H; l, s, h, d = look(c); lcd = (x > .6) & (y < .115); led = (x > .33) & (x < .57) & (y < .12) & (blur(s, 2) > .4) & (l > .25); keys = (x > .28) & (y > .12)
    e = c * np.where(led, 1., np.where(lcd, .35, 0))[..., None]; return dict(n=n, e=e, orm=orm(ao, np.where(lcd, .1, np.where(led, .15, np.where(keys, .58, .5))), 0., .05))

def inside(c, n, ao):
    n = flipg(n); l, s, h, d = look(c); worn = sm(.03, .08, d); return dict(n=n, orm=orm(ao * crease(n), .5 - worn * .12, worn * .6, .08))

def terminal(c, n, ao, spec):
    n = flipg(n); s = spec.mean(-1); l = look(c)[0]; metal = sm(.45, .58, s) * sm(.95, .88, s); label = sm(.9, .95, s); glass = sm(.22, .16, l) * (c[..., 0] > c[..., 2] * 1.6)      # the maker's own shininess map tells steel from plastic; its metal and roughness maps were blank
    return dict(n=n, orm=orm(ao * crease(n), .52 * (1 - metal - label - glass).clip(0, 1) + metal * .38 + label * .6 + glass * .09, metal, .06))

MADE = {'enemies/thin_zombie/thin_zombie': {'thin_zombie': ghoul}, 'props/medical_lab/hospital_bed/hospital_bed': {'bed': bed}, 'environment/industrial/industrial_control_terminal/industrial_control_terminal': {'control_terminal': control},
        'environment/industrial/industrial_tank_sphere/industrial_tank_sphere': {'tank_sphere': sphere}, 'environment/industrial/pressure_tank_2/pressure_tank_2': {'tank_2.001': tank},
        'props/facility/security_locker/security_locker': {'locker': locker, 'glow': keypad, 'interior': inside}, 'props/facility/crt_terminal/crt_terminal': {'Terminal': terminal}}


def connect_occlusion(p):
    """For the hands: their maps are complete, but Blender leaves occlusion unconnected."""
    g = Glb(pathlib.Path(p))
    for m in g.j['materials']:
        q = m['pbrMetallicRoughness'].get('metallicRoughnessTexture')
        if q: m.setdefault('occlusionTexture', dict(q))
    g.save()


def models(words):
    root = A.parent; used = set()
    import re
    for f in [*root.glob('scenes/*.tscn'), *root.glob('scripts/*.gd')]: used |= set(re.findall(r'res://assets/([^"\n]+\.gl(?:b|tf))"', f.read_text()))
    for u in sorted(used):
        if words and not any(w in u for w in words) or 'player/arms' in u: continue
        p = A / u
        if u.endswith('.gltf'):
            t = p.read_text(); j = json.loads(t); ch = 0
            for m in j['materials']:
                q = m.get('pbrMetallicRoughness', {}).get('metallicRoughnessTexture')
                if q and '_arm' in j['images'][j['textures'][q['index']]['source']]['uri'] and 'occlusionTexture' not in m: m['occlusionTexture'] = dict(q); ch = 1
            if ch: p.write_text(json.dumps(j, indent=1)); print('occlusion connected', u)
            continue
        g = Glb(p); made = MADE.get(u[:-4], {}); ao = None; ch = 0
        for m in g.j['materials']:
            if m.get('extras', {}).get('pbr'): continue
            q = m.setdefault('pbrMetallicRoughness', {}); name = m['name']; src = A / 'materials/metal' / name
            if name in made:
                ao = ao or bake(p); n = g.image(m['normalTexture'], 1024) if 'normalTexture' in m else None; a = [g.image(q['baseColorTexture'], 1024), n, ao[name]]
                if made[name] is terminal: a.append(g.image(m.pop('extensions')['KHR_materials_specular']['specularTexture'], 1024))
                r = made[name](*a)
                if 'c' in r: q['baseColorTexture'] = g.add(name + '_colour', r['c'])
                if 'n' in r: m['normalTexture'] = g.add(name + '_normal_gl', r['n'])
                if 'e' in r: m['emissiveTexture'] = g.add(name + '_emissive', r['e']); m['emissiveFactor'] = [1, 1, 1]
                o = r['orm']
            elif src.is_dir():
                f = lambda k: np.asarray(Image.open(src / f'{name}_{k}.jpg').convert('L')).astype(np.float32) / 255
                o = np.stack([f('ao'), f('roughness'), f('metallic') if (src / f'{name}_metallic.jpg').exists() else 0 * f('ao')], -1)
            elif name == 'lamp':
                M = A / 'materials/metal/paintedmetal009'; f = lambda k: np.asarray(Image.open(M / f'paintedmetal009_{k}.jpg').convert('RGB')).astype(np.float32) / 255
                c, mt = f('albedo'), f('metallic')[..., :1]; l, s, h, d = look(c); rust = blur(sm(.30, .2, l), 1)[..., None]; c = mix(np.array([.74, .74, .69]) + d[..., None] * .8, c, rust); q.pop('baseColorFactor', None)      # enamelled steel with the rust pattern of the project's painted metal
                q['baseColorTexture'] = g.add('lamp_colour', c); m['normalTexture'] = g.add('lamp_normal', f('normal')); o = np.stack([f('ao')[..., 0], mix(np.full(l.shape, .32), f('roughness')[..., 0], rust[..., 0]), mt[..., 0]], -1)
            elif 'metallicRoughnessTexture' in q:
                if 'occlusionTexture' not in m: m['occlusionTexture'] = dict(q['metallicRoughnessTexture']); ch = 1; print('occlusion connected', u, name)
                m['extras'] = dict(m.get('extras', {}), pbr=1); continue
            else: print('!! no maps for', u, name); continue
            t = g.add(name + '_orm', o); q.update(metallicRoughnessTexture=t, metallicFactor=1, roughnessFactor=1); m['occlusionTexture'] = dict(t); m['extras'] = dict(m.get('extras', {}), pbr=1); ch = 1; print('full set', u, name, 'mean AO/rough/metal', o.reshape(-1, 3).mean(0).round(2))
        if ch:
            if 'KHR_materials_specular' not in json.dumps(g.j['materials']) and 'extensionsUsed' in g.j:
                g.j['extensionsUsed'] = [e for e in g.j['extensionsUsed'] if e != 'KHR_materials_specular'] or None
                if not g.j['extensionsUsed']: del g.j['extensionsUsed']
            g.save()


def decals():
    D = A / 'decals'; put = lambda p, a: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(p, optimize=True)
    for d in ('leaks/leaking004', 'leaks/leaking007', 'signs/sign001'):
        b = D / d; k = b.name; r = np.asarray(Image.open(b / f'{k}_roughness.png').convert('L')).astype(np.float32) / 255; put(b / f'{k}_orm.png', np.stack([r * 0 + 1, r, r * 0], -1))
    for k in ('brush010', 'brush022', 'brush035'):      # blood: thick where the splash is wide, wet in the middle, dried at the edge
        a = np.asarray(Image.open(D / f'splatter_white/{k}.png').convert('RGBA')).astype(np.float32)[..., 3] / 255; e = np.clip(distance_transform_edt(a > .5) / 9, 0, 1); h = blur(np.sqrt(e), 1.2) + noise(a.shape, 3) * .02
        put(D / f'splatter_white/{k}_normal.png', relief(h, 1.6)); put(D / f'splatter_white/{k}_orm.png', np.stack([a * 0 + 1, np.clip(.62 - .42 * sm(.1, .8, e) + noise(a.shape, 5) * .03, .1, 1), a * 0], -1))
    im = np.asarray(Image.open(D / 'bullet/bullet_hole.png').convert('RGBA')).astype(np.float32) / 255; H, W = im.shape[:2]; y, x = np.mgrid[0:H, 0:W]; a, l = im[..., 3], im[..., :3].mean(-1); hole = (l < .06) & (a > .9)
    cy, cx = np.argwhere(hole & (np.hypot(x - W * .52, y - H * .48) < W * .3)).mean(0); q = np.hypot(x - cx, y - cy) / (W * .17); h = -1.0 * sm(1.25, .5, q) + .28 * np.exp(-((q - 1.45) / .28) ** 2) + noise(a.shape, 3) * .05 * sm(2.6, 1, q)
    put(D / 'bullet/bullet_hole_normal.png', relief(blur(h, 1.2), 14)); put(D / 'bullet/bullet_hole_orm.png', np.stack([1 - .85 * sm(1.2, .6, q), .9 - .1 * sm(1.2, .8, q), a * 0], -1)); print('decals done')


if __name__ == '__main__':
    w = sys.argv[1:]; models(w)
    if not w or 'decals' in w: decals()
