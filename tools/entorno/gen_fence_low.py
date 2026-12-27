"""
gen_fence_low.py  (Entorno - valla de madera a media altura entre carriles)
===========================================================================
Sustituye las mini barreras azules del lado norte (24-dic-2026, aprobado por Alvaro) por una
valla de tablones a media altura, con la misma madera que la del perimetro (gen_fence_wood.py):
la larga entre la recta norte y el cesped, que sigue por detras de los boxes (1WALL0), y la
corta que cierra ese cesped y se une a ella (1WALL26).

Las barreras viejas median ~10 u. y su clip no dejaba saltarlas. Ahora los tablones llegan a
46 u. y hay un hilo de espino entre postes de 57-62 u.: se ve por encima, pero se entiende que
no se salta.

Los ejes estan en fence_low_config.json. Tambien quita de mc_barr_plastic_curves los tramos de
`remove_axes`: los dos sustituidos y los pegados a la valla alta del perimetro (1WALL11, 17, 18).
cut_barriers.py aplica el mismo recorte si se vuelve a lanzar.

Que hace (idempotente):
  1. mc_barr_plastic_curves sin esos tramos y mc_env_fence_low nuevo (BO3 y repo).
  2. Entrada del GDT y misc_model en 000_Global/03_Barreras (bloque FENCE_LOW).
  3. Clips: compara con gen_fase1_clips.build() y solo cambia los brushes que difieren, para que
     el diff del .map sea pequeno. Lanzar gen_fase1_clips.py despues da los mismos clips.

Uso (PowerShell, desde la raiz del repo):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\entorno\\gen_fence_low.py [--dry-run]
"""
import argparse
import collections
import json
import math
import os
import random
import re
import shutil
import sys
import uuid

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_fence_wood as F                             # noqa: E402
from place_kerbs import terrain_grid, ground_z         # noqa: E402
sys.path.insert(0, os.path.join(F.REPO, 'tools', 'fase1'))
sys.path.insert(0, os.path.join(F.REPO, 'tools', 'fase2'))
import gen_fase1_clips as C                            # noqa: E402
import cut_barriers as CB                              # noqa: E402

B_MARK = '// === BEGIN_AUTO_MONTECALO_FENCE_LOW ==='
E_MARK = '// === END_AUTO_MONTECALO_FENCE_LOW ==='


def posts_on(line, cfg):
    """Postes sobre el eje: cada tramo <= max_bay_u y sin separarse mas de max_chord_u de la curva."""
    raw = np.array(line, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(raw, axis=0), axis=1))]
    u = np.linspace(0, s[-1], max(2, int(round(s[-1] / 8.0)) + 1))
    p = np.c_[np.interp(u, s, raw[:, 0]), np.interp(u, s, raw[:, 1])]
    q, i, n = [0], 0, len(p)
    while i < n - 1:
        j = i + 1
        while j + 1 < n and u[j + 1] - u[i] <= cfg['max_bay_u']:
            d = (p[j + 1] - p[i]) / np.linalg.norm(p[j + 1] - p[i])
            r = p[i:j + 2] - p[i]
            if np.abs(r[:, 0] * d[1] - r[:, 1] * d[0]).max() > cfg['max_chord_u']:
                break
            j += 1
        q.append(j)
        i = j
    if len(q) > 2 and u[q[-1]] - u[q[-2]] < 28:
        q.pop(-2)
    return [(float(p[k][0]), float(p[k][1])) for k in q]


def sample_polyline(line, step_u):
    """Muestrea una polilinea cada ~step_u manteniendo todos los vertices originales."""
    pts = [tuple(float(c) for c in line[0])]
    for a, b in zip(line, line[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(L / float(step_u))))
        for k in range(1, n + 1):
            t = k / float(n)
            pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return pts


def split_at_windows(line):
    """Parte el eje en los huecos de las ventanas de zombis (keep_walls en fase2_config.json)."""
    wins = C.window_openings()
    if not any(C.in_window(x, y, wins) for x, y in sample_polyline(line, 2.0)):
        return [line]
    out, cur = [], []
    for x, y in sample_polyline(line, 2.0):
        if C.in_window(x, y, wins):
            if len(cur) > 1:
                out.append(cur)
            cur = []
        else:
            cur.append((x, y))
    if len(cur) > 1:
        out.append(cur)
    # quitar los puntos intermedios: solo hacen falta los extremos y los vertices del eje
    keep = set(tuple(float(c) for c in p) for p in line)
    return [[p for i, p in enumerate(s) if i in (0, len(s) - 1) or p in keep] for s in out]


