"""
extract_lidar_extras.py  (Entorno - extrae RGB real y matorral del .LAZ PNOA 2024)
==================================================================================
Lee la nube de puntos PNOA-LiDAR 2024 de la hoja del circuito
(`PNOA_2024_GAL_496-4775_H29_NPC01.LAZ`, no subida a Git por su peso) y genera
dos derivados ligeros en `tools/entorno/lidar/` para `gen_vista.py`:

  1. `rgb_496-4775_1m.png`: ortocolor real a 1 m (1000x1000 RGB 8 bits, norte arriba,
     filtro PNG 'Up' en todas las filas, mismo formato ligero que los relieves).
     Excluye edificios (clase 6) y ruido (clase 7), e inpainta los pocos huecos bajo copa.
  2. `matorral.csv`: grupos reales de vegetacion baja (clase 3) y media (clase 4)
     con altura sobre el suelo entre 0,45 m y 4,0 m en la franja cercana al circuito
     (hasta 40 m fuera del suelo jugable y margen exterior de la valla).

Uso:
  uv run --with laspy --with lazrs --with numpy python tools/entorno/extract_lidar_extras.py --laz "C:\\ruta\\PNOA_2024_GAL_496-4775_H29_NPC01.LAZ"
"""
import argparse
import csv
import json
import math
import os
import struct
import sys
import zlib

import laspy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
LIDAR = os.path.join(HERE, 'lidar')
CFG = json.load(open(os.path.join(HERE, 'vista_config.json'), encoding='utf-8'))
MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')

if HERE not in sys.path:
    sys.path.insert(0, HERE)
from place_kerbs import terrain_grid  # noqa: E402

M = 39.37
E_MIN, N_MIN, SIZE = 496000.0, 4774000.0, 1000


def write_png_rgb_up(path, rgb_north_up):
    """Escribe PNG RGB 8-bit con filtro Up (2) en todas las filas (compatible con lector propio de gen_vista.py)."""
    arr = np.clip(rgb_north_up, 0, 255).astype(np.uint8)
    h, w, c = arr.shape
    assert c == 3
    prev = np.zeros((1, w, 3), dtype=np.uint8)
    diff = ((arr.astype(np.int16) - np.vstack([prev, arr[:-1]]).astype(np.int16)) & 0xFF).astype(np.uint8)
    rows = np.hstack([np.full((h, 1), 2, dtype=np.uint8), diff.reshape(h, w * 3)])
    idat = zlib.compress(rows.tobytes(), 9)

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    with open(path, 'wb') as fh:
        fh.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', idat) + chunk(b'IEND', b''))


