"""
gen_vista.py  (Entorno - fondo real de Montecalo a partir del LiDAR del IGN)
============================================================================
Genera el paisaje que rodea el circuito con el relieve y los arboles reales
(datos en `tools/entorno/lidar/`, ajustes en `tools/entorno/vista_config.json`):

  - `mc_env_vista_terrain_01..08`: relieve en 8 sectores. Empieza justo en el borde de los
    Terrain Patches jugables (misma cota) y llega al horizonte. Hasta `radio_exacto_m` (300 m)
    va a escala y en su sitio; mas lejos se acerca y se reduce a la vez, de forma que desde el
    circuito se ve con el mismo angulo que en la realidad.
    Su textura son losetas `mc_mat_vista_monte_NN` (color y normal) que pinta vista_terreno.py.
  - `mc_env_vista_trees_01..08`: arboles del LiDAR (posicion y altura reales) como planos
    cruzados con textura. Se descartan los que el monte tapa desde el circuito.
  - `mc_env_vista_road`: la carretera nacional real (sur del mapa) con sus lineas.
  - Arboles nativos `p7_foliage_tree_albizia_tall_full` para los mas cercanos a la valla.

En el `.map` toca SOLO: las 6 caras de la caja de cielo (`sky`), una linea de capa y su bloque
`BEGIN/END_AUTO_MONTECALO_VISTA_ENTS`. Nada tiene colision ni entra en los
Terrain Patches, asi que no afecta al NavMesh, ni a las zonas.

`volume_sun`, `umbra_volume` y `volume_fpstool` se quedan como estan: solo cubren lo jugable,
igual que `umbra_volume`/`volume_fpstool` en el ejemplo `mp_combine.map` de Treyarch.

Es idempotente. Solo necesita Python + numpy.

Uso:
  uv run --offline --with numpy python tools/entorno/gen_vista.py [--only-textures] [--dry-run] [--no-bo3]
"""
import argparse
import csv
import json
import math
import multiprocessing
import os
import re
import struct
import sys
import uuid
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from xbin_write import write_xmodel_bin  # noqa: E402
from place_kerbs import terrain_grid, ground_z  # noqa: E402
from castillo_sitio import Sitio  # noqa: E402
import vista_terreno  # noqa: E402

LIDAR = os.path.join(HERE, 'lidar')
CFG = json.load(open(os.path.join(HERE, 'vista_config.json'), encoding='utf-8'))
GDT = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
TEX_DIR = os.path.join(BO3, 'texture_assets', 'zm_montecalo')
FOLDER = '05_entorno'
LAYER = '000_Global/14_Fondo_Real'
# Plantillas del GDT y escritura de TIFF: copia propia, para no depender de gen_paddock_tents.py.
IMG_BLOCK = '''\t"{name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "texture_assets\\\\zm_montecalo\\\\{name}.tif"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "{comp}"
\t\t"coreSemantic" "sRGB3chAlpha"
\t\t"doNotResize" "0"
\t\t"forceStreaming" "0"
\t\t"fromAlpha" "0"
\t\t"germanUnsafe" "0"
\t\t"glossVarianceScale" "1"
\t\t"himipStreaming" "0"
\t\t"imageType" "Texture"
\t\t"japaneseUnsafe" "0"
\t\t"legallyApproved" "0"
\t\t"matureContent" "0"
\t\t"mipBase" "1/1"
\t\t"mipMask" ""
\t\t"mipMode" "Average"
\t\t"mipNorm" "0"
\t\t"noMipMaps" "0"
\t\t"noPicMip" "0"
\t\t"premulAlpha" "0"
\t\t"semantic" "diffuseMap"
\t\t"streamable" "1"
\t\t"textureAtlasColumnCount" "1"
\t\t"textureAtlasRowCount" "1"
\t\t"type" "image"
\t}}'''

MAT_ALPHA_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
\t\t"alphaTest" "GE128"
\t\t"cullFace" "None"
\t\t"colorMap" "{img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit_alphatest"
\t\t"surfaceType" "plastic"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

MAT_LIT_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit"
\t\t"surfaceType" "dirt"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

