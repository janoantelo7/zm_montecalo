"""
gen_lighting.py  (iluminacion exterior "funcional", decision de Alvaro 2026-12-13)
==================================================================================
En las Mod Tools solo hay UNA farola de exterior con modelo (`p7_light_metal_circle_pole`);
las demas luces son pequenas (focos y lamparas de Der Riese, paneles LED...). Por eso:

  1. Farolas redondas: pocas (max. `poles_max`) y SOLO fuera de la pista
     (carretera / zona del helicoptero y franja sur detras de la valla).
  2. Focos de Der Riese (`p7_zm_der_light_spot_*`) colgados de las carpas, la pared sur
     del Bar y las barandillas del puente, cada uno con una luz omni calida.
  3. Luz de relleno invisible (sin modelo) a ~400 u. sobre la pista, repartida por las
     5 zonas, fria y suave, para que de noche se vea por donde se anda.

Ademas baja las luces del Bar a `bar_stops` (con 17 salia quemado).
Todas las luces son sin sombras (PRIMARY_NOSHADOWMAP 1) para no pasar el limite de
luces primarias. Bloque idempotente BEGIN/END_AUTO_MONTECALO_LIGHTS al final del .map.
Ajustes en `fase2_config.json` -> "lighting". Los modelos bonitos (torres de focos)
se haran en Blender mas adelante.

Uso (despues de gen_fase2.py):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase2\\gen_lighting.py [--dry-run]
"""
import os, sys, re, math, argparse
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import zonelib as ZL                  # noqa: E402
import gen_fase2 as F2                # noqa: E402

B = '// === BEGIN_AUTO_MONTECALO_LIGHTS ==='
E = '// === END_AUTO_MONTECALO_LIGHTS ==='
LAYER = '000_Global/07_Iluminacion'
POLE = 'p7_light_metal_circle_pole'
POLE_HEAD = (40.0, 352.0)          # brazo +Y del modelo, altura de la cabeza
SPOT_PARTS = ['p7_zm_der_light_spot_base_plate', 'p7_zm_der_light_spot_frame', 'p7_zm_der_light_spot_housing']
SPOT_BACK = 29.0                   # la placa del foco esta a -29 u. en X: distancia a la pared
TENTS = {'carpa_oeste': (70, -1150, 487, -870, 260), 'carpa_este': (422, -1231, 886, -913, 280)}  # bbox + z del foco


def kvs(pairs):
    return [('layer', LAYER)] + pairs


def light(name, x, y, z, color, radius, stops):
    return kvs([('classname', 'light'), ('PRIMARY_NOSHADOWMAP', '1'), ('_color', color),
                ('animmode', 'loop'), ('animscale', '1'), ('bulbRadius', '2'), ('culling_cutoff', '3000'),
                ('culling_falloff', '3500'), ('def', 'white_light'), ('dirSpan', '100 100 100'), ('exploderFade', '1'),
                ('name', name), ('origin', '%s %s %s' % (F2.fm(x), F2.fm(y), F2.fm(z))), ('radius', str(radius)),
                ('shadowUpdate', 'Never'), ('stops', str(stops)), ('ENABLE_FALLOFF', '1'), ('PRIMARY_TYPE', 'PRIMARY_OMNI'),
                ('client_server', 'ClientSide'), ('def_tile', '1 1'), ('excludeDedicated', 'Off'), ('falloffdistance', '64'),
                ('far_edge', '0.95'), ('fov_outer', '90'), ('lightingstate1', '1'), ('lightingstate2', '1'),
                ('lightingstate3', '1'), ('lightingstate4', '1'), ('penumbraRadius', '1.5'), ('roundness', '0.5'),
                ('shadowmapScale', '1'), ('superellipse', '0.75 1 0.75 1'), ('volumetricSampleCount', '8'), ('spawnflags', '66')])


