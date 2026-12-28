"""place_castillo.py - mete en el .map el patio jugable del castillo: colision, zona, Pack-a-Punch, llegada del transportador y Thundergun.

Se puede repetir: sustituye sus dos bloques, mueve el prefab del Pack-a-Punch y rehace el umbra_volume. No toca nada mas.
  bloque CASTILLO_CLIPS (en worldspawn)   suelos y muros invisibles del patio, la escalera y el adarve, y el porton cerrado
  bloque CASTILLO_ENTS (capa 16_Castillo) castillo_zone, reloj y foco del Pack-a-Punch, pad y panel, Thundergun, sol y sondas
Aqui no hay zombis. Las posiciones estan en castillo_config.json. Los pads del circuito los pone
tools/teletransportador/gen_teletransportador.py. Necesita numpy.
Uso: python tools/entorno/place_castillo.py [--map <ruta>]      (sin --map, el .map del repo)
"""
import argparse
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
import castillo_sitio as CS  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
M = CC.M
LAYER, CLIP = '000_Global/16_Castillo', '000_Global/01_Colisiones_Clip'
BC, EC = '// === BEGIN_AUTO_MONTECALO_CASTILLO_CLIPS ===', '// === END_AUTO_MONTECALO_CASTILLO_CLIPS ==='
BE, EE = '// === BEGIN_AUTO_MONTECALO_CASTILLO_ENTS ===', '// === END_AUTO_MONTECALO_CASTILLO_ENTS ==='
FASE1_END = '// === END_AUTO_MONTECALO_FASE1_CLIPS ==='
VISTA = '// === BEGIN_AUTO_MONTECALO_VISTA_ENTS ==='
G_PAP = '{1127C9B4-8853-4BC7-A81D-DD7CB0A50EBB}'
CHAPA, LED = 't7_metal_diamond_plate_worn', 'mc_mat_farola_led_on'
MARGEN = 3                                                                 # celdas de 8 u libres alrededor de cada punto


def guid(key):
    return '{%s}' % str(uuid.uuid5(uuid.NAMESPACE_URL, 'zm_montecalo/castillo/' + key)).upper()


def fm(*c):
    return ' '.join(('%.2f' % k).rstrip('0').rstrip('.') if k else '0' for k in (round(float(q), 2) + 0.0 for q in c))


def prism(key, pts, z0, z1, tex='clip', layer=CLIP, detail=False):
    """Prisma vertical: `pts` = planta."""
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    pts = pts if a > 0 else pts[::-1]
    P = lambda i, z: '( %s )' % fm(*pts[i % len(pts)], z)
    f = [(P(0, z0), P(1, z0), P(2, z0)), (P(0, z1), P(2, z1), P(1, z1))]
    f += [(P(i, z0), P(i, z1), P(i + 1, z0)) for i in range(len(pts))]
    return '\n'.join(['// castillo ' + key, '{', ' guid "%s"' % guid(key), ' layer "%s"' % layer] + ['  contents detail;'] * detail
                     + [' %s %s 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0' % (' '.join(q), tex) for q in f] + ['}'])


def ent(key, kv, brushes=()):
    return '\n'.join(['// castillo ' + key, '{', 'guid "%s"' % guid(key), 'layer "%s"' % LAYER]
                     + ['"%s" "%s"' % k for k in kv] + list(brushes) + ['}'])


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def floor_z(lev, x, y):
    """Cota del suelo pisable en ese punto; falla si no hay sitio para un jugador."""
    r, c = int((y - CC.Y0) / CC.C), int((x - CC.X0) / CC.C)
    if (r, c) not in lev:
        sys.exit('[CASTILLO] (%s, %s) no es suelo pisable' % (x, y))
    z = min(lev[(r, c)])
    for i in range(-MARGEN, MARGEN + 1):
        for j in range(-MARGEN, MARGEN + 1):
            if not any(abs(q - z) <= 18 for q in lev.get((r + i, c + j), [])):
                sys.exit('[CASTILLO] (%s, %s) esta demasiado cerca de un muro o de un borde' % (x, y))
    return z