XM_BLOCK = '''\t"{name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "None"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\{folder}\\\\{name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats}"
\t\t"noCastShadow" "0"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def write_tif_rgba(path, arr):
    h, w, _ = arr.shape
    raw = np.clip(arr, 0, 255).astype(np.uint8).tobytes()
    header = struct.pack('<2sHI', b'II', 42, 8)
    off_bps = 8 + 2 + 12 * 10 + 4
    off_px = off_bps + 8
    entries = [
        (256, 4, 1, w), (257, 4, 1, h), (258, 3, 4, off_bps),
        (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, off_px),
        (277, 3, 1, 4), (278, 4, 1, h), (279, 4, 1, len(raw)),
        (338, 3, 1, 2),
    ]
    ifd = struct.pack('<H', len(entries))
    for tag, typ, cnt, val in entries:
        ifd += struct.pack('<HHII', tag, typ, cnt, val)
    ifd += struct.pack('<I', 0)
    bps = struct.pack('<4H', 8, 8, 8, 8)
    with open(path, 'wb') as fh:
        fh.write(header + ifd + bps + raw)


def write_tif_rgb(path, arr):
    """TIFF RGB de 8 bits sin comprimir (las losetas del relieve no llevan alfa: ocupan un cuarto menos)."""
    h, w, _ = arr.shape
    raw = np.ascontiguousarray(arr, np.uint8).tobytes()
    bps = 8 + 2 + 12 * 9 + 4
    rows = [(256, 4, 1, w), (257, 4, 1, h), (258, 3, 3, bps), (259, 3, 1, 1), (262, 3, 1, 2), (273, 4, 1, bps + 6),
            (277, 3, 1, 3), (278, 4, 1, h), (279, 4, 1, len(raw))]
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<2sHIH', b'II', 42, 8, len(rows)) + b''.join(struct.pack('<HHII', *r) for r in rows)
                 + struct.pack('<I3H', 0, 8, 8, 8) + raw)


BEGIN = '// === BEGIN_AUTO_MONTECALO_VISTA_ENTS ==='
END = '// === END_AUTO_MONTECALO_VISTA_ENTS ==='

GDT_ANCHOR = 'mc_env_log_pile_west'
MAP_ANCHOR = '// === BEGIN_AUTO_MONTECALO_FASE3_2_ENTS ==='

M = 39.37                                         # 1 m en unidades de BO3
SECTORS = 8
IMG_TREE = 'mc_img_vista_trees_c'
MAT_TREE = 'mc_mat_vista_trees'
OLD_WOOD = ('mc_mat_vista_bosque', 'mc_img_vista_bosque_c')   # relleno del bosque del 27-dic, retirado
OLD_TERRAIN = ('mc_mat_vista_terrain', 'mc_img_vista_terrain_c')   # una sola textura para todo; sustituida por losetas
MAT_ROAD = 't7_asphalt_damaged_dark_wet'          # el mismo de mc_env_north_road
MAT_LINE = 'mc_mat_plastic_white'
ROAD_MATS = [MAT_ROAD, MAT_LINE]


# --------------------------------------------------------------------------- datos reales
def read_png(path):
    """PNG gris de 8/16 bits con filtro 'Up' en todas las filas (como los de lidar/), norte arriba."""
    b = open(path, 'rb').read()
    i, idat = 8, b''
    while i < len(b):
        n, tag = struct.unpack_from('>I4s', b, i)
        body = b[i + 8:i + 8 + n]
        if tag == b'IHDR':
            w, h, depth, color = struct.unpack_from('>IIBB', body)
        elif tag == b'IDAT':
            idat += body
        i += 12 + n
    assert color == 0, path
    bpp = depth // 8
    raw = np.frombuffer(zlib.decompress(idat), np.uint8).reshape(h, 1 + w * bpp)
    if not (raw[:, 0] == 2).all():
        raise RuntimeError(path + ': PNG reguardado con otro programa; restaurarlo desde Git')
    px = np.cumsum(raw[:, 1:], axis=0, dtype=np.uint32).astype(np.uint8)
    return np.frombuffer(px.tobytes(), '>u2' if bpp == 2 else np.uint8).reshape(h, w)[::-1].astype(float)


def read_png_rgb(path):
    """PNG RGB de 8 bits con filtro 'Up' en todas las filas (rgb_496-4775_1m.png), devuelve sur-a-norte."""
    b = open(path, 'rb').read()
    i, idat = 8, b''
    while i < len(b):
        n, tag = struct.unpack_from('>I4s', b, i)
        body = b[i + 8:i + 8 + n]
        if tag == b'IHDR':
            w, h, depth, color = struct.unpack_from('>IIBB', body)
        elif tag == b'IDAT':
            idat += body
        i += 12 + n
    assert color == 2 and depth == 8, path
    raw = np.frombuffer(zlib.decompress(idat), np.uint8).reshape(h, 1 + w * 3)
    if not (raw[:, 0] == 2).all():
        raise RuntimeError(path + ': PNG reguardado con otro programa; restaurarlo desde Git')
    px = np.cumsum(raw[:, 1:], axis=0, dtype=np.uint32).astype(np.uint8)
    return px.reshape(h, w, 3)[::-1].astype(np.float32)


def bilinear(g, fx, fy):
    """Muestrea la malla g[fila=norte, col=este] en indices reales, sujetando al borde."""
    fx = np.clip(fx, 0, g.shape[1] - 1.001)
    fy = np.clip(fy, 0, g.shape[0] - 1.001)
    x0, y0 = fx.astype(int), fy.astype(int)
    ax, ay = fx - x0, fy - y0
    if g.ndim == 3:
        ax = ax[..., None]
        ay = ay[..., None]
    return ((g[y0, x0] * (1 - ax) + g[y0, x0 + 1] * ax) * (1 - ay)
            + (g[y0 + 1, x0] * (1 - ax) + g[y0 + 1, x0 + 1] * ax) * ay)


class Real:
    """Relieve, RGB real y bosque consultables en metros del mapa (x, y = unidades / 39,37)."""

    def __init__(self):
        self.d1 = read_png(os.path.join(LIDAR, 'relieve_496-4775_1m.png')) / 100.0
        self.d5 = read_png(os.path.join(LIDAR, 'relieve_entorno_5m.png')) / 100.0
        self.forest = read_png(os.path.join(LIDAR, 'bosque_5m.png')) / 255.0
        rgb_path = os.path.join(LIDAR, 'rgb_496-4775_1m.png')
        self.rgb1 = read_png_rgb(rgb_path) if os.path.exists(rgb_path) else None
        k = CFG['encaje']
        self.e0, self.n0, self.s, self.z0 = k['e0'], k['n0'], k['escala'], k['cota_m']
        a = math.radians(k['giro_grados'])
        self.c, self.i = math.cos(a), math.sin(a)

    def to_real(self, x, y):
        return (self.e0 + self.s * (self.c * x - self.i * y), self.n0 + self.s * (self.i * x + self.c * y))

    def to_map(self, e, n):
        u, v = (e - self.e0) / self.s, (n - self.n0) / self.s
        return self.c * u + self.i * v, -self.i * u + self.c * v

    def z(self, x, y):
        e, n = self.to_real(x, y)
        far = bilinear(self.d5, (e - 493500) / 5, (n - 4771800) / 5)
        fx, fy = e - 496000, n - 4774000
        w = np.clip(np.minimum(np.minimum(fx, 1000 - fx), np.minimum(fy, 1000 - fy)) / 25, 0, 1)
        return (far * (1 - w) + bilinear(self.d1, fx - 0.5, fy - 0.5) * w - self.z0) / self.s

    def is_forest(self, x, y):
        e, n = self.to_real(x, y)
        return bilinear(self.forest, (e - 493500) / 5, (n - 4771800) / 5) > 0.5


# --------------------------------------------------------------------------- superficie del fondo
class Vista:
    def __init__(self, map_text):
        self.real = Real()
        self.xs, self.ys, self.g = terrain_grid(map_text)
        self.rect = (self.xs[0] / M, self.xs[-1] / M, self.ys[0] / M, self.ys[-1] / M)
        self.cx, self.cy = CFG['centro_m']
        self.r0, self.r1, self.rr = CFG['radio_exacto_m'], CFG['radio_total_m'], CFG['radio_real_m']
        self.k = (self.r1 - self.r0) / (self.rr - self.r0)
        self.sitio = Sitio(CFG) if CFG.get('castillo') else None
        axis = self.sitio.axis if self.sitio else np.array(CFG['nacional']['eje_m'], float)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(axis, axis=0).T))]
        t = np.arange(0, s[-1], 2.0)
        self.road = np.stack([np.interp(t, s, axis[:, 0]), np.interp(t, s, axis[:, 1])], 1)

    def factor(self, x, y):
        """Cuanto mas lejos esta en la realidad que en el juego (1 dentro del radio exacto)."""
        g = np.hypot(x - self.cx, y - self.cy)
        r = np.where(g < self.r0, g, np.minimum(self.r0 + (g - self.r0) / self.k, self.rr))
        return np.where(g < self.r0, 1.0, r / np.maximum(g, 1.0))

    def source(self, x, y):
        f = self.factor(x, y)
        return self.cx + (x - self.cx) * f, self.cy + (y - self.cy) * f, f

    def edge(self, x, y):
        """Distancia al rectangulo jugable y punto mas cercano de su borde."""
        x0, x1, y0, y1 = self.rect
        px, py = np.clip(x, x0, x1), np.clip(y, y0, y1)
        return np.hypot(x - px, y - py), px, py

    def z(self, x, y):
        """Cota de juego (m): igual a la del suelo jugable en el borde y real a partir de 25 m."""
        sx, sy, f = self.source(x, y)
        z = CFG['ojo_m'] + (self.real.z(sx, sy) - CFG['ojo_m']) / f
        d, px, py = self.edge(x, y)
        w = np.clip(d / 25.0, 0, 1)
        w = w * w * (3 - 2 * w)
        return ground_z(self.xs, self.ys, self.g, px * M, py * M) / M * (1 - w) + z * w

    def road_dist(self, x, y):
        d = np.full(np.shape(x), 1e9)
        for a, b in zip(self.road[:-1:8], self.road[8::8]):
            v = b - a
            t = np.clip(((x - a[0]) * v[0] + (y - a[1]) * v[1]) / (v @ v), 0, 1)
            d = np.minimum(d, np.hypot(x - a[0] - t * v[0], y - a[1] - t * v[1]))
        return d

    def road_z(self):
        z = self.z(self.road[:, 0], self.road[:, 1])
        z = np.convolve(np.pad(z, 8, 'edge'), np.ones(17) / 17, 'valid')
        return self.sitio.road_profile(z) if self.sitio else z

    def visible(self, x, y, top):
        """True si la punta (x, y, top) se ve por encima del terreno desde el circuito o la muralla."""
        eyes = [(53.3, -25.0, 14.5), (34.7, -29.5, 10.5), (0.0, -10.0, 6.0), (-55.0, -30.0, 4.0),
                (-20.0, -48.0, 4.0), (60.0, 2.0, 10.0)]
        if self.sitio:                            # y desde lo alto de la muralla del castillo, que se pisa
            c, z = self.sitio.c, self.sitio.z0 + 8.0
            eyes += [(c[0] + 16 * math.cos(q), c[1] + 16 * math.sin(q), z) for q in np.arange(0, 6.2, math.pi / 4)]
        out = np.zeros(len(x), bool)
        for ex, ey, ez in eyes:
            ok = np.ones(len(x), bool)
            for t in np.linspace(0.04, 0.985, 70):
                px, py = ex + (x - ex) * t, ey + (y - ey) * t
                ok &= self.z(px, py) < ez + (top - ez) * t + 0.5
            out |= ok
        return out


# --------------------------------------------------------------------------- mallas
def sector_of(v, x, y):
    a = np.arctan2(y - v.cy, x - v.cx) % (2 * math.pi)
    return np.minimum((a / (2 * math.pi) * SECTORS).astype(int), SECTORS - 1)


class Mesh:
    """Caras con sentido antihorario visto desde fuera; al guardar se invierte (convencion XMODEL_BIN)."""

    def __init__(self):
        self.verts, self.tris = [], []

    def add(self, pts, faces, mat, normals, uvs):
        b = len(self.verts)
        self.verts += [tuple(float(c) * M for c in p) for p in pts]
        for f in faces:
            self.tris.append((mat, [(b + i, tuple(normals[i]), tuple(uvs[i])) for i in (f[0], f[2], f[1])]))


def build_terrain(v):
    """Relieve en sectores. Material y UV los pone despues terrain_tiles()."""
    x0, x1, y0, y1 = v.rect
    # contorno: vertices del borde jugable cada ~2 m + abanicos en las 4 esquinas
    ex, ey = v.xs[::4] / M, v.ys[::4] / M
    per = ([(a, y0, 0, -1) for a in ex] + [(x1, b, 1, 0) for b in ey]
           + [(a, y1, 0, 1) for a in ex[::-1]] + [(x0, b, -1, 0) for b in ey[::-1]])
    cols = []
    for a, b in zip(per, per[1:] + per[:1]):
        cols.append(a)
        if a[2:] != b[2:]:                        # esquina: girar 90 grados en pasos de 7,5
            t0 = math.atan2(a[3], a[2])
            k = 6 if v.sitio and a[0] == x0 and a[1] == y0 else 1   # esquina del castillo: mas fina
            cols += [(a[0], a[1], math.cos(t0 + math.radians(7.5 * i / k)), math.sin(t0 + math.radians(7.5 * i / k)))
                     for i in range(1, 12 * k)]
    cols = np.array(cols)
    d = np.r_[-0.5, 0.0, 1.0, 2.5, 4.5, 7, 10, 13.5, 17, 21, 25, np.arange(29.5, 100, 5),
              np.geomspace(100, v.r1 - 62, 30)]
    x = cols[None, :, 0] + d[:, None] * cols[None, :, 2]
    y = cols[None, :, 1] + d[:, None] * cols[None, :, 3]
    z = v.z(x, y)
    z[0] -= 0.4                                   # faldon bajo el suelo jugable: tapa rendijas
    rd = v.road_dist(x, y)
    # bajo la nacional el terreno queda siempre por debajo del asfalto, con talud suave a los lados
    k = np.argmin(np.hypot(x[..., None] - v.road[::2, 0], y[..., None] - v.road[::2, 1]), -1)
    cap = v.road_z()[::2][k] - 0.35 + np.maximum(rd - CFG['nacional']['ancho_m'] / 2 - 5, 0) * 0.5
    z = np.where(d[:, None] > 0.5, np.minimum(z, cap), z)
    if v.sitio:                                   # el parche fino de castillo_sitio.py tapa esta zona: bajar lo que asome
        g = v.sitio.ground(v, x, y)
        near = (np.hypot(x - v.sitio.c[0], y - v.sitio.c[1]) < 75) | (rd < 60) & (x < -205)
        z = np.where(near & (np.abs(g - v.z(x, y)) > .05), np.minimum(z, g - .8), z)
    nr, nc = x.shape
    P = np.stack([x, y, z], -1)
    du = np.roll(P, -1, 1) - np.roll(P, 1, 1)
    dv = np.gradient(P, axis=0)
    N = np.cross(dv, du)
    norm = np.linalg.norm(N, axis=-1, keepdims=True)
    bad = norm[..., 0] < 1e-9
    N = np.where(bad[..., None], np.array([0.0, 0.0, 1.0]), N / np.maximum(norm, 1e-9))
    N[N[..., 2] < 0] *= -1
    # descartar lo que el propio monte tapa
    vis = v.visible(x.ravel(), y.ravel(), z.ravel() + 2.0).reshape(x.shape) | (d[:, None] < 250)
    for ax in (0, 1):                             # una celda de margen alrededor de lo visible
        vis = vis | np.roll(vis, 1, ax) | np.roll(vis, -1, ax)
    sec = sector_of(v, x, y)
    out = [Mesh() for _ in range(SECTORS)]
    index = [dict() for _ in range(SECTORS)]
    for r in range(nr - 1):
        for c in range(nc):
            q = [(r, c), (r + 1, c), (r + 1, (c + 1) % nc), (r, (c + 1) % nc)]
            if not any(vis[p] for p in q):
                continue
            k = sec[q[0]]
            mat = 0
            m, ix = out[k], index[k]
            for p in q:
                if p not in ix:
                    ix[p] = len(m.verts)
                    m.verts.append(tuple(P[p] * M))
            for t in ((0, 1, 2), (0, 2, 3)):
                a, b, c_ = (q[i] for i in t)
                n = np.cross(P[b] - P[a], P[c_] - P[a])
                if np.linalg.norm(n) < 1e-6:
                    continue
                o = (a, c_, b) if n[2] > 0 else (a, b, c_)
                m.tris.append((mat, [(ix[p], tuple(N[p]), (0, 0)) for p in o]))
    return out


def build_patch(v):
    """Terreno fino del castillo, la explanada y el tramo nuevo de la nacional."""
    x, y, z, cells, _ = v.sitio.patch(v)
    gz_y, gz_x = np.gradient(z, y[:, 0], x[0])
    n = np.stack([-gz_x, -gz_y, np.ones_like(z)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    m, ix = Mesh(), {}
    for i, j in zip(*np.nonzero(cells)):
        q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
        for p in q:
            if p not in ix:
                ix[p] = len(m.verts)
                m.verts.append((x[p] * M, y[p] * M, z[p] * M))
        for t in ((0, 2, 1), (0, 3, 2)):
            m.tris.append((0, [(ix[q[k]], tuple(n[q[k]]), (0, 0)) for k in t]))
    return m


def build_road(v):
    m = Mesh()
    p = v.road
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    nrm = np.stack([-t[:, 1], t[:, 0]], 1)
    z = v.road_z()
    n = len(p)
    up = (0.0, 0.0, 1.0)
    half = CFG['nacional']['ancho_m'] / 2
    s = np.arange(n) * 2.0 * M / 256

    def top(o):
        # donde la nacional pisa la hierba sur del suelo jugable, sigue sus baches sin hundirse
        q = p + nrm * o
        inside = v.edge(q[:, 0], q[:, 1])[0] < 6.0
        return np.where(inside, np.maximum(z, v.z(q[:, 0], q[:, 1])), z)

    def strip(o0, o1, dz0, dz1, mat):
        pts = np.r_[np.c_[p + nrm * o0, top(o0) + dz0], np.c_[p + nrm * o1, top(o1) + dz1]]
        uvs = np.r_[np.c_[np.full(n, o0 * M / 256), s], np.c_[np.full(n, o1 * M / 256), s]]
        faces = []
        for i in range(n - 1):
            for f in ((i, i + 1, n + i + 1), (i, n + i + 1, n + i)):
                a, b, c = (pts[j] for j in f)
                faces.append(f if np.cross(b - a, c - a)[2] >= 0 else (f[0], f[2], f[1]))
        m.add(pts, faces, mat, [up] * (2 * n), uvs)

    for a, b in zip(np.linspace(-half, half, 13)[:-1], np.linspace(-half, half, 13)[1:]):
        strip(a, b, 0.12, 0.12, 0)
    strip(-half - 1.6, -half, -0.7, 0.12, 0)      # taludes laterales: sin hueco bajo el asfalto
    strip(half, half + 1.6, 0.12, -0.7, 0)
    for o in (-half + 0.7, 0.0, half - 0.7):
        strip(o - 0.09, o + 0.09, 0.15, 0.15, 1)
    return m


def collect_trees(v, map_text):
    rows = list(csv.DictReader(open(os.path.join(LIDAR, 'arboles.csv'), encoding='utf-8')))
    e, n, h = (np.array([float(r[k]) for r in rows]) for k in ('este', 'norte', 'altura_m'))
    x, y = v.real.to_map(e, n)
    keep = np.hypot(x - v.cx, y - v.cy) < v.r0
    x, y, h = x[keep], y[keep], h[keep]
    d = v.edge(x, y)[0]
    hx, hy = (c / M for c in CFG['helicoptero_libre']['xy'])
    ok = ((d > 2.0) & (v.road_dist(x, y) > CFG['nacional']['ancho_m'] / 2 + 2)
          & (np.hypot(x - hx, y - hy) > CFG['helicoptero_libre']['radio'] / M))
    x, y, h, d = x[ok], y[ok], h[ok], d[ok]
    z = v.z(x, y)
    vis = v.visible(x, y, z + h)
    x, y, z, h, d = x[vis], y[vis], z[vis], h[vis], d[vis]
    near = d < CFG['arboles_nativos_hasta_m']
    ap = CFG.get('arboles_planos', {})
    # mas alla del radio exacto: bosque reducido a la misma escala que el monte
    rng = np.random.default_rng(20241224)
    m = int(ap.get('lejanos_muestras', 9000))
    a = rng.random(m) * 2 * math.pi
    g = v.r0 + rng.random(m) * (v.r1 - v.r0 - 15)
    fx, fy = v.cx + g * np.cos(a), v.cy + g * np.sin(a)
    sx, sy, f = v.source(fx, fy)
    fh = rng.choice(h[h > 8], m) / f * 1.15
    ok = v.real.is_forest(sx, sy)
    fx, fy, fh = fx[ok], fy[ok], fh[ok]
    if v.sitio:                                   # sin arboles en el castillo, la explanada, la carretera ni la vista desde la pasarela
        ok = ((v.sitio.ring_dist(fx, fy) > 24) & (v.sitio.plaza_dist(fx, fy) > 9)
              & (v.road_dist(fx, fy) > CFG['nacional']['ancho_m'] / 2 + 4))
        fx, fy, fh = fx[ok], fy[ok], fh[ok]
    fz = v.sitio.ground(v, fx, fy) if v.sitio else v.z(fx, fy)
    vis = v.visible(fx, fy, fz + fh)
    native = np.stack([x[near], y[near], z[near], h[near]], 1)
    cx, cy, cz, ch, cd = x[~near], y[~near], z[~near], h[~near], d[~near]
    sep_far = float(ap.get('separacion_lejos_m', 0.0))
    far_from = float(ap.get('desde_lejos_m', 60.0))
    if sep_far > 0.0 and len(cx):
        # Evita apilar varios billboards del LiDAR en la misma celda lejos del circuito (reduce overdraw)
        keep_c = np.ones(len(cx), dtype=bool)
        seen = set()
        for idx in np.argsort(-ch):
            if cd[idx] < far_from:
                continue
            cell = (int(math.floor(cx[idx] / sep_far)), int(math.floor(cy[idx] / sep_far)))
            if cell in seen:
                keep_c[idx] = False
            else:
                seen.add(cell)
        cx, cy, cz, ch = cx[keep_c], cy[keep_c], cz[keep_c], ch[keep_c]
    cards = np.r_[np.stack([cx, cy, cz, ch], 1),
                  np.stack([fx[vis], fy[vis], fz[vis], fh[vis]], 1)]
    return native, cards


def collect_screen(v, native, cards):
    """Franja de arboles jovenes, iguales a los de `cards`, que tapa el hueco entre los troncos desde el circuito."""
    k = CFG['pantalla']
    rng = np.random.default_rng(20261228)
    d0, d1 = k['franja_m']
    x0, x1, y0, y1 = v.rect
    x = rng.uniform(x0 - d1, x1 + d1, 40000)
    y = rng.uniform(y0 - d1, y1 + d1, 40000)
    d = v.edge(x, y)[0]
    ok = (d > d0) & (d < d1) & v.real.is_forest(x, y) & (v.road_dist(x, y) > CFG['nacional']['ancho_m'] / 2 + 6)
    if v.sitio:                                   # el castillo tiene que seguir viendose desde la pasarela
        a = np.array(k['pasarela_m'], float)
        n = np.hypot(*(v.sitio.c - a))
        u = (v.sitio.c - a) / n
        s, t = (x - a[0]) * u[0] + (y - a[1]) * u[1], (y - a[1]) * u[0] - (x - a[0]) * u[1]
        ok &= ~((s > 0) & (np.abs(t) < 4 + 45 * s / n))
    x, y = x[ok], y[ok]
    h = rng.uniform(*k['altura_m'], len(x))
    z = v.z(x, y)
    vis = v.visible(x, y, z + h)
    real = np.r_[native[:, :2], cards[:, :2]]
    out = []
    for a in np.stack([x, y, z, h], 1)[vis]:
        if (np.hypot(*(real - a[:2]).T).min() > k['separa_reales_m']
                and all(math.hypot(a[0] - b[0], a[1] - b[1]) > k['separacion_m'] for b in out)):
            out.append(a)
    return np.array(out)


def collect_shrubs(v, native):
    """Matorral y arbustos reales del LiDAR (clases 3, 4 y sotobosque 5) pegados a vallas y talud."""
    path = os.path.join(LIDAR, 'matorral.csv')
    mc = CFG.get('matorral')
    if not mc or not os.path.exists(path):
        return []
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    if not rows:
        return []
    e = np.array([float(r['este']) for r in rows])
    n = np.array([float(r['norte']) for r in rows])
    h = np.array([float(r['altura_m']) for r in rows])
    cls = np.array([int(r['clase']) for r in rows])
    x, y = v.real.to_map(e, n)
    xu, yu = x * M, y * M

    d_edge = v.edge(x, y)[0]
    d_road = v.road_dist(x, y)
    hx, hy = (c / M for c in CFG['helicoptero_libre']['xy'])
    d_heli = np.hypot(x - hx, y - hy)

    sf = np.array(mc['valla_sur_u'], float) / M
    nf = np.array(mc['valla_norte_u'], float) / M
    wins = np.array(mc['ventanas_sur_u'], float) / M
    d_win = np.min(np.hypot(x[:, None] - wins[None, :, 0], y[:, None] - wins[None, :, 1]), axis=1)

    # Distancia a la carretera norte-oeste (Zona 5) para poder poblar su talud exterior sin pisar la calzada
    nroad_path = os.path.join(REPO, 'model_export', 'zm_montecalo', FOLDER, 'mc_env_north_road.XMODEL_BIN')
    d_nroad_m = np.full(len(x), 999.0)
    if os.path.exists(nroad_path):
        sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
        from xbin_mesh import parse as parse_xbin  # noqa: E402
        vr, _ = parse_xbin(nroad_path)
        vr_xy = np.array(vr[::6], float)[:, :2] / M
        d_nroad_m = np.min(np.hypot(x[:, None] - vr_xy[None, :, 0], y[:, None] - vr_xy[None, :, 1]), axis=1)

    # 4 franjas visibles y seguras (estrictamente fuera de lo jugable y de la calzada):
    max_d = float(mc['hasta_m'])
    #   1) Margen sur pegado por fuera de la valla sur (incluso dentro del rectangulo jugable)
    in_sf_x = (x >= sf[0, 0]) & (x <= sf[-1, 0])
    sf_y = np.interp(np.clip(x, sf[0, 0], sf[-1, 0]), sf[:, 0], sf[:, 1])
    d_south_fence = sf_y - y
    south_margin = in_sf_x & (d_south_fence >= float(mc['margen_valla_sur_m'])) & (d_south_fence <= max_d)

    #   2) Margen oeste por fuera de la valla oeste (al sur de la pila de troncos)
    west_margin = (xu < -2040.0 - float(mc['margen_valla_oeste_m']) * M) & (yu < -1450.0) & (d_nroad_m > 5.0) & (d_edge <= max_d)

    #   3) Talud exterior de la carretera norte-oeste (Zona 5): por fuera de la calzada hacia el monte
    nf_y = np.interp(np.clip(x, nf[0, 0], nf[-1, 0]), nf[:, 0], nf[:, 1])
    talud_margin = (d_nroad_m >= 3.2) & (d_nroad_m <= max_d) & (y > nf_y + 5.5) & (xu >= -2550.0) & (xu <= 2500.0)

    #   4) Resto del perimetro inmediato fuera del rectangulo jugable (detras del Bar, talud alto, etc.)
    out_rect = (d_edge >= 1.5) & (d_edge <= max_d)

    ok = ((south_margin | west_margin | talud_margin | out_rect)
          & (d_road > CFG['nacional']['ancho_m'] / 2 + 2.5)
          & (d_heli > CFG['helicoptero_libre']['radio'] / M)
          & (d_win > float(mc['ventanas_libres_m'])))
    if len(native) > 0:
        d_tree = np.min(np.hypot(x[:, None] - native[None, :, 0], y[:, None] - native[None, :, 1]), axis=1)
        ok &= d_tree >= 1.5
    if not ok.any():
        return []

    # Prioridad: cuanto mas cerca de la valla sur/oeste o del talud de la carretera, mejor
    prio = np.minimum(d_edge + 12.0, np.where(south_margin, d_south_fence, 99.0))
    prio = np.minimum(prio, np.where(talud_margin, d_nroad_m, 99.0))
    prio = np.minimum(prio, np.where(west_margin, (-2040.0 - xu) / M, 99.0))

    x, y, h, cls, prio = x[ok], y[ok], h[ok], cls[ok], prio[ok]
    z = v.z(x, y)
    vis = v.visible(x, y, z + h + 0.6)
    x, y, z, h, cls, prio = x[vis], y[vis], z[vis], h[vis], cls[vis], prio[vis]
    order = np.argsort(prio)[:int(mc.get('max_entidades', 260))]
    return [(float(x[i]), float(y[i]), float(z[i]), float(h[i]), int(cls[i])) for i in order]


def build_trees(v, cards, low=0):
    """Arboles en planos cruzados. Los ultimos `low` son jovenes: el mismo dibujo sin el tramo de tronco pelado."""
    rng = np.random.default_rng(7)
    out = [Mesh() for _ in range(SECTORS)]
    sec = sector_of(v, cards[:, 0], cards[:, 1])
    three_r = float(CFG.get('arboles_planos', {}).get('tres_planos_hasta_m', 150.0))
    for i, ((x, y, z, h), k) in enumerate(zip(cards, sec)):
        cut = CFG['pantalla']['recorte_tronco'] if i >= len(cards) - low else 0.0
        kind = rng.choice(4, p=[0.3, 0.3, 0.25, 0.15])
        planes = 3 if np.hypot(x - v.cx, y - v.cy) < three_r else 2
        a0 = rng.random() * math.pi
        w = h * 0.26 / (1 - cut)
        v1 = 0.998 - cut
        for j in range(planes):
            c, s = math.cos(a0 + j * math.pi / planes), math.sin(a0 + j * math.pi / planes)
            pts = [(x - c * w, y - s * w, z - 0.4), (x + c * w, y + s * w, z - 0.4),
                   (x + c * w, y + s * w, z + h), (x - c * w, y - s * w, z + h)]
            nr = [(-c * 0.6, -s * 0.6, 0.53), (c * 0.6, s * 0.6, 0.53), (c * 0.45, s * 0.45, 0.77), (-c * 0.45, -s * 0.45, 0.77)]
            u0, u1 = kind / 4 + 0.004, (kind + 1) / 4 - 0.004
            out[k].add(pts, [(0, 1, 2), (0, 2, 3)], 0, nr, [(u0, v1), (u1, v1), (u1, 0.002), (u0, 0.002)])
    return out


# --------------------------------------------------------------------------- textura de los arboles
def tree_texture():
    """Atlas 2048x1024 RGBA: pino, eucalipto, eucalipto y frondosa."""
    H, W = 1024, 512
    atlas = np.zeros((H, W * 4, 4), np.float32)
    atlas[..., :3] = (44, 54, 38)                 # color bajo el alfa: evita halos claros en los mips
    kinds = [('pino', 1), ('euca', 2), ('euca', 5), ('caduco', 3)]
    for i, (kind, seed) in enumerate(kinds):
        r = np.random.default_rng(seed)
        im = atlas[:, i * W:(i + 1) * W]

        def tri(p, col):
            p = np.array(p, float)
            x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), (4, 2))
            x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int) + 1, (W - 4, H))
            if x1 <= x0 or y1 <= y0:
                return
            yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
            e = [(b[0] - a[0]) * (yy - a[1]) - (b[1] - a[1]) * (xx - a[0]) for a, b in zip(p, np.roll(p, -1, 0))]
            inside = (np.min(e, 0) >= 0) | (np.max(e, 0) <= 0)
            im[y0:y1, x0:x1][inside] = (*col, 255)

        bark = (92, 84, 74) if kind == 'euca' else (62, 50, 42)
        tri([(246, 1024), (266, 1024), (259, 110)], bark)
        tri([(246, 1024), (259, 110), (253, 110)], bark)
        leaf = {'pino': (50, 68, 44), 'euca': (72, 90, 70), 'caduco': (66, 78, 42)}[kind]
        base = {'pino': .42, 'euca': .35, 'caduco': .2}[kind]
        blobs = {'pino': 34, 'euca': 44, 'caduco': 46}[kind]
        for b in range(blobs):
            t = b / blobs
            y = H * (1 - base) - t * (H * (1 - base) - 60)
            w = {'pino': 175 * (1 - t) ** .75 + 22, 'euca': 120 * math.sin(math.pi * (.15 + .8 * t)) + 15,
                 'caduco': 215 * math.sin(math.pi * (.1 + .85 * t)) + 15}[kind]
            x = min(max(256 + r.normal() * w * .55, 60), 452)
            tri([(255, y + 28), (257, y + 32), (x, y)], (60, 52, 44))
            size = 28 + w * .28
            for _ in range(int(size * 2.4)):
                a, q = r.random() * 6.283, size * math.sqrt(r.random())
                px, py = x + q * math.cos(a), y + q * .6 * math.sin(a)
                ln, an = r.integers(8, 17), r.random() * 6.283
                k = .7 + .6 * r.random() - .25 * q * math.sin(a) / size
                tri([(px, py), (px + ln * math.cos(an), py + ln * math.sin(an)),
                     (px + ln * .8 * math.cos(an + .8), py + ln * .8 * math.sin(an + .8))],
                    tuple(min(255, c * k) for c in leaf))
    return atlas


def terrain_tiles(v, terrain):
    """Reparte el relieve en losetas y le pone materiales y UV. Devuelve (losetas, materiales de cada malla).

    Loseta: (recuadro en metros, ancho px, alto px)."""
    cfg = CFG['terreno_monte']
    cajas, usados = vista_terreno.asignar(v, cfg, terrain)
    cast = v.sitio.c if v.sitio else None
    los = []
    for x0, y0, w, h in cajas:
        d = min(vista_terreno._dist_vista(cfg, v.rect, cast, x0 + i * w / 4, y0 + j * h / 4, min(w, h) / 4)
                for i in range(4) for j in range(4))
        los.append(((x0, y0, w, h), vista_terreno.medida_px(cfg, w, d), vista_terreno.medida_px(cfg, h, d)))
    return los, [[vista_terreno.nombre(i)[0] for i in u] for u in usados]


_PINTOR = []


def _pintor(map_text):
    _PINTOR[:] = [vista_terreno.Pintor(Vista(map_text), CFG['terreno_monte'], read_png, read_png_rgb)]


def _paint_tile(job):
    i, (caja, w, h), folder = job
    _, ic, inn = vista_terreno.nombre(i)
    color, normal = _PINTOR[0].pinta(caja, w, h)
    if max(w, h) > 1024:                          # la normal, a la mitad: no se nota y ocupa la cuarta parte
        normal = normal[::2, ::2]
    write_tif_rgb(os.path.join(folder, inn + '.tif'), normal)
    write_tif_rgb(os.path.join(folder, ic + '.tif'), color)
    return f'{ic}.tif {w}x{h}, {100 * caja[2] / w:.1f} cm por pixel'


def write_tiles(map_text, tiles, folder):
    """Pinta todas las losetas repartidas entre los nucleos del PC (unos minutos la primera vez)."""
    jobs = sorted(((i, t, folder) for i, t in enumerate(tiles)), key=lambda j: -j[1][1] * j[1][2])
    n = max(1, min((os.cpu_count() or 2) - 1, 6))
    with multiprocessing.Pool(n, _pintor, (map_text,)) as pool:
        for k, line in enumerate(pool.imap_unordered(_paint_tile, jobs)):
            print(f'[TEXTURA]  {k + 1}/{len(jobs)} {line}', flush=True)


# --------------------------------------------------------------------------- GDT y .map
def names():
    t = [f'mc_env_vista_terrain_{i + 1:02d}' for i in range(SECTORS)]
    a = [f'mc_env_vista_trees_{i + 1:02d}' for i in range(SECTORS)]
    return t, a


def put_gdt(new, drop=()):
    """Escribe o reemplaza bloques del GDT ({nombre: bloque}) y quita los de `drop`."""
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    for name in drop:
        text = re.sub(r'\t"%s"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\}\n' % re.escape(name), '', text, flags=re.S)
    for name, blk in new.items():
        pat = re.compile(r'\t"%s"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\}' % re.escape(name), re.S)
        if pat.search(text):
            text = pat.sub(lambda _: blk, text, count=1)
        else:
            # en medio del archivo y no al final, donde anaden todos los demas: evita conflictos de Git
            m = re.search(r'\t"%s"\s*\(.*?\n\t\}\n' % GDT_ANCHOR, text, re.S)
            end = m.end() if m else text.rstrip().rfind('}')
            text = text[:end] + blk + '\n' + text[end:]
    with open(GDT, 'w', encoding='utf-8', newline=nl) as fh:
        fh.write(text)


def update_gdt(models, tiles):
    new = {IMG_TREE: IMG_BLOCK.format(name=IMG_TREE, comp='compressed high color'),
           MAT_TREE: MAT_ALPHA_BLOCK.format(name=MAT_TREE, img=IMG_TREE).replace('"plastic"', '"wood"')}
    for i in range(len(tiles)):
        mat, ic, inn = vista_terreno.nombre(i)
        clamp = lambda b: b.replace('"clampU" "0"', '"clampU" "1"').replace('"clampV" "0"', '"clampV" "1"')  # noqa: E731
        new[ic] = clamp(IMG_BLOCK.format(name=ic, comp='compressed no alpha'))
        new[inn] = clamp(IMG_BLOCK.format(name=inn, comp='compressed')).replace('"sRGB3chAlpha"', '"Normal"').replace(
            '"diffuseMap"', '"normalMap"')
        new[mat] = MAT_LIT_BLOCK.format(name=mat, img=ic).replace(
            '\t\t"surfaceType"', f'\t\t"normalMap" "{inn}"\n\t\t"surfaceType"')
    for name, mats in models:
        new[name] = XM_BLOCK.format(name=name, folder=FOLDER, mats=''.join(x + '\\r\\n' for x in mats)).replace(
            '"noCastShadow" "0"', '"noCastShadow" "1"')
    put_gdt(new, OLD_WOOD + OLD_TERRAIN + (('mc_env_vista_road',) if CFG.get('castillo') else ()))


def guid(key):
    return '{%s}' % str(uuid.uuid5(uuid.NAMESPACE_URL, 'zm_montecalo/vista/' + key)).upper()


def model_ent(key, model, origin=(0, 0, 0), yaw=0, scale=1.0):
    lines = [f'// vista {key}', '{', f'guid "{guid(key)}"', f'layer "{LAYER}"', '"classname" "misc_model"']
    if yaw:
        lines.append(f'"angles" "0 {yaw:.1f} 0"')
    lines += [f'"model" "{model}"', '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"',
              '"lightingstate4" "1"', f'"modelscale" "{scale:.3g}"',
              '"origin" "%s"' % ' '.join(f'{c:.6g}' for c in origin), '"static" "1"', '}']
    return '\n'.join(lines)


def sky_brushes(text):
    """Reescribe las 6 caras de la caja de cielo con los limites del config, conservando su guid."""
    lo, hi, w = CFG['cielo']['min'], CFG['cielo']['max'], CFG['cielo']['grosor']
    pat = re.compile(r'\{\n guid "[^"]+"\n(?: \([^\n]*\) sky [^\n]*\n){6}\}')
    found = pat.findall(text)
    if len(found) != 6:
        raise RuntimeError(f'se esperaban 6 brushes sky y hay {len(found)}')
    boxes = [(lo, (hi[0], hi[1], lo[2] + w)), ((lo[0], lo[1], hi[2] - w), hi),
             (lo, (hi[0], lo[1] + w, hi[2])), ((lo[0], hi[1] - w, lo[2]), hi),
             (lo, (lo[0] + w, hi[1], hi[2])), ((hi[0] - w, lo[1], lo[2]), hi)]
    it = iter(boxes)

    def repl(m):
        (x0, y0, z0), (x1, y1, z1) = next(it)
        g = re.search(r'guid "([^"]+)"', m.group(0)).group(1)
        planes = [((x1, y1, z0), (x0, y1, z0), (x0, y0, z0)), ((x0, y0, z1), (x0, y1, z1), (x1, y1, z1)),
                  ((x0, y0, z1), (x1, y0, z1), (x1, y0, z0)), ((x1, y0, z1), (x1, y1, z1), (x1, y1, z0)),
                  ((x1, y1, z1), (x0, y1, z1), (x0, y1, z0)), ((x0, y1, z1), (x0, y0, z1), (x0, y0, z0))]
        rows = [' ' + ' '.join('( %d %d %d )' % p for p in pl) + ' sky 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'
                for pl in planes]
        return '{\n guid "%s"\n' % g + '\n'.join(rows) + '\n}'

    return pat.sub(repl, text)


def _castillo_light_ents(st, lz):
    sombras = bool(lz.get('sombras', False))
    noshadow = '0' if sombras else '1'
    sflags = '66' if sombras else '82'
    keys = (
        LIGHT_KEYS
        .replace('"PRIMARY_NOSHADOWMAP" "1"', f'"PRIMARY_NOSHADOWMAP" "{noshadow}"')
        .replace('"spawnflags" "82"', f'"spawnflags" "{sflags}"')
    )
    ents = []
    for i, (x, y, z) in enumerate(lz['puntos_locales_m']):
        o = np.r_[st.c + st.rot @ (x, y), st.z0 + z] * M
        ents.append('\n'.join([f'// vista luz_castillo_{i}', '{', f'guid "{guid(f"luz_castillo_{i}")}"', f'layer "{LAYER}"',
                               '"classname" "light"', f'"name" "mc_light_castillo_{i}"',
                               '"origin" "%s"' % ' '.join(f'{c:.6g}' for c in o), f'"_color" "{lz["color"]}"',
                               f'"stops" "{lz["stops"]}"', f'"radius" "{lz["radio_u"]}"', keys, '}']))
    return ents


def decorado_ents():
    """Castillo, nacional detallada (gen_decorado.py) y las luces calidas del castillo."""
    k = CFG.get('castillo')
    if not k:
        return []
    st = Sitio(CFG)
    ents = [model_ent('castillo' + p, 'mc_env_castillo' + p, (*(st.c * M), st.z0 * M), k['giro_grados'])
            for p in ('', '_torres', '_patio', '_foso')]                   # las piezas de gen_decorado.py
    ents += [model_ent(n, n) for n in ('mc_env_nacional', 'mc_env_nacional_detalles')]
    ents += _castillo_light_ents(st, k['luz'])
    return ents


def sync_castillo_lights_in_map(map_path):
    """Actualiza solo las entidades mc_light_castillo_* existentes en el .map sin regenerar XMODEL_BIN ni texturas."""
    k = CFG.get('castillo')
    if not k:
        return
    st = Sitio(CFG)
    new_ents = _castillo_light_ents(st, k['luz'])
    raw = open(map_path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    for i, blk in enumerate(new_ents):
        pat = re.compile(r'// vista luz_castillo_%d\n\{\n.*?\n\}' % i, re.S)
        text, n = pat.subn(blk, text, count=1)
        if n != 1:
            raise RuntimeError(f'No se encontro // vista luz_castillo_{i} en {map_path}')
    with open(map_path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print(f'[LUZ_CASTILLO] {len(new_ents)} luces actualizadas en {map_path} (sombras={bool(k["luz"].get("sombras", False))})')


LIGHT_KEYS = """"falloffdistance" "12"
"bulbRadius" "0.01"
"PRIMARY_TYPE" "PRIMARY_OMNI"
"PRIMARY_NOSHADOWMAP" "1"
"ENABLE_FALLOFF" "1"
"spawnflags" "82"
"def" "white_light"
"animmode" "loop"
"animscale" "1"
"dirSpan" "100 100 100"
"exploderFade" "1"
"shadowUpdate" "Never"
"client_server" "ClientSide"
"def_tile" "1 1"
"excludeDedicated" "Off"
"far_edge" "0.95"
"fov_outer" "115"
"fov_inner" "50"
"lightingstate1" "1"
"lightingstate2" "1"
"lightingstate3" "1"
"lightingstate4" "1"
"penumbraRadius" "1.5"
"roundness" "0.5"
"shadowmapScale" "1"
"superellipse" "0.75 1 0.75 1"
"volumetricSampleCount" "1\""""


def update_map(text, models, native, shrubs):
    text = re.sub(re.escape(BEGIN) + r'.*?' + re.escape(END) + r'\n?', '', text, flags=re.S)
    text = sky_brushes(text)
    layer = f'"{LAYER}" flags \n'
    if layer not in text:
        anchor = '"000_Global/11_Helicoptero_Estrellado" flags \n'
        assert anchor in text
        text = text.replace(anchor, anchor + layer, 1)
    ents = [model_ent(n, n) for n in models]
    ents += decorado_ents()
    rng = np.random.default_rng(11)
    for i, (x, y, z, h) in enumerate(native):
        ents.append(model_ent(f'arbol_{i:03d}', CFG['arbol_nativo'], (x * M, y * M, z * M - 6),
                              rng.random() * 359 + .5, min(max(h / CFG['altura_nativa_m'], .5), 1.5)))
    mc = CFG.get('matorral', {})
    low_models = mc.get('modelos_bajo', [])
    for i, (x, y, z, h, cls) in enumerate(shrubs):
        yaw = rng.random() * 359 + .5
        if h >= 1.8:
            mdl = mc['modelo_alto']
            sc = min(max(h / 4.2, 0.55), 0.90)
            sink = 10.0
        elif cls == 4 or h >= 0.90:
            mdl = mc['modelo_medio']
            sc = min(max(h / 1.5, 0.85), 1.35)
            sink = 8.0
        else:
            mdl = low_models[int(rng.integers(0, len(low_models)))]
            sc = min(max(h * 2.4, 1.50), 2.40)
            sink = 4.0
        ents.append(model_ent(f'matorral_{i:03d}', mdl, (x * M, y * M, z * M - sink), yaw, sc))
    at = text.find(MAP_ANCHOR)
    at = len(text) if at < 0 else at
    return text[:at] + BEGIN + '\n' + '\n'.join(ents) + '\n' + END + '\n' + text[at:]


def main():
    ap = argparse.ArgumentParser(description='Fondo real de Montecalo a partir del LiDAR.')
    ap.add_argument('--only-textures', action='store_true')
    ap.add_argument('--only-castillo-lights', action='store_true', help='actualiza solo mc_light_castillo_* en el .map')
    ap.add_argument('--map', default=MAP_REPO, help='ruta al .map (usado con --only-castillo-lights)')
    ap.add_argument('--dry-run', action='store_true', help='calcula todo sin escribir nada')
    ap.add_argument('--no-bo3', action='store_true', help='no escribe en la raiz de BO3 (solo repo)')
    args = ap.parse_args()

    if args.only_castillo_lights:
        sync_castillo_lights_in_map(args.map)
        return

    if not args.no_bo3 and not args.dry_run:
        os.makedirs(TEX_DIR, exist_ok=True)
        write_tif_rgba(os.path.join(TEX_DIR, IMG_TREE + '.tif'), tree_texture())
    raw = open(MAP_REPO, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    v = Vista(text)
    terrain = build_terrain(v) + ([build_patch(v)] if v.sitio else [])
    tiles, tmats = terrain_tiles(v, terrain)
    if not args.no_bo3 and not args.dry_run:
        write_tiles(text, tiles, TEX_DIR)
        print(f'[TEXTURAS] {IMG_TREE}.tif y {len(tiles)} losetas del relieve en {TEX_DIR}')
    if args.only_textures:
        return
    native, cards = collect_trees(v, text)
    shrubs = collect_shrubs(v, native)
    screen = collect_screen(v, native, cards)
    cards = np.r_[cards, screen]
    tn, an = names()
    models = [(n, m, mats) for n, m, mats in zip(tn, terrain, tmats)]
    models += [(n, m, [MAT_TREE]) for n, m in zip(an, build_trees(v, cards, len(screen)))]
    if v.sitio:                                   # la nacional detallada y el castillo son de gen_decorado.py
        models.append(('mc_env_vista_castillo', terrain[-1], tmats[-1]))
    else:
        models.append(('mc_env_vista_road', build_road(v), ROAD_MATS))
    models = [t for t in models if t[1].tris]
    lo = np.min([np.min(m.verts, 0) for _, m, _ in models], 0)
    hi = np.max([np.max(m.verts, 0) for _, m, _ in models], 0)
    s0, s1, w = np.array(CFG['cielo']['min']), np.array(CFG['cielo']['max']), CFG['cielo']['grosor']
    if (lo < s0 + w).any() or (hi > s1 - w).any():
        raise RuntimeError(f'el fondo {lo.round()} {hi.round()} no cabe en la caja de cielo')
    for n, m, _ in models:
        print(f'[MODELO]   {n}: {len(m.verts)} verts, {len(m.tris)} tris')
    print(f'[TOTAL]    {sum(len(m.tris) for _, m, _ in models)} tris, {len(cards)} arboles en planos ({len(screen)} de la franja), '
          f'{len(native)} nativos, {len(shrubs)} matorrales, limites {lo.round().tolist()} {hi.round().tolist()}')
    if args.dry_run:
        print('--dry-run: no se escriben archivos')
        return
    for root in [REPO] if args.no_bo3 else [REPO, BO3]:
        folder = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER)
        os.makedirs(folder, exist_ok=True)
        old = os.path.join(folder, 'mc_env_vista_road.XMODEL_BIN')
        if v.sitio and os.path.exists(old):       # lo sustituye mc_env_nacional
            os.remove(old)
        for n, m, mats in models:
            write_xmodel_bin(os.path.join(folder, n + '.XMODEL_BIN'), m.verts, m.tris, mats, n)
    update_gdt([(n, mats) for n, _, mats in models], tiles)
    with open(MAP_REPO, 'w', encoding='utf-8', newline=nl) as fh:
        fh.write(update_map(text, [n for n, _, _ in models], native, shrubs))
    print(f'[MAP]      {MAP_REPO} actualizado (copiarlo a map_source/zm de BO3_ROOT)')


if __name__ == '__main__':
    main()
