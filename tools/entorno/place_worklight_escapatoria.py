"""Coloca el foco LED de obra portatil (amarillo/negro, sin cable) en la escapatoria de Zona 2.

Ubicacion:
  1. Foco de obra portatil (`mc_env_foco_obra_off` / `_on`, estilo foco LED con marco tubular
     amarillo y empunaduras negras) en el cesped de la escapatoria de Zona 2 (-835, -492),
     apuntando al kart destruido (-880, -610). Ligado a `power_on` (`mc_power_lamp`), o siempre
     encendido con `--always-on`.
  2. Luz `PRIMARY_SPOT` `foco_obra_escapatoria` delante del panel LED emisivo (calibracion `zm_factory`),
     sin omni adicional para no iluminar la valla situada detras del foco.

Las luces de fuego de bidones, karts y hoguera SO viven en `tools/entorno/place_fire_lights.py`.
Sin cable ni rollo de cable (retira `mc_env_worklight_cable` de `.map`, GDT y `model_export/`).

Uso (con el .map cerrado en Radiant):
  uv run --offline --with numpy python tools/entorno/place_worklight_escapatoria.py [--dry-run] [--no-backup] [--always-on] [--map RUTA]
"""
import argparse
import datetime
import math
import os
import re
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [
    HERE,
    os.path.join(REPO, 'tools', 'bar_interior'),
]

from place_kerbs import terrain_grid, ground_z                                      # noqa: E402
from place_infield_surfaces import (                                                # noqa: E402
    Z_LIFT_GRASS,
    kart_angles_on_terrain,
    local_to_world_bo3,
)
from xbin_write import write_xmodel_bin                                             # noqa: E402

MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
GDT_REPO = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
OUT_DIR = os.path.join(REPO, 'model_export', 'zm_montecalo', '05_entorno')

OLD_CABLE_NAME = 'mc_env_worklight_cable'
OLD_CABLE_BIN = os.path.join(OUT_DIR, f'{OLD_CABLE_NAME}.XMODEL_BIN')

WORKLIGHT_MODEL_ON = 'mc_env_foco_obra_on'
WORKLIGHT_MODEL_OFF = 'mc_env_foco_obra_off'
WORKLIGHT_BIN_ON = os.path.join(OUT_DIR, f'{WORKLIGHT_MODEL_ON}.XMODEL_BIN')
WORKLIGHT_BIN_OFF = os.path.join(OUT_DIR, f'{WORKLIGHT_MODEL_OFF}.XMODEL_BIN')

MAT_YELLOW = 't7_metal_painted_yellow'
MAT_BLACK = 't7_plastic_black_matte'
MAT_HOUSING = 'mc_mat_farola_housing'
MAT_LED_ON = 'mc_mat_farola_led_on'
MAT_LED_OFF = 'mc_mat_farola_led_off'

WORKLIGHT_XY = (-835.0, -492.0)
WORKLIGHT_YAW = 248.0
WORKLIGHT_SCALE = 1.0
WORKLIGHT_LIGHT_NAME = 'foco_obra_escapatoria'
WORKLIGHT_LIGHT_LOCAL = (2.6, 0.0, 11.5)

LAYER_LIGHT = '000_Global/07_Iluminacion'

B_MARK = '// === BEGIN_AUTO_MONTECALO_WORKLIGHT ==='
E_MARK = '// === END_AUTO_MONTECALO_WORKLIGHT ==='

GUID_LAMP = '{F4B20003-F5B1-11F1-9084-50BBB5EE4073}'
GUID_LIGHT = '{F4B20004-F5B1-11F1-9084-50BBB5EE4073}'