class Patio:
    def __init__(self, S, lev, cfg):
        self.S, self.lev, self.cfg, self.cz, self.out = S, lev, cfg, S.z0 * M, []

    def w(self, x, y):
        return tuple(self.S.c * M + self.S.rot @ np.array([x, y], float))

    def org(self, x, y, z):
        return 'origin', fm(*self.w(x, y), self.cz + z)

    def yaw(self, d):
        """Rumbo en el mapa de una direccion en ejes del castillo."""
        return math.degrees(math.atan2(*(self.S.rot @ np.array(d, float))[::-1])) % 360

    def ang(self, a):
        return 'angles', '0 %s 0' % fm(a % 360)

    def add(self, key, kv, brushes=()):
        self.out.append(ent(key, kv, brushes))

    def model(self, key, name, p, z, yaw):
        self.add(key, [('classname', 'misc_model'), ('model', name), self.org(*p, z), self.ang(yaw)]
                 + [('lightingstate%d' % i, 1) for i in (1, 2, 3, 4)] + [('modelscale', 1), ('static', 1)])

    def prism(self, key, pts, z0, z1, tex, detail=False):
        return prism(key, [self.w(*p) for p in pts], self.cz + z0, self.cz + z1, tex, LAYER, detail)

    def pap(self):
        """Reloj y foco. Devuelve posicion y rumbo del prefab (su rumbo es el frente + 180)."""
        g = self.cfg['pap']
        a, b = np.array(g['a']), np.array(g['b'])
        u = (b - a) / np.hypot(*(b - a))
        n = np.array([u[1], -u[0]])                                        # hacia el patio
        p, front = a + u * g['t'], self.yaw(n)
        z = floor_z(self.lev, *(p + n * 70))
        self.model('reloj', 'mc_prop_pap_clock_face', p + n * 7, z + g['reloj_alto'], front)
        self.add('reloj_aguja', [('classname', 'script_model'), ('model', 'mc_prop_pap_clock_hand'), ('targetname', 'mc_tp_clock_hand'),
                                 self.org(*(p + n * 10.4), z + g['reloj_alto']), self.ang(front), ('client_server', 'ServerSide'),
                                 ('modelscale', 1), ('shadow_casting', 0)])
        self.model('foco', 'mc_env_foco_led_on', p + n * 5, z + g['foco_alto'], front)
        k = g['luz']
        self.add('foco_luz', [
            ('classname', 'light'), ('name', 'mc_light_castillo_pap'), self.org(*(p + n * 27), z + g['foco_alto'] - 5), ('_color', k['color']),
            ('stops', k['stops']), ('radius', k['radio_u']), ('def', 'white_light'), ('PRIMARY_TYPE', 'PRIMARY_SPOT'), ('PRIMARY_NOSHADOWMAP', 0),
            ('ENABLE_FALLOFF', 1), ('spawnflags', 68), ('falloffdistance', 12), ('bulbRadius', '0.01'), ('far_edge', '0.45'), ('fov_outer', 115),
            ('fov_inner', 38), ('superellipse', '0.2 1 0.2 1'), ('roundness', '0.85'), ('penumbraRadius', '2.5'), ('shadowmapScale', 1),
            ('shadowUpdate', 'Never'), ('animmode', 'loop'), ('animscale', 1), ('dirSpan', '100 100 100'), ('exploderFade', 1), ('def_tile', '1 1'),
            ('volumetricSampleCount', 1), ('client_server', 'ClientSide'), ('excludeDedicated', 'Off')] + [('lightingstate%d' % i, 1) for i in (1, 2, 3, 4)])
        self.pap_xy = p + n * g['separacion']
        return fm(*self.w(*self.pap_xy), self.cz + z), fm((front + 180) % 360)

    def llegada(self):
        """Chapa con ribete encendido, cuatro sitios mirando al Pack-a-Punch y el panel de vuelta. Devuelve sus brushes."""
        g = self.cfg['llegada']
        c, h = np.array(g['xy'], float), g['medio']
        z, d = floor_z(self.lev, *c), self.pap_xy - c
        d = d / np.hypot(*d)
        s = np.array([-d[1], d[0]])
        q = lambda a0, a1, b0, b1: [tuple(c + d * a + s * b) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]
        br = [self.prism('pad_chapa', q(-h, h, -h, h), z - 2, z + 2, CHAPA, True)]
        for k, r in (('s', (-h - 2, h + 2, -h - 2, -h)), ('n', (-h - 2, h + 2, h, h + 2)), ('o', (-h - 2, -h, -h, h)), ('e', (h, h + 2, -h, h))):
            br.append(self.prism('pad_led_' + k, q(*r), z - 2, z + 2.6, LED, True))
        for i, (a, b) in enumerate(((-16, -16), (-16, 16), (16, -16), (16, 16))):
            self.add('llegada_%d' % i, [('classname', 'script_struct'), ('targetname', 'mc_tp_castle_dest'), self.org(*(c + d * a + s * b), z + 3), self.ang(self.yaw(d))])
        self.add('llegada_fx', [('classname', 'script_struct'), ('targetname', 'mc_tp_castle_fx'), self.org(*c, z + 3)])
        r = math.radians(g['panel_giro'])
        e = d * math.cos(r) + s * math.sin(r)
        p = c + e * g['panel_a']
        f = np.array([-e[1], e[0]])
        self.model('panel', 'p7_zm_der2_teleporter_control_panel', p, floor_z(self.lev, *p), self.yaw(-e))
        t = [tuple(p + e * a + f * b) for a, b in ((-30, -28), (24, -28), (24, 28), (-30, 28))]
        self.add('panel_trigger', [('classname', 'trigger_use'), ('targetname', 'mc_tp_exit_trigger'), ('cursorhint', 'HINT_ACTIVATE')],
                 [self.prism('panel_trigger_b', t, z - 4, z + 84, 'trigger')])
        return br

    def thundergun(self):
        g = self.cfg['thundergun']
        a, b = np.array(g['a'], float), np.array(g['b'], float)
        p = a + (b - a) * (g['x'] - a[0]) / (b - a)[0]
        u = (b - a) / np.hypot(*(b - a))
        n = np.array([-u[1], u[0]])                                        # hacia el patio
        z = floor_z(self.lev, *(p + n * 45)) + g['altura']
        yaw = self.yaw(n)
        self.model('thundergun_silueta', 'mc_prop_wallbuy_thundergun', p + n * .4, z, yaw)
        gun = p + n * g['separacion'] + np.array([-n[1], n[0]]) * g['atras']   # el canon apunta a -90 grados de la normal
        self.add('thundergun', [('classname', 'script_struct'), ('targetname', 'castillo_thundergun'), self.org(*gun, z), self.ang(yaw - 90)])

    def zona_y_luz(self, text):
        """Zona sin zombis (sin `target`), y sol y sondas de reflejo del castillo y de la nacional, que se ven desde el circuito y la muralla."""
        self.add('castillo_zone', [('classname', 'info_volume'), ('script_noteworthy', 'player_volume'), ('targetname', 'castillo_zone')],
                 [self.prism('castillo_zone_b', box(*self.cfg['zona']), -80, 640, 'volume')])
        cz, c = self.cz, self.S.c * M
        sun = re.search(r'\{\nguid "[^"]+"\n"classname" "volume_sun"\n(.*?)// brush 0', text, re.S).group(1).rstrip('\n')
        sun = re.sub(r'\n?"target" "[^"]*"', '', sun).strip('\n')

        def sun_kv(d, ssd, tgt):
            s = re.sub(r'"grid_density" "\d+"', '"grid_density" "%d"' % d, sun)
            s = re.sub(r'"shadowSplitDistance" "\d+"', '"shadowSplitDistance" "%d"' % ssd, s)
            return s + '\n"target" "%s"' % tgt

        for k, d, ssd, b, z0, z1, tgt, probe_org in (
            ('sol_castillo', 64, 1500, box(round(c[0] - 1700), round(c[1] - 1700), max(round(c[0] + 1700), -12800), max(round(c[1] + 1700), -8600)), round(cz - 500), round(cz + 1100), 'mc_sun_probe_castillo', self.org(60, 60, 200)),
            ('sol_nacional_o', 64, 2000, box(-14200, -6400, -2950, -2450), -350, 1100, 'mc_sun_probe_nacional_o', ('origin', fm(-7500, -4400, 350))),
            ('sol_nacional_s', 64, 2000, box(-14400, -8600, -11000, -6400), -200, 1200, 'mc_sun_probe_nacional_s', ('origin', fm(-13100, -7600, 620))),
        ):
            self.add(k, [('classname', 'volume_sun')], [sun_kv(d, ssd, tgt), prism(k + '_b', b, z0, z1, 'sun_volume', LAYER)])
            self.add(k + '_probe', [('classname', 'info_null'), probe_org, ('targetname', tgt), ('_color', '0 0.5 0')])
        probe_kv = [
            ('ao_power', '1'), ('ao_range', '16'), ('ao_strength', '1'),
            ('ao_strength_double_sided', '0.2'), ('blend_maxs', '256 256 128'),
            ('blend_mins', '256 256 128'), ('box', '1'), ('client_server', 'ClientSide'),
            ('debugColor', '0.2 0.8 0.9'), ('exploderFade', '1'), ('grid_density', '0'),
            ('high_detail', '1'), ('in_play_space', '1'), ('inpaint_occluded_rays', '1'),
            ('placement_offset', '72'), ('resolution', '3x'), ('adaptive_quality_boost', 'Off'),
        ]
        probe = lambda k, o, r, hi, lo: self.add(
            k, [('classname', 'reflection_probe'), o, ('radius', r),
                ('size_max', hi), ('size_min', lo), ('name', 'probe_' + k[6:])] + probe_kv)
        probe('sonda_castillo', self.org(60, 60, 160), 1800, '1600 1600 600', '1600 1600 400')
        # Sondas de la nacional AC-432 estrictamente al sur/este de la valla del circuito (sin invadir pista)
        for k, p, r, hi, lo in (
            ('sonda_nac_se', (3750, -2800, 280),   1200, '950 1100 800',  '750 1200 800'),
            ('sonda_nac_1',  (350, -3700, 160),    2650, '2650 1220 800', '2650 1400 800'),
            ('sonda_nac_2',  (-5000, -4400, 120),  2700, '2700 1850 800', '2700 1900 800'),
            ('sonda_nac_3',  (-10200, -4900, 80),  2800, '2600 1900 800', '2800 1900 800'),
            ('sonda_nac_4',  (-13482, -7900, 320), 1600, '1400 1400 800', '1400 1500 800'),
        ):
            probe(k, ('origin', fm(*p)), r, hi, lo)


