"""
gen_fase3_3.py  (Fase 3.3 - Issue #17: SOLO la extraccion en helicoptero)
=========================================================================
Edita `<BO3_ROOT>/map_source/zm/zm_montecalo.map` de forma idempotente (se puede
ejecutar las veces que haga falta: borra lo que genero la vez anterior y lo vuelve
a crear). Todo sale de `tools/fase3/fase3_3_config.json`. El Easter Egg NO se toca.

Requisitos: haber ejecutado antes la Fase 2 (usa las zonas de tools/fase2/zonelib.py)
y tener el .map CERRADO en Radiant. Es independiente de las Fases 3.1 y 3.2 (capas 09 y 10);
se pueden aplicar en cualquier orden. La capa nueva se coloca antes de "No Comp".

Que coloca (capa `000_Global/11_Fase3_Extraccion`, todo dentro de carretera_heli_zone):
  a) Helicoptero estrellado: graybox de brushes en el worldspawn (cabina, morro,
     cola partida, palas tiradas) con material quemado, y una luz naranja de fuego.
     Si en el config se pone `wreck.model`, coloca ese xmodel (misc_model) en su lugar.
  b) Radio de la extraccion: `trigger_use` con `targetname heli_exfil_trigger` junto a
     la puerta del helicoptero estrellado + una caja de madera que la marca.
  c) Zona de aterrizaje: `script_struct` `heli_exfil_land` (punto donde se posa el
     helicoptero de rescate), `trigger_multiple` `heli_exfil_zone` (quien cuenta como
     "a bordo") y 4 sacos terreros en las esquinas.
  d) Helicoptero de rescate: `script_brushmodel` `heli_exfil_rescue` (cuerpo) y
     `heli_exfil_rescue_rotor` (rotor), cada uno con su brush `origin`, construidos
     APARCADOS en el cielo (encima y al norte del aterrizaje, fuera del NavMesh).
     _zm_montecalo_ending.gsc los esconde al empezar y los baja al final del aguante.
  e) Marcadores `script_struct` `montecalo_fx_marker` (script_noteworthy = efecto que
     va ahi) para colocar a mano los FX y exploders en Radiant (ver docs/FASE3_3_GUIA.md).

Uso (en la raiz del repo, dentro de la carpeta de BO3):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase3\\gen_fase3_3.py --dry-run
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase3\\gen_fase3_3.py
Opciones: --dry-run (no escribe), --map <ruta> (otro .map), --png <ruta> (dibujo).
"""
import os, sys, re, math, json, argparse

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase2'))
import zonelib as ZL                     # noqa: E402
import gen_fase2 as G2                   # noqa: E402

CFG3 = json.load(open(os.path.join(HERE, 'fase3_3_config.json'), encoding='utf-8-sig'))
LAYER = '000_Global/11_Fase3_Extraccion'
B_WORLD = '// === BEGIN_AUTO_MONTECALO_FASE3_3_WORLD ==='
E_WORLD = '// === END_AUTO_MONTECALO_FASE3_3_WORLD ==='
B_ENTS = '// === BEGIN_AUTO_MONTECALO_FASE3_3_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_FASE3_3_ENTS ==='

# GUIDs propios (Fase 2: F2E0, Fase 3.1: F3E1, Fase 3.3: F3E3)
_gid = [0]


def guid33():
    _gid[0] += 1
    return '{F3E3%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


G2.guid = guid33
fm, brush, oriented_box, aabb, yaw_of = G2.fm, G2.brush, G2.oriented_box, G2.aabb, G2.yaw_of

# Piezas del helicoptero en coordenadas locales: u = hacia el morro, v = a la izquierda,
# z = altura sobre los patines. (u0, u1, v_centro, medio_ancho, z0, z1, 'body'|'trim')
# Mide unas 500 u. de largo sin rotor (~12,7 m) y 520 u. de rotor.
HELI_BODY = [
    (-100, 90, 0, 50, 30, 140, 'body', 'cabina'),
    (90, 150, 0, 38, 40, 120, 'trim', 'morro'),
    (-70, 40, 0, 30, 140, 170, 'body', 'motor'),
    (-24, -6, 0, 6, 170, 186, 'trim', 'mastil'),
    (-330, -100, 0, 14, 95, 125, 'body', 'cola'),
    (-345, -305, 0, 4, 95, 200, 'body', 'deriva'),
    (-335, -315, 10, 2, 140, 196, 'trim', 'rotor_cola'),
]
HELI_SKIDS = [
    (-90, 110, 52, 3, 0, 6, 'trim', 'patin_izq'),
    (-90, 110, -52, 3, 0, 6, 'trim', 'patin_der'),
    (-64, -56, 52, 3, 6, 30, 'trim', 'soporte'),
    (56, 64, 52, 3, 6, 30, 'trim', 'soporte'),
    (-64, -56, -52, 3, 6, 30, 'trim', 'soporte'),
    (56, 64, -52, 3, 6, 30, 'trim', 'soporte'),
]
MAST_U = -15.0
ROTOR_Z = (188, 192)
ROTOR_HALF = 260
ROTOR_W = 10