def fm(v):
    s = ('%.2f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def gz_at(xs, ys, g, x, y):
    return float(ground_z(xs, ys, g, np.array([x]), np.array([y]))[0])


class MeshBuilder:
    def __init__(self):
        self.verts = []
        self.tris = []

    def add_vert(self, p):
        idx = len(self.verts)
        self.verts.append((float(p[0]), float(p[1]), float(p[2])))
        return idx

    def add_quad(self, mat_idx, p0, p1, p2, p3, normal, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
        """Anade un quad plano (p0,p1,p2,p3 en orden CCW visto desde fuera)."""
        i0 = self.add_vert(p0)
        i1 = self.add_vert(p1)
        i2 = self.add_vert(p2)
        i3 = self.add_vert(p3)
        n = np.array(normal, dtype=np.float64)
        ln = float(np.linalg.norm(n))
        n = (n / ln) if ln > 1e-8 else np.array([0.0, 0.0, 1.0])
        nt = (float(n[0]), float(n[1]), float(n[2]))
        # Orden horario visto desde fuera (convencion pv_blender_cod / xbin_write / gen_farolas.py)
        self.tris.append((mat_idx, [(i0, nt, uvs[0]), (i2, nt, uvs[2]), (i1, nt, uvs[1])]))
        self.tris.append((mat_idx, [(i0, nt, uvs[0]), (i3, nt, uvs[3]), (i2, nt, uvs[2])]))

    def add_box(self, mat_idx, x0, x1, y0, y1, z0, z1, xform=None, uv_scale=12.0):
        """Anade una caja alineada a ejes, transformada opcionalmente con xform(p) -> (p, rot_only)."""
        def tp(x, y, z):
            p = np.array([x, y, z], dtype=np.float64)
            return xform(p)[0] if xform else p

        def tn(nx, ny, nz):
            n = np.array([nx, ny, nz], dtype=np.float64)
            return xform(n, vector_only=True) if xform else n

        su = (y1 - y0) / uv_scale
        sv = (z1 - z0) / uv_scale
        sx = (x1 - x0) / uv_scale
        # +X
        self.add_quad(mat_idx, tp(x1, y0, z0), tp(x1, y1, z0), tp(x1, y1, z1), tp(x1, y0, z1), tn(1, 0, 0),
                      ((0, 0), (su, 0), (su, sv), (0, sv)))
        # -X
        self.add_quad(mat_idx, tp(x0, y1, z0), tp(x0, y0, z0), tp(x0, y0, z1), tp(x0, y1, z1), tn(-1, 0, 0),
                      ((0, 0), (su, 0), (su, sv), (0, sv)))
        # +Y
        self.add_quad(mat_idx, tp(x1, y1, z0), tp(x0, y1, z0), tp(x0, y1, z1), tp(x1, y1, z1), tn(0, 1, 0),
                      ((0, 0), (sx, 0), (sx, sv), (0, sv)))
        # -Y
        self.add_quad(mat_idx, tp(x0, y0, z0), tp(x1, y0, z0), tp(x1, y0, z1), tp(x0, y0, z1), tn(0, -1, 0),
                      ((0, 0), (sx, 0), (sx, sv), (0, sv)))
        # +Z
        self.add_quad(mat_idx, tp(x0, y0, z1), tp(x1, y0, z1), tp(x1, y1, z1), tp(x0, y1, z1), tn(0, 0, 1),
                      ((0, 0), (sx, 0), (sx, su), (0, su)))
        # -Z
        self.add_quad(mat_idx, tp(x0, y1, z0), tp(x1, y1, z0), tp(x1, y0, z0), tp(x0, y0, z0), tn(0, 0, -1),
                      ((0, 0), (sx, 0), (sx, su), (0, su)))

    def add_tube(self, mat_idx, path_pts, radius, sides=12, uv_v_len=10.0, cap_start=True, cap_end=True):
        """Anade un tubo cerrado a lo largo de path_pts con transporte paralelo y normales exteriores."""
        pts = [np.array(p, dtype=np.float64) for p in path_pts]
        n_pts = len(pts)
        assert n_pts >= 2

        tangents = []
        for i in range(n_pts):
            if i == 0:
                t = pts[1] - pts[0]
            elif i == n_pts - 1:
                t = pts[-1] - pts[-2]
            else:
                t1 = pts[i] - pts[i - 1]
                t2 = pts[i + 1] - pts[i]
                n1 = float(np.linalg.norm(t1))
                n2 = float(np.linalg.norm(t2))
                t = (t1 / n1 if n1 > 1e-8 else t1) + (t2 / n2 if n2 > 1e-8 else t2)
            ln = float(np.linalg.norm(t))
            tangents.append(t / ln if ln > 1e-8 else np.array([1.0, 0.0, 0.0]))

        ref = np.array([0.0, 0.0, 1.0])
        if abs(float(np.dot(tangents[0], ref))) > 0.9:
            ref = np.array([1.0, 0.0, 0.0])
        nrm = np.cross(tangents[0], ref)
        nrm /= np.linalg.norm(nrm)
        binrm = np.cross(tangents[0], nrm)
        binrm /= np.linalg.norm(binrm)

        frames = [(nrm, binrm)]
        for i in range(1, n_pts):
            t_prev, t_curr = tangents[i - 1], tangents[i]
            axis = np.cross(t_prev, t_curr)
            sin_a = float(np.linalg.norm(axis))
            cos_a = float(np.clip(np.dot(t_prev, t_curr), -1.0, 1.0))
            if sin_a > 1e-6:
                k = axis / sin_a
                nrm = nrm * cos_a + np.cross(k, nrm) * sin_a + k * float(np.dot(k, nrm)) * (1.0 - cos_a)
            else:
                nrm = nrm - t_curr * float(np.dot(nrm, t_curr))
            nrm /= np.linalg.norm(nrm)
            binrm = np.cross(t_curr, nrm)
            binrm /= np.linalg.norm(binrm)
            frames.append((nrm, binrm))

        base_idx = len(self.verts)
        ring_normals = []
        ring_vs = []
        dist = 0.0
        for i in range(n_pts):
            if i > 0:
                dist += float(np.linalg.norm(pts[i] - pts[i - 1]))
            ring_vs.append(dist / uv_v_len)
            nr, bn = frames[i]
            for s in range(sides):
                ang = (2.0 * math.pi * s) / sides
                d = math.cos(ang) * nr + math.sin(ang) * bn
                d /= np.linalg.norm(d)
                self.add_vert(pts[i] + d * radius)
                ring_normals.append((float(d[0]), float(d[1]), float(d[2])))

        for i in range(n_pts - 1):
            v0, v1 = ring_vs[i], ring_vs[i + 1]
            for s in range(sides):
                sn = (s + 1) % sides
                u0, u1 = s / float(sides), (s + 1) / float(sides)
                i00 = base_idx + i * sides + s
                i01 = base_idx + i * sides + sn
                i10 = base_idx + (i + 1) * sides + s
                i11 = base_idx + (i + 1) * sides + sn
                n00 = ring_normals[i * sides + s]
                n01 = ring_normals[i * sides + sn]
                n10 = ring_normals[(i + 1) * sides + s]
                n11 = ring_normals[(i + 1) * sides + sn]
                # Orden horario visto desde fuera (convencion BO3: (v1-v0) x (v2-v0) apunta hacia -radial)
                self.tris.append((mat_idx, [(i00, n00, (u0, v0)), (i10, n10, (u0, v1)), (i01, n01, (u1, v0))]))
                self.tris.append((mat_idx, [(i01, n01, (u1, v0)), (i10, n10, (u0, v1)), (i11, n11, (u1, v1))]))

        if cap_start:
            c0 = self.add_vert(pts[0])
            n0 = (-float(tangents[0][0]), -float(tangents[0][1]), -float(tangents[0][2]))
            for s in range(sides):
                sn = (s + 1) % sides
                ang0 = (2.0 * math.pi * s) / sides
                ang1 = (2.0 * math.pi * sn) / sides
                uv0 = (0.5 + 0.5 * math.cos(ang0), 0.5 + 0.5 * math.sin(ang0))
                uv1 = (0.5 + 0.5 * math.cos(ang1), 0.5 + 0.5 * math.sin(ang1))
                self.tris.append((mat_idx, [(c0, n0, (0.5, 0.5)), (base_idx + s, n0, uv0), (base_idx + sn, n0, uv1)]))

        if cap_end:
            c1 = self.add_vert(pts[-1])
            n1 = (float(tangents[-1][0]), float(tangents[-1][1]), float(tangents[-1][2]))
            lr = base_idx + (n_pts - 1) * sides
            for s in range(sides):
                sn = (s + 1) % sides
                ang0 = (2.0 * math.pi * s) / sides
                ang1 = (2.0 * math.pi * sn) / sides
                uv0 = (0.5 + 0.5 * math.cos(ang0), 0.5 + 0.5 * math.sin(ang0))
                uv1 = (0.5 + 0.5 * math.cos(ang1), 0.5 + 0.5 * math.sin(ang1))
                self.tris.append((mat_idx, [(c1, n1, (0.5, 0.5)), (lr + sn, n1, uv1), (lr + s, n1, uv0)]))


def rounded_arc(center, r, u_vec, v_vec, a0_deg, a1_deg, steps=6):
    c = np.array(center, dtype=np.float64)
    u = np.array(u_vec, dtype=np.float64)
    v = np.array(v_vec, dtype=np.float64)
    pts = []
    for k in range(steps + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * (k / float(steps)))
        pts.append(c + r * (math.cos(a) * u + math.sin(a) * v))
    return pts


def build_worklight_mesh(lit=True):
    """Foco LED de obra portatil (marco tubular amarillo + empunaduras negras + proyector LED)."""
    mb = MeshBuilder()
    M_YEL = 0
    M_BLK = 1
    M_HSG = 2
    M_LED = 3

    # 1) Base tubular amarilla en U apoyada en Z=0 (centro del tubo Z=0.75, radio 0.75)
    z_b = 0.75
    r_tube = 0.75
    r_crn = 1.8
    # U completa por delante y por detras formando una peana estable de -6.5 a +4.8 en X
    base_path = [np.array([0.0, -7.8, z_b])]
    base_path.extend(rounded_arc((4.8 - r_crn, -7.8 + r_crn, z_b), r_crn, (0, -1, 0), (1, 0, 0), 0, 90, 5))
    base_path.extend(rounded_arc((4.8 - r_crn, 7.8 - r_crn, z_b), r_crn, (1, 0, 0), (0, 1, 0), 0, 90, 5))
    base_path.extend(rounded_arc((-6.5 + r_crn, 7.8 - r_crn, z_b), r_crn, (0, 1, 0), (-1, 0, 0), 0, 90, 5))
    base_path.extend(rounded_arc((-6.5 + r_crn, -7.8 + r_crn, z_b), r_crn, (-1, 0, 0), (0, -1, 0), 0, 90, 5))
    base_path.append(np.array([0.0, -7.8, z_b]))
    mb.add_tube(M_YEL, base_path, radius=r_tube, sides=10, cap_start=False, cap_end=False)

    # 2) Arco superior tubular amarillo invertido en U (Z=5.5..19.2)
    arch_path = [np.array([0.0, -7.8, 5.5])]
    arch_path.extend(rounded_arc((0.0, -7.8 + 2.0, 19.2 - 2.0), 2.0, (0, -1, 0), (0, 0, 1), 0, 90, 6))
    arch_path.extend(rounded_arc((0.0, 7.8 - 2.0, 19.2 - 2.0), 2.0, (0, 0, 1), (0, 1, 0), 0, 90, 6))
    arch_path.append(np.array([0.0, 7.8, 5.5]))
    mb.add_tube(M_YEL, arch_path, radius=r_tube, sides=10, cap_start=True, cap_end=True)

    # 3) Empunadura de espuma negra en la barra superior (Y=-4.5..+4.5, r=1.25)
    mb.add_tube(M_BLK, [(0.0, -4.5, 19.2), (0.0, 4.5, 19.2)], radius=1.25, sides=12)

    # 4) Empunadura de espuma negra inferior en la barra frontal (X=+4.8, Y=-3.8..+3.8, r=1.20)
    mb.add_tube(M_BLK, [(4.8, -3.8, 1.2), (4.8, 3.8, 1.2)], radius=1.20, sides=12)

    # 5) Soportes / articulaciones laterales negros (Y=±7.8, Z=0..6.2)
    for sy in (-1.0, 1.0):
        yc = sy * 7.8
        mb.add_box(M_BLK, -1.5, 1.5, yc - 1.15, yc + 1.15, 0.0, 6.2)
        # Base ensanchada de la pata
        mb.add_box(M_BLK, -1.9, 1.9, yc - 1.35, yc + 1.35, 0.0, 2.2)
        # Eje metalico/plastico desde el marco a la carcasa
        y_inner = sy * 6.3
        y_outer = sy * 8.9
        mb.add_tube(M_BLK, [(0.0, y_inner, 11.2), (0.0, y_outer, 11.2)], radius=0.45, sides=10)
        # Pomo redondo lateral de apriete (Y=±9.3, r=1.35)
        mb.add_tube(M_BLK, [(0.0, sy * 8.75, 11.2), (0.0, sy * 9.85, 11.2)], radius=1.35, sides=12)

    # 6) Carcasa del proyector LED inclinada 10 grados hacia arriba (+X -> +Z)
    tilt = math.radians(10.0)
    ct, st = math.cos(tilt), math.sin(tilt)
    pivot = np.array([0.0, 0.0, 11.2], dtype=np.float64)

    def xform_head(v, vector_only=False):
        x, y, z = float(v[0]), float(v[1]), float(v[2])
        rx = x * ct - z * st
        ry = y
        rz = x * st + z * ct
        res = np.array([rx, ry, rz], dtype=np.float64)
        if vector_only:
            return res
        return res + pivot, None

    # Cuerpo principal rectangular (Y=12.6, Z=9.2, X=3.2)
    mb.add_box(M_HSG, -1.6, 1.6, -6.3, 6.3, -4.6, 4.6, xform=xform_head)

    # Bisel frontal en relieve (rodea el panel LED rehundido)
    mb.add_box(M_HSG, 1.6, 2.2, -6.3, 6.3, 3.2, 4.6, xform=xform_head)     # arriba
    mb.add_box(M_HSG, 1.6, 2.2, -6.3, 6.3, -4.6, -3.2, xform=xform_head)   # abajo
    mb.add_box(M_HSG, 1.6, 2.2, -6.3, -4.9, -3.2, 3.2, xform=xform_head)   # izquierda
    mb.add_box(M_HSG, 1.6, 2.2, 4.9, 6.3, -3.2, 3.2, xform=xform_head)     # derecha

    # Aletas de refrigeracion traseras (5 costillas horizontales)
    for zf in (-3.2, -1.6, 0.0, 1.6, 3.2):
        mb.add_box(M_HSG, -2.15, -1.6, -5.2, 5.2, zf - 0.25, zf + 0.25, xform=xform_head)

    # Panel LED frontal rehundido dentro del bisel (en X=1.75 mirando hacia +X inclinado)
    p0 = xform_head(np.array([1.75, -4.9, -3.2]))[0]
    p1 = xform_head(np.array([1.75, 4.9, -3.2]))[0]
    p2 = xform_head(np.array([1.75, 4.9, 3.2]))[0]
    p3 = xform_head(np.array([1.75, -4.9, 3.2]))[0]
    pn = xform_head(np.array([1.0, 0.0, 0.0]), vector_only=True)
    mb.add_quad(M_LED, p0, p1, p2, p3, pn, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)))

    # Verificar que todos los triangulos siguen la convencion horaria de BO3:
    # dot(cross(p1 - p0, p2 - p0), n_avg) < 0
    for ti, (_mi, fv) in enumerate(mb.tris):
        (i0, n0, _), (i1, n1, _), (i2, n2, _) = fv
        q0 = np.array(mb.verts[i0], dtype=np.float64)
        q1 = np.array(mb.verts[i1], dtype=np.float64)
        q2 = np.array(mb.verts[i2], dtype=np.float64)
        n_avg = (np.array(n0) + np.array(n1) + np.array(n2)) / 3.0
        val = float(np.dot(np.cross(q1 - q0, q2 - q0), n_avg))
        assert val < 0.0, f'Triangulo {ti} con winding CCW invertido (dot={val:.6f})'

    mats = [MAT_YELLOW, MAT_BLACK, MAT_HOUSING, MAT_LED_ON if lit else MAT_LED_OFF]
    return mb.verts, mb.tris, mats