def umbra(text):
    """El volumen de oclusion cubre el circuito, la nacional y el castillo."""
    m = re.search(r'"classname" "umbra_volume"\n// brush 0\n\{\n guid "([^"]+)"\n layer "([^"]+)"\n.*?\n\}\n', text, re.S)
    b = prism('umbra', box(-17500, -13500, 4200, 750), -1000, 1700, 'umbra_volume', m.group(2)).split('\n')
    b[0], b[2] = '// brush 0', ' guid "%s"' % m.group(1)
    return text[:m.start()] + '"classname" "umbra_volume"\n' + '\n'.join(b) + '\n' + text[m.end():]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--map', default=os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map'))
    path = ap.parse_args().map
    raw = open(path, encoding='utf-8', newline='').read()
    text = raw.replace('\r\n', '\n')
    for a, b in ((BC, EC), (BE, EE)):
        text = re.sub(re.escape(a) + '.*?' + re.escape(b) + '\n', '', text, flags=re.S)
    S = CS.Sitio(json.load(open(os.path.join(HERE, 'vista_config.json'), encoding='utf-8')))
    boxes, lev = CC.build()
    P = Patio(S, lev, json.load(open(os.path.join(HERE, 'castillo_config.json'), encoding='utf-8')))

    clips = [prism('%s_%04d' % (k, i), [P.w(*p) for p in box(x0, y0, x1, y1)], P.cz + q0, P.cz + q1) for i, (k, x0, y0, x1, y1, q0, q1) in enumerate(boxes)]
    a, b = np.array(CC.ARCO) * M
    d = (b - a) / np.hypot(*(b - a))
    n = np.array([-d[1], d[0]])
    clips.append(prism('porton', [P.w(*q) for q in (a - d * 20, b + d * 20, b + d * 20 + n * 8, a - d * 20 + n * 8)], P.cz - 60, P.cz + 200))
    origin, yaw = P.pap()
    clips += P.llegada()
    P.thundergun()
    P.zona_y_luz(text)

    layer = '"%s" flags \n' % LAYER
    if layer not in text:
        an = '"000_Global/14_Fondo_Real" flags \n'
        text = text.replace(an, an + layer, 1)
    for an in (FASE1_END, VISTA, layer.strip()):
        if text.count(an) < 1:
            sys.exit('[CASTILLO] Falta %s en el .map: no escribo nada' % an)
    text = text.replace(FASE1_END + '\n', FASE1_END + '\n' + '\n'.join([BC] + clips + [EC]) + '\n', 1)
    text = text.replace(VISTA, '\n'.join([BE] + P.out + [EE]) + '\n' + VISTA, 1)
    text, k = re.subn(r'(guid "%s"\n(?:"[^\n]*\n)*?"angles" ")[^"]*("\n(?:"[^\n]*\n)*?"origin" ")[^"]*"' % re.escape(G_PAP),
                      lambda m: m.group(1) + '0 %s 0' % yaw + m.group(2) + origin + '"', text)
    if k != 1:
        sys.exit('[CASTILLO] No encuentro el prefab del Pack-a-Punch: no escribo nada')
    text = umbra(text)
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', '\r\n' if '\r\n' in raw else '\n'))
    print('[MAP] %s: %d brushes, %d entidades. Pack-a-Punch en (%s), rumbo %s: mismo valor en tools/fase2/fase2_config.json' % (path, len(clips), len(P.out), origin, yaw))


if __name__ == '__main__':
    main()
