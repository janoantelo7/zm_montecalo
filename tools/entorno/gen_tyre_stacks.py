"""
gen_tyre_stacks.py  (Entorno - hileras de neumaticos apilados)
==============================================================
Sustituye tres barreras de 11-16 u. de alto (1WALL20, 1WALL28 y 1WALL16) que parecian saltables y no lo
eran, por pilas de 6 a 8 neumaticos de unas 45 u. (25-dic-2026, elegido por Alvaro).

Desde el 27-dic-2026 hace tambien los demas muros de neumaticos del circuito (`walls` de tyre_walls.json), en el
mismo sitio y con la misma altura que los de Assetto, que no tenian interior, y la hilera que sustituye al plastico
blanco de 1WALL29. Los modelos mc_barr_tyres_west y mc_barr_tyres_east dejan de usarse.

Los neumaticos son una version ligera de p7_tire_rubber_worn (unos 110 triangulos en vez de 5.120) con su
mismo material nativo y las mismas UV: hay mas de 500 y el modelo nativo pesaria demasiado.

Que hace (idempotente):
  1. Quita los tramos viejos de mc_barr_plastic_blocks y mc_barr_plastic_curves
     (`remove_axes` de fence_low_config.json, los mismos que aplica cut_barriers.py).
     y retira mc_barr_tyres_west/east del .map, del GDT y de model_export.
  2. Escribe los modelos de `rows` de tyre_stacks_config.json y de `walls` de tyre_walls.json (BO3 y repo), su entrada del GDT y sus misc_model
     (bloque TYRE_STACKS, capa 000_Global/03_Barreras).
  3. Cambia solo los clips afectados, como gen_fence_low.py.

Uso (PowerShell, desde la raiz del repo):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\entorno\\gen_tyre_stacks.py [--dry-run]
"""
import argparse
import json
import math
import os
import random
import re
import shutil
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_fence_low as L                              # noqa: E402
from gen_fence_low import F, CB, terrain_grid, ground_z   # noqa: E402

B_MARK = '// === BEGIN_AUTO_MONTECALO_TYRE_STACKS ==='
E_MARK = '// === END_AUTO_MONTECALO_TYRE_STACKS ==='
CUT = ('mc_barr_plastic_blocks', 'mc_barr_plastic_curves')
RETIRED = ('mc_barr_tyres_west', 'mc_barr_tyres_east')

# Perfil (radio, altura desde el centro, u de la textura) medido en p7_tire_rubber_worn
OUTER = [(7.3, -2.9, 0.245), (11.2, -3.1, 0.112), (12.4, -2.2, 0.085), (12.4, 2.2, -0.085), (11.2, 3.1, -0.112), (7.3, 2.9, -0.245)]
INNER = [(7.3, 2.9, -0.255), (10.2, 0.0, -0.5), (7.3, -2.9, -0.745)]


def along(axis, step):
    s = [0.0]
    for a, b in zip(axis, axis[1:]):
        s.append(s[-1] + math.dist(a, b))
    n = max(1, round(s[-1] / step))
    out = []
    for k in range(n + 1):
        u = s[-1] * k / n
        i = next((i for i in range(1, len(s)) if s[i] >= u - 1e-6), len(s) - 1)
        f = (u - s[i - 1]) / (s[i] - s[i - 1])
        out.append(tuple(axis[i - 1][c] + (axis[i][c] - axis[i - 1][c]) * f for c in (0, 1)))
    return out