def remove_gdt_entry(gdt_path, name):
    raw = open(gdt_path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    pat = re.compile(rf'\t"{re.escape(name)}"\s*\(\s*"xmodel\.gdf"\s*\)\s*\{{.*?\}}\n', re.S)
    new_text, count = pat.subn('', text)
    if count:
        open(gdt_path, 'w', encoding='utf-8', newline='').write(new_text.replace('\n', nl))
    return count


def update_gdt_multi(gdt_path, entries):
    """Fusiona o actualiza entradas xmodel.gdf con multiples materiales en zm_montecalo_assets.gdt."""
    raw = open(gdt_path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    for name, filename, mats in entries:
        mats_str = '\\r\\n'.join(mats) + '\\r\\n'
        block = (
            f'\t"{name}" ( "xmodel.gdf" )\n'
            f'\t{{\n'
            f'\t\t"BulletCollisionLOD" "None"\n'
            f'\t\t"ShadowLOD" "None"\n'
            f'\t\t"dropLOD" "Auto"\n'
            f'\t\t"filename" "{filename}"\n'
            f'\t\t"highLodDist" "0"\n'
            f'\t\t"lodPresets" "custom"\n'
            f'\t\t"materials" "{mats_str}"\n'
            f'\t\t"noCastShadow" "1"\n'
            f'\t\t"scale" "1"\n'
            f'\t\t"type" "rigid"\n'
            f'\t}}\n'
        )
        pat = re.compile(rf'\t"{re.escape(name)}"\s*\(\s*"xmodel\.gdf"\s*\)\s*\{{.*?\}}\n', re.S)
        if pat.search(text):
            text = pat.sub(lambda _m: block, text, count=1)
        else:
            idx = text.rfind('\n}')
            assert idx != -1, 'No se encontro cierre final de GDT'
            text = text[:idx + 1] + block + text[idx + 1:]

    open(gdt_path, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))


def format_entity(ent_num, guid, layer, kv_pairs):
    lines = [f'// entity {ent_num}', '{', f'guid "{guid}"', f'layer "{layer}"']
    for k, v in kv_pairs:
        lines.append(f'"{k}" "{v}"')
    lines.append('}')
    return lines


def main():
    ap = argparse.ArgumentParser(description='Coloca foco LED portatil amarillo/negro (sin cable) y luz de fuego del bidon oeste.')
    ap.add_argument('--dry-run', action='store_true', help='No escribe archivos; solo informa.')
    ap.add_argument('--no-backup', action='store_true', help='No guarda copia previa del .map.')
    ap.add_argument('--always-on', action='store_true', help='Deja el foco siempre encendido (ignora power_on).')
    ap.add_argument('--map', dest='map_path', default=MAP_DEFAULT, help='Ruta al .map a actualizar.')
    args = ap.parse_args()

    raw = open(args.map_path, 'r', encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    xs, ys, g = terrain_grid(text)

    # 1. Modelos del foco portatil (_on / _off)
    v_on, t_on, m_on = build_worklight_mesh(lit=True)
    v_off, t_off, m_off = build_worklight_mesh(lit=False)
    print(f'[MODEL] {WORKLIGHT_MODEL_ON}:  {len(v_on)} verts, {len(t_on)} tris, mats={m_on}')
    print(f'[MODEL] {WORKLIGHT_MODEL_OFF}: {len(v_off)} verts, {len(t_off)} tris, mats={m_off}')

    # 2. Foco de obra en la escapatoria de Zona 2
    wx, wy = WORKLIGHT_XY
    wz = gz_at(xs, ys, g, wx, wy) + Z_LIFT_GRASS
    w_pitch, w_yaw, w_roll = kart_angles_on_terrain(xs, ys, g, wx, wy, WORKLIGHT_YAW)
    lamp_model = WORKLIGHT_MODEL_ON if args.always_on else WORKLIGHT_MODEL_OFF
    print(f'[FOCO]  {lamp_model} (always_on={args.always_on}): pos=({wx:.1f},{wy:.1f},{wz:.2f}) ang=({w_pitch} {w_yaw} {w_roll}) scale={WORKLIGHT_SCALE}')

    # 3. Luz PRIMARY_SPOT del foco (estrictamente hacia delante, fov_outer 96 -> cero luz detras)
    lx, ly, lz = local_to_world_bo3((wx, wy, wz), (w_pitch, w_yaw, w_roll), WORKLIGHT_LIGHT_LOCAL)
    light_yaw = int(round((WORKLIGHT_YAW + 180.0) % 360.0))
    light_ang = f'90 {light_yaw} 0'
    print(f'[LUZ]   {WORKLIGHT_LIGHT_NAME}: pos=({lx:.2f},{ly:.2f},{lz:.2f}) angles="{light_ang}" fov_outer=96 lightingstate2={"1" if args.always_on else "0"}')

    assert f'"{LAYER_LIGHT}" flags' in text, f'Capa ausente en cabecera del .map: {LAYER_LIGHT}'

    if args.dry_run:
        print('--dry-run: no se escribe ningun archivo')
        return

    # Escribir XMODEL_BIN nuevos y borrar el cable obsoleto
    os.makedirs(OUT_DIR, exist_ok=True)
    n_on = write_xmodel_bin(
        WORKLIGHT_BIN_ON, v_on, t_on, m_on,
        object_name=WORKLIGHT_MODEL_ON,
        comment='Generated by tools/entorno/place_worklight_escapatoria.py',
    )
    n_off = write_xmodel_bin(
        WORKLIGHT_BIN_OFF, v_off, t_off, m_off,
        object_name=WORKLIGHT_MODEL_OFF,
        comment='Generated by tools/entorno/place_worklight_escapatoria.py',
    )
    print(f'[XBIN]  escrito {WORKLIGHT_BIN_ON} ({n_on} bytes raw)')
    print(f'[XBIN]  escrito {WORKLIGHT_BIN_OFF} ({n_off} bytes raw)')

    if os.path.exists(OLD_CABLE_BIN):
        os.remove(OLD_CABLE_BIN)
        print(f'[CLEAN] borrado {OLD_CABLE_BIN}')

    # Actualizar GDT (quitar cable y registrar foco _on/_off)
    removed = remove_gdt_entry(GDT_REPO, OLD_CABLE_NAME)
    if removed:
        print(f'[GDT]   eliminada entrada obsoleta {OLD_CABLE_NAME}')
    update_gdt_multi(GDT_REPO, [
        (WORKLIGHT_MODEL_ON, f'zm_montecalo\\\\05_entorno\\\\{WORKLIGHT_MODEL_ON}.XMODEL_BIN', m_on),
        (WORKLIGHT_MODEL_OFF, f'zm_montecalo\\\\05_entorno\\\\{WORKLIGHT_MODEL_OFF}.XMODEL_BIN', m_off),
    ])
    print(f'[GDT]   actualizado {GDT_REPO}')

    # Actualizar .map de forma idempotente (3 entidades, sin cable ni rollo)
    text = re.sub(r'\n?' + re.escape(B_MARK) + r'.*?' + re.escape(E_MARK) + r'\n?', '\n', text, flags=re.S)
    last_ent = max(int(m) for m in re.findall(r'^// entity (\d+)$', text, flags=re.M))

    lines = [B_MARK]

    # 1) Foco de obra (script_model ligado a power_on, o misc_model con --always-on)
    last_ent += 1
    if args.always_on:
        lamp_kv = [
            ('classname', 'misc_model'),
            ('model', WORKLIGHT_MODEL_ON),
            ('origin', f'{fm(wx)} {fm(wy)} {fm(wz)}'),
            ('angles', f'{fm(w_pitch)} {fm(w_yaw)} {fm(w_roll)}'),
            ('lightingstate1', '1'),
            ('lightingstate2', '1'),
            ('lightingstate3', '1'),
            ('lightingstate4', '1'),
            ('modelscale', f'{fm(WORKLIGHT_SCALE)}'),
            ('static', '1'),
        ]
    else:
        lamp_kv = [
            ('classname', 'script_model'),
            ('model', WORKLIGHT_MODEL_OFF),
            ('targetname', 'mc_power_lamp'),
            ('origin', f'{fm(wx)} {fm(wy)} {fm(wz)}'),
            ('angles', f'{fm(w_pitch)} {fm(w_yaw)} {fm(w_roll)}'),
            ('client_server', 'ServerSide'),
            ('modelscale', f'{fm(WORKLIGHT_SCALE)}'),
        ]
    lines.extend(format_entity(last_ent, GUID_LAMP, LAYER_LIGHT, lamp_kv))

    # 2) Luz PRIMARY_SPOT del foco (solo hacia delante, sin omni trasero que manche la valla)
    last_ent += 1
    lines.extend(format_entity(last_ent, GUID_LIGHT, LAYER_LIGHT, [
        ('classname', 'light'),
        ('PRIMARY_NOSHADOWMAP', '0'),
        ('_color', '1.0 0.84 0.56'),
        ('angles', light_ang),
        ('animmode', 'loop'),
        ('animscale', '1'),
        ('bulbRadius', '0.01'),
        ('cut_on', '1'),
        ('def', 'white_light'),
        ('def_tile', '1 1'),
        ('dirSpan', '100 100 100'),
        ('exploderFade', '1'),
        ('name', WORKLIGHT_LIGHT_NAME),
        ('origin', f'{fm(lx)} {fm(ly)} {fm(lz)}'),
        ('radius', '420'),
        ('shadowUpdate', 'Never'),
        ('stops', '9.2'),
        ('ENABLE_FALLOFF', '1'),
        ('PRIMARY_TYPE', 'PRIMARY_SPOT'),
        ('client_server', 'ClientSide'),
        ('excludeDedicated', 'Off'),
        ('falloffdistance', '12'),
        ('far_edge', '0.5'),
        ('fov_outer', '96'),
        ('fov_inner', '38'),
        ('lightingstate1', '1'),
        ('lightingstate2', '1' if args.always_on else '0'),
        ('lightingstate3', '1'),
        ('lightingstate4', '1'),
        ('penumbraRadius', '2.0'),
        ('roundness', '1'),
        ('shadowmapScale', '1'),
        ('superellipse', '0.1 1 0.1 1'),
        ('volumetricSampleCount', '1'),
        ('spawnflags', '68'),
    ]))

    lines.append(E_MARK)

    if not text.endswith('\n'):
        text += '\n'
    text += '\n'.join(lines) + '\n'

    if not args.no_backup:
        bdir = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups')
        os.makedirs(bdir, exist_ok=True)
        bk = os.path.join(bdir, 'zm_montecalo_pre_worklight_%s.map' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(args.map_path, bk)
        print(f'[BACKUP] {bk}')

    open(args.map_path, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print(f'[MAP]   actualizado {args.map_path}')


if __name__ == '__main__':
    main()
