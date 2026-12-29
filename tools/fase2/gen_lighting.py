"""
gen_lighting.py  (iluminacion exterior 100% fisica inspirada en Karting Montecalo)
==================================================================================
Coloca las farolas reales del circuito (generadas por `tools/entorno/gen_farolas.py`)
y luminarias LED fisicas montadas sobre edificios/estructuras para que CADA punto de luz
salga de un foco real con panel LED emisivo (`lit_emissive`), sin luces flotantes:

  1. Farolas (`cfg['poles']`): las 26 del circuito son las del MONTECALO.blend original
     (`"model": "calle"`, ver `cfg['pole_types']`); las 10 de la carretera usan `mc_env_farola_on/off`.
     Cada una lleva su `PRIMARY_SPOT` justo debajo del foco.
  2. Focos fisicos montados (`PRIMARY_SPOT` justo delante del panel LED):
     - Fachada sur del Bar y aleros de las carpas: `mc_env_foco_led_on` anclado a ras.
     - Barandilla norte del puente peatonal: `mc_env_foco_puente_on`.
  Con `"power": true` en `lighting` (29-dic) todo arranca APAGADO hasta dar la electricidad: `light` con
  `lightingstate2 0` y luminaria `script_model` `mc_power_lamp` con el modelo `_off`, que cambia
  `_zm_montecalo_power.gsc`. La fachada del Bar luce siempre. Para dejar una luz siempre encendida:
  `"power": false` en su entrada de `poles`, `paddock_spots` o `bridge_spots`.

  3. Sin rellenos invisibles flotantes por defecto (`fill_enabled: false`).

Calibracion validada para SSI `zm_factory` (skill `bo3-radiant-lighting`):
  - `falloffdistance "12"`, `bulbRadius "0.01"`, sin `culling_cutoff` ni `culling_falloff`.
  - Sin sombras (`PRIMARY_NOSHADOWMAP 1`, spawnflags 84 SPOT / 82 OMNI).
  - Sincroniza `worldspawn` y `volume_sun` (`ssi` y `ssi1..4` = `zm_factory`, autoexposicion acotada).
  - Bloque idempotente BEGIN/END_AUTO_MONTECALO_LIGHTS al final del .map.

Uso (despues de gen_farolas.py y gen_fase2.py):
  uv run --offline --with numpy python tools\\fase2\\gen_lighting.py [--dry-run] [--map RUTA]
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

# Offsets locales (en coordenadas del modelo, donde +X apunta en direccion `face`)
_gid = [0]


def guid():
    """GUID propios (F2E1): los de la Fase 2 empiezan por F2E0 y antes se repetian con los de las luces."""
    _gid[0] += 1
    return '{F2E1%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


F2.guid = guid

POLE_ON_DEFAULT = 'mc_env_farola_on'
POLE_OFF_DEFAULT = 'mc_env_farola_off'
WALL_SPOT_DEFAULT = 'mc_env_foco_led_on'
BRIDGE_SPOT_DEFAULT = 'mc_env_foco_puente_on'

FAROLA_LIGHT_LOCAL = (56.0, 0.0, 331.0)       # justo debajo del panel LED de mc_env_farola_on
WALL_LIGHT_LOCAL = (18.0, 0.0, -4.0)          # justo delante/debajo del panel LED de mc_env_foco_led_on
BRIDGE_LIGHT_LOCAL = (22.0, 0.0, 58.0)        # justo debajo del panel LED de mc_env_foco_puente_on


def local_to_world(ox, oy, oz, yaw_deg, local_xyz):
    rad = math.radians(yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    lx, ly, lz = local_xyz
    return (ox + lx * ca - ly * sa, oy + lx * sa + ly * ca, oz + lz)


def kvs(pairs):
    return [('layer', LAYER)] + pairs


def light(name, x, y, z, color, radius, stops, spot=False, falloff_distance=12, fov_outer=104, fov_inner=45, shadows=False,
          shadow_update='Never', cut_on=None, volumetric=False, power=False):
    # Bitmask oficial BO3 (verificado en zm_giant_light.map):
    #   bit 1 (2)  = PRIMARY_OMNI
    #   bit 2 (4)  = PRIMARY_SPOT
    #   bit 4 (16) = PRIMARY_NOSHADOWMAP
    #   bit 6 (64) = ENABLE_FALLOFF
    # Sin culling_cutoff/culling_falloff (como las luces exteriores grandes de zm_giant)
    # para evitar que las luces se apaguen a distancia y parezcan seguir al jugador.
    # En PRIMARY_SPOT, omitir "angles" apunta recto hacia abajo (-Z).
    # Bordes suaves inspirados en The Giant (superellipse 0.1 1 0.1 1, roundness 1, far_edge 0.5).
    light_type = 'PRIMARY_SPOT' if spot else 'PRIMARY_OMNI'
    if shadows:
        spawnflags = '68' if spot else '66'
        noshadow = '0'
    else:
        spawnflags = '84' if spot else '82'
        noshadow = '1'
    se = '0.1 1 0.1 1'
    fe = '0.5'
    rnd = '1'
    pairs = [
        ('classname', 'light'), ('PRIMARY_NOSHADOWMAP', noshadow), ('_color', color),
        ('animmode', 'loop'), ('animscale', '1'), ('bulbRadius', '0.01'),
        ('def', 'white_light'), ('dirSpan', '100 100 100'), ('exploderFade', '1'),
        ('name', name), ('origin', '%s %s %s' % (F2.fm(x), F2.fm(y), F2.fm(z))), ('radius', str(radius)),
        ('shadowUpdate', shadow_update if shadows else 'Never'), ('stops', str(stops)),
        ('ENABLE_FALLOFF', '1'), ('PRIMARY_TYPE', light_type),
        ('client_server', 'ClientSide'), ('def_tile', '1 1'), ('excludeDedicated', 'Off'),
        ('falloffdistance', str(falloff_distance)), ('far_edge', fe),
        ('fov_outer', str(fov_outer)), ('fov_inner', str(fov_inner)),
        ('lightingstate1', '1'), ('lightingstate2', '0' if power else '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
        ('penumbraRadius', '2.0' if shadows else '1.5'), ('roundness', rnd), ('shadowmapScale', '1'),
        ('superellipse', se), ('volumetricSampleCount', '1'), ('spawnflags', spawnflags),
    ]
    if shadows and cut_on is not None:
        pairs.insert(-1, ('cut_on', str(cut_on)))
    if volumetric:   # haz visible dentro del volume_litfog (place_giant_f5.py)
        pairs.insert(-1, ('volumetric', '1'))
    return kvs(pairs)


def _sync_global_lighting(text):
    """Asegura parametros nocturnos coherentes en worldspawn y volume_sun (ref. zm_giant.map).

    - worldspawn: quita wsi=default_day y fija ventana de autoexposicion estable (evauto/evmin/evmax/evcmp).
    - volume_sun: fija ssi1..ssi4 a zm_factory (zm_usermap.gsc llama set_lighting_state(1) -> ssi2).
    """
    ssi = ZL.CFG['lighting'].get('ssi', 'zm_factory')     # lo cambia gen_luna.py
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
            'ssi': ssi,
            'vsky': 'zm_factory_lightning_ukko',
            'lutmaterial': 'luts_t7_default',
            'evauto': '1',
            'evmin': '3',
            'evmax': '3.5',
            'evcmp': '2.5',
            'secondsLerpToDarker': '1',
            'secondsLerpToLighter': '1',
        },
        removals=('wsi', 'bloom', 'vcolor', 'fogtime'),
    )
    lines = patch_entity(
        'volume_sun',
        {
            'ssi': ssi,
            'ssi1': ssi,
            'ssi2': ssi,
            'ssi3': ssi,
            'ssi4': ssi,
        },
    )
    return '\n'.join(lines)


def off_model(m_on):
    assert m_on.endswith('_on'), m_on
    return m_on[:-3] + '_off'


def model(m, x, y, z, ang):
    return kvs([('classname', 'misc_model'), ('model', m), ('origin', '%s %s %s' % (F2.fm(x), F2.fm(y), F2.fm(z))),
                ('angles', ang), ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'),
                ('lightingstate4', '1'), ('modelscale', '1'), ('static', '1')])


def power_lamp(m_off, x, y, z, ang):
    """Luminaria que arranca apagada (`*_off`): _zm_montecalo_power.gsc le pone el modelo `*_on` al dar la luz."""
    return kvs([('classname', 'script_model'), ('model', m_off), ('targetname', 'mc_power_lamp'),
                ('origin', '%s %s %s' % (F2.fm(x), F2.fm(y), F2.fm(z))), ('angles', ang),
                ('client_server', 'ServerSide'), ('modelscale', '1')])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', dest='map_path', default=ZL.MAP_PATH,
                    help='Ruta al .map a actualizar (por defecto BO3_ROOT/map_source/zm/zm_montecalo.map)')
    a = ap.parse_args()
    cfg = ZL.CFG.get('lighting', {})
    with open(a.map_path, 'r', encoding='utf-8', newline='') as fh:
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
    pole_color = cfg.get('pole_color', cfg.get('color', '0.82 0.90 1'))
    spot_color = cfg.get('spot_color', cfg.get('color', '0.80 0.88 0.96'))
    bar_spot_color = cfg.get('bar_spot_color', spot_color)
    fd = cfg.get('falloff_distance', 12)
    all_power = bool(cfg.get('power', False))     # todo menos el Bar espera a la electricidad
    ents = []
    count = {'farolas_on': 0, 'farolas_off': 0, 'focos': 0, 'relleno': 0, 'con_luz': 0, 'focos_con_luz': 0}

    # ---- 1) farolas perimetrales reales del circuito (mc_env_farola_on / mc_env_farola_off)
    # Local +X apunta hacia delante -> angles "0 <face> 0".
    pole_model_on = cfg.get('pole_model_on', POLE_ON_DEFAULT)
    pole_model_off = cfg.get('pole_model_off', POLE_OFF_DEFAULT)
    wall_spot_model = cfg.get('wall_spot_model', WALL_SPOT_DEFAULT)
    bridge_spot_model = cfg.get('bridge_spot_model', BRIDGE_SPOT_DEFAULT)

    for p in cfg.get('poles', []):
        x, y = float(p['xy'][0]), float(p['xy'][1])
        face = float(p.get('face', F2.away_from_wall(grid, x, y) or 0.0)) % 360.0
        gz_raw = p['z'] if 'z' in p else grid.ground.z(x, y)     # 'z' a mano fuera de los Terrain Patches
        kind = cfg.get('pole_types', {}).get(p.get('model'), {})
        if gz_raw is None:
            print('[WARN] poste %s (%.0f, %.0f) fuera de los Terrain Patches; usando z=0' % (p.get('name', '?'), x, y))
            gz = 0.0
        else:
            gz = float(gz_raw)
        active = bool(p.get('active', True))
        mname = kind.get('model_on', pole_model_on) if active else pole_model_off
        power = active and bool(p.get('power', all_power))   # solo con electricidad (lightingstate1)
        if power:
            ents += F2.ent(power_lamp(off_model(mname), x, y, gz, '0 %s 0' % F2.fm(face)))
            count['con_luz'] += 1
        else:
            ents += F2.ent(model(mname, x, y, gz, '0 %s 0' % F2.fm(face)))
        if active:
            lx, ly, lz = local_to_world(x, y, gz, face, kind.get('light_local', FAROLA_LIGHT_LOCAL))
            count['farolas_on'] += 1
            pname = p.get('name') or ('%02d' % count['farolas_on'])
            p_shadows = bool(p.get('shadows', cfg.get('pole_shadows', True)))
            p_supdate = p.get('shadow_update', 'Never')
            p_cut_on = p.get('cut_on', cfg.get('pole_cut_on', 4))
            ents += F2.ent(light('farola_%s' % pname, lx, ly, lz,
                                 p.get('color', pole_color),
                                 p.get('radius', kind.get('radius', cfg.get('pole_radius', 680))),
                                 p.get('stops', kind.get('stops', cfg.get('pole_stops', 9.9))),
                                 spot=True, falloff_distance=fd,
                                 fov_outer=p.get('fov_outer', kind.get('fov_outer', cfg.get('pole_fov_outer', 104))),
                                 fov_inner=p.get('fov_inner', cfg.get('pole_fov_inner', 45)),
                                 shadows=p_shadows, shadow_update=p_supdate, cut_on=p_cut_on,
                                 volumetric=bool(p.get('volumetric', False)), power=power))
        else:
            count['farolas_off'] += 1

    # ---- 2) focos fisicos montados en Bar, carpas y puente (cada luz sale de un modelo LED emisivo)
    base_rad = cfg.get('spot_radius', 380)
    base_stops = cfg.get('spot_stops', 8.6)
    base_fov_o = cfg.get('spot_fov_outer', 102)
    base_fov_i = cfg.get('spot_fov_inner', 46)
    spot_cut_on = cfg.get('spot_cut_on', 4)

    def add_mounted_spot(name, mx, my, mz, yaw_deg, mname, light_local, col, rad, st, fovo, fovi,
                         shadows=True, shadow_update='Never', cut_on=spot_cut_on, power=False):
        yaw = yaw_deg % 360.0
        if power:
            ents.extend(F2.ent(power_lamp(off_model(mname), mx, my, mz, '0 %s 0' % F2.fm(yaw))))
            count['focos_con_luz'] += 1
        else:
            ents.extend(F2.ent(model(mname, mx, my, mz, '0 %s 0' % F2.fm(yaw))))
        lx, ly, lz = local_to_world(mx, my, mz, yaw, light_local)
        count['focos'] += 1
        ents.extend(F2.ent(light('foco_' + name, lx, ly, lz, col, rad, st,
                                 spot=True, falloff_distance=fd, fov_outer=fovo, fov_inner=fovi,
                                 shadows=shadows, shadow_update=shadow_update, cut_on=cut_on, power=power)))

    # 2a) Paddock / Carpas: anclados a ras del alero real de mc_bldg_box_west/east
    for sp in cfg.get('paddock_spots', []):
        mx, my, mz = [float(v) for v in sp['xyz']]
        yaw = float(sp.get('face', 270.0))
        add_mounted_spot(
            sp['name'], mx, my, mz, yaw, wall_spot_model, WALL_LIGHT_LOCAL,
            sp.get('color', spot_color),
            sp.get('radius', base_rad),
            sp.get('stops', base_stops),
            sp.get('fov_outer', base_fov_o),
            sp.get('fov_inner', base_fov_i),
            shadows=bool(sp.get('shadows', True)),
            shadow_update=sp.get('shadow_update', 'Never'),
            power=bool(sp.get('power', all_power)),
        )

    # 2b) Fachada sur del Bar / Terraza: anclados a ras de BAR_SOUTH_FACE
    (ax, ay), (bx, by) = F2.BAR_SOUTH_FACE
    dx, dy = bx - ax, by - ay; Lw = math.hypot(dx, dy); nx, ny = dy / Lw, -dx / Lw
    bar_face = F2.yaw_of(nx, ny)
    bar_z = float(cfg.get('bar_spot_z', 338.0))
    bar_rad = cfg.get('bar_spot_radius', base_rad)
    bar_st = cfg.get('bar_spot_stops', 8.7)
    for t in cfg.get('bar_spot_t', [0.32, 0.78]):
        mx = ax + dx * t + nx * 0.5
        my = ay + dy * t + ny * 0.5
        add_mounted_spot(
            'bar_sur_%d' % int(t * 100), mx, my, bar_z, bar_face, wall_spot_model, WALL_LIGHT_LOCAL,
            bar_spot_color, bar_rad, bar_st, base_fov_o, base_fov_i, shadows=True,
        )

    # 2c) Puente peatonal: postes compactos anclados a la barandilla norte mirando a la pasarela
    cx, cy, ang = F2.BRIDGE_AXIS
    ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    vx, vy = -uy, ux   # +v apunta hacia la barandilla norte
    br_face = (ang - 90.0) % 360.0   # apunta hacia -v (hacia el centro de la pasarela)
    br_rad = cfg.get('bridge_spot_radius', 350)
    br_st = cfg.get('bridge_spot_stops', 8.5)
    br_fov_o = cfg.get('bridge_spot_fov_outer', 102)
    br_fov_i = cfg.get('bridge_spot_fov_inner', 44)
    for bs in cfg.get('bridge_spots', []):
        u = float(bs['u']); v_off = float(bs.get('v', 34.5)); rz = float(bs.get('rail_z', 325.0))
        mx = cx + u * ux + v_off * vx
        my = cy + u * uy + v_off * vy
        add_mounted_spot(
            bs['name'], mx, my, rz, br_face, bridge_spot_model, BRIDGE_LIGHT_LOCAL,
            spot_color, br_rad, br_st, br_fov_o, br_fov_i,
            shadows=bool(bs.get('shadows', True)),
            shadow_update=bs.get('shadow_update', 'Never'),
            power=bool(bs.get('power', all_power)),
        )

    # ---- 3) relleno lunar ambiental (desactivado por defecto: toda la luz sale de focos fisicos)
    if cfg.get('fill_enabled', False):
        track = np.zeros_like(blk)
        for z in ('start_zone', 'recta_meta_zone', 'curva_sur_zone', 'paddock_central_zone'):
            track |= masks[z]
        js, is_ = np.nonzero(track)
        cands = np.stack([ZL.X0 + (is_ + .5) * ZL.C, ZL.Y0 + (js + .5) * ZL.C], 1)
        for (x, y) in F2.farthest_points(cands, 99, [], cfg.get('fill_spacing', 1350), (450, -1300)):
            count['relleno'] += 1
            ents += F2.ent(light('relleno_%02d' % count['relleno'], x, y, F2.zgr(grid, x, y) + cfg.get('fill_height', 460),
                                 cfg.get('fill_color', '0.50 0.64 0.88'), cfg.get('fill_radius', 900),
                                 cfg.get('fill_stops', 7.6), spot=False, falloff_distance=fd))

    ents = [('layer "%s"' % LAYER) if l == '"layer" "%s"' % LAYER else l for l in ents]
    while text.endswith('\n'):
        text = text[:-1]
    text = text + '\n' + '\n'.join([B] + ents + [E]) + '\n'
    print('[LUZ] %(farolas_on)d farolas activas (%(con_luz)d se encienden con la electricidad), %(farolas_off)d postes apagados, %(focos)d focos dirigidos (%(focos_con_luz)d con la electricidad), %(relleno)d rellenos lunares' % count)
    if not a.dry_run:
        with open(a.map_path, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text.replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map_path)


if __name__ == '__main__':
    main()