def add_tyre(mesh, centre, tilt, tilt_dir, spin, seg, top, floor, light=False):
    """top: con hueco por dentro; floor: con el hueco tapado (se ve al mirar dentro de la de encima);
    light: sin la cara de arriba si queda tapada por otro neumatico."""
    ct, st = math.cos(tilt), math.sin(tilt)
    cd, sd = math.cos(tilt_dir), math.sin(tilt_dir)

    def rot(p):                                    # inclinacion alrededor del eje horizontal (cd, sd)
        x, y, z = p
        a, b = x * cd + y * sd, -x * sd + y * cd
        b, z = b * ct - z * st, b * st + z * ct
        return (a * cd - b * sd, a * sd + b * cd, z)

    def strip(prof):
        base = len(mesh.verts)
        m = len(prof)
        nq = []                                    # normal suave en cada punto del perfil
        for i in range(m):
            p, q = prof[max(i - 1, 0)], prof[min(i + 1, m - 1)]
            dr, dz = q[0] - p[0], q[1] - p[1]
            k = math.hypot(dr, dz)
            nq.append((dz / k, -dr / k))
        for j in range(seg):
            a = 2 * math.pi * j / seg
            for r, z, _ in prof:
                mesh.verts.append(F.add(centre, rot((r * math.cos(a), r * math.sin(a), z))))
        for j in range(seg):
            j2 = (j + 1) % seg
            for i in range(m - 1):
                q = []
                for jj, ii, w in ((j, i, j), (j2, i, j + 1), (j2, i + 1, j + 1), (j, i + 1, j)):
                    a = 2 * math.pi * jj / seg
                    nr, nz = nq[ii]
                    q.append((base + jj * m + ii, F.norm(rot((nr * math.cos(a), nr * math.sin(a), nz))),
                              (prof[ii][2], w / seg + spin)))
                for tri in ((0, 2, 1), (0, 3, 2)):  # horario visto desde fuera, como en gen_fence_wood.py
                    mesh.tris.append((0, [q[k] for k in tri]))
    strip(OUTER[1:] if top or floor or not light else OUTER[1:-1])
    if top:
        strip(INNER)
    if floor:
        r, z, u = OUTER[-1]
        base = len(mesh.verts)
        n = rot((0.0, 0.0, 1.0))
        mesh.verts.append(F.add(centre, rot((0.0, 0.0, z - 1.0))))
        for j in range(seg):
            a = 2 * math.pi * j / seg
            mesh.verts.append(F.add(centre, rot((r * math.cos(a), r * math.sin(a), z))))
        for j in range(seg):
            j2 = (j + 1) % seg
            mesh.tris.append((0, [(base, n, (0.5, (j + 0.5) / seg)), (base + 1 + j2, n, (0.42, (j + 1) / seg)),
                                  (base + 1 + j, n, (0.42, j / seg))]))


def build_row(row, cfg, rnd, ground):
    mesh = F.Mesh(64)
    h, seg = cfg['tyre']['height_u'], cfg['tyre']['segments']
    pts = along(row['axis'], cfg['spacing_u'])
    total, lo, hi = 0, 1e9, 0
    for x, y in pts:
        n = cfg['tyres_per_stack'] if rnd.random() > cfg['uneven_ratio'] else rnd.choice(cfg['uneven_counts'])
        z = min(ground(x + dx, y + dy) for dx in (-9, 0, 9) for dy in (-9, 0, 9)) - cfg['sink_u']
        for j in range(n):
            k, a = rnd.uniform(0, cfg['jitter_u']) if j else 0.0, rnd.uniform(0, 2 * math.pi)
            add_tyre(mesh, (x + math.cos(a) * k, y + math.sin(a) * k, z + h * (j + 0.5)),
                     math.radians(rnd.uniform(0, cfg['tilt_deg'])), rnd.uniform(0, 2 * math.pi), rnd.random(), seg,
                     j == n - 1, j == n - 2)
        total += n
        top = z + h * n - ground(x, y)
        lo, hi = min(lo, top), max(hi, top)
    print('[PILAS] %s: %d pilas, %d neumaticos, %.0f-%.0f u. de alto, %d verts, %d tris'
          % (row['model'], len(pts), total, lo, hi, len(mesh.verts), len(mesh.tris)))
    return mesh


def build_wall(wall, seg, cfg, rnd, ground):
    """Muro con las pilas ya colocadas: [x, y, numero de neumaticos]."""
    mesh = F.Mesh(64)
    h = cfg['tyre']['height_u']
    for x, y, n in wall['stacks']:
        z = min(ground(x + dx, y + dy) for dx in (-9, 0, 9) for dy in (-9, 0, 9)) - cfg['sink_u']
        for j in range(n):
            k, a = rnd.uniform(0, cfg['jitter_u']) if j else 0.0, rnd.uniform(0, 2 * math.pi)
            add_tyre(mesh, (x + math.cos(a) * k, y + math.sin(a) * k, z + h * (j + 0.5)),
                     math.radians(rnd.uniform(0, cfg['tilt_deg'])), rnd.uniform(0, 2 * math.pi), rnd.random(), seg,
                     j == n - 1, j == n - 2, light=True)
    print('[MURO] %s: %d pilas, %d neumaticos, %d verts, %d tris'
          % (wall['model'], len(wall['stacks']), sum(s[2] for s in wall['stacks']), len(mesh.verts), len(mesh.tris)))
    return mesh


