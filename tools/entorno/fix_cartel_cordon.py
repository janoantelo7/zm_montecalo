"""Repone la lona del cartel "Karting MonteCalo - Vimianzo, A Coruna" en mc_bldg_cartel_cordon.

Uso: py -I tools/entorno/fix_cartel_cordon.py [--dry-run]

Problema (visto en Radiant el 13-dic): el XMODEL_BIN exportado de Blender solo trae el marco amarillo
(4 listones con el material mc_mat_cartel_cordon, pero con todas las UV en un mismo punto amarillo de la
textura) y los postes metalicos (mc_mat_metal). La lona en si no se exporto, asi que el marco sale vacio.

Arreglo: anade dentro del marco dos caras (una por cada lado, 0.25 u. delante y detras del plano medio)
con el material mc_mat_cartel_cordon y UV 0..1, leidas para que el texto se lea bien desde los dos lados.
La textura mc_img_cartel_cordon_c.tif ya existe en texture_assets (es la misma que kartdetalle.jpg).

Escribe sobre model_export/zm_montecalo/02_edificios/mc_bldg_cartel_cordon.XMODEL_BIN del repo.
Idempotente: si el modelo ya tiene la lona (alguna cara con UV que cubren la textura), no hace nada.
Despues hay que copiar el XMODEL_BIN a <BO3>\\model_export\\zm_montecalo\\02_edificios\\ y enlazar.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
sys.path.insert(0, HERE)
from xbin_dump import load  # noqa: E402
from xbin_write import write_xmodel_bin, material_names  # noqa: E402

MODEL = os.path.join(REPO, 'model_export', 'zm_montecalo', '02_edificios', 'mc_bldg_cartel_cordon.XMODEL_BIN')
HALF = 0.25          # separacion de cada cara respecto al plano medio del marco


def parse_full(d):
    """Vertices y caras con normal y UV por vertice (formato de pv_blender_cod, version 7)."""
    verts, tris = [], []
    i, n = 0, len(d)
    while i < n - 4:
        t, p = struct.unpack_from('<HH', d, i)
        if t == 0x9383 and p == 0:
            verts.append(struct.unpack_from('<3f', d, i + 4)); i += 16; continue
        if t == 0x562F and struct.unpack_from('<H', d, i + 4)[0] == 0x8F03:
            mat = d[i + 3]
            j = i + 4; fv = []
            for _ in range(3):
                t2, vi = struct.unpack_from('<HH', d, j)
                assert t2 == 0x8F03
                nx, ny, nz = (c / 32767.0 for c in struct.unpack_from('<3h', d, j + 6))
                u, v = struct.unpack_from('<2f', d, j + 24)
                fv.append((vi, (nx, ny, nz), (u, v)))
                j += 32
            tris.append((mat, fv)); i = j; continue
        i += 4
    return verts[1:], tris          # el primer OFFSET es el del hueso


def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def main():
    dry = '--dry-run' in sys.argv
    d = load(MODEL)
    mats = material_names(d)
    assert mats[0] == 'mc_mat_cartel_cordon', mats
    verts, tris = parse_full(d)
    frame = [t for t in tris if t[0] == 0]
    us = [uv[0] for _, fv in frame for _, _, uv in fv]
    if max(us) - min(us) > 0.5:
        print('El cartel ya tiene la lona: no se toca nada.')
        return

    # Convencion de giro del exportador: comparar la normal guardada con la geometrica
    _, fv = frame[0]
    a, b, c = (verts[vi] for vi, _, _ in fv)
    ccw = dot(cross(sub(b, a), sub(c, a)), fv[0][1]) > 0

    # Marco: listones verticales izquierdo/derecho y travesanos superior/inferior
    fidx = sorted({vi for _, fv in frame for vi, _, _ in fv})
    P = [verts[i] for i in fidx]
    zmin = min(p[2] for p in P); zmax = max(p[2] for p in P)
    zs = sorted({round(p[2], 2) for p in P})
    z_bot = [z for z in zs if z > zmin + 0.05][0]          # cara superior del travesano inferior
    z_top = [z for z in reversed(zs) if z < zmax - 0.05][0]  # cara inferior del travesano superior
    xmin = min(p[0] for p in P); xmax = max(p[0] for p in P)
    left = [p for p in P if p[0] < xmin + 3.0]; right = [p for p in P if p[0] > xmax - 3.0]
    L = (sum(p[0] for p in left) / len(left), sum(p[1] for p in left) / len(left))
    R = (sum(p[0] for p in right) / len(right), sum(p[1] for p in right) / len(right))
    dx, dy = R[0] - L[0], R[1] - L[1]
    ln = (dx * dx + dy * dy) ** 0.5
    nrm = (dy / ln, -dx / ln, 0.0)       # normal horizontal; para quien la mira, R queda a la derecha
    print('marco: L=(%.1f, %.1f) R=(%.1f, %.1f) z %.1f..%.1f  normal (%.3f, %.3f)'
          % (L[0], L[1], R[0], R[1], z_bot, z_top, nrm[0], nrm[1]))

    new_verts = list(verts)
    new_tris = list(tris)
    for side in (1, -1):
        n = (nrm[0] * side, nrm[1] * side, 0.0)
        off = (n[0] * HALF, n[1] * HALF)
        # izquierda/derecha vistas desde ese lado
        a_, b_ = (L, R) if side == 1 else (R, L)
        base = len(new_verts)
        new_verts += [(a_[0] + off[0], a_[1] + off[1], z_top), (b_[0] + off[0], b_[1] + off[1], z_top),
                      (b_[0] + off[0], b_[1] + off[1], z_bot), (a_[0] + off[0], a_[1] + off[1], z_bot)]
        uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]   # v=0 arriba (como exporta pv_blender_cod)
        for q in ((0, 1, 2), (0, 2, 3)):
            pa, pb, pc = (new_verts[base + k] for k in q)
            geo_ccw = dot(cross(sub(pb, pa), sub(pc, pa)), n) > 0
            if geo_ccw != ccw:
                q = (q[0], q[2], q[1])
            new_tris.append((0, [(base + k, n, uv[k]) for k in q]))

    print('caras: %d -> %d, vertices: %d -> %d' % (len(tris), len(new_tris), len(verts), len(new_verts)))
    if dry:
        print('--dry-run: no se escribe nada')
        return
    write_xmodel_bin(MODEL, new_verts, new_tris, mats, object_name='mc_bldg_cartel_cordon',
                     comment='mc_bldg_cartel_cordon + lona (tools/entorno/fix_cartel_cordon.py)')
    print('escrito', MODEL)


if __name__ == '__main__':
    main()