def ent(kv, brushes=None):
    out = ['{', 'guid "%s"' % guid33(), 'layer "%s"' % LAYER]
    out += ['"%s" "%s"' % (k, v) for k, v in kv]
    for i, br in enumerate(brushes or []):
        out.append('// brush %d' % i)
        out += br
    out.append('}')
    return out


def to_world(cx, cy, yaw, u, v):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return cx + u * c - v * s, cy + u * s + v * c


def part(cx, cy, cz, yaw, u0, u1, vc, hw, z0, z1, tex, comment, du=0.0, dv=0.0, dyaw=0.0, pivot=(0.0, 0.0)):
    """Caja local -> brush orientado. dyaw gira la pieza alrededor de `pivot` (local)."""
    def lw(u, v):
        if dyaw:
            pu, pv = pivot
            c, s = math.cos(math.radians(dyaw)), math.sin(math.radians(dyaw))
            u, v = pu + (u - pu) * c - (v - pv) * s, pv + (u - pu) * s + (v - pv) * c
        return to_world(cx, cy, yaw, u + du, v + dv)
    a = lw(u0, vc)
    b = lw(u1, vc)
    return brush(oriented_box(a, b, hw, cz + z0, cz + z1), tex, layer=LAYER, comment='fase3_3 ' + comment)


def origin_brush(x, y, z, h=8):
    return brush(aabb(x - h, y - h, x + h, y + h, z - h, z + h), 'origin', layer=LAYER, comment='fase3_3 origin')


