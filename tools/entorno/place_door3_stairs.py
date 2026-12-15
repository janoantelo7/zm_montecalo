"""Genera una escalera metalica industrial en la Puerta 3 (desnivel Curva Sur <-> Recta de Meta)
y coloca la barrera comprable de sacos terreros (`debris_3`) limpiamente al pie de la escalera.

Uso:
  uv run --offline --with numpy python tools/entorno/place_door3_stairs.py [--dry-run] [--no-backup]

Que hace (idempotente):
  1. Inserta en `worldspawn` (capa `000_Global/04_Entorno_Nativo`, bloque
     `BEGIN/END_AUTO_MONTECALO_DOOR3_STAIRS`) brushes nativos de BO3:
       - 7 peldanos metalicos (`t7_metal_diamond_plate_worn` en huella, `t7_metal_dark` en
         contrahuella/cuerpo) subiendo de Z=31.4 u. (d=-10) a Z=75.8 u. (d=+67), ancho libre 126 u.
       - Descansillo superior metalico (d=+66.5..+80, Z=75.8 u.) enrasado con el hormigon.
       - 2 zancas laterales inclinadas (`t7_metal_dark`) y 2 barandillas metalicas con postes
         (`t7_metal_dark`) y pasamanos de acero cepillado (`t7_metal_bare_stainless_steel_brushed`).
  2. Reubica de forma idempotente la barrera comprable `debris_3` (el `script_brushmodel` clip y
     los 4 `script_model` de sacos `p7_sandbag_stack_44_middle`) a `d = -26 u.` (justo al pie de
     la escalera sobre el suelo llano de `curva_sur_zone`, sin solapar los peldanos y manteniendo
     intacto el `trigger_use` comprable de 1000 pts).
"""
import datetime
import math
import os
import re
import shutil
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
from place_kerbs import terrain_grid, ground_z  # noqa: E402

MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
LAYER = '000_Global/04_Entorno_Nativo'
B_MARK = '// === BEGIN_AUTO_MONTECALO_DOOR3_STAIRS ==='
E_MARK = '// === END_AUTO_MONTECALO_DOOR3_STAIRS ==='

# Eje de la Puerta 3 (fase2_config.json: a=[-1611,-1118], b=[-1489,-1186])
DOOR_A = np.array([-1611.0, -1118.0])
DOOR_B = np.array([-1489.0, -1186.0])
MID = 0.5 * (DOOR_A + DOOR_B)
_t = DOOR_B - DOOR_A
DOOR_LEN = float(np.linalg.norm(_t))
T_VEC = _t / DOOR_LEN                                  # a lo largo del ancho (O -> E)
N_VEC = np.array([-T_VEC[1], T_VEC[0]])                # perpendicular subiendo hacia recta_meta_zone

# Geometria de la escalera (en coordenadas locales s = ancho, d = profundidad a lo largo de N_VEC)
HALF_W = 63.0           # ancho libre = 126 u.
STRINGER_W = 4.5        # grosor de cada zanca lateral -> ancho total 135 u.
D_START = -10.0
D_TOP = 67.0
D_LAND_END = 80.0
N_STEPS = 7
Z_BOTTOM = 31.4
Z_TOP = 75.8

# Posicion objetivo de la barrera de sacos terreros (al pie de la escalera, en suelo llano)
DEBRIS_TARGET_D = -26.0
DEBRIS_CLIP_GUID = '{F2E00104-F5B1-11F1-9084-50BBB5EE4073}'
DEBRIS_BAG_GUIDS = (
    '{F2E00106-F5B1-11F1-9084-50BBB5EE4073}',
    '{F2E00108-F5B1-11F1-9084-50BBB5EE4073}',
    '{F2E0010A-F5B1-11F1-9084-50BBB5EE4073}',
    '{F2E0010C-F5B1-11F1-9084-50BBB5EE4073}',
)

MAT_TREAD = 't7_metal_diamond_plate_worn'
MAT_FRAME = 't7_metal_dark'
MAT_RAIL = 't7_metal_bare_stainless_steel_brushed'


def fmt(v):
    s = ('%.3f' % v).rstrip('0').rstrip('.')
    return '0' if s == '-0' else s


