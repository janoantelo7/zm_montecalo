"""place_autobus.py - mete en el .map la parada, el porton, las colisiones y la zona del castillo, y escribe la ruta en GSC.

Antes: gen_decorado.py (bionda abierta y explanada de giro) y gen_bus.py (modelos). Se puede repetir: sustituye sus bloques.
  map_source/zm/zm_montecalo.map            bloques AUTOBUS_CLIPS (en worldspawn) y AUTOBUS_ENTS, y el umbra_volume ampliado
  scripts/zm/_zm_montecalo_bus_path.gsc     recorrido, asientos y puntos de subida y bajada (no editar a mano)
Uso: python tools/entorno/place_autobus.py
"""
import json
import math
import os
import re
import sys
import uuid

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import castillo_colision as CC  # noqa: E402
import gen_bus as B  # noqa: E402
import gen_vista as G  # noqa: E402
import ruta_autobus as RA  # noqa: E402

CFG, M = B.CFG, G.M
LAYER, CLIP = '000_Global/16_Autobus', '000_Global/01_Colisiones_Clip'
BC, EC = '// === BEGIN_AUTO_MONTECALO_AUTOBUS_CLIPS ===', '// === END_AUTO_MONTECALO_AUTOBUS_CLIPS ==='
BE, EE = '// === BEGIN_AUTO_MONTECALO_AUTOBUS_ENTS ===', '// === END_AUTO_MONTECALO_AUTOBUS_ENTS ==='
FASE1_END = '// === END_AUTO_MONTECALO_FASE1_CLIPS ==='
GSC = os.path.join(G.REPO, 'scripts', 'zm', '_zm_montecalo_bus_path.gsc')


def guid(key):
    return '{%s}' % str(uuid.uuid5(uuid.NAMESPACE_URL, 'zm_montecalo/autobus/' + key)).upper()


def fm(*c):
    return ' '.join(('%.2f' % k).rstrip('0').rstrip('.') if k else '0' for k in (round(float(q), 2) + 0.0 for q in c))


def prism(key, pts, z0, z1, tex='clip', layer=CLIP):
    """Prisma vertical: `pts` = planta antihoraria."""
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    pts = pts if a > 0 else pts[::-1]
    P = lambda i, z: '( %s )' % fm(*pts[i % len(pts)], z)
    f = [(P(0, z0), P(1, z0), P(2, z0)), (P(0, z1), P(2, z1), P(1, z1))]
    f += [(P(i, z0), P(i, z1), P(i + 1, z0)) for i in range(len(pts))]
    return '\n'.join(['// autobus ' + key, '{', ' guid "%s"' % guid(key), ' layer "%s"' % layer]
                     + [' %s %s 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0' % (' '.join(q), tex) for q in f] + ['}'])


