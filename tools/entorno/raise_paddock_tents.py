"""
raise_paddock_tents.py - Eleva las dos carpas del Paddock (+32 u.) y mete power_switch dentro
=============================================================================================
1. Modifica en el sitio los `.XMODEL_BIN` de `mc_bldg_box_west` y `mc_bldg_box_east`
   (solo los float32 Z de los vertices, conservando intactos UVs, normales, huesos y material):
     - Mantiene los pies de todas las patas apoyados en el suelo (`h <= 6 u.` -> `dz = 0`).
     - Estira verticalmente el tramo recto inferior (`6 < h < 52 u.` -> `0..+32 u.`).
     - Desplaza rigidamente `+32 u.` toda la cenefa, cerchas y techo (`h >= 52 u.`),
       dejando ~111-115 u. de altura libre bajo los faldones (el jugador mide 70 u.).
   Idempotente: si la altura total (`z_max - z_min`) ya supera 182 u., no vuelve a elevar.
2. Mueve el prefab `power_switch` (`{03FC8C4D-0512-4201-97AA-1B07B23EC1DC}`) dentro de la
   carpa este (`mc_bldg_box_east`), pegado a la pared interior norte (entre dos patas)
   mirando hacia el pasillo interior (`yaw = 348.5`).

Uso:
  & "<blender>\\python\\bin\\python.exe" tools\\entorno\\raise_paddock_tents.py [--dry-run] [--no-bo3] [--map <ruta>]
"""
import argparse
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase1'))
from xbin_dump import load  # noqa: E402
from xbin_write import lz4_literal_wrap  # noqa: E402
import mapground as MG  # noqa: E402

FOLDER = '02_edificios'
TENTS = ('mc_bldg_box_west', 'mc_bldg_box_east')
LIFT = 32.0
H_PIN = 6.0      # hasta 6 u. sobre el plano del suelo de la carpa: patas fijas
H_TOP = 52.0     # desde 52 u. hacia arriba: desplazamiento rigido completo (+LIFT)
IDEMPOTENT_SPAN = 182.0

G_POWER = '{03FC8C4D-0512-4201-97AA-1B07B23EC1DC}'
POWER_ORIGIN = '644.12 -975.03 167.5'
POWER_ANGLES = '0 348.5 0'
DEFAULT_MAP = os.path.join(BO3, 'map_source', 'zm', 'zm_montecalo.map')


def find_vertex_offsets(d):
    """Offsets de cada (x, y, z) en bloques 0x9383 (saltando el primero, que es el hueso tag_origin)."""
    offs = []
    i = 0
    n = len(d)
    while i < n - 16:
        t, p = struct.unpack_from('<HH', d, i)
        if t == 0x9383 and p == 0:
            offs.append(i + 4)
            i += 16
            continue
        i += 4
    return offs[1:]


def fit_base_plane(verts):
    """Ajusta un plano z = a*x + b*y + c a los vertices bajos (patas/borde inferior) de la carpa."""
    import numpy as np
    z_min = min(p[2] for p in verts)
    low = [p for p in verts if p[2] < z_min + 35.0]
    # Para cada celda 32 u. en XY quedarnos con el punto mas bajo (evita pilares intermedios)
    bins = {}
    for x, y, z in low:
        k = (int(round(x / 32.0)), int(round(y / 32.0)))
        if k not in bins or z < bins[k][2]:
            bins[k] = (x, y, z)
    pts = list(bins.values())
    A = np.array([[p[0], p[1], 1.0] for p in pts], dtype='float64')
    b = np.array([p[2] for p in pts], dtype='float64')
    coef, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
    return float(coef[0]), float(coef[1]), float(coef[2])


def raise_xmodel(name, dry=False, no_bo3=False):
    src = os.path.join(REPO, 'model_export', 'zm_montecalo', FOLDER, name + '.XMODEL_BIN')
    d = bytearray(load(src))
    offs = find_vertex_offsets(d)
    verts = [struct.unpack_from('<3f', d, o) for o in offs]
    zmin = min(p[2] for p in verts)
    zmax = max(p[2] for p in verts)
    span = zmax - zmin
    if span >= IDEMPOTENT_SPAN:
        print(f'[TENTS] {name}: ya elevada (alto={span:.1f} u. >= {IDEMPOTENT_SPAN:.0f}), sin cambios')
        return False

    a, b, c = fit_base_plane(verts)
    moved_rigid = 0
    moved_stretch = 0
    for o, (x, y, z) in zip(offs, verts):
        h = z - (a * x + b * y + c)
        if h <= H_PIN:
            dz = 0.0
        elif h >= H_TOP:
            dz = LIFT
            moved_rigid += 1
        else:
            dz = LIFT * (h - H_PIN) / (H_TOP - H_PIN)
            moved_stretch += 1
        if dz != 0.0:
            struct.pack_into('<f', d, o + 8, z + dz)

    new_verts = [struct.unpack_from('<3f', d, o) for o in offs]
    new_span = max(p[2] for p in new_verts) - min(p[2] for p in new_verts)
    print(f'[TENTS] {name}: {len(verts)} verts | alto {span:.1f} -> {new_span:.1f} u. (+{LIFT:.0f} u., rigid={moved_rigid}, stretch={moved_stretch})')
    if not dry:
        packed = lz4_literal_wrap(bytes(d))
        roots = [REPO] if no_bo3 else [REPO, BO3]
        for root in roots:
            dst = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER, name + '.XMODEL_BIN')
            with open(dst, 'wb') as fh:
                fh.write(packed)
    return True


def move_power_switch(map_path, dry=False):
    raw = open(map_path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    lines = raw.replace('\r\n', '\n').split('\n')

    i = 0
    found = False
    while i < len(lines):
        if lines[i].strip() == '{':
            depth = 1
            j = i + 1
            while j < len(lines) and depth > 0:
                st = lines[j].strip()
                if st == '{':
                    depth += 1
                elif st == '}':
                    depth -= 1
                j += 1
            if (j - i) < 20 and any(G_POWER in ln for ln in lines[i:j]):
                for k in range(i, j):
                    if lines[k].startswith('"origin" '):
                        lines[k] = f'"origin" "{POWER_ORIGIN}"'
                    elif lines[k].startswith('"angles" '):
                        lines[k] = f'"angles" "{POWER_ANGLES}"'
                found = True
                break
            i = j
        else:
            i += 1
    if not found:
        raise RuntimeError(f'No se encontro power_switch {G_POWER} en {map_path}')
    print(f'[POWER] {G_POWER} movido dentro de mc_bldg_box_east -> origin "{POWER_ORIGIN}", angles "{POWER_ANGLES}"')
    if not dry:
        with open(map_path, 'w', encoding='utf-8', newline=nl) as fh:
            fh.write('\n'.join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-bo3', action='store_true')
    ap.add_argument('--map', default=DEFAULT_MAP)
    args = ap.parse_args()

    for name in TENTS:
        raise_xmodel(name, dry=args.dry_run, no_bo3=args.no_bo3)
    move_power_switch(args.map, dry=args.dry_run)
    if args.dry_run:
        print('[TENTS] --dry-run: sin escribir archivos')


if __name__ == '__main__':
    main()