def P(pt):
    return f'( {fmt(pt[0])} {fmt(pt[1])} {fmt(pt[2])} )'


def tex(mat, size=64):
    return f'{mat} {size} {size} 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'


def W(s, d, z):
    xy = MID + T_VEC * s + N_VEC * d
    return np.array([float(xy[0]), float(xy[1]), float(z)], dtype=np.float64)


def make_face(p0, p1, p2, center, mat, size=64):
    """Orientacion segura en iwmap 4: normal exterior = (p2 - p0) x (p1 - p0) apuntando fuera de center."""
    n_out = np.cross(p2 - p0, p1 - p0)
    if float(np.dot(n_out, p0 - center)) < 0.0:
        p1, p2 = p2, p1
    return f' {P(p0)} {P(p1)} {P(p2)} {tex(mat, size)}'


def hex_brush(idx, label, corners8, mats_by_face, detail=True):
    """Construye un brush hexaedrico convexo de 6 caras a partir de 8 esquinas:
    corners8 = [b00, b10, b11, b01, t00, t10, t11, t01]
      b/t = bottom/top; primer indice = s0/s1; segundo indice = d0/d1.
    mats_by_face = dict con claves: bottom, top, front(d0), back(d1), left(s0), right(s1).
    """
    b00, b10, b11, b01, t00, t10, t11, t01 = corners8
    center = sum(corners8) / 8.0
    guid = f'{{C481{idx:04X}-F5B2-11F1-9084-50BBB5EE4073}}'
    lines = [
        f'// auto_door3_stair {idx} ({label})',
        '{',
        f' guid "{guid}"',
        f' layer "{LAYER}"',
    ]
    if detail:
        lines.append('  contents detail;')
    faces = [
        ('bottom', b00, b10, b11),
        ('top',    t00, t11, t10),
        ('front',  b00, t00, b10),
        ('back',   b11, t11, b01),
        ('left',   b01, t01, b00),
        ('right',  b10, t10, b11),
    ]
    for fname, p0, p1, p2 in faces:
        mat, sz = mats_by_face[fname]
        lines.append(make_face(p0, p1, p2, center, mat, sz))
    lines.append('}')
    return '\n'.join(lines)


def sloped_box(idx, label, s0, s1, d0, d1, z0_bot, z0_top, z1_bot, z1_top, mat, top_mat=None, sz=64):
    tm = top_mat or mat
    c8 = [
        W(s0, d0, z0_bot), W(s1, d0, z0_bot), W(s1, d1, z1_bot), W(s0, d1, z1_bot),
        W(s0, d0, z0_top), W(s1, d0, z0_top), W(s1, d1, z1_top), W(s0, d1, z1_top),
    ]
    mats = {
        'bottom': (mat, sz),
        'top':    (tm, sz),
        'front':  (mat, sz),
        'back':   (mat, sz),
        'left':   (mat, sz),
        'right':  (mat, sz),
    }
    return hex_brush(idx, label, c8, mats, detail=True)