def add_blue_barrier(mesh, fence, cfg, ground):
    """Barrera azul corrugada paralela a la valla de madera por el lado pista (`blue_side`)."""
    bb = cfg.get('blue_barrier')
    side = fence.get('blue_side', 0)
    if not bb or not side:
        return
    pts = sample_polyline(fence['axis'], bb.get('step_u', 24))
    off = float(fence.get('blue_offset_u', 4.5))
    prof = [(float(d), float(z)) for d, z in bb['profile']]
    mi = int(bb.get('material_index', 3))
    uv_tile = mesh.uv_tile

    # Normales laterales suavizadas con bisector acotado para esquinas limpias
    seg_n = []
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        seg_n.append(((-dy / L) * side, (dx / L) * side))
    norms = []
    for i in range(len(pts)):
        if i == 0:
            norms.append(seg_n[0])
        elif i == len(pts) - 1:
            norms.append(seg_n[-1])
        else:
            bx = seg_n[i - 1][0] + seg_n[i][0]
            by = seg_n[i - 1][1] + seg_n[i][1]
            bL = math.hypot(bx, by)
            if bL < 1e-6:
                norms.append(seg_n[i])
            else:
                bx, by = bx / bL, by / bL
                cos_h = max(0.7, bx * seg_n[i][0] + by * seg_n[i][1])
                norms.append((bx / cos_h, by / cos_h))

    # Longitud acumulada para U y perfil para V
    ss = [0.0]
    for a, b in zip(pts, pts[1:]):
        ss.append(ss[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    pv = [0.0]
    for a, b in zip(prof, prof[1:]):
        pv.append(pv[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    pv_end = pv[-1] + math.hypot(prof[0][0] - prof[-1][0], prof[0][1] - prof[-1][1])

    # Secciones 3D en cada punto (evaluando ground_z en la posicion desplazada de la barrera)
    rings = []
    mid_d = sum(d for d, _ in prof) / len(prof)
    for (x, y), (nx, ny) in zip(pts, norms):
        gx = x + nx * (off + mid_d)
        gy = y + ny * (off + mid_d)
        gz = ground(gx, gy)
        rings.append([(x + nx * (off + d), y + ny * (off + d), gz + z) for d, z in prof])

    def emit_quad(q, want_n, uvs):
        n = F.norm(F.cross(F.sub(q[1], q[0]), F.sub(q[2], q[0])))
        if F.dot(n, want_n) < 0:
            q = q[::-1]
            uvs = uvs[::-1]
            n = F.mul(n, -1.0)
        base = len(mesh.verts)
        for p in q:
            mesh.verts.append(p)
        for (i0, i1, i2) in ((0, 1, 2), (0, 2, 3)):
            e1 = F.sub(q[i1], q[i0])
            e2 = F.sub(q[i2], q[i0])
            if F.dot(F.cross(e1, e2), F.cross(e1, e2)) < 1e-8:
                continue
            mesh.tris.append((mi, [(base + i0, n, uvs[i0]), (base + i2, n, uvs[i2]), (base + i1, n, uvs[i1])]))

    np_len = len(prof)
    for k in range(len(pts) - 1):
        r0, r1 = rings[k], rings[k + 1]
        snx, sny = seg_n[k]
        u0, u1 = ss[k] / uv_tile, ss[k + 1] / uv_tile
        for e in range(np_len):
            e2 = (e + 1) % np_len
            dd = prof[e2][0] - prof[e][0]
            dz = prof[e2][1] - prof[e][1]
            want_n = (snx * dz, sny * dz, -dd)
            v0 = pv[e] / uv_tile
            v1 = (pv[e2] if e2 != 0 else pv_end) / uv_tile
            emit_quad([r0[e], r1[e], r1[e2], r0[e2]], want_n,
                      [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])

    # Tapas cerradas exactas en ambos extremos (base + 2 nervios convexos)
    cap_quads = ((0, 1, 9, 10), (2, 3, 4, 5), (6, 7, 8, 9))
    for end_idx, tan in ((0, F.norm((pts[0][0] - pts[1][0], pts[0][1] - pts[1][1], 0.0))),
                         (len(pts) - 1, F.norm((pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1], 0.0)))):
        r = rings[end_idx]
        for cq in cap_quads:
            if max(cq) < np_len:
                emit_quad([r[i] for i in cq], tan, [(prof[i][0] / uv_tile, prof[i][1] / uv_tile) for i in cq])


def build(cfg, ground):
    H = cfg['heights']
    mesh = F.Mesh(cfg['uv_tile_units'])
    rnd = random.Random(cfg['seed'])
    bays = 0
    length = 0.0
    for fence in cfg.get('blue_only_barriers', []):
        for axis in split_at_windows(fence['axis']):
            add_blue_barrier(mesh, dict(fence, axis=axis), cfg, ground)
    for fence in cfg['fences']:
        add_blue_barrier(mesh, fence, cfg, ground)
        ps = posts_on(fence['axis'], cfg)
        tops = []
        for x, y in ps:
            g = ground(x, y)
            top = g + rnd.uniform(H['posts_top_min_u'], H['posts_top_max_u'])
            tops.append(top)
            lean = (rnd.uniform(-1.6, 1.6), rnd.uniform(-1.6, 1.6), 0.0)
            F.stick(mesh, (x, y, g - 6.0), F.add((x, y, top), lean), 5.0, 5.0, 1, rnd)
        for i, (a, b) in enumerate(zip(ps, ps[1:])):
            L = math.dist(a, b)
            bays += 1
            length += L
            ga, gb = ground(*a), ground(*b)
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L

            def at(t):
                return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            low = min(ground(*at(k / 8.0)) - (ga + (gb - ga) * k / 8.0) for k in range(9)) - 1.0
            z = H['boards_top_u'] + rnd.uniform(-1.2, 1.2)
            while z > low + 2.0:
                h = min(rnd.uniform(6.0, 7.8), z - low)
                tilt = rnd.uniform(-1.0, 1.0)
                if not (rnd.random() < cfg['missing_board_ratio'] and z < 40.0 and L > 50.0):
                    e0, e1 = rnd.uniform(-1.0, 2.5), rnd.uniform(-1.0, 2.5)
                    F.slab(mesh, (a[0] - ux * e0, a[1] - uy * e0), (b[0] + ux * e1, b[1] + uy * e1),
                           ga + tilt, gb - tilt, z - h, z, -3.3 + rnd.uniform(-0.3, 0.3), 1.2,
                           int(rnd.random() < 0.33), rnd)
                z -= h + rnd.uniform(0.7, 2.0)
            if L > 60.0:
                c = at(0.5)
                gm = (ga + gb) / 2.0
                F.slab(mesh, (c[0] - ux * 2.7, c[1] - uy * 2.7), (c[0] + ux * 2.7, c[1] + uy * 2.7), gm, gm,
                       low, H['boards_top_u'] + 1.5, -2.1, 1.2, 0, rnd)
                if bays % 3 == 0:                    # diagonal de refuerzo
                    q0, q1 = at(0.08), at(0.92)
                    zz = [7.0, 41.0]
                    rnd.shuffle(zz)
                    F.stick(mesh, (q0[0] + uy, q0[1] - ux, ga + zz[0]), (q1[0] + uy, q1[1] - ux, gb + zz[1]),
                            1.2, 5.5, 1, rnd)
            n = 5                                    # espino, algo combado, con puas
            for s in range(n):
                w = []
                for t in (s / n, (s + 1) / n):
                    q = at(t)
                    w.append((q[0], q[1], tops[i] + (tops[i + 1] - tops[i]) * t - 4.0 - 2.0 * math.sin(math.pi * t)))
                F.stick(mesh, w[0], w[1], 0.5, 0.5, 2, rnd)
                m = [(w[0][k] + w[1][k]) / 2.0 for k in range(3)]
                F.stick(mesh, (m[0], m[1], m[2] - 1.6), (m[0] + 0.8, m[1] + 0.8, m[2] + 1.6), 0.3, 0.3, 2, rnd)
    return mesh, bays, length


def cut_curves(dry):
    """Quita los tramos sustituidos del modelo actual (no del original: el del repo es una exportacion posterior)."""
    name = 'mc_barr_plastic_curves'
    rel = os.path.join('model_export', 'zm_montecalo', CB.FOLDER, name + '.XMODEL_BIN')
    src = os.path.join(F.REPO, rel)
    v, t = CB.parse(src)
    drop = CB.axis_drop(name, v, t)
    print('[CUT] %s: quito %d de %d triangulos' % (name, len(drop), len(t)))
    if drop and not dry:
        CB.save_modified(CB.load(src), drop, [], src)
    if not dry:
        shutil.copy2(src, os.path.join(F.BO3, rel))


def update_gdt(name, mats, autolod=False):
    """Solo toca la entrada del modelo nuevo. autolod: el Linker genera 3 niveles de detalle."""
    text = open(F.GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    blk = F.XM_BLOCK.format(name=name, folder=F.FOLDER, mats='\\r\\n'.join(mats) + '\\r\\n')
    if autolod:
        blk = blk.replace('\t\t"dropLOD"', ''.join('\t\t"autogen%sLod" "1"\n\t\t"autogen%sLodPercent" "%d"\n' % (k, k, p)
                          for k, p in (('Low', 25), ('Lowest', 10), ('Medium', 50))) + '\t\t"dropLOD"')
        blk = blk.replace('\t\t"scale"', '\t\t"numLods" "4"\n\t\t"scale"')
    blk = blk.replace('\n', nl)
    pat = re.compile(r'\t"%s" \( "xmodel\.gdf" \)\s*\{.*?\n\t\}' % re.escape(name), re.S)
    if pat.search(text):
        text = pat.sub(lambda _: blk, text, count=1)
    else:
        k = text.rindex('}')
        text = text[:k] + blk + nl + text[k:]
    with open(F.GDT, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)


def update_model_entity(name, layer):
    text = open(F.MAP_BO3, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    guid = str(uuid.uuid5(uuid.NAMESPACE_DNS, 'zm_montecalo.' + name)).upper()
    lines = [B_MARK, '// fence_low ' + name, '{', 'guid "{%s}"' % guid, 'layer "%s"' % layer,
             '"classname" "misc_model"', '"model" "%s"' % name,
             '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
             '"modelscale" "1"', '"origin" "0 0 0"', '"static" "1"', '}', E_MARK]
    pat = re.compile(re.escape(B_MARK) + r'.*?' + re.escape(E_MARK), re.S)
    if pat.search(text):
        text = pat.sub(lambda _: nl.join(lines), text, count=1)
    else:
        k = text.index(F.E_MARK) + len(F.E_MARK)
        text = text[:k] + nl + nl.join(lines) + text[k:]
    with open(F.MAP_BO3, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)


def update_clips(only=None):
    """only: solo cambia los clips de esos modelos y deja los demas como esten en el .map."""
    def key(s):
        return re.sub(r'// fase1_clip \d+|guid "[^"]*"', '', s).strip()
    text = open(F.MAP_BO3, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    text = text.replace('\r\n', '\n')
    a, b = text.index(C.BEGIN) + len(C.BEGIN), text.index(C.END)
    cur = re.findall(r'// fase1_clip.*?\n\}', text[a:b], re.S)
    brushes, _ = C.build('walkable', map_path=F.MAP_BO3)
    if only is not None:
        brushes = [b for b in brushes if b[0] in only]
    want = collections.Counter(key(C.poly_brush_text(0, n, v)) for n, v in brushes)
    keep = []
    for blk in cur:
        if only is not None and re.match(r'// fase1_clip \d+ \((\w+)\)', blk)[1] not in only:
            keep.append(blk)
        elif want[key(blk)] > 0:
            want[key(blk)] -= 1
            keep.append(blk)
    used = [int(re.match(r'// fase1_clip (\d+)', blk)[1]) for blk in cur]
    idx = max(used) + 1
    added = 0
    for n, v in brushes:
        k = key(C.poly_brush_text(0, n, v))
        if want[k] > 0:
            want[k] -= 1
            keep.append(C.poly_brush_text(idx, n, v))
            idx += 1
            added += 1
    text = text[:a] + '\n' + '\n'.join(keep) + '\n' + text[b:]
    with open(F.MAP_BO3, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print('[CLIP] %d brushes: quito %d, anado %d' % (len(keep), len(cur) - (len(keep) - added), added))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, 'fence_low_config.json'), encoding='utf-8-sig'))
    tg = terrain_grid(open(F.MAP_BO3, encoding='utf-8').read())
    mesh, bays, length = build(cfg, lambda x, y: float(ground_z(tg[0], tg[1], tg[2], x, y)))
    print('[VALLA] %s: %d tramos, %.0f m, %d verts, %d tris'
          % (cfg['model'], bays, length / F.M, len(mesh.verts), len(mesh.tris)))
    cut_curves(a.dry_run)
    if a.dry_run:
        print('dry-run: no escribo nada')
        return
    for root in (F.BO3, F.REPO):
        F.write_xmodel_bin(os.path.join(root, 'model_export', 'zm_montecalo', F.FOLDER, cfg['model'] + '.XMODEL_BIN'),
                           mesh.verts, mesh.tris, cfg['materials'], cfg['model'],
                           'Generated by tools/entorno/gen_fence_low.py (zm_montecalo)')
    update_gdt(cfg['model'], cfg['materials'])
    update_model_entity(cfg['model'], cfg['map_layer'])
    update_clips()
    shutil.copy2(F.MAP_BO3, F.MAP_REPO)
    print('[MAP] %s (copiado al repo)' % F.MAP_BO3)


if __name__ == '__main__':
    main()
