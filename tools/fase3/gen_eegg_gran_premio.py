"""
gen_eegg_gran_premio.py  (Easter Egg "Gran Premio de Montecalo", issue #39)
==========================================================================
Genera los modelos, texturas, GDT y entidades de Radiant del Easter Egg. Es idempotente:
se puede ejecutar las veces que haga falta. Posiciones en `eegg_gran_premio_config.json`.

Modelos (`model_export/zm_montecalo/05_entorno/`):
  - `mc_prop_semaforo_off` / `_red` / `_green`: semaforo de salida de 3 focos. Mira a +X y
    el origen es el centro de la placa trasera (se apoya en un mastil o viga).
  - `mc_prop_wallbuy_thundergun`: silueta de tiza (mira a +X) para la pared de los aseos.

Entidades del .map (capa `000_Global/15_Easter_Egg`):
  - 3 `trigger_damage` "eegg_gp_light" + 3 `script_model` "eegg_gp_light_model" (script_int 1..3)
  - silueta (`misc_model`) + `script_struct` "eegg_gp_thundergun" (sitio del arma)
  - `script_struct` "eegg_gp_tube" (fluorescente que chispea)

No necesita Blender. Requiere el .map CERRADO en Radiant.

Uso (en la raiz del repo):
  uv run --with numpy python tools\\fase3\\gen_eegg_gran_premio.py
Opciones: --only-textures (solo .tif), --dry-run (no escribe), --no-bo3 (no toca BO3_ROOT;
sin esta opcion el .map que se edita es el de BO3_ROOT), --map <ruta>.
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
for sub in ('entorno', 'fase2', 'bar_interior'):
    sys.path.insert(0, os.path.join(REPO, 'tools', sub))
import gen_farolas as GF                 # noqa: E402
import gen_bridge as GB                  # noqa: E402

BO3 = GF.BO3
TEX_DIR = GF.TEX_DIR
GDT = GF.GDT
FOLDER = '05_entorno'
MAP_REL = os.path.join('map_source', 'zm', 'zm_montecalo.map')

LAYER = '000_Global/15_Easter_Egg'
LAYER_AFTER = '000_Global/11_Fase3_Extraccion'
B_ENTS = '// === BEGIN_AUTO_MONTECALO_EEGG_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_EEGG_ENTS ==='

MAT_RED = 'mc_mat_semaforo_red'
MAT_GREEN = 'mc_mat_semaforo_green'
MAT_CHALK = 'mc_mat_wallbuy_thundergun'
IMG_RED = 'mc_img_semaforo_red_c'
IMG_GREEN = 'mc_img_semaforo_green_c'
IMG_CHALK = 'mc_img_wallbuy_thundergun_c'

CHALK_W, CHALK_H = 56.0, 28.0
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


# --------------------------------------------------------------------------- modelos
def build_light(mat_lens):
    """Semaforo de salida: placa, carcasa de 34x13 y tres focos con visera."""
    mesh = GF.Mesh(uv_tile=24.0)
    steel, housing, lens = 0, 1, 2
    mesh.box_local((1.0, 0.0, 0.0), *AXES, 6.0, 7.0, 9.0, steel)
    mesh.box_local((7.0, 0.0, 0.0), *AXES, 6.5, 34.0, 13.0, housing)
    for y in (-11.0, 0.0, 11.0):
        mesh.tube((10.2, y, 0.0), (11.0, y, 0.0), 4.5, 4.5, 14, lens, cap0=False)
        # Visera: tres tablillas sobre el foco
        for dy, dz, w in ((0.0, 5.3, 6.0), (-4.2, 3.7, 3.4), (4.2, 3.7, 3.4)):
            mesh.box_local((12.6, y + dy, dz), *AXES, 5.0, w, 0.7, housing)
    return mesh, [GF.MAT_STEEL, GF.MAT_HOUSING, mat_lens]


def build_chalk():
    """Plano de una cara mirando a +X; u crece hacia +Y (derecha de quien lo mira)."""
    mesh = GF.Mesh()
    hw, hh = CHALK_W * 0.5, CHALK_H * 0.5
    quad = [(0.0, -hw, -hh), (0.0, hw, -hh), (0.0, hw, hh), (0.0, -hw, hh)]
    uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
    mesh._add_quad(quad, 0, uvs=uvs, outward_ref=(-1.0, 0.0, 0.0))
    return mesh, [MAT_CHALK]


# --------------------------------------------------------------------------- texturas
def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


# Contorno del arma en unidades del plano (56x28, y hacia abajo), canon a la izquierda
CHALK_STROKES = [
    rect(3, 7, 7, 19),                                  # boca del canon
    rect(7, 8.5, 21, 17.5),                             # tambor delantero
    [(11.5, 8.5), (11.5, 17.5)], [(16, 8.5), (16, 17.5)],
    [(21, 9.5), (36, 9.5), (39, 11), (53, 11.5), (53, 20), (48, 20),
     (43, 16), (39, 16), (41, 24), (36.5, 24), (34.5, 17), (21, 17)],   # cuerpo, empunadura y culata
    [(23, 17), (23, 23), (27, 23), (27.5, 17)],         # empunadura delantera
    [(18, 8.5), (20, 4.5), (34, 4.5), (36, 9.5)],       # asa superior
    [(24, 13), (33, 13)],
    [(34.8, 18.5), (31.5, 18.5), (31.5, 17)],           # guardamonte
]


def chalk_image():
    import numpy as np
    w, h = 512, 256
    rs = np.random.RandomState(39)
    yy, xx = np.mgrid[0:h, 0:w].astype('float32')
    px = (xx + 0.5) * CHALK_W / w
    py = (yy + 0.5) * CHALK_H / h
    # Pulso irregular de la tiza
    px = px + 0.12 * np.sin(yy * 0.11) + 0.08 * np.sin(xx * 0.07)
    py = py + 0.12 * np.sin(xx * 0.09) + 0.08 * np.sin(yy * 0.13)
    dist = np.full((h, w), 1e9, 'float32')
    for stroke in CHALK_STROKES:
        for (x0, y0), (x1, y1) in zip(stroke, stroke[1:]):
            dx, dy = x1 - x0, y1 - y0
            t = np.clip(((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy), 0.0, 1.0)
            dist = np.minimum(dist, np.hypot(px - (x0 + t * dx), py - (y0 + t * dy)))
    grain = np.repeat(np.repeat(rs.rand(h // 2, w // 2), 2, 0), 2, 1)
    alpha = np.clip((0.52 - dist) / 0.16, 0.0, 1.0) * (grain > 0.16)
    img = np.zeros((h, w, 4), 'float32')
    shade = 176.0 + 42.0 * grain
    img[..., 0], img[..., 1], img[..., 2] = shade, shade, shade * 0.95
    img[..., 3] = alpha * 255.0
    return img


def lens_image(rgb):
    import numpy as np
    img = np.zeros((32, 32, 3), 'float32')
    img[:] = rgb
    return img


def make_textures(dry=False):
    names = [IMG_RED, IMG_GREEN, IMG_CHALK]
    if not dry:
        os.makedirs(TEX_DIR, exist_ok=True)
        GF.write_tif(os.path.join(TEX_DIR, IMG_RED + '.tif'), lens_image((255.0, 22.0, 12.0)))
        GF.write_tif(os.path.join(TEX_DIR, IMG_GREEN + '.tif'), lens_image((24.0, 255.0, 60.0)))
        GB.write_tif_rgba(os.path.join(TEX_DIR, IMG_CHALK + '.tif'), chalk_image())
    return names


# --------------------------------------------------------------------------- GDT
def update_gdt(specs):
    """Quita nuestros assets y los vuelve a anadir al final; el resto no se toca."""
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    new = {
        IMG_RED: GF.IMG_BLOCK.format(name=IMG_RED),
        IMG_GREEN: GF.IMG_BLOCK.format(name=IMG_GREEN),
        IMG_CHALK: GB.IMG_BLOCK.format(name=IMG_CHALK, comp='compressed high color'),
        MAT_RED: GF.MAT_EMISSIVE_BLOCK.format(name=MAT_RED, img=IMG_RED, scale_rgb='7'),
        MAT_GREEN: GF.MAT_EMISSIVE_BLOCK.format(name=MAT_GREEN, img=IMG_GREEN, scale_rgb='7'),
        MAT_CHALK: GB.MAT_ALPHA_BLOCK.format(name=MAT_CHALK, img=IMG_CHALK),
    }
    for name, (_, mats) in specs:
        new[name] = GF.XM_BLOCK.format(name=name, folder=FOLDER, mats='\\r\\n'.join(mats) + '\\r\\n')
    for name in new:
        text = re.sub(r'\t"%s" \( "[^"]+" \)\n\t\{\n.*?\n\t\}\n' % re.escape(name), '', text, flags=re.S)
    body = text.rstrip()
    if not body.endswith('\n}'):
        sys.exit('[EEGG] El GDT no acaba como se esperaba: no lo toco.')
    text = body[:-1] + '\n'.join(new.values()) + '\n}\n'
    with open(GDT, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    return list(new)


# --------------------------------------------------------------------------- .map
class Ents:
    def __init__(self, g2):
        self.g2 = g2
        self.n = 0
        self.out = [B_ENTS]
        g2.guid = self.guid

    def guid(self):
        self.n += 1
        return '{F3E4%04X-F5B1-11F1-9084-50BBB5EE4073}' % self.n

    def add(self, kv, brushes=()):
        self.out += ['{', 'guid "%s"' % self.guid(), 'layer "%s"' % LAYER]
        self.out += ['"%s" "%s"' % pair for pair in kv]
        for i, br in enumerate(brushes):
            self.out.append('// brush %d' % i)
            self.out += br
        self.out.append('}')


def build_entities(cfg):
    import gen_fase2 as G2
    import gen_bar_interior as BAR
    fm = G2.fm
    ents = Ents(G2)
    rep = []

    def vec(p):
        return '%s %s %s' % tuple(fm(c) for c in p)

    half, half_z = cfg['trigger_half'], cfg['trigger_half_z']
    for li in cfg['lights']:
        if 'bridge_u' in li:
            u = li['bridge_u']
            x, y, _ = GB.bridge_world(u, 0.0)
            z = GB.deck_z(u) - 14.5       # tablero de 7,5 u. + media carcasa
        else:
            x, y, z = li['origin']
        yaw = li['yaw']
        a = math.radians(yaw)
        cx, cy = x + 7.0 * math.cos(a), y + 7.0 * math.sin(a)
        box = G2.aabb(cx - half, cy - half, cx + half, cy + half, z - half_z, z + half_z)
        ents.add([('classname', 'script_model'), ('model', 'mc_prop_semaforo_off'),
                  ('targetname', 'eegg_gp_light_model'), ('script_int', li['id']),
                  ('origin', vec((x, y, z))), ('angles', '0 %s 0' % fm(yaw)),
                  ('client_server', 'ServerSide'), ('modelscale', '1')])
        ents.add([('classname', 'trigger_damage'), ('targetname', 'eegg_gp_light'),
                  ('script_int', li['id']), ('spawnflags', '0')],
                 [G2.brush(box, 'trigger', layer=LAYER)])
        rep.append('semaforo %d (%s): %s, mira a %s grados' % (li['id'], li['label'], vec((x, y, z)), fm(yaw)))

    g = cfg['gun']
    z = BAR.FLOOR_Z + g['height']
    wx, wy = BAR.W2(g['s'] - 0.4, g['t'])
    ents.add([('classname', 'misc_model'), ('model', 'mc_prop_wallbuy_thundergun'),
              ('origin', vec((wx, wy, z))), ('angles', '0 %s 0' % fm(BAR.WALL_YAW + 180.0)),
              ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
              ('modelscale', '1'), ('static', '1')])
    gx, gy = BAR.W2(g['s'] - g['wall_gap'], g['t'] + g['barrel_shift'])
    ents.add([('classname', 'script_struct'), ('targetname', 'eegg_gp_thundergun'),
              ('origin', vec((gx, gy, z))), ('angles', '0 %s 0' % fm(BAR.WALL_YAW + 90.0))])
    rep.append('Thundergun en la pared de los aseos: %s' % vec((gx, gy, z)))

    tb = cfg['tube']
    tx, ty = BAR.W2(tb['s'], tb['t'])
    ents.add([('classname', 'script_struct'), ('targetname', 'eegg_gp_tube'), ('origin', vec((tx, ty, tb['z'])))])
    rep.append('fluorescente: %s' % vec((tx, ty, tb['z'])))

    ents.out.append(E_ENTS)
    return ents.out, rep


def patch_map(path, lines, dry):
    with open(path, encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)
    if '"%s" flags' % LAYER not in text:
        text, n = re.subn(r'^("%s" flags[^\n]*\n)' % re.escape(LAYER_AFTER), r'\1"%s" flags \n' % LAYER,
                          text, count=1, flags=re.M)
        if n != 1:
            sys.exit('[EEGG] No encuentro la capa %s en la cabecera del .map.' % LAYER_AFTER)
    text = text.rstrip('\n') + '\n' + '\n'.join(lines) + '\n'
    if not dry:
        with open(path, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text.replace('\n', nl))
        print('[MAP] actualizado: %s' % path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument('--only-textures', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-bo3', action='store_true')
    ap.add_argument('--map')
    a = ap.parse_args()

    if a.only_textures:
        print('[TEX] %s' % ', '.join(make_textures(a.dry_run)))
        return

    specs = [
        ('mc_prop_semaforo_off', build_light(GF.MAT_LED_OFF)),
        ('mc_prop_semaforo_red', build_light(MAT_RED)),
        ('mc_prop_semaforo_green', build_light(MAT_GREEN)),
        ('mc_prop_wallbuy_thundergun', build_chalk()),
    ]
    roots = [REPO] if a.no_bo3 else [REPO, BO3]
    for name, (mesh, mats) in specs:
        print('[EEGG] %s: %d tris, mats=%s' % (name, len(mesh.tris), ', '.join(mats)))
        if a.dry_run:
            continue
        for root in roots:
            d = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER)
            os.makedirs(d, exist_ok=True)
            GF.write_xmodel_bin(os.path.join(d, name + '.XMODEL_BIN'), mesh.verts, mesh.tris, mats, name,
                                'Generated by tools/fase3/gen_eegg_gran_premio.py (zm_montecalo)')
    if not a.no_bo3:
        print('[TEX] %s' % ', '.join(make_textures(a.dry_run)))
    if not a.dry_run:
        print('[GDT] %s' % ', '.join(update_gdt(specs)))

    with open(os.path.join(HERE, 'eegg_gran_premio_config.json'), encoding='utf-8-sig') as fh:
        cfg = json.load(fh)
    lines, rep = build_entities(cfg)
    for r in rep:
        print('[EEGG] %s' % r)
    map_path = a.map or os.path.join(REPO if a.no_bo3 else BO3, MAP_REL)
    patch_map(map_path, lines, a.dry_run)


if __name__ == '__main__':
    main()