def model(m, x, y, z, ang):
    return kvs([('classname', 'misc_model'), ('model', m), ('origin', '%s %s %s' % (F2.fm(x), F2.fm(y), F2.fm(z))),
                ('angles', ang), ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'),
                ('lightingstate4', '1'), ('modelscale', '1'), ('static', '1')])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    cfg = ZL.CFG.get('lighting', {})
    with open(ZL.MAP_PATH, 'r', encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    text = re.sub(r'\n?' + re.escape(B) + r'.*?' + re.escape(E) + r'\n?', '\n', text, flags=re.S)
    if '"%s" flags' % LAYER not in text:
        text = text.replace('"000_Global/05_Interior_Bar" flags \n', '"000_Global/05_Interior_Bar" flags \n"%s" flags \n' % LAYER, 1)

    # luces del Bar
    bar_stops = str(cfg.get('bar_stops', '')); nb = 0
    L = text.split('\n'); in_bar = False
    for k, l in enumerate(L):
        if l.strip() == '{':
            in_bar = False
        elif l.startswith('"name" "bar_light_'):
            in_bar = True; nb += 1
        elif in_bar and bar_stops and l.startswith('"stops" '):
            L[k] = '"stops" "%s"' % bar_stops; in_bar = False
    text = '\n'.join(L)
    print('[LUZ] luces del Bar a %s stops: %d' % (bar_stops, nb))

    grid = ZL.Grid(text)
    rep, masks, blk, ok = ZL.analyse(grid)
    warm = cfg.get('color', '1 0.78 0.5')
    ents = []
    count = {'farolas': 0, 'focos': 0, 'relleno': 0}

    # ---- 1) farolas solo por fuera
    near = np.zeros_like(blk)
    for d in (3, 4):
        near |= np.roll(blk, d, 0) | np.roll(blk, -d, 0) | np.roll(blk, d, 1) | np.roll(blk, -d, 1)
    outside = []
    m = masks['carretera_heli_zone']
    outside.append((m, cfg.get('poles_road', 5), ZL.CFG['seeds']['carretera_heli_zone']))
    south = masks['start_zone'] & (ZL.GY < cfg.get('south_strip_y', -2200))
    outside.append((south, cfg.get('poles_south', 4), (1000, -2400)))
    for msk, nmax, seed in outside:
        okc = F2.free_spots(grid, msk, 20) & near
        js, is_ = np.nonzero(okc)
        cands = np.stack([ZL.X0 + (is_ + .5) * ZL.C, ZL.Y0 + (js + .5) * ZL.C], 1)
        avoid = [((c['a'][0] + c['b'][0]) / 2, (c['a'][1] + c['b'][1]) / 2, 250) for c in ZL.CFG['cuts']]
        for (x, y) in F2.farthest_points(cands, nmax, avoid, cfg.get('pole_spacing', 700), seed):
            face = F2.away_from_wall(grid, x, y) or 0.0
            gz = F2.zgr(grid, x, y)
            hx = x + POLE_HEAD[0] * math.cos(math.radians(face)); hy = y + POLE_HEAD[0] * math.sin(math.radians(face))
            count['farolas'] += 1
            ents += F2.ent(model(POLE, x, y, gz, '0 %s 0' % F2.fm((face - 90) % 360)))
            ents += F2.ent(light('farola_%02d' % count['farolas'], hx, hy, gz + POLE_HEAD[1], warm,
                                 cfg.get('pole_radius', 650), cfg.get('pole_stops', 14)))

    # ---- 2) focos de Der Riese
    spots = []   # (nombre, punto en la pared, yaw hacia fuera, z)
    for name, (x0, y0, x1, y1, zz) in TENTS.items():
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        spots += [(name + '_sur', (cx, y0), 270.0, zz), (name + '_norte', (cx, y1), 90.0, zz),
                  (name + '_oeste', (x0, cy), 180.0, zz), (name + '_este', (x1, cy), 0.0, zz)]
    (ax, ay), (bx, by) = F2.BAR_SOUTH_FACE
    dx, dy = bx - ax, by - ay; Lw = math.hypot(dx, dy); nx, ny = dy / Lw, -dx / Lw
    for t in cfg.get('bar_spot_t', [0.32, 0.82]):
        spots.append(('bar_sur_%d' % int(t * 100), (ax + dx * t, ay + dy * t), F2.yaw_of(nx, ny), F2.FLOOR_Z if hasattr(F2, 'FLOOR_Z') else 342))
    cx, cy, ang = F2.BRIDGE_AXIS
    ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    for u in cfg.get('bridge_spot_u', [-120, 160]):
        for side in (-1, 1):
            w = side * 42
            px, py = cx + u * ux - w * uy, cy + u * uy + w * ux
            spots.append(('puente_%d_%s' % (u, 'n' if side > 0 else 's'), (px, py), F2.yaw_of(-side * uy, side * ux), F2.BRIDGE_DECK_Z + 40))
    for name, (wx, wy), yaw, zz in spots:
        if name.startswith('bar_'):
            zz = 342
        r = math.radians(yaw)
        ox, oy = wx + SPOT_BACK * math.cos(r), wy + SPOT_BACK * math.sin(r)
        for part in (SPOT_PARTS if cfg.get('spot_models', False) else []):   # sin modelo: las piezas no encajaban y flotaban
            pitch = cfg.get('spot_pitch', 35) if part.endswith('housing') else 0
            ents += F2.ent(model(part, ox, oy, zz, '%s %s 0' % (pitch, F2.fm(yaw))))
        # luz delante del foco, un poco por debajo
        lx, ly = ox + 60 * math.cos(r), oy + 60 * math.sin(r)
        count['focos'] += 1
        ents += F2.ent(light('foco_' + name, lx, ly, zz - 30, warm, cfg.get('spot_radius', 480), cfg.get('spot_stops', 13)))

    # ---- 3) relleno invisible sobre la pista
    track = np.zeros_like(blk)
    for z in ('start_zone', 'recta_meta_zone', 'curva_sur_zone', 'paddock_central_zone'):
        track |= masks[z]
    track &= ~(ZL.GY < cfg.get('south_strip_y', -2200))
    js, is_ = np.nonzero(track)
    cands = np.stack([ZL.X0 + (is_ + .5) * ZL.C, ZL.Y0 + (js + .5) * ZL.C], 1)
    for (x, y) in F2.farthest_points(cands, 99, [], cfg.get('fill_spacing', 900), (450, -1300)):
        count['relleno'] += 1
        ents += F2.ent(light('relleno_%02d' % count['relleno'], x, y, F2.zgr(grid, x, y) + cfg.get('fill_height', 420),
                             cfg.get('fill_color', '0.72 0.8 1'), cfg.get('fill_radius', 950), cfg.get('fill_stops', 11)))

    ents = [('layer "%s"' % LAYER) if l == '"layer" "%s"' % LAYER else l for l in ents]
    while text.endswith('\n'):
        text = text[:-1]
    text = text + '\n' + '\n'.join([B] + ents + [E]) + '\n'
    print('[LUZ] %(farolas)d farolas, %(focos)d focos de Der Riese, %(relleno)d luces de relleno' % count)
    if not a.dry_run:
        with open(ZL.MAP_PATH, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text.replace('\n', nl))
        print('[MAP] actualizado')


if __name__ == '__main__':
    main()