def ent(key, kv, brushes=()):
    return '\n'.join(['// autobus ' + key, '{', 'guid "%s"' % guid(key), 'layer "%s"' % LAYER]
                     + ['"%s" "%s"' % k for k in kv] + list(brushes) + ['}'])


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def main():
    raw = open(G.MAP_REPO, encoding='utf-8', newline='').read()
    text = raw.replace('\r\n', '\n')
    for a, b in ((BC, EC), (BE, EE)):
        text = re.sub(re.escape(a) + '.*?' + re.escape(b) + '\n', '', text, flags=re.S)
    v = G.Vista(text)
    ruta, ida, vuelta = RA.make(v)
    c, A, Bv = B.frame()
    z0, yaw = B.base_z(v), math.degrees(math.atan2(A[1], A[0]))
    pt = lambda a, b: tuple(c + A * a + Bv * b)
    ab = lambda a0, a1, b0, b1: [pt(a0, b0), pt(a1, b0), pt(a1, b1), pt(a0, b1)]
    P, g = CFG['parada'], CFG['porton']
    (a0, a1), (b0, b1), top, h = P['a'], P['b'], P['z'], CFG['camino']['ancho'] / 2

    # --- colisiones de la parada: anden, peldano y paredes hasta 150 u (no se salta la valla ni se baja a la carretera)
    clips = [prism('anden', ab(a0, a1, b0, b1), top - 40, top), prism('peldano', ab(-45, 45, b0 - 13, b0), top - 24, top - 4)]
    hi = z0 + 190
    for k, q in (('camino_o', (-h - 8, -h, -4, b0 + 4)), ('camino_e', (h, h + 8, -4, b0 + 4)), ('fondo_o', (a0, -h, b0, b0 + 7)),
                 ('fondo_e', (h, a1, b0, b0 + 7)), ('lado_o', (a0 - 4, a0 + 6, b0, b1)), ('lado_e', (a1 - 6, a1 + 4, b0, b1)),
                 ('bordillo', (a0 - 4, a1 + 4, b1 - 11, b1 + 2)), ('poste_bus', (-115, -109, b1 - 29, b1 - 23)),
                 ('farola', (CFG['farola']['a'] - 4, CFG['farola']['a'] + 4, CFG['farola']['b'] - 4, CFG['farola']['b'] + 4))):
        clips.append(prism(k, ab(*q), z0 - 40, hi))
    clips.append(prism('banco', ab(172, 298, b0 + 22, b0 + 39), top, top + 20))
    clips.append(prism('marquesina', ab(156, 314, b0 + 7, b0 + 18), top, hi))
    # --- castillo
    S = v.sitio
    boxes, lev = CC.build(S, os.path.join(G.REPO, 'model_export', 'zm_montecalo', G.FOLDER))
    w = lambda x, y: tuple(S.c * M + S.rot @ np.array([x, y]))
    cz = S.z0 * M
    for i, (k, x0, y0, x1, y1, q0, q1) in enumerate(boxes):
        clips.append(prism('castillo_%s_%04d' % (k, i), [w(*p) for p in box(x0, y0, x1, y1)], cz + q0, cz + q1))

    # --- entidades
    st = [('lightingstate%d' % i, 1) for i in (1, 2, 3, 4)]
    org = lambda *p: ('origin', fm(*p))
    ents = [ent('parada', [('classname', 'misc_model'), ('model', 'mc_env_parada_bus'), org(*c, z0), ('angles', '0 %s 0' % fm(yaw))]
                + st + [('modelscale', 1), ('static', 1)])]
    for n, a, y, k in (('o', -g['ancho'] / 2 + .5, yaw, -1), ('e', g['ancho'] / 2 - .5, yaw + 180, 1)):
        ents.append(ent('hoja_' + n, [('classname', 'script_model'), ('DYNAMICPATH', 1), ('model', 'mc_env_porton_hoja'), org(*pt(a, 0), z0),
                                      ('angles', '0 %s 0' % fm(y)), ('targetname', 'porton_bus'), ('script_angles', '0 %s 0' % fm(y + k * g['giro'])),
                                      ('script_transition_time', g['segundos']), ('client_server', 'ServerSide'), ('modelscale', 1),
                                      ('shadow_casting', 1), ('spawnflags', 1)]))
    ents.append(ent('porton_clip', [('classname', 'script_brushmodel'), ('DYNAMICPATH', 1), ('script_noteworthy', 'clip'), ('targetname', 'porton_bus'),
                                    ('spawnflags', 1)], [prism('porton_clip_b', ab(-g['ancho'] / 2 - 4, g['ancho'] / 2 + 4, -7, 7), z0 - 30, hi, layer=LAYER)]))
    ents.append(ent('porton_trig', [('classname', 'trigger_use'), ('targetname', 'zombie_door'), ('target', 'porton_bus'), ('script_flag', 'enter_parada_bus'),
                                    ('zombie_cost', g['coste']), ('cursorhint', 'HINT_ACTIVATE')],
                    [prism('porton_trig_b', ab(-g['ancho'] / 2 - 6, g['ancho'] / 2 + 6, -56, 30), z0 - 10, z0 + 110, 'trigger', LAYER)]))
    # zona del viaje y del castillo; sus salidas de zombis las pone place_castillo_zombis.py, que va despues
    vol = [box(-17500, -13500, -2736, -2000), box(-2736, -5600, 4200, -2496), box(2992, -2496, 4200, -1500)]
    ents.append(ent('castillo_zone', [('classname', 'info_volume'), ('script_noteworthy', 'player_volume'),
                                      ('target', 'castillo_zone_spawners'), ('targetname', 'castillo_zone')],
                    [prism('castillo_zone_%d' % i, q, -900, 1600, 'volume', LAYER) for i, q in enumerate(vol)]))
    f = CFG['farola']
    ents.append(ent('luz_farola', [('classname', 'light'), ('name', 'mc_light_parada_bus'), org(*pt(f['a'], f['b'] + 34), top + f['alto'] - 14),
                                   ('_color', f['color']), ('stops', f['stops']), ('radius', f['radio_u'])], [G.LIGHT_KEYS]))
    # sol y reflejos del castillo y toda la carretera nacional (sin huecos en ida ni vuelta, ni raqueta este)
    m = re.search(r'\{\nguid "[^"]+"\n"classname" "volume_sun"\n(.*?)// brush 0', text, re.S)
    sun_kv = m.group(1).rstrip('\n')
    sun_kv_64 = re.sub(r'"grid_density" "\d+"', '"grid_density" "64"', sun_kv)
    sun_kv_256 = re.sub(r'"grid_density" "\d+"', '"grid_density" "256"', sun_kv)
    lo, up = S.c * M - 1700, S.c * M + 1700
    # Castillo: ampliado hacia el este/norte para cubrir entera la raqueta de giro del castillo
    ents.append(ent('sol_castillo', [('classname', 'volume_sun')], [sun_kv_64, prism(
        'sol_castillo_b', box(round(lo[0]), round(lo[1]), max(round(up[0]), -12800), max(round(up[1]), -8600)),
        round(cz - 500), round(cz + 1100), 'sun_volume', LAYER)]))
    # Carretera nacional + raqueta este: solapan con el circuito (Y=-2650, X=3150) y con el castillo
    for ksun, qbox, z0s, z1s in (
        ('sol_nacional_e', box(-14200, -6400, 4000, -2450), -350, 1100),
        ('sol_nacional_raqueta', box(2950, -2650, 4000, -1400), -200, 1100),
        ('sol_nacional_s', box(-14400, -9400, -11000, -4600), -200, 1200),
    ):
        ents.append(ent(ksun, [('classname', 'volume_sun')], [sun_kv_256, prism(ksun + '_b', qbox, z0s, z1s, 'sun_volume', LAYER)]))

    m = re.search(r'\{\nguid "[^"]+"\n"classname" "reflection_probe"\n(?:"[^\n]*\n)*?"size_min"[^\n]*\n', text).group(0)
    k = [q for q in re.findall(r'"([^"]+)" "([^"]*)"', m) if q[0] not in ('classname', 'origin', 'radius', 'size_max', 'size_min', 'name')]
    ents.append(ent('sonda_castillo', [('classname', 'reflection_probe'), org(*w(60, 60), cz + 160), ('radius', 1800), ('size_max', '1600 1600 600'),
                                       ('size_min', '1600 1600 400'), ('name', 'probe_castillo')] + k))
    # Sondas de reflejo repartidas a lo largo de la nacional y la raqueta este (evitan que el bus y las manos quemen a blanco)
    for kpr, px, py, pz, rad in (
        ('sonda_nac_raqueta', 3150.0, -2100.0, 380.0, 1800),
        ('sonda_nac_1',        338.0, -2645.0, 294.0, 2600),
        ('sonda_nac_2',      -4781.0, -3829.0, 150.0, 3200),
        ('sonda_nac_3',     -10186.0, -4819.0, 209.0, 3200),
        ('sonda_nac_4',     -13482.0, -8089.0, 587.0, 2600),
    ):
        sz = '%d %d 800' % (rad, rad)
        ents.append(ent(kpr, [('classname', 'reflection_probe'), org(px, py, pz), ('radius', rad),
                              ('size_max', sz), ('size_min', sz), ('name', 'probe_' + kpr[6:])] + k))

    # Niebla nocturna SOLO en la carretera nacional (tapa las costuras del terreno durante el viaje).
    # `niebla_base` (prioridad 0, fsi=default) garantiza 0 niebla al volver al circuito o llegar al castillo.
    fog_common = [('BANK_1', 1), ('BANK_2', 1), ('DISABLE_FOG', 0), ('ENABLE_SUN_FOG', 0),
                  ('LIGHTSTATE_1', 1), ('LIGHTSTATE_2', 1), ('LIGHTSTATE_3', 1), ('LIGHTSTATE_4', 1),
                  ('AUTO_PRIORITY', 1), ('fogtime', '2.0'), ('spawnflags', 14851)]
    ents.append(ent('niebla_base', [('classname', 'volume_worldfog'), ('name', 'mc_fog_base'), ('priority', 0),
                                    ('fsi', 'default'), ('fsi_1', 'default'), ('fsi_2', 'default'),
                                    ('fsi_3', 'default'), ('fsi_4', 'default')] + fog_common,
                    [prism('niebla_base_b', box(-22000, -23000, 22000, 21000), -1200, 7000, 'fog', LAYER)]))
    for kfg, qbox, z0f, z1f in (
        ('niebla_nacional_e', box(-14200, -6400, -200, -2750), -350, 1100),
        ('niebla_nacional_s', box(-14400, -9000, -11000, -4600), -200, 1200),
    ):
        ents.append(ent(kfg, [('classname', 'volume_worldfog'), ('name', 'mc_' + kfg), ('priority', 2),
                              ('fsi', 'mc_fog_nacional'), ('fsi_1', 'mc_fog_nacional'), ('fsi_2', 'mc_fog_nacional'),
                              ('fsi_3', 'mc_fog_nacional'), ('fsi_4', 'mc_fog_nacional')] + fog_common,
                        [prism(kfg + '_b', qbox, z0f, z1f, 'fog', LAYER)]))

    # --- mapa
    layer = '"%s" flags \n' % LAYER
    if layer not in text:
        an = '"000_Global/14_Fondo_Real" flags \n'
        text = text.replace(an, an + layer, 1)
    text = text.replace(FASE1_END + '\n', FASE1_END + '\n' + '\n'.join([BC] + clips + [EC]) + '\n', 1)
    at = text.index('// === BEGIN_AUTO_MONTECALO_VISTA_ENTS ===')
    text = text[:at] + '\n'.join([BE] + ents + [EE]) + '\n' + text[at:]
    # matorral que cae en el camino, la parada o la explanada de giro (gen_vista.py ya no lo pone)
    gone = []

    def shrub(q):
        x, y = (float(t) / M for t in q.group(1).split()[:2])
        if G.en_autobus(x, y):
            gone.append(q.group(0)[:30])
            return ''
        return q.group(0)
    text = re.sub(r'// vista matorral_\d+\n\{\n(?:"[^\n]*\n|guid[^\n]*\n|layer[^\n]*\n)*?"origin" "([^"]+)"\n(?:"[^\n]*\n)*\}\n', shrub, text)
    if '--sin-umbra' not in sys.argv:
        text = umbra(text)
    with open(G.MAP_REPO, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', '\r\n' if '\r\n' in raw else '\n'))
    print('[MAP] %d colisiones (%d del castillo), %d entidades, %d matorrales quitados' % (len(clips), len(boxes), len(ents), len(gone)))

    # --- GSC
    off = lambda q, x, y: (q[0] + x * math.cos(math.radians(q[4])) - y * math.sin(math.radians(q[4])),
                           q[1] + x * math.sin(math.radians(q[4])) + y * math.cos(math.radians(q[4])))
    vec = lambda *p: '( %s )' % ', '.join('%.1f' % t for t in p)
    out = [HEAD]
    for n, q in (('get_path_out', ida), ('get_path_back', vuelta)):
        out += ['function %s()' % n, '{', '\ta_path = [];']
        out += ['\ta_path[%d] = array( %s, %s );' % (i, vec(*r[:3]), vec(r[3], (r[4] + 180) % 360 - 180, 0)) for i, r in enumerate(q)]
        out += ['\treturn a_path;', '}', '']
    cas = lambda t, u: S.gate * M + (S.t * t + S.u * u) * M
    zc = S.pz * M + 9
    yc = math.degrees(math.atan2(-S.u[1], -S.u[0]))
    spots = {'get_circuit_spots': ([(*pt(a, 408), top + 2) for a in (-54, -18, 18, 54)], yaw + 90),
             'get_castle_spots': ([(*cas(t, 2.3), zc) for t in (-5.4, -4.4, -3.4, -2.4)], yc)}
    for n, (q, y) in spots.items():
        out += ['function %s()' % n, '{', '\ta_spots = [];']
        out += ['\ta_spots[%d] = %s;' % (i, vec(*p)) for i, p in enumerate(q)] + ['\treturn a_spots;', '}', '']
        out += ['function %s_yaw()' % n[:-6], '{', '\treturn %.1f;' % ((y + 180) % 360 - 180), '}', '']
    out += ['function get_circuit_door()', '{', '\treturn %s;' % vec(*pt(P['bus_a'] - 152, 418), top + 4), '}', '',
            'function get_castle_door()', '{', '\treturn %s;' % vec(*cas(-152 / M, 3.2), zc + 2), '}', '']
    with open(GSC, 'w', encoding='utf-8', newline='\r\n') as fh:
        fh.write('\n'.join(out))
    print('[GSC] ida %d muestras, vuelta %d' % (len(ida), len(vuelta)))
    d = off(ida[0], 152, -80), pt(P['bus_a'] - 152, 418)
    print('puerta', np.round(d, 0).tolist(), 'castillo', np.round((off(ida[-1], 152, -80), cas(-152 / M, 3.2)), 0).tolist())
    lx = S.rot.T @ (np.array(spots['get_castle_spots'][0][0][:2]) - S.c * M)
    cel = (int((lx[1] - CC.Y0) / CC.C), int((lx[0] - CC.X0) / CC.C))
    print('suelo del castillo en la bajada', lev.get(cel), 'pies', zc - cz)


def umbra(text):
    """Amplia el volumen de oclusion a la carretera y al castillo: ahora el jugador llega hasta alli."""
    m = re.search(r'"classname" "umbra_volume"\n// brush 0\n\{\n guid "([^"]+)"\n layer "([^"]+)"\n.*?\n\}\n', text, re.S)
    b = prism('umbra', box(-17500, -13500, 4200, 750), -1000, 1700, 'umbra_volume', m.group(2)).split('\n')
    b[0], b[2] = '// brush 0', ' guid "%s"' % m.group(1)
    return text[:m.start()] + '"classname" "umbra_volume"\n' + '\n'.join(b) + '\n' + text[m.end():]


HEAD = """#using scripts\\shared\\array_shared;

#insert scripts\\shared\\shared.gsh;

#namespace zm_montecalo_bus_path;

//*****************************************************************************
// BUS PATH - Recorrido del autobus. GENERADO por tools/entorno/place_autobus.py: no editar a mano.
//
// Cada muestra es ( posicion, angulos ) y dura BUS_STEP (0,25 s) en _zm_montecalo_bus.gsc.
//*****************************************************************************
"""


if __name__ == '__main__':
    main()