def seg_blocked(grid, a, b, w):
    n = 0
    for (j, i) in grid.seg_cells(a, b, w):
        if grid.blk[j, i]:
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    ap.add_argument('--png', default=os.path.join(HERE, 'fase3_3_preview.png'))
    a = ap.parse_args()

    with open(a.map, 'r', encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    if 'BEGIN_AUTO_MONTECALO_FASE2_ENTS' not in text:
        sys.exit('[FASE3.3] El .map no tiene la Fase 2 (zonas). Ejecuta antes tools/fase2/gen_fase2.py.')
    for tn in ('heli_exfil_trigger', 'heli_exfil_zone', 'heli_exfil_rescue'):
        if ('"targetname" "%s"' % tn) in re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS), '', text, flags=re.S):
            sys.exit('[FASE3.3] Ya hay un "%s" puesto a mano en el .map. Borralo en Radiant antes de usar el generador.' % tn)

    # limpiar la generacion anterior
    text = re.sub(re.escape(B_WORLD) + r'.*?' + re.escape(E_WORLD) + r'\n', '', text, flags=re.S)
    text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)
    if '"%s" flags' % LAYER not in text:
        # justo antes de "No Comp": asi queda detras de todas las capas de fases anteriores
        text, n = re.subn(r'^("000_Global/No Comp" flags[^\n]*\n)', lambda m: '"%s" flags \n' % LAYER + m.group(1), text, count=1, flags=re.M)
        if n != 1:
            text, n = re.subn(r'^("000_Global/06_Fase2_Zonas" flags[^\n]*\n)', lambda m: m.group(1) + '"%s" flags \n' % LAYER, text, count=1, flags=re.M)
        if n != 1:
            prev = '000_Global/No Comp'
            sys.exit('[FASE3.3] No encuentro la capa %s en la cabecera del .map.' % prev)

    grid = ZL.Grid(text)
    _, masks, _, _ = ZL.analyse(grid)
    zmask = masks[CFG3['zone']]
    if zmask is None:
        sys.exit('[FASE3.3] La zona %s no existe en el .map.' % CFG3['zone'])
    doc = G2.MapDoc(text)
    rep = []
    warn = []
    world = [B_WORLD]
    new = [B_ENTS]
    marks = []

    W, T, L, R = CFG3['wreck'], CFG3['terminal'], CFG3['landing'], CFG3['rescue']

    # ---------------------------------------------------------------- c) aterrizaje (primero: es lo mas grande)
    lh = L['half']
    lx, ly = G2.nearest_cell(G2.free_spots(grid, zmask, lh * 1.05), *L['target'])
    lz = G2.zgr(grid, lx, ly)
    new += ent([('classname', 'script_struct'), ('targetname', 'heli_exfil_land'),
                ('origin', '%s %s %s' % (fm(lx), fm(ly), fm(lz))), ('angles', '0 %s 0' % fm(R['yaw']))])
    trig_zone = brush(aabb(lx - lh, ly - lh, lx + lh, ly + lh, lz - 16, lz + L['height']), 'trigger', layer=LAYER)
    new += ent([('classname', 'trigger_multiple'), ('targetname', 'heli_exfil_zone'), ('spawnflags', '0')], [trig_zone])
    for (cu, cv) in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        px, py = lx + cu * (lh - 24), ly + cv * (lh - 24)
        new += ent([('classname', 'misc_model'), ('model', L['corner_model']),
                    ('origin', '%s %s %s' % (fm(px), fm(py), fm(G2.zgr(grid, px, py)))),
                    ('angles', '0 %s 0' % fm(yaw_of(px - lx, py - ly) + 90)),
                    ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
                    ('modelscale', '1'), ('static', '1')])
        new += ent([('classname', 'script_struct'), ('targetname', 'montecalo_fx_marker'),
                    ('script_noteworthy', 'exploder fx_montecalo_exfil_flares: light/fx_light_flashing_red_factory_zmb'),
                    ('origin', '%s %s %s' % (fm(px), fm(py), fm(G2.zgr(grid, px, py) + 40)))])
    new += ent([('classname', 'script_struct'), ('targetname', 'montecalo_fx_marker'),
                ('script_noteworthy', 'exploder fx_montecalo_exfil_landing: dirt/fx_dust_swirl_debris_500'),
                ('origin', '%s %s %s' % (fm(lx), fm(ly), fm(lz + 8)))])
    marks.append(('box', lx, ly, lh, (80, 160, 255)))
    rep.append('aterrizaje -> (%s, %s, z %s), area heli_exfil_zone de %s x %s u.' % (fm(lx), fm(ly), fm(lz), 2 * lh, 2 * lh))

    # ---------------------------------------------------------------- a) helicoptero estrellado
    ok = G2.free_spots(grid, zmask, W['clear'])
    far = np.zeros_like(ok)
    js, is_ = np.nonzero(ok)
    px_ = ZL.X0 + (is_ + .5) * ZL.C
    py_ = ZL.Y0 + (js + .5) * ZL.C
    good = (px_ - lx) ** 2 + (py_ - ly) ** 2 >= L['min_dist_wreck'] ** 2
    far[js[good], is_[good]] = True
    wx, wy = G2.nearest_cell(far, *W['target'])
    wz = G2.zgr(grid, wx, wy) - 10      # medio enterrado
    wyaw = W['yaw']
    mats = {'body': W['material'], 'trim': W['trim']}
    if W.get('model'):
        new += ent([('classname', 'misc_model'), ('model', W['model']),
                    ('origin', '%s %s %s' % (fm(wx), fm(wy), fm(wz + 10))), ('angles', '0 %s 0' % fm(wyaw)),
                    ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
                    ('modelscale', '1'), ('static', '1')])
        rep.append('helicoptero estrellado: modelo %s' % W['model'])
    else:
        for (u0, u1, vc, hw, z0, z1, m, c) in HELI_BODY:
            if c in ('cola', 'deriva', 'rotor_cola'):
                # cola partida: girada 28 grados y separada 30 u.
                world += part(wx, wy, wz, wyaw, u0, u1, vc, hw, z0 - 80, z1 - 80, mats[m], 'restrellado ' + c,
                              du=-30, dv=0, dyaw=28, pivot=(-100, 0))
            elif c == 'mastil':
                world += part(wx, wy, wz, wyaw, u0, u1, vc, hw, z0, z1, mats[m], 'restrellado ' + c)
            else:
                world += part(wx, wy, wz, wyaw, u0, u1, vc, hw, z0, z1, mats[m], 'restrellado ' + c)
        # palas del rotor tiradas por el suelo
        gz = wz + 10
        for k, (bu, bv, byaw) in enumerate(((60, 190, 70), (-200, -170, 140), (230, -90, 15))):
            bx, by = to_world(wx, wy, wyaw, bu, bv)
            byw = wyaw + byaw
            a2 = to_world(bx, by, byw, -150, 0)
            b2 = to_world(bx, by, byw, 150, 0)
            world += brush(oriented_box(a2, b2, ROTOR_W, gz - 2, gz + 3), W['trim'], layer=LAYER, comment='fase3_3 restrellado pala %d' % (k + 1))
        rep.append('helicoptero estrellado (graybox) -> (%s, %s), rumbo %s grados' % (fm(wx), fm(wy), fm(wyaw)))
    # luz de fuego encima de la cabina
    new += ent([('classname', 'light'), ('PRIMARY_NOSHADOWMAP', '0'), ('_color', W['light_color']),
                ('animmode', 'loop'), ('animscale', '1'), ('bulbRadius', '0.01'), ('culling_cutoff', '400'),
                ('culling_falloff', '500'), ('def', 'white_light'), ('dirSpan', '100 100 100'), ('exploderFade', '1'),
                ('name', 'heli_wreck_fire_light'), ('origin', '%s %s %s' % (fm(wx), fm(wy), fm(wz + 260))),
                ('radius', str(W['light_radius'])), ('shadowUpdate', 'Never'), ('stops', '11'), ('ENABLE_FALLOFF', '1'),
                ('PRIMARY_TYPE', 'PRIMARY_SPOT'), ('client_server', 'ClientSide'), ('def_tile', '1 1'),
                ('excludeDedicated', 'Off'), ('falloffdistance', '24'), ('far_edge', '0.95'), ('fov_outer', '150'),
                ('fov_inner', '60'), ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'),
                ('lightingstate4', '1'), ('penumbraRadius', '2.5'), ('roundness', '0.5'), ('shadowmapScale', '1'),
                ('superellipse', '0.75 1 0.75 1'), ('volumetricSampleCount', '8'), ('spawnflags', '66'), ('angles', '90 0 0')])
    for (fu, fv, fz, fx) in ((0, 0, 150, 'fire/fx_fire_vehicle_sector'), (-20, 0, 180, 'smoke/fx_smk_plume_4000_slow_black'),
                             (-260, 40, 20, 'fire/fx_fire_ground_rubble_50x50'), (120, 0, 60, 'smoke/fx_smk_vehicle_sector')):
        mx, my = to_world(wx, wy, wyaw, fu, fv)
        new += ent([('classname', 'script_struct'), ('targetname', 'montecalo_fx_marker'),
                    ('script_noteworthy', 'fx (siempre): %s' % fx), ('origin', '%s %s %s' % (fm(mx), fm(my), fm(wz + fz)))])
    for (u0, u1, vc, hw) in ((-100, 150, 0, 50), (-345, -100, 0, 14)):
        n = seg_blocked(grid, to_world(wx, wy, wyaw, u0, vc), to_world(wx, wy, wyaw, u1, vc), 2 * hw)
        if n:
            warn.append('el helicoptero estrellado pisa %d celdas ocupadas (valla o barrera). Cambia wreck.yaw o wreck.target.' % n)
            break
    marks.append(('dot', wx, wy, 10, (255, 120, 30)))

    # ---------------------------------------------------------------- b) radio / heli_exfil_trigger
    side = 1 if T.get('side', 1) >= 0 else -1
    tx, ty = to_world(wx, wy, wyaw, 0, side * (50 + T['gap']))
    if seg_blocked(grid, (tx - 1, ty), (tx + 1, ty), 2 * T['half']):
        side = -side
        tx, ty = to_world(wx, wy, wyaw, 0, side * (50 + T['gap']))
        rep.append('la radio va al otro lado del helicoptero (el lado pedido estaba bloqueado)')
    tz = G2.zgr(grid, tx, ty)
    th = T['half']
    trig = brush(aabb(tx - th, ty - th, tx + th, ty + th, tz - 8, tz + T['height']), 'trigger', layer=LAYER)
    new += ent([('classname', 'trigger_use'), ('targetname', 'heli_exfil_trigger'), ('cursorhint', 'HINT_NOICON'),
                ('spawnflags', '0')], [trig])
    cx, cy = to_world(wx, wy, wyaw, 0, side * (50 + T['gap'] + 8))
    new += ent([('classname', 'misc_model'), ('model', T['crate_model']),
                ('origin', '%s %s %s' % (fm(cx), fm(cy), fm(G2.zgr(grid, cx, cy)))), ('angles', '0 %s 0' % fm(wyaw)),
                ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
                ('modelscale', '1'), ('static', '1')])
    marks.append(('dot', tx, ty, 5, (255, 255, 0)))
    rep.append('radio heli_exfil_trigger -> (%s, %s, z %s), a %s u. del aterrizaje'
               % (fm(tx), fm(ty), fm(tz), fm(math.hypot(tx - lx, ty - ly))))

    # ---------------------------------------------------------------- d) helicoptero de rescate (aparcado)
    ox, oy, oz = R['park_offset']
    hx, hy, hz = lx + ox, ly + oy, lz + oz
    ryaw = R['yaw']
    rm = {'body': R['material'], 'trim': R['trim']}
    body = [part(hx, hy, hz, ryaw, *p[:6], tex=rm[p[6]], comment='rescate ' + p[7]) for p in HELI_BODY + HELI_SKIDS]
    body.append(origin_brush(hx, hy, hz))      # origen = centro de los patines, a ras de suelo
    new += ent([('classname', 'script_brushmodel'), ('targetname', 'heli_exfil_rescue'), ('spawnflags', '0')], body)
    mx, my = to_world(hx, hy, ryaw, MAST_U, 0)
    rz0, rz1 = ROTOR_Z
    rotor = []
    for k in range(2):
        ang = ryaw + 45 + 90 * k
        a3 = to_world(mx, my, ang, -ROTOR_HALF, 0)
        b3 = to_world(mx, my, ang, ROTOR_HALF, 0)
        rotor.append(brush(oriented_box(a3, b3, ROTOR_W, hz + rz0, hz + rz1), R['trim'], layer=LAYER, comment='fase3_3 rescate pala %d' % (k + 1)))
    rotor.append(origin_brush(mx, my, hz + (rz0 + rz1) / 2.0))
    new += ent([('classname', 'script_brushmodel'), ('targetname', 'heli_exfil_rescue_rotor'), ('spawnflags', '0')], rotor)
    rep.append('helicoptero de rescate aparcado en (%s, %s, z %s); bajara a heli_exfil_land' % (fm(hx), fm(hy), fm(hz)))
    if hz + 200 > 1150:
        warn.append('el helicoptero de rescate aparcado toca el techo de la caja de cielo (z 1200): baja rescue.park_offset[2].')

    new.append(E_ENTS)
    world.append(E_WORLD)

    wa, wb = doc.find(G2.G_WORLD)
    doc.lines[wb:wb] = world
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += new + ['']

    # dibujo de comprobacion (rejilla recalculada con lo nuevo)
    try:
        grid = ZL.Grid(doc.text())
        img = np.zeros((ZL.NY, ZL.NX, 3), np.uint8) + 30
        for z, m in masks.items():
            if m is None:
                continue
            img[m] = ZL.COL.get(z, (120, 120, 120))
            img[m] = (img[m] * 0.45).astype(np.uint8)
        img[zmask] = (110, 110, 40)
        img[grid.blk] = (200, 200, 200)
        for (kind, x, y, r, col) in marks:
            j, i = ZL.cell(x, y)
            rr = int(r / ZL.C) if kind == 'box' else int(r)
            if kind == 'box':
                img[max(0, j - rr):j + rr + 1, max(0, i - rr)] = col
                img[max(0, j - rr):j + rr + 1, min(ZL.NX - 1, i + rr)] = col
                img[max(0, j - rr), max(0, i - rr):i + rr + 1] = col
                img[min(ZL.NY - 1, j + rr), max(0, i - rr):i + rr + 1] = col
            else:
                img[max(0, j - rr):j + rr + 1, max(0, i - rr):i + rr + 1] = col
        ZL.png(a.png, img[::-1])
        rep.append('dibujo: %s' % a.png)
    except Exception as e:  # el dibujo es solo ayuda
        rep.append('dibujo no generado (%s)' % e)

    for r in rep:
        print('[FASE3.3]', r)
    for w in warn:
        print('[FASE3.3] AVISO:', w)
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(doc.text().replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