def build_stairs_brushes():
    brushes = []
    idx = 1

    # 1. 7 peldanos metalicos solidos
    step_d = (D_TOP - D_START) / float(N_STEPS)
    step_z = (Z_TOP - Z_BOTTOM) / float(N_STEPS)
    for k in range(N_STEPS):
        d0 = D_START + k * step_d
        d1 = d0 + step_d + 0.5  # 0.5 u. de solape para evitar rendijas
        zt = Z_BOTTOM + (k + 1) * step_z
        zb = max(Z_BOTTOM - 8.0, zt - 18.0)
        brushes.append(sloped_box(
            idx, f'step_{k + 1}',
            -HALF_W, HALF_W, d0, d1, zb, zt, zb, zt,
            MAT_FRAME, top_mat=MAT_TREAD, sz=64
        ))
        idx += 1

    # 2. Descansillo superior metalico enrasado con el hormigon
    brushes.append(sloped_box(
        idx, 'top_landing',
        -HALF_W, HALF_W, D_TOP - 0.5, D_LAND_END,
        Z_TOP - 14.0, Z_TOP, Z_TOP - 14.0, Z_TOP,
        MAT_FRAME, top_mat=MAT_TREAD, sz=64
    ))
    idx += 1

    # Funcion de linea superior de las zancas laterales
    def zanca_z(d):
        t = max(0.0, min(1.0, (d - D_START) / (D_TOP - D_START)))
        return Z_BOTTOM + step_z + t * (Z_TOP - (Z_BOTTOM + step_z)) + 1.5

    # 3. Dos zancas laterales inclinadas + remate horizontal del descansillo + barandillas
    for side_name, s_in, s_out in (('left', -HALF_W, -HALF_W - STRINGER_W),
                                   ('right', HALF_W, HALF_W + STRINGER_W)):
        s0, s1 = min(s_in, s_out), max(s_in, s_out)
        sc = 0.5 * (s0 + s1)

        # Zanca inclinada
        brushes.append(sloped_box(
            idx, f'stringer_{side_name}',
            s0, s1, D_START - 1.0, D_TOP,
            Z_BOTTOM - 6.0, zanca_z(D_START),
            Z_TOP - 14.0, zanca_z(D_TOP),
            MAT_FRAME, sz=64
        ))
        idx += 1

        # Remate horizontal de la zanca junto al descansillo
        brushes.append(sloped_box(
            idx, f'stringer_top_{side_name}',
            s0, s1, D_TOP - 0.5, D_LAND_END,
            Z_TOP - 14.0, zanca_z(D_TOP),
            Z_TOP - 14.0, zanca_z(D_TOP),
            MAT_FRAME, sz=64
        ))
        idx += 1

        # 4 postes verticales de la barandilla
        for pi, dp in enumerate((D_START + 2.0, D_START + 27.0, D_START + 52.0, D_LAND_END - 3.0)):
            zb = zanca_z(dp) - 2.0
            zt = zanca_z(dp) + 38.0
            brushes.append(sloped_box(
                idx, f'post_{side_name}_{pi}',
                sc - 1.3, sc + 1.3, dp - 1.3, dp + 1.3,
                zb, zt, zb, zt,
                MAT_FRAME, sz=64
            ))
            idx += 1

        # Pasamanos superior inclinado (acero cepillado)
        brushes.append(sloped_box(
            idx, f'handrail_slope_{side_name}',
            sc - 1.5, sc + 1.5, D_START, D_TOP,
            zanca_z(D_START) + 36.0, zanca_z(D_START) + 38.8,
            zanca_z(D_TOP) + 36.0, zanca_z(D_TOP) + 38.8,
            MAT_RAIL, sz=64
        ))
        idx += 1

        # Pasamanos superior horizontal en el descansillo
        brushes.append(sloped_box(
            idx, f'handrail_top_{side_name}',
            sc - 1.5, sc + 1.5, D_TOP - 0.5, D_LAND_END - 1.0,
            zanca_z(D_TOP) + 36.0, zanca_z(D_TOP) + 38.8,
            zanca_z(D_TOP) + 36.0, zanca_z(D_TOP) + 38.8,
            MAT_RAIL, sz=64
        ))
        idx += 1

        # Barra intermedia inclinada + horizontal
        brushes.append(sloped_box(
            idx, f'midrail_slope_{side_name}',
            sc - 1.0, sc + 1.0, D_START + 1.0, D_TOP,
            zanca_z(D_START) + 18.0, zanca_z(D_START) + 20.0,
            zanca_z(D_TOP) + 18.0, zanca_z(D_TOP) + 20.0,
            MAT_FRAME, sz=64
        ))
        idx += 1

        brushes.append(sloped_box(
            idx, f'midrail_top_{side_name}',
            sc - 1.0, sc + 1.0, D_TOP - 0.5, D_LAND_END - 1.5,
            zanca_z(D_TOP) + 18.0, zanca_z(D_TOP) + 20.0,
            zanca_z(D_TOP) + 18.0, zanca_z(D_TOP) + 20.0,
            MAT_FRAME, sz=64
        ))
        idx += 1

    return brushes


