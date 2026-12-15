"""Hace visibles en partida los pianos (bordillos azul/blanco) del circuito.

Uso: py -I tools/entorno/place_kerbs.py [ruta_map_entrada] [ruta_map_salida] [--dry-run] [--no-backup]
     (por defecto lee y escribe map_source/zm/zm_montecalo.map del repo)

Deja siempre una vista previa en tools/entorno/kerbs_preview.png (planta: azul = piano por encima del
suelo, rojo = por debajo tras el ajuste) y, salvo --dry-run/--no-backup, copia el .map original a
Documentos\\zm_montecalo_backups\\zm_montecalo_pre_kerbs_<fecha>.map antes de escribir.

- El modelo `mc_graybox_kerbs` (1KERB* de MONTECALO.blend con las texturas `Retocado.png` / `Piano.dds`,
  azul y blanco) estaba en la capa `000_Global/00_Graybox_Ref`, que esta oculta y marcada `ignore`,
  asi que no se compilaba y en partida no habia pianos.
- Este script saca SOLO ese misc_model de donde este y lo vuelve a escribir al final del .map, dentro del
  bloque `BEGIN/END_AUTO_MONTECALO_KERBS`, en la capa nueva `000_Global/01_Pianos` (visible y compilada), con un
  `origin` en Z para que quede justo por encima de los Terrain Patches de `01_Suelo_Jugable`
  (sin ese ajuste el ~40 % de la malla queda 0.3-1.9 u. por debajo del suelo y se ve a parches).
- El desfase se calcula comparando cada vertice del XMODEL_BIN con la altura interpolada de los patches
  (bloque BEGIN/END_AUTO_MONTECALO_GROUND_AND_CLIPS). Idempotente: se puede relanzar tras regenerar el suelo.
- El modelo no tiene colision (`BulletCollisionLOD None`): se sigue pisando el terreno.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
from xbin_mesh import parse  # noqa: E402

MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
KERBS_BIN = os.path.join(REPO, 'model_export', 'zm_montecalo', '01_graybox', 'mc_graybox_kerbs.XMODEL_BIN')
LAYER = '000_Global/01_Pianos'
B_MARK = '// === BEGIN_AUTO_MONTECALO_KERBS ==='
E_MARK = '// === END_AUTO_MONTECALO_KERBS ==='
GUID = '{C479FC20-F5AF-11F1-9084-50BBB5EE4073}'   # el del misc_model original
PREVIEW = os.path.join(HERE, 'kerbs_preview.png')
CLEARANCE = 1.6      # u. minimas por encima del suelo para el 99 % de los vertices (por encima del infield +0.85/+0.95)
PCT = 1.0            # percentil de (piano - suelo) que se sube hasta CLEARANCE


def terrain_grid(text):
    import numpy as np
    a = text.index('// === BEGIN_AUTO_MONTECALO_GROUND_AND_CLIPS ===')
    b = text.index('// === END_AUTO_MONTECALO_GROUND_AND_CLIPS ===')
    pts = np.array([[float(x), float(y), float(z)] for x, y, z in
                    re.findall(r'\tv ([-\d.e]+) ([-\d.e]+) ([-\d.e]+) t', text[a:b])])
    xs = np.unique(np.round(pts[:, 0], 2)); ys = np.unique(np.round(pts[:, 1], 2))
    g = np.full((len(ys), len(xs)), np.nan)
    g[np.searchsorted(ys, np.round(pts[:, 1], 2)), np.searchsorted(xs, np.round(pts[:, 0], 2))] = pts[:, 2]
    assert not np.isnan(g).any(), 'los Terrain Patches no forman una malla regular'
    return xs, ys, g


def ground_z(xs, ys, g, x, y):
    import numpy as np
    fx = np.interp(x, xs, np.arange(len(xs))); fy = np.interp(y, ys, np.arange(len(ys)))
    x0 = np.clip(np.floor(fx).astype(int), 0, len(xs) - 2); y0 = np.clip(np.floor(fy).astype(int), 0, len(ys) - 2)
    ax, ay = fx - x0, fy - y0
    return (g[y0, x0] * (1 - ax) * (1 - ay) + g[y0, x0 + 1] * ax * (1 - ay)
            + g[y0 + 1, x0] * (1 - ax) * ay + g[y0 + 1, x0 + 1] * ax * ay)


def write_png(path, rgb):
    import struct
    import zlib
    h, w, _ = rgb.shape
    raw = b''.join(b'\x00' + rgb[y].tobytes() for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    with open(path, 'wb') as fh:
        fh.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                 + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def write_preview(np, v, after, xs, ys, scale=0.25):
    """Planta: gris = suelo jugable, azul = piano por encima del suelo, rojo = por debajo."""
    w = int((xs[-1] - xs[0]) * scale) + 1; h = int((ys[-1] - ys[0]) * scale) + 1
    img = np.full((h, w, 3), 70, 'uint8')
    px = ((v[:, 0] - xs[0]) * scale).astype(int).clip(0, w - 1)
    py = (h - 1 - (v[:, 1] - ys[0]) * scale).astype(int).clip(0, h - 1)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ok = after >= 0
            img[(py + dy).clip(0, h - 1)[ok], (px + dx).clip(0, w - 1)[ok]] = (90, 190, 255)
    bad = after < 0
    img[py[bad], px[bad]] = (255, 40, 40)
    write_png(PREVIEW, img)
    print('vista previa', PREVIEW)


def main():
    import numpy as np
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    src = args[0] if args else MAP_REPO
    dst = args[1] if len(args) > 1 else src
    raw = open(src, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    verts, _ = parse(KERBS_BIN)
    v = np.array(verts)
    xs, ys, g = terrain_grid(text)
    d = v[:, 2] - ground_z(xs, ys, g, v[:, 0], v[:, 1])
    dz = max(0.0, round(CLEARANCE - float(np.percentile(d, PCT)), 1))
    after = d + dz
    print('piano - suelo (antes): p1 %.2f  mediana %.2f  p99 %.2f' % tuple(np.percentile(d, [1, 50, 99])))
    print('desfase Z aplicado: +%.1f u.  -> por debajo del suelo: %.1f %%  max encima: %.1f u.'
          % (dz, (after < 0).mean() * 100, after.max()))

    # 1) quitar una generacion anterior y el misc_model original (este donde este)
    text = re.sub(re.escape(B_MARK) + r'.*?' + re.escape(E_MARK) + r'\n?', '', text, flags=re.S)
    ent = re.compile(r'// entity \d+\n\{\n(?:(?!\n\}\n).)*?"model" "mc_graybox_kerbs"\n.*?\n\}\n', re.S)
    text, n = ent.subn('', text)
    assert n <= 1, f'hay {n} misc_model mc_graybox_kerbs'
    # 2) bloque nuevo al final
    last = max(int(m) for m in re.findall(r'^// entity (\d+)$', text, flags=re.M))
    block = '\n'.join([
        B_MARK, f'// entity {last + 1}', '{', f'guid "{GUID}"', f'layer "{LAYER}"',
        '"classname" "misc_model"', '"model" "mc_graybox_kerbs"', f'"origin" "0 0 {dz:g}"',
        '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
        '"modelscale" "1"', '"static" "1"', '}', E_MARK]) + '\n'
    if not text.endswith('\n'):
        text += '\n'
    text += block
    write_preview(np, v, after, xs, ys)

    if f'"{LAYER}" flags' not in text:
        anchor = '"000_Global/01_Suelo_Jugable" flags \n'
        assert anchor in text, 'no encuentro la capa 01_Suelo_Jugable en la cabecera'
        text = text.replace(anchor, anchor + f'"{LAYER}" flags \n', 1)

    if dry:
        print('--dry-run: no se escribe nada')
        return
    if '--no-backup' not in sys.argv:
        import shutil, datetime
        bdir = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups')
        os.makedirs(bdir, exist_ok=True)
        bk = os.path.join(bdir, 'zm_montecalo_pre_kerbs_%s.map' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(src, bk)
        print('backup', bk)
    open(dst, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print('escrito', dst)


if __name__ == '__main__':
    main()
