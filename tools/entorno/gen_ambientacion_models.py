"""gen_ambientacion_models.py - garrafa de gasolina y botella rota (lo que las Mod Tools no traen).

Escribe en model_export/zm_montecalo/04_props/:
  mc_prop_jerrycan.XMODEL_BIN        garrafa metalica de 20 l, de pie, base en z=0
  mc_prop_bottle_broken.XMODEL_BIN   culo de botella con el borde roto, cuello suelto y cristales
y fusiona en source_data/zm_montecalo_assets.gdt los 3 xmodel (la botella en verde y en marron) y sus
materiales. No genera texturas: usan imagenes nativas de BO3 con un tinte. Sin colision (se pisan).
Todo sale de codigo propio; no copia geometria de Treyarch. Es idempotente.

Uso: & $py tools\\entorno\\gen_ambientacion_models.py
"""
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
from xbin_write import write_xmodel_bin                   # noqa: E402

OUT = os.path.join(REPO, 'model_export', 'zm_montecalo', '04_props')
GDT = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')


class Mesh:
    def __init__(self):
        self.v, self.f = [], []                            # f: (material, [indices], [uvs])

    def grid(self, rows, mat, uvs, close=True):
        """Une anillos de puntos consecutivos con quads (cara hacia fuera si los anillos van CCW hacia +z)."""
        b = len(self.v)
        n = len(rows[0])
        for r in rows:
            self.v += r
        for i in range(len(rows) - 1):
            for j in range(n if close else n - 1):
                k = (j + 1) % n
                q = [b + i * n + j, b + i * n + k, b + (i + 1) * n + k, b + (i + 1) * n + j]
                t = [uvs(i, j), uvs(i, j + 1), uvs(i + 1, j + 1), uvs(i + 1, j)]
                self.f += [(mat, [q[0], q[1], q[2]], [t[0], t[1], t[2]]), (mat, [q[0], q[2], q[3]], [t[0], t[2], t[3]])]

    def fan(self, pts, mat, scale, flip=False):
        b = len(self.v)
        c = tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))
        self.v += [c] + list(pts)
        n = len(pts)
        for j in range(n):
            t = [b, b + 1 + j, b + 1 + (j + 1) % n]
            if flip:
                t = [t[0], t[2], t[1]]
            self.f.append((mat, t, [(self.v[i][0] * scale, self.v[i][1] * scale) for i in t]))

    def tris(self, crease=40.0):
        """Triangulos con normales suavizadas por angulo, en el formato de xbin_write."""
        def area2(t):
            a, b, c = (tuple(round(x, 3) for x in self.v[i]) for i in t)
            u, w = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
            return math.hypot(u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])

        self.f = [f for f in self.f if area2(f[1]) > 1e-3]  # el Linker rechaza el modelo si una normal es 0
        fn, at = [], {}
        for k, (_, t, _) in enumerate(self.f):
            a, b, c = (self.v[i] for i in t)
            u = [b[i] - a[i] for i in range(3)]
            w = [c[i] - a[i] for i in range(3)]
            fn.append((u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]))
            for i in t:
                at.setdefault(tuple(round(x, 3) for x in self.v[i]), []).append(k)
        lim = math.cos(math.radians(crease))
        ln = [math.sqrt(sum(x * x for x in n)) or 1.0 for n in fn]
        out = []
        for k, (m, t, uv) in enumerate(self.f):
            fv = []
            for i, q in zip(t, uv):
                s = [0.0, 0.0, 0.0]
                for o in at[tuple(round(x, 3) for x in self.v[i])]:
                    if sum(a * b for a, b in zip(fn[k], fn[o])) >= lim * ln[k] * ln[o]:
                        s = [a + b for a, b in zip(s, fn[o])]
                d = math.sqrt(sum(x * x for x in s)) or 1.0
                fv.append((i, tuple(x / d for x in s), q))
            out.append((m, fv))
        return out