def inpaint_rgb(img, mask, max_iters=40):
    """Rellena huecos (~mask) por difusion de 4 vecinos hasta cubrir el 100%."""
    out = img.astype(np.float32).copy()
    valid = mask.copy()
    for _ in range(max_iters):
        if valid.all():
            break
        v = valid.astype(np.float32)
        s_val = np.zeros_like(out)
        s_cnt = np.zeros_like(v)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ys = slice(max(0, dy), SIZE + min(0, dy))
            xs = slice(max(0, dx), SIZE + min(0, dx))
            yd = slice(max(0, -dy), SIZE + min(0, -dy))
            xd = slice(max(0, -dx), SIZE + min(0, -dx))
            s_val[yd, xd] += out[ys, xs] * v[ys, xs, None]
            s_cnt[yd, xd] += v[ys, xs]
        fill = (~valid) & (s_cnt > 0)
        if not fill.any():
            break
        out[fill] = s_val[fill] / s_cnt[fill, None]
        valid[fill] = True
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser(description='Extrae RGB a 1 m y matorral perimetral desde el .LAZ PNOA 2024.')
    ap.add_argument('--laz', required=True, help='Ruta a PNOA_2024_GAL_496-4775_H29_NPC01.LAZ')
    args = ap.parse_args()

    las = laspy.read(args.laz)
    E = np.asarray(las.x, dtype=np.float64)
    N = np.asarray(las.y, dtype=np.float64)
    Z = np.asarray(las.z, dtype=np.float64)
    cls = np.asarray(las.classification, dtype=np.uint8)
    R = (np.asarray(las.red) >> 8).astype(np.float32)
    G = (np.asarray(las.green) >> 8).astype(np.float32)
    B = (np.asarray(las.blue) >> 8).astype(np.float32)

    # ------------------------------------------------------------------ 1. RGB a 1 m
    # Preferimos suelo + vegetacion (2,3,4,5) y usamos 1/12 donde falte; excluimos edificios (6) y ruido (7).
    rgb_ok = (R + G + B) > 0
    ix = np.clip((E - E_MIN).astype(np.int32), 0, SIZE - 1)
    iy = np.clip((N - N_MIN).astype(np.int32), 0, SIZE - 1)  # 0 = sur (N_MIN), 999 = norte

    def raster_rgb(mask):
        cnt = np.zeros((SIZE, SIZE), dtype=np.float32)
        sr = np.zeros((SIZE, SIZE), dtype=np.float32)
        sg = np.zeros((SIZE, SIZE), dtype=np.float32)
        sb = np.zeros((SIZE, SIZE), dtype=np.float32)
        np.add.at(cnt, (iy[mask], ix[mask]), 1.0)
        np.add.at(sr, (iy[mask], ix[mask]), R[mask])
        np.add.at(sg, (iy[mask], ix[mask]), G[mask])
        np.add.at(sb, (iy[mask], ix[mask]), B[mask])
        ok = cnt > 0
        rgb = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
        rgb[..., 0] = np.where(ok, sr / np.maximum(cnt, 1.0), 0.0)
        rgb[..., 1] = np.where(ok, sg / np.maximum(cnt, 1.0), 0.0)
        rgb[..., 2] = np.where(ok, sb / np.maximum(cnt, 1.0), 0.0)
        return rgb, ok

    m_pri = np.isin(cls, [2, 3, 4, 5]) & rgb_ok
    m_sec = np.isin(cls, [1, 12]) & rgb_ok
    rgb_pri, ok_pri = raster_rgb(m_pri)
    rgb_sec, ok_sec = raster_rgb(m_sec)
    rgb = np.where(ok_pri[..., None], rgb_pri, rgb_sec)
    ok = ok_pri | ok_sec
    filled_pct = 100.0 * ok.mean()
    rgb_full = inpaint_rgb(rgb, ok)
    # Guardar norte arriba (igual que relieve_496-4775_1m.png)
    rgb_path = os.path.join(LIDAR, 'rgb_496-4775_1m.png')
    write_png_rgb_up(rgb_path, rgb_full[::-1])
    print(f'[RGB]      {rgb_path} ({os.path.getsize(rgb_path) / 1024:.0f} KB, cobertura directa {filled_pct:.2f}%)')

    # ------------------------------------------------------------------ 2. Matorral (clases 3 y 4)
    # Cota de suelo a 1 m desde clase 2 (con inpainting para huecos bajo matorral denso)
    m_grd = cls == 2
    gsum = np.zeros((SIZE, SIZE), dtype=np.float64)
    gcnt = np.zeros((SIZE, SIZE), dtype=np.float64)
    np.add.at(gsum, (iy[m_grd], ix[m_grd]), Z[m_grd])
    np.add.at(gcnt, (iy[m_grd], ix[m_grd]), 1.0)
    gok = gcnt > 0
    ggrid = np.where(gok, gsum / np.maximum(gcnt, 1.0), 0.0).astype(np.float32)
    # Rellenar huecos de suelo bajo matorral denso
    g_rgb = np.repeat(ggrid[..., None], 3, axis=-1)
    # Reutilizamos difusion en float64
    gv = ggrid.copy()
    gm = gok.copy()
    for _ in range(25):
        if gm.all():
            break
        vf = gm.astype(np.float32)
        sv = np.zeros_like(gv)
        sc = np.zeros_like(vf)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ys = slice(max(0, dy), SIZE + min(0, dy))
            xs = slice(max(0, dx), SIZE + min(0, dx))
            yd = slice(max(0, -dy), SIZE + min(0, -dy))
            xd = slice(max(0, -dx), SIZE + min(0, -dx))
            sv[yd, xd] += gv[ys, xs] * vf[ys, xs]
            sc[yd, xd] += vf[ys, xs]
        fill = (~gm) & (sc > 0)
        if not fill.any():
            break
        gv[fill] = sv[fill] / sc[fill]
        gm[fill] = True

    enc = CFG['encaje']
    ang = math.radians(enc['giro_grados'])
    ca, sa, scale = math.cos(ang), math.sin(ang), enc['escala']
    e0, n0 = enc['e0'], enc['n0']

    xs_g, ys_g, _ = terrain_grid(open(MAP_REPO, encoding='utf-8').read())
    rx0, rx1, ry0, ry1 = xs_g[0] / M, xs_g[-1] / M, ys_g[0] / M, ys_g[-1] / M

    u = (E - e0) / scale
    v = (N - n0) / scale
    xm = ca * u + sa * v
    ym = -sa * u + ca * v
    d_rect = np.hypot(xm - np.clip(xm, rx0, rx1), ym - np.clip(ym, ry0, ry1))

    # Seleccionamos puntos de clase 3 y 4 (0.45..4.5 m) y sotobosque bajo de clase 5 (1.5..4.5 m)
    m_sh = np.isin(cls, [3, 4, 5]) & (d_rect <= 35.0)
    se, sn, sz, scls = E[m_sh], N[m_sh], Z[m_sh], cls[m_sh]
    sxm, sym = xm[m_sh], ym[m_sh]
    six = np.clip((se - E_MIN).astype(np.int32), 0, SIZE - 1)
    siy = np.clip((sn - N_MIN).astype(np.int32), 0, SIZE - 1)
    sh = sz - gv[siy, six]
    valid = ((scls != 5) & (sh >= 0.45) & (sh <= 4.5)) | ((scls == 5) & (sh >= 1.5) & (sh <= 4.5))
    se, sn, sh, scls, sxm, sym = se[valid], sn[valid], sh[valid], scls[valid], sxm[valid], sym[valid]

    # Agrupar en celdas de 2x2 m
    cells = {}
    bx = np.floor(se / 2.0).astype(np.int32)
    by = np.floor(sn / 2.0).astype(np.int32)
    for k in range(len(se)):
        key = (int(bx[k]), int(by[k]))
        cells.setdefault(key, []).append(k)

    cands = []
    for key, idxs in cells.items():
        if len(idxs) < 2:
            continue
        arr_e = se[idxs]
        arr_n = sn[idxs]
        arr_h = sh[idxs]
        arr_c = scls[idxs]
        arr_xm = sxm[idxs]
        arr_ym = sym[idxs]
        ce, cn = float(arr_e.mean()), float(arr_n.mean())
        h85 = float(np.percentile(arr_h, 85))
        dom_cls = 4 if ((arr_c >= 4).mean() >= 0.30 or h85 >= 1.05) else 3
        cands.append((ce, cn, h85, dom_cls, len(idxs), float(arr_xm.mean()), float(arr_ym.mean())))

    # Ordenar por densidad/altura y adelgazar con espaciado natural
    cands.sort(key=lambda r: (r[3], r[4], r[2]), reverse=True)
    kept = []
    for c in cands:
        min_d = 2.4 if c[3] == 4 else 1.8
        min_d2 = min_d * min_d
        if any((c[0] - k[0]) ** 2 + (c[1] - k[1]) ** 2 < min_d2 for k in kept):
            continue
        kept.append(c)

    csv_path = os.path.join(LIDAR, 'matorral.csv')
    with open(csv_path, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['este', 'norte', 'altura_m', 'clase', 'puntos', 'mapa_x', 'mapa_y'])
        for ce, cn, h85, dom_cls, npts, mx, my in kept:
            w.writerow([f'{ce:.2f}', f'{cn:.2f}', f'{h85:.2f}', dom_cls, npts, f'{mx * M:.1f}', f'{my * M:.1f}'])
    c4 = sum(1 for r in kept if r[3] == 4)
    c3 = sum(1 for r in kept if r[3] == 3)
    print(f'[MATORRAL] {csv_path}: {len(kept)} grupos (clase 4 medio={c4}, clase 3 bajo={c3})')


if __name__ == '__main__':
    main()