def relocate_debris3(text, xs, ys, g):
    """Mueve de forma idempotente el clip y los 4 sacos terreros de `debris_3` a d = DEBRIS_TARGET_D."""
    # 1. Mover los 4 script_model de sacos terreros
    moved_bags = 0
    for bguid in DEBRIS_BAG_GUIDS:
        pat = re.compile(
            rf'(guid "{re.escape(bguid)}"\n(?:[^\n]*\n)*?"origin" ")([-\d.]+) ([-\d.]+) ([-\d.]+)(")',
            re.M
        )
        m = pat.search(text)
        assert m, f'No se encontro saco debris_3 {bguid}'
        ox, oy = float(m.group(2)), float(m.group(3))
        rel = np.array([ox, oy]) - MID
        s_cur = float(np.dot(rel, T_VEC))
        new_xy = MID + T_VEC * s_cur + N_VEC * DEBRIS_TARGET_D
        new_z = float(ground_z(xs, ys, g, np.array([new_xy[0]]), np.array([new_xy[1]]))[0])
        repl = f'{m.group(1)}{fmt(new_xy[0])} {fmt(new_xy[1])} {fmt(new_z)}{m.group(5)}'
        text = text[:m.start()] + repl + text[m.end():]
        moved_bags += 1

    # 2. Mover el brush clip de debris_3 ({F2E00104...}) al mismo d = DEBRIS_TARGET_D
    clip_pat = re.compile(
        rf'( guid "{re.escape(DEBRIS_CLIP_GUID)}"\n.*?\n\}})',
        re.S
    )
    mc = clip_pat.search(text)
    assert mc, f'No se encontro brush clip debris_3 {DEBRIS_CLIP_GUID}'
    cblk = mc.group(1)
    pts = re.findall(r'\( ([-\d.]+) ([-\d.]+) ([-\d.]+) \)', cblk)
    xy_arr = np.array([[float(x), float(y)] for x, y, _ in pts])
    # Calcular d medio actual del clip respecto a MID
    d_cur = float(np.mean(np.dot(xy_arr - MID, N_VEC)))
    delta = N_VEC * (DEBRIS_TARGET_D - d_cur)

    def shift_pt(mm):
        x, y, z = float(mm.group(1)), float(mm.group(2)), float(mm.group(3))
        return f'( {fmt(x + delta[0])} {fmt(y + delta[1])} {fmt(z)} )'

    new_cblk = re.sub(r'\( ([-\d.]+) ([-\d.]+) ([-\d.]+) \)', shift_pt, cblk)
    text = text[:mc.start()] + new_cblk + text[mc.end():]
    return text, moved_bags, d_cur


def main():
    dry = '--dry-run' in sys.argv
    raw = open(MAP_REPO, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    xs, ys, g = terrain_grid(text)
    brushes = build_stairs_brushes()
    block = '\n'.join([B_MARK, *brushes, E_MARK]) + '\n'

    # Eliminar generacion anterior si existe
    text = re.sub(re.escape(B_MARK) + r'.*?' + re.escape(E_MARK) + r'\n?', '', text, flags=re.S)

    # Insertar dentro de worldspawn (justo antes de // === END_AUTO_MONTECALO_GROUND_AND_CLIPS === o del cierre de worldspawn)
    anchor = '// === END_AUTO_MONTECALO_GROUND_AND_CLIPS ===\n'
    assert anchor in text, 'No se encontro END_AUTO_MONTECALO_GROUND_AND_CLIPS en worldspawn'
    text = text.replace(anchor, anchor + block, 1)

    # Reubicar barrera debris_3 al pie de la escalera (idempotente)
    text, moved_bags, prev_d = relocate_debris3(text, xs, ys, g)

    print(f'Escalera metalica Puerta 3: {len(brushes)} brushes (7 peldanos + descansillo + zancas + barandillas)')
    print(f'Barrera debris_3: {moved_bags} sacos + clip movidos de d={prev_d:+.1f} u. -> d={DEBRIS_TARGET_D:+.1f} u. (al pie de la escalera)')

    if dry:
        print('--dry-run: no se escribe nada')
        return

    if '--no-backup' not in sys.argv:
        bdir = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups')
        os.makedirs(bdir, exist_ok=True)
        bk = os.path.join(bdir, 'zm_montecalo_pre_stairs_%s.map' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(MAP_REPO, bk)
        print('backup', bk)

    open(MAP_REPO, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print('escrito', MAP_REPO)


if __name__ == '__main__':
    main()
