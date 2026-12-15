"""Hace visibles en partida los pianos (bordillos azul/blanco) del circuito.

Uso: py -I tools/entorno/place_kerbs.py [ruta_map_entrada] [ruta_map_salida] [--dry-run]
     (por defecto lee y escribe map_source/zm/zm_montecalo.map del repo)

- El modelo `mc_graybox_kerbs` (1KERB* de MONTECALO.blend con las texturas `Retocado.png` / `Piano.dds`,
  azul y blanco) estaba en la capa `000_Global/00_Graybox_Ref`, que esta oculta y marcada `ignore`,
  asi que no se compilaba y en partida no habia pianos.
- Este script mueve SOLO ese misc_model a la capa nueva `000_Global/01_Pianos` (visible y compilada) y le
  pone un `origin` en Z para que quede justo por encima de los Terrain Patches de `01_Suelo_Jugable`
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
CLEARANCE = 0.6      # u. minimas por encima del suelo para el 99 % de los vertices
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

    pat = re.compile(r'(// entity \d+\n\{\nguid "[^"]+"\n)layer "[^"]+"\n("classname" "misc_model"\n"model" "mc_graybox_kerbs"\n)'
                     r'(?:"origin" "[^"]+"\n)?')
    text, n = pat.subn(lambda m: m.group(1) + f'layer "{LAYER}"\n' + m.group(2) + f'"origin" "0 0 {dz:g}"\n', text)
    assert n == 1, f'esperaba 1 misc_model mc_graybox_kerbs, encontrados {n}'

    if f'"{LAYER}" flags' not in text:
        anchor = '"000_Global/01_Suelo_Jugable" flags \n'
        assert anchor in text, 'no encuentro la capa 01_Suelo_Jugable en la cabecera'
        text = text.replace(anchor, anchor + f'"{LAYER}" flags \n', 1)

    if dry:
        print('--dry-run: no se escribe nada')
        return
    open(dst, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print('escrito', dst)


if __name__ == '__main__':
    main()