def rrect(hx, hy, r, z, seg=4):
    """Rectangulo redondeado CCW a altura z."""
    p = []
    for cx, cy, a0 in ((hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90.0 * k / seg)
            p.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    return p


def tube(m, a, b, r, mat, n=8):
    """Tubo recto con tapas entre a y b."""
    d = [b[i] - a[i] for i in range(3)]
    L = math.sqrt(sum(x * x for x in d))
    d = [x / L for x in d]
    h = (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)
    u = [h[1] * d[2] - h[2] * d[1], h[2] * d[0] - h[0] * d[2], h[0] * d[1] - h[1] * d[0]]
    lu = math.sqrt(sum(x * x for x in u))
    u = [x / lu for x in u]
    w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    ring = [[tuple(c[i] + r * (math.cos(t) * u[i] + math.sin(t) * w[i]) for i in range(3))
             for t in (2 * math.pi * k / n for k in range(n))] for c in (a, b)]
    m.grid(ring, mat, lambda i, j: (j / n * .3, i * L / 40))
    m.fan(ring[1], mat, 1 / 40)
    m.fan(ring[0], mat, 1 / 40, flip=True)


def jerrycan():
    m = Mesh()
    prof = [(5.9, 2.1, .3), (6.6, 2.8, .0 + .9), (6.75, 3.0, 2.0), (6.75, 3.0, 14.2), (6.5, 2.85, 15.6), (5.6, 2.3, 16.5)]
    rows = [rrect(hx, hy, min(1.9, hy * .75), z) for hx, hy, z in prof]
    n = len(rows[0])
    per = [0.0]
    for j in range(n):
        per.append(per[-1] + math.dist(rows[2][j], rows[2][(j + 1) % n]))
    m.grid(rows, 0, lambda i, j: (per[j] / 40, prof[i][2] / 40))
    m.fan(rows[-1], 0, 1 / 40)
    m.fan(rows[0], 0, 1 / 40, flip=True)
    for s in (-1, 1):                                       # aspa y marco estampados en las dos caras
        y = s * 3.0
        for a, b in (((-4.4, 3.6), (4.4, 12.8)), ((-4.4, 12.8), (4.4, 3.6)), ((-5.2, 2.8), (5.2, 2.8)), ((-5.2, 13.6), (5.2, 13.6)),
                     ((-5.2, 2.8), (-5.2, 13.6)), ((5.2, 2.8), (5.2, 13.6))):
            tube(m, (a[0], y, a[1]), (b[0], y, b[1]), .38, 0, 6)
    for y in (-1.5, 0.0, 1.5):                              # las tres asas
        tube(m, (-3.4, y, 16.2), (-2.8, y, 18.3), .36, 0, 6)
        tube(m, (-2.8, y, 18.3), (2.0, y, 18.3), .36, 0, 6)
        tube(m, (2.0, y, 18.3), (2.6, y, 16.2), .36, 0, 6)
    tube(m, (4.3, 0, 15.6), (5.7, 0, 18.0), 1.15, 0, 12)    # boca, sin tapon: esta vacia
    tube(m, (5.68, 0, 17.97), (5.72, 0, 18.03), .85, 1, 12)
    return m


def lathe(m, prof, mat, jag=None, n=20, wall=.22, place=lambda p: p):
    """Vidrio torneado con pared (fuera y dentro). jag(j) = altura del ultimo anillo en el sector j."""
    ang = [2 * math.pi * j / n for j in range(n)]
    def ring(r, z, last):
        return [place((r * math.cos(a), r * math.sin(a), jag(j) if last and jag else z)) for j, a in enumerate(ang)]
    out = [ring(r, z, i == len(prof) - 1) for i, (r, z) in enumerate(prof)]
    inn = [ring(max(r - wall, .05), z + (wall if i == 0 else 0), i == len(prof) - 1) for i, (r, z) in enumerate(prof)]
    uv = lambda i, j: (j / n, i / 4)
    m.grid(out, mat, uv)
    m.grid(inn[::-1], mat, uv)
    m.grid([out[-1], inn[-1]], mat, uv)                     # canto roto
    m.grid([inn[0], out[0]], mat, uv)
    return out, inn


def bottle():
    m = Mesh()
    rnd = random.Random(1986)
    hs = [rnd.uniform(3.2, 7.6) if j % 2 else rnd.uniform(2.4, 4.6) for j in range(20)]
    out, inn = lathe(m, [(1.35, 0), (1.55, .35), (1.55, 2.2), (1.55, 5)], 0, jag=lambda j: hs[j])
    m.fan(inn[0], 0, .1)
    m.fan(out[0], 0, .1, flip=True)
    # cuello suelto, tumbado al lado
    a = math.radians(35)
    def lay(p):
        x, y, z = p
        X, Y, Z = z, y, x + .62                             # eje de la botella en horizontal
        return (4.2 + X * math.cos(a) - Y * math.sin(a), -2.6 + X * math.sin(a) + Y * math.cos(a), max(Z, .03))
    ks = [rnd.uniform(-1.4, .5) for _ in range(20)]
    # giro (x,y,z)->(z,y,x) invierte la orientacion: el torno va de la boca al roto para compensarlo
    lathe(m, [(.62, 5.2), (.62, 4.7), (.5, 4.6), (.5, 2.6), (.95, 1.2), (1.35, .2)], 0, jag=lambda j: ks[j], place=lay, wall=.16)
    for k in range(13):                                     # esquirlas curvas por el suelo
        d, t, s, w = rnd.uniform(2.4, 9.5), rnd.uniform(0, 6.28), rnd.uniform(.5, 1.5), rnd.uniform(0, 6.28)
        cx, cy = d * math.cos(t), d * math.sin(t)
        pts = []
        for q in range(rnd.choice((3, 4, 5))):
            g = w + q * 6.28 / 5 + rnd.uniform(-.3, .3)
            pts.append((cx + s * math.cos(g), cy + s * math.sin(g) * .7, rnd.uniform(.08, .5)))
        m.fan(pts, 0, .1)
        m.fan([(x, y, z - .07) for x, y, z in pts], 0, .1, flip=True)
    return m


def mat_block(name, kv):
    return '\t"%s" ( "material.gdf" )\n\t{\n%s\t}\n' % (name, ''.join('\t\t"%s" "%s"\n' % p for p in sorted(kv.items(), key=lambda p: p[0].lower())))


def xm_block(name, fn, mats, skin='', cull='0'):
    kv = {'BulletCollisionLOD': 'None', 'ShadowLOD': 'Auto', 'dropLOD': 'Auto', 'filename': 'zm_montecalo\\\\04_props\\\\' + fn,
          'highLodDist': '0', 'lodPresets': 'custom', 'materials': ''.join(x + '\\r\\n' for x in mats), 'noCastShadow': '0',
          'scale': '1', 'type': 'rigid'}
    if skin:
        kv['skinOverride'] = skin
    return '\t"%s" ( "xmodel.gdf" )\n\t{\n%s\t}\n' % (name, ''.join('\t\t"%s" "%s"\n' % p for p in sorted(kv.items(), key=lambda p: p[0].lower())))


def glass(tint):
    return {'colorMap': '$white_diffuse', 'colorTint': tint, 'cosinePowerMap': '$white_gloss', 'glossRangeMax': '17', 'glossRangeMin': '6',
            'glossSurfaceType': 'glass', 'materialCategory': 'Geometry', 'materialType': 'lit', 'surfaceType': 'glass',
            'template': 'material.template', 'usage': '<not in editor>'}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, m, mats in (('mc_prop_jerrycan', jerrycan(), ['mc_mat_jerrycan', 'metal_charred']), ('mc_prop_bottle_broken', bottle(), ['mc_mat_bottle_green'])):
        t = m.tris()
        write_xmodel_bin(os.path.join(OUT, name + '.XMODEL_BIN'), m.v, t, mats, object_name=name)
        print('[AMBIENTACION] %s: %d verts, %d tris' % (name, len(m.v), len(t)))
    blocks = {
        'mc_mat_jerrycan': mat_block('mc_mat_jerrycan', {
            'colorMap': 'i_t7_metal_paint_rust_brown_c', 'colorTint': '0.62 0.09 0.06 1', 'cosinePowerMap': 'i_t7_metal_paint_rust_brown_g',
            'glossRangeMax': '9', 'glossRangeMin': '3', 'glossSurfaceType': '<custom>', 'materialCategory': 'Geometry', 'materialType': 'lit',
            'surfaceType': 'metalhollow', 'template': 'material.template', 'usage': '<not in editor>'}),
        'mc_mat_bottle_green': mat_block('mc_mat_bottle_green', glass('0.03 0.13 0.045 1')),
        'mc_mat_bottle_brown': mat_block('mc_mat_bottle_brown', glass('0.15 0.055 0.015 1')),
        'mc_prop_jerrycan': xm_block('mc_prop_jerrycan', 'mc_prop_jerrycan.XMODEL_BIN', ['mc_mat_jerrycan', 'metal_charred']),
        'mc_prop_bottle_broken': xm_block('mc_prop_bottle_broken', 'mc_prop_bottle_broken.XMODEL_BIN', ['mc_mat_bottle_green']),
        'mc_prop_bottle_broken_brown': xm_block('mc_prop_bottle_broken_brown', 'mc_prop_bottle_broken.XMODEL_BIN', ['mc_mat_bottle_green'],
                                                skin='mc_mat_bottle_green mc_mat_bottle_brown\\r\\n'),
    }
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    for name, block in blocks.items():
        pat = re.compile(r'\t"%s" \( "\w+\.gdf" \)\n\t\{.*?\n\t\}\n' % re.escape(name), re.S)
        if pat.search(text):
            text = pat.sub(lambda _m: block, text, count=1)
        else:
            i = text.rstrip().rfind('\n}')
            text = text[:i + 1] + block + text[i + 1:]
    if text != raw.replace('\r\n', '\n'):
        open(GDT, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))


if __name__ == '__main__':
    main()
