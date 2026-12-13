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


def light(name, x, y, z, color, radius, stops, spot=False, falloff_distance=12, fov_outer=115, fov_inner=50):
    # Bitmask oficial BO3 (verificado en zm_giant_light.map):
    #   bit 1 (2)  = PRIMARY_OMNI
    #   bit 2 (4)  = PRIMARY_SPOT
    #   bit 4 (16) = PRIMARY_NOSHADOWMAP
    #   bit 6 (64) = ENABLE_FALLOFF
    # Sin culling_cutoff/culling_falloff (como las luces exteriores grandes de zm_giant)
    # para evitar que las luces se apaguen a distancia y parezcan seguir al jugador.
    # En PRIMARY_SPOT, omitir "angles" apunta recto hacia abajo (-Z).
    light_type = 'PRIMARY_SPOT' if spot else 'PRIMARY_OMNI'
    spawnflags = '84' if spot else '82'
    pairs = [
        ('classname', 'light'), ('PRIMARY_NOSHADOWMAP', '1'), ('_color', color),
        ('animmode', 'loop'), ('animscale', '1'), ('bulbRadius', '0.01'),
        ('def', 'white_light'), ('dirSpan', '100 100 100'), ('exploderFade', '1'),
        ('name', name), ('origin', '%s %s %s' % (F2.fm(x), F2.fm(y), F2.fm(z))), ('radius', str(radius)),
        ('shadowUpdate', 'Never'), ('stops', str(stops)), ('ENABLE_FALLOFF', '1'), ('PRIMARY_TYPE', light_type),
        ('client_server', 'ClientSide'), ('def_tile', '1 1'), ('excludeDedicated', 'Off'),
        ('falloffdistance', str(falloff_distance)), ('far_edge', '0.95'),
        ('fov_outer', str(fov_outer)), ('fov_inner', str(fov_inner)),
        ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
        ('penumbraRadius', '1.5'), ('roundness', '0.5'), ('shadowmapScale', '1'),
        ('superellipse', '0.75 1 0.75 1'), ('volumetricSampleCount', '1'), ('spawnflags', spawnflags),
    ]
    return kvs(pairs)


