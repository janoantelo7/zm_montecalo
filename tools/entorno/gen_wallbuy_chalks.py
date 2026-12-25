"""
gen_wallbuy_chalks.py  (Entorno - siluetas de tiza para armas de pared custom: ICR-1 y MP40)
============================================================================================
Genera los 2 modelos planos de tiza (`mc_prop_wallbuy_icr` y `mc_prop_wallbuy_mp40`), sus
texturas RGBA `.tif` en `texture_assets/zm_montecalo/` y sus entradas en
`source_data/zm_montecalo_assets.gdt`.

Convencion de orientacion (identica a los prefabs nativos `_prefabs/zm/zm_core/spawnable_weapon_*`):
  - Plano en y = 0 mirando a +Y local (hacia el jugador).
  - Canon a la izquierda del jugador (+X local, u=0), culata a la derecha (-X local, u=1).
  - Se colocan en (ox, oy, oz + 55) con `angles "0 <yaw> 0"`.

Uso (PowerShell):
  uv run --with numpy python tools\\entorno\\gen_wallbuy_chalks.py
  uv run --with numpy python tools\\entorno\\gen_wallbuy_chalks.py --only-textures
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, HERE)
import gen_farolas as GF  # noqa: E402
import gen_bridge as GB  # noqa: E402

FOLDER = '05_entorno'
TEX_DIR = os.path.join(BO3, 'texture_assets', 'zm_montecalo')
GDT = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')


# Contorno exterior + detalles interiores en unidades del plano (y hacia abajo, canon a la izquierda)
ICR_W, ICR_H = 44.0, 18.0
ICR_STROKES = [
    # Silueta exterior cerrada de la ICR-1 (canon -> alza -> culata -> pistolete -> cargador -> guardamanos)
    [
        (2.0, 6.0), (8.5, 6.0), (8.5, 4.6), (10.5, 4.6), (11.2, 3.0), (12.4, 3.0), (12.8, 4.6),
        (24.5, 4.6), (25.2, 3.0), (26.6, 3.0), (27.2, 4.6), (28.8, 4.6), (28.8, 5.4),
        (33.5, 5.4), (34.2, 4.4), (42.0, 4.4), (42.0, 11.4), (39.0, 11.4), (34.2, 9.0),
        (28.8, 8.6), (30.4, 15.2), (27.4, 15.8), (25.6, 9.8), (25.0, 11.8), (21.6, 11.8),
        (21.2, 9.8), (19.6, 16.4), (15.8, 15.8), (17.2, 9.4), (9.0, 9.0), (8.5, 7.6),
        (2.0, 7.6), (2.0, 6.0),
    ],
]

MP40_W, MP40_H = 38.0, 18.0
MP40_STROKES = [
    # Silueta exterior cerrada de la MP40 / HG-40 (canon largo con mira y barra -> cargador vertical -> pistolete -> culata plegable)
    [
        (2.0, 5.8), (3.4, 5.8), (3.8, 3.8), (5.0, 3.8), (5.4, 5.8), (10.8, 5.8),
        (11.4, 4.6), (24.0, 4.6), (24.6, 3.4), (26.0, 3.4), (26.5, 4.6), (28.2, 4.8),
        (28.2, 5.6), (35.8, 5.2), (36.2, 11.6), (34.2, 11.6), (34.0, 9.2), (28.2, 8.2),
        (30.2, 14.6), (27.4, 15.2), (25.4, 9.0), (24.8, 11.0), (21.6, 11.0), (21.2, 8.6),
        (16.6, 8.6), (16.2, 16.8), (13.2, 16.8), (13.5, 8.4), (10.8, 8.0), (4.5, 8.0),
        (4.5, 7.2), (2.0, 7.2), (2.0, 5.8),
    ],
]

SPECS = [
    ('mc_prop_wallbuy_icr',  'mc_mat_wallbuy_icr',  'mc_img_wallbuy_icr_c',  ICR_W,  ICR_H,  ICR_STROKES,  71),
    ('mc_prop_wallbuy_mp40', 'mc_mat_wallbuy_mp40', 'mc_img_wallbuy_mp40_c', MP40_W, MP40_H, MP40_STROKES, 73),
]


def build_chalk(mat_name, w, h):
    """Plano de una cara en y=0 mirando a +Y local; u=0 en +X (izquierda del jugador), u=1 en -X (derecha)."""
    mesh = GF.Mesh()
    hw, hh = w * 0.5, h * 0.5
    quad = [(hw, 0.0, -hh), (-hw, 0.0, -hh), (-hw, 0.0, hh), (hw, 0.0, hh)]
    uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
    mesh._add_quad(quad, 0, uvs=uvs, outward_ref=(0.0, -1.0, 0.0))
    return mesh, [mat_name]


def chalk_image(w_u, h_u, strokes, seed):
    import numpy as np
    w, h = 512, 256
    rs = np.random.RandomState(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype('float32')
    px = (xx + 0.5) * w_u / w
    py = (yy + 0.5) * h_u / h
    # Pulso irregular tipo tiza BO3
    px = px + 0.14 * np.sin(yy * 0.12 + seed) + 0.09 * np.sin(xx * 0.08)
    py = py + 0.14 * np.sin(xx * 0.10 + seed) + 0.09 * np.sin(yy * 0.14)
    dist = np.full((h, w), 1e9, 'float32')
    for stroke in strokes:
        for (x0, y0), (x1, y1) in zip(stroke, stroke[1:]):
            dx, dy = x1 - x0, y1 - y0
            t = np.clip(((px - x0) * dx + (py - y0) * dy) / max(dx * dx + dy * dy, 1e-6), 0.0, 1.0)
            dist = np.minimum(dist, np.hypot(px - (x0 + t * dx), py - (y0 + t * dy)))
    grain = np.repeat(np.repeat(rs.rand(h // 2, w // 2), 2, 0), 2, 1)
    alpha = np.clip((0.62 - dist) / 0.18, 0.0, 1.0) * (grain > 0.14)
    img = np.zeros((h, w, 4), 'float32')
    shade = 212.0 + 42.0 * grain
    img[..., 0], img[..., 1], img[..., 2] = shade, shade, shade * 0.97
    img[..., 3] = alpha * 255.0
    return img


def make_textures(dry=False):
    names = []
    if not dry:
        os.makedirs(TEX_DIR, exist_ok=True)
    for _, _, img_name, w_u, h_u, strokes, seed in SPECS:
        names.append(img_name)
        if not dry:
            GB.write_tif_rgba(os.path.join(TEX_DIR, img_name + '.tif'), chalk_image(w_u, h_u, strokes, seed))
    return names


def update_gdt():
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    new = {}
    for xm_name, mat_name, img_name, *_ in SPECS:
        new[img_name] = GB.IMG_BLOCK.format(name=img_name, comp='compressed high color')
        new[mat_name] = GB.MAT_ALPHA_BLOCK.format(name=mat_name, img=img_name)
        new[xm_name] = GF.XM_BLOCK.format(name=xm_name, folder=FOLDER, mats=mat_name + '\\r\\n')
    for name in new:
        text = re.sub(r'\t"%s" \( "[^"]+" \)\n\t\{\n.*?\n\t\}\n' % re.escape(name), '', text, flags=re.S)
    body = text.rstrip()
    if not body.endswith('\n}'):
        sys.exit('[CHALK] El GDT no acaba como se esperaba: no lo toco.')
    text = body[:-1] + '\n'.join(new.values()) + '\n}\n'
    with open(GDT, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    return list(new)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only-textures', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-bo3', action='store_true')
    a = ap.parse_args()
    if a.only_textures:
        print('[TEX] %s' % ', '.join(make_textures(a.dry_run)))
        return
    roots = [REPO] if a.no_bo3 else [REPO, BO3]
    for xm_name, mat_name, _, w_u, h_u, _, _ in SPECS:
        mesh, mats = build_chalk(mat_name, w_u, h_u)
        print('[CHALK] %s: %d tris, mats=%s' % (xm_name, len(mesh.tris), ', '.join(mats)))
        if a.dry_run:
            continue
        for root in roots:
            d = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER)
            os.makedirs(d, exist_ok=True)
            GF.write_xmodel_bin(os.path.join(d, xm_name + '.XMODEL_BIN'), mesh.verts, mesh.tris, mats, xm_name,
                                'Generated by tools/entorno/gen_wallbuy_chalks.py (zm_montecalo)')
    if not a.no_bo3:
        print('[TEX] %s' % ', '.join(make_textures(a.dry_run)))
    if not a.dry_run:
        print('[GDT] actualizados: %s' % ', '.join(update_gdt()))


if __name__ == '__main__':
    main()