def retire(dry):
    """Quita los muros de neumaticos de Assetto: entidad del .map, entrada del GDT y modelo."""
    if dry:
        return
    for path, pat in ((F.MAP_BO3, r'// entity \d+\r?\n\{\r?\n(?:(?!\}\r?\n)[^\n]*\n)*?"model" "%s"\r?\n(?:(?!\})[^\n]*\n)*\}\r?\n'),
                      (F.GDT, r'\t"%s" \( "xmodel\.gdf" \)\s*\{.*?\n\t\}\r?\n')):
        text = open(path, encoding='utf-8', newline='').read()
        for name in RETIRED:
            text = re.sub(pat % name, '', text, flags=re.S if path == F.GDT else 0)
        with open(path, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text)
    for name in RETIRED:
        for root in (F.BO3, F.REPO):
            p = os.path.join(root, 'model_export', 'zm_montecalo', CB.FOLDER, name + '.XMODEL_BIN')
            if os.path.exists(p):
                os.remove(p)


def cut_old(dry):
    for name in CUT:
        rel = os.path.join('model_export', 'zm_montecalo', CB.FOLDER, name + '.XMODEL_BIN')
        src = os.path.join(F.REPO, rel)
        v, t = CB.parse(src)
        drop = CB.axis_drop(name, v, t)
        print('[CUT] %s: quito %d de %d triangulos' % (name, len(drop), len(t)))
        if not dry:
            if drop:
                CB.save_modified(CB.load(src), drop, [], src)
            shutil.copy2(src, os.path.join(F.BO3, rel))


def update_entities(models, layer):
    text = open(F.MAP_BO3, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = [B_MARK]
    for name in models:
        guid = str(uuid.uuid5(uuid.NAMESPACE_DNS, 'zm_montecalo.' + name)).upper()
        lines += ['// tyre_stacks ' + name, '{', 'guid "{%s}"' % guid, 'layer "%s"' % layer,
                  '"classname" "misc_model"', '"model" "%s"' % name,
                  '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
                  '"modelscale" "1"', '"origin" "0 0 0"', '"static" "1"', '}']
    lines.append(E_MARK)
    pat = re.compile(re.escape(B_MARK) + r'.*?' + re.escape(E_MARK), re.S)
    if pat.search(text):
        text = pat.sub(lambda _: nl.join(lines), text, count=1)
    else:
        k = text.index(L.E_MARK) + len(L.E_MARK)
        text = text[:k] + nl + nl.join(lines) + text[k:]
    with open(F.MAP_BO3, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, 'tyre_stacks_config.json'), encoding='utf-8-sig'))
    tg = terrain_grid(open(F.MAP_BO3, encoding='utf-8').read())
    rnd = random.Random(cfg['seed'])
    meshes = [(r['model'], build_row(r, cfg, rnd, lambda x, y: float(ground_z(tg[0], tg[1], tg[2], x, y))))
              for r in cfg['rows']]
    walls = json.load(open(os.path.join(HERE, 'tyre_walls.json'), encoding='utf-8-sig'))
    meshes += [(w['model'], build_wall(w, walls['segments'], cfg, rnd, lambda x, y: float(ground_z(tg[0], tg[1], tg[2], x, y))))
               for w in walls['walls']]
    cut_old(a.dry_run)
    retire(a.dry_run)
    if a.dry_run:
        print('dry-run: no escribo nada')
        return
    for name, mesh in meshes:
        for root in (F.BO3, F.REPO):
            F.write_xmodel_bin(os.path.join(root, 'model_export', 'zm_montecalo', F.FOLDER, name + '.XMODEL_BIN'),
                               mesh.verts, mesh.tris, [cfg['material']], name,
                               'Generated by tools/entorno/gen_tyre_stacks.py (zm_montecalo)')
        L.update_gdt(name, [cfg['material']], autolod=name.startswith('mc_env_tyre_wall_'))
    update_entities([m for m, _ in meshes], cfg['map_layer'])
    L.update_clips(only=[m for m, _ in meshes] + ['mc_barr_plastic_blocks'] + list(RETIRED))
    shutil.copy2(F.MAP_BO3, F.MAP_REPO)
    print('[MAP] %s (copiado al repo)' % F.MAP_BO3)


if __name__ == '__main__':
    main()