def _sync_global_lighting(text):
    """Asegura parametros nocturnos coherentes en worldspawn y volume_sun (ref. zm_giant.map).

    - worldspawn: quita wsi=default_day y fija ventana de autoexposicion estable (evauto/evmin/evmax/evcmp).
    - volume_sun: fija ssi1..ssi4 a zm_factory (zm_usermap.gsc llama set_lighting_state(1) -> ssi2).
    """
    lines = text.split('\n')

    def patch_entity(target_class, updates, removals=()):
        out = []
        i = 0
        n = len(lines)
        while i < n:
            if lines[i].strip() == '{':
                # Buscar inicio de cabecera de entidad (hasta primer brush '{' o cierre '}')
                j = i + 1
                header_end = None
                is_target = False
                while j < n:
                    s = lines[j].strip()
                    if s == '{' or s == '}' or s.startswith('// brush'):
                        header_end = j
                        break
                    if s == '"classname" "%s"' % target_class:
                        is_target = True
                    j += 1
                if is_target and header_end is not None:
                    seen = set()
                    for k in range(i, header_end):
                        m = re.match(r'^"([^"]+)"\s+"([^"]*)"$', lines[k].strip())
                        if m:
                            key = m.group(1)
                            if key in removals:
                                continue
                            if key in updates:
                                out.append('"%s" "%s"' % (key, updates[key]))
                                seen.add(key)
                                continue
                        out.append(lines[k])
                    for key, val in updates.items():
                        if key not in seen:
                            out.append('"%s" "%s"' % (key, val))
                    i = header_end
                    continue
            out.append(lines[i])
            i += 1
        return out

    lines = patch_entity(
        'worldspawn',
        {
            'skyboxmodel': 'skybox_zm_factory',
            'ssi': 'zm_factory',
            'evauto': '1',
            'evmin': '2.5',
            'evmax': '3.5',
            'evcmp': '2.5',
            'secondsLerpToDarker': '1',
            'secondsLerpToLighter': '1',
        },
        removals=('wsi',),
    )
    lines = patch_entity(
        'volume_sun',
        {
            'ssi': 'zm_factory',
            'ssi1': 'zm_factory',
            'ssi2': 'zm_factory',
            'ssi3': 'zm_factory',
            'ssi4': 'zm_factory',
        },
    )
    return '\n'.join(lines)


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

    # Sincroniza parametros globales nocturnos en worldspawn y volume_sun (ssi1..4 + autoexposicion estable)
    text = _sync_global_lighting(text)

    # luces del Bar (opcional si bar_stops esta en config)
    bar_stops = str(cfg.get('bar_stops', '')); nb = 0
    if bar_stops:
        L = text.split('\n'); in_bar = False
        for k, l in enumerate(L):
            if l.strip() == '{':
                in_bar = False
            elif l.startswith('"name" "bar_light_'):
                in_bar = True; nb += 1
            elif in_bar and l.startswith('"stops" '):
                L[k] = '"stops" "%s"' % bar_stops; in_bar = False
        text = '\n'.join(L)
        print('[LUZ] luces del Bar a %s stops: %d' % (bar_stops, nb))

    grid = ZL.Grid(text)
    rep, masks, blk, ok = ZL.analyse(grid)
    warm = cfg.get('color', '1 0.80 0.56')
    fd = cfg.get('falloff_distance', 12)
    ents = []
    count = {'farolas': 0, 'focos': 0, 'relleno': 0}

    # ---- 1) farolas solo por fuera (PRIMARY_SPOT hacia abajo: haz de farola real sin quemar en 360)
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
                                 cfg.get('pole_radius', 600), cfg.get('pole_stops', 10.5),
                                 spot=True, falloff_distance=fd,
                                 fov_outer=cfg.get('pole_fov_outer', 120), fov_inner=cfg.get('pole_fov_inner', 55)))

    # ---- 2) focos (PRIMARY_SPOT hacia abajo, sin apilar 4-6 omnidireccionales en el mismo punto)
    spots = []   # (nombre, (lx, ly), z)
    # Carpas: 2 focos por carpa (sur y norte) en lugar de 4 solapados por carpa
    for name, (x0, y0, x1, y1, zz) in TENTS.items():
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        spots += [(name + '_sur', (cx, y0 - 40), zz + 30),
                  (name + '_norte', (cx, y1 + 40), zz + 30)]
    # Fachada sur del Bar: 2 focos apuntando al suelo del spawn
    (ax, ay), (bx, by) = F2.BAR_SOUTH_FACE
    dx, dy = bx - ax, by - ay; Lw = math.hypot(dx, dy); nx, ny = dy / Lw, -dx / Lw
    for t in cfg.get('bar_spot_t', [0.32, 0.82]):
        spots.append(('bar_sur_%d' % int(t * 100), (ax + dx * t + nx * 60, ay + dy * t + ny * 60), 330))
    # Puente: 2 focos centrados sobre el tablero (+85 u. sobre el suelo del puente) en vez de 4 en barandillas
    cx, cy, ang = F2.BRIDGE_AXIS
    ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    for u in cfg.get('bridge_spot_u', [-120, 160]):
        spots.append(('puente_%d' % u, (cx + u * ux, cy + u * uy), F2.BRIDGE_DECK_Z + 85))
    for name, (lx, ly), zz in spots:
        count['focos'] += 1
        ents += F2.ent(light('foco_' + name, lx, ly, zz, warm,
                             cfg.get('spot_radius', 380), cfg.get('spot_stops', 8.8),
                             spot=True, falloff_distance=fd,
                             fov_outer=cfg.get('spot_fov_outer', 115), fov_inner=cfg.get('spot_fov_inner', 50)))

    # ---- 3) relleno invisible sutil sobre la pista (luz lunar fria, sin culling)
    track = np.zeros_like(blk)
    for z in ('start_zone', 'recta_meta_zone', 'curva_sur_zone', 'paddock_central_zone'):
        track |= masks[z]
    track &= ~(ZL.GY < cfg.get('south_strip_y', -2200))
    js, is_ = np.nonzero(track)
    cands = np.stack([ZL.X0 + (is_ + .5) * ZL.C, ZL.Y0 + (js + .5) * ZL.C], 1)
    for (x, y) in F2.farthest_points(cands, 99, [], cfg.get('fill_spacing', 900), (450, -1300)):
        count['relleno'] += 1
        ents += F2.ent(light('relleno_%02d' % count['relleno'], x, y, F2.zgr(grid, x, y) + cfg.get('fill_height', 420),
                             cfg.get('fill_color', '0.62 0.76 1'), cfg.get('fill_radius', 850),
                             cfg.get('fill_stops', 8.5), spot=False, falloff_distance=fd))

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
