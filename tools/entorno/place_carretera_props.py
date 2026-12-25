"""place_carretera_props.py - coches quemados, karts, bidones, ruedas y tablones en la carretera de fuera del circuito.

Que hace en el .map (donde va cada cosa: carretera_config.json; se puede repetir):
  1. Cambia el coche nuevo de al lado de los troncos por un sedan destrozado (mismo sitio y mismo clip).
  2. Escribe los bloques BEGIN/END_AUTO_MONTECALO_CARRETERA_PROPS_*: props, clips y los script_struct
     montecalo_ambient_fx del fuego de los bidones. No pone ninguna luz.
Antes de escribir comprueba que nada tapa spawns, perks, puertas, armas o la caja, que las zonas siguen igual, que no
quedan rincones encerrados y que la carretera conserva un paso libre de `min_paso` u. Si algo falla, no escribe.
Los coches salen de gen_car_wrecks.py.

Uso (con el .map cerrado en Radiant y Python de Blender):
  & $py tools\\entorno\\place_carretera_props.py [--dry-run] [--map RUTA]
"""
import argparse
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'fase2')]
import zonelib as ZL                                                        # noqa: E402
import gen_fase2 as F2                                                      # noqa: E402
import north_road_geom as NRG                                               # noqa: E402
from gen_road_puddles_fx import fm                                          # noqa: E402
from place_ambientacion import DRUM_H, DRUM_R, TIRE_HALF, angles, avoid_list, rx, ry, rz  # noqa: E402

CFG = json.load(open(os.path.join(HERE, 'carretera_config.json'), encoding='utf-8'))
LAYER = CFG['layer']
MARK = '// === %s_AUTO_MONTECALO_CARRETERA_PROPS_%s ==='
DRUMS = ('p7_barrel_metal_55gal_blue', 'p7_barrel_metal_55gal_green_drk', 'p7_barrel_metal_55gal_blue_lt')
# caja del clip en el modelo: x0, x1, y0, y1, alto
BOX = {'mc_veh_wreck_sedan': (-93, 103, -45, 68, 60), 'mc_veh_wreck_compact': (-66, 61, -35, 35, 64),
       'mc_veh_wreck_truck': (-69, 195, -68, 60, 172), 'mc_prop_kart_destroyed': (-38, 38, -32, 32, 40),
       'mc_prop_kart_overturned': (-38, 38, -28, 28, 44)}
_gid = [0]


def guid():
    _gid[0] += 1
    return '{A4C2%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


F2.guid = guid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    a = ap.parse_args()
    raw = open(a.map, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    for k in ('WORLD', 'ENTS'):
        text = re.sub(re.escape(MARK % ('BEGIN', k)) + r'.*?' + re.escape(MARK % ('END', k)) + r'\n?', '', text, flags=re.S)
    sub = CFG['sustituir']
    text, n = re.subn(r'(guid "\{%s\}"\n(?:[^{}]*\n)*?"model" ")[^"]+' % sub['guid'], lambda m: m.group(1) + sub['model'], text, count=1)
    if n != 1:
        sys.exit('[CARRETERA] No encuentro el coche de los troncos (%s)' % sub['guid'])

    grid, road = ZL.Grid(text), NRG.sample_centerline()
    avoid = avoid_list(text)
    segs = [(np.array(c['a'], float), np.array(c['b'], float), 'puerta ' + c['label']) for c in ZL.CFG['cuts'] if c['kind'] == 'door']
    props = []                                              # todo lo que ya hay a ras de suelo, para no pisarlo
    for m in re.finditer(r'^\{\n(?:(?!\{|\}).*\n)*?\}', text, re.M):
        kv = dict(re.findall(r'^"([^"]+)" "([^"]*)"', m.group(0), re.M))
        if kv.get('classname') in ('misc_model', 'script_model') and 'origin' in kv:
            x, y = [float(v) for v in kv['origin'].split()[:2]]
            props.append((x, y, 95 if 'veh_' in kv.get('model', '') else 0))
    world, ents, bad = [MARK % ('BEGIN', 'WORLD')], [MARK % ('BEGIN', 'ENTS')], []

    def at(s, d):
        c, tg, on = NRG.eval_at_s(*road, s)
        return c + on * d, math.degrees(math.atan2(tg[1], tg[0]))

    def ground(x, y):
        return grid.ground.z(x, y)

    def tilt(x, y, r):
        """Rotacion que lleva +Z a la normal del suelo, medida a r u. alrededor."""
        n = np.array([ground(x - r, y) - ground(x + r, y), ground(x, y - r) - ground(x, y + r), 2 * r])
        n /= np.linalg.norm(n)
        v = np.cross([0, 0, 1.0], n)
        K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        return np.eye(3) + K + K @ K / (1 + n[2]), n

    def why(x, y, r):
        """Motivo por el que un objeto de radio r no puede ir en x,y (o None)."""
        j, i = ZL.cell(x, y)
        if not (0 <= j < ZL.NY and 0 <= i < ZL.NX) or ground(x, y) is None:
            return 'fuera del suelo jugable'
        if grid.blk[j, i]:
            return 'dentro de una colision'
        for ax, ay, dist, what in avoid:
            if math.hypot(x - ax, y - ay) < dist + r:
                return 'a %.0f u. de %s' % (math.hypot(x - ax, y - ay), what)
        for p, q, what in segs:
            t = np.clip(((x, y) - p) @ (q - p) / ((q - p) @ (q - p)), 0, 1)
            if np.linalg.norm(p + t * (q - p) - (x, y)) < 70 + r:
                return 'tapa la ' + what

    def reserved(x, y):
        """True si x,y cae en el pasillo de salida de una ventana de zombis."""
        for wx, wy, ex, ey in CFG['reservado']['salidas']:
            u = np.array([ex - wx, ey - wy]) / math.hypot(ex - wx, ey - wy)
            v = np.array([x - wx, y - wy])
            if 0 <= v @ u <= CFG['reservado']['largo'] and abs(u[0] * v[1] - u[1] * v[0]) <= CFG['reservado']['ancho'] / 2:
                return True
        return False

    def misc(model, x, y, yaw, local=np.eye(3), up=0.0, r=10.0):
        T, nrm = tilt(x, y, r)
        o = np.array([x, y, ground(x, y)]) + nrm * up
        ents.extend(['{', 'guid "%s"' % guid(), 'layer "%s"' % LAYER, '"classname" "misc_model"', '"model" "%s"' % model,
                     '"origin" "%s"' % ' '.join(fm(v) for v in o),
                     '"angles" "%s"' % ' '.join(fm(v % 360) for v in angles(T @ rz(yaw) @ local)), '"modelscale" "1"', '"static" "1"', '}'])

    def clip(x, y, yaw, box, what):
        """Clip orientado; comprueba el contorno, no solo el centro."""
        x0, x1, y0, y1, h = box
        R = rz(yaw)[:2, :2]
        w = lambda u, v: R @ (u, v) + (x, y)
        for u in np.linspace(x0, x1, 5):
            for v in np.linspace(y0, y1, 3):
                e = why(*w(u, v), 0) or ('en la salida de una ventana de zombis' if reserved(*w(u, v)) else None)
                if e:
                    bad.append('%s (%.0f, %.0f): %s' % (what, x, y, e))
        zs = [ground(*w(u, v)) or 0 for u in (x0, x1) for v in (y0, y1)]
        ym = (y0 + y1) / 2
        world.extend(F2.brush(F2.oriented_box(tuple(w(x0, ym)), tuple(w(x1, ym)), (y1 - y0) / 2, min(zs) - 16, ground(x, y) + h),
                              'clip', layer=LAYER, comment='carretera clip ' + what))

    for it in CFG['coches'] + CFG['karts']:
        (x, y), yaw = at(it['s'], it['d'])
        yaw += it['giro']
        misc(it['model'], x, y, yaw, r=40.0 if 'veh' in it['model'] else 22.0)
        clip(x, y, yaw, BOX[it['model']], it['model'])
        props.append((x, y, 130 if 'truck' in it['model'] else 100 if 'veh' in it['model'] else 36))
        print('[CARRETERA] %-26s (%.0f, %.0f)' % (it['model'], x, y))
    for k, it in enumerate([dict(f, fuego=1) for f in CFG['bidones_fuego']] + CFG['bidones']):
        (x, y), yaw = at(it['s'], it['d'])
        yaw += it.get('giro', 0)
        if it.get('pose') == 'tumbado':
            misc(DRUMS[k % 3], x, y, yaw, ry(90), DRUM_R)
            clip(x, y, yaw, (-1, DRUM_H + 1, 1 - DRUM_R, DRUM_R - 1, 24), 'bidon')
        else:
            misc(DRUMS[k % 3], x, y, yaw)
            clip(x, y, yaw, (1 - DRUM_R, DRUM_R - 1, 1 - DRUM_R, DRUM_R - 1, 48), 'bidon')
        props.append((x, y, 30))
        if it.get('fuego'):
            print('[CARRETERA] bidon ardiendo              (%.0f, %.0f)' % (x, y))
            for key in ('kart_engine_fire', 'kart_engine_embers'):
                ents.extend(['{', 'guid "%s"' % guid(), 'layer "%s"' % LAYER, '"classname" "script_struct"', '"targetname" "montecalo_ambient_fx"',
                             '"script_string" "%s"' % key, '"origin" "%s"' % ' '.join(fm(v) for v in (x, y, ground(x, y) + DRUM_H - 4)), '"angles" "0 0 0"', '}'])

    S = CFG['sueltos']
    rnd, total = np.random.default_rng(S['semilla']), 0
    for g in S['grupos']:
        for k in range(g['n']):
            for _ in range(400):
                (x, y), _yaw = at(rnd.uniform(*S['s']), rnd.uniform(*S['d']))
                if not why(x, y, 24) and not reserved(x, y) and all(math.hypot(x - px, y - py) > S['aire'] + pr for px, py, pr in props):
                    break
            else:
                sys.exit('[CARRETERA] no encuentro sitio para %s' % g['models'])
            md, yaw = g['models'][k % len(g['models'])], rnd.uniform(0, 360)
            if md == 'p7_tire_rubber_worn':
                misc(md, x, y, yaw, ry(90), TIRE_HALF)
            elif md == 'mc_prop_jerrycan':
                misc(md, x, y, yaw, rx(90), 3.4)
            else:
                misc(md, x, y, yaw, up=1.0, r=24.0)
            props.append((x, y, 8))
            total += 1
    if bad:
        sys.exit('\n'.join(sorted(set(bad))) + '\n[CARRETERA] No escribo el .map.')
    world.append(MARK % ('END', 'WORLD'))
    ents.append(MARK % ('END', 'ENTS'))

    doc = F2.MapDoc(text)
    end = doc.find(F2.G_WORLD)[1]
    doc.lines[end:end] = '\n'.join(world).split('\n')
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += ents + ['']
    new = doc.text()

    after = ZL.Grid(new)
    zb, (rep, za, _, ok) = ZL.analyse(grid)[1], ZL.analyse(after)
    print('[CARRETERA] ' + rep[0])
    if not ok:
        sys.exit('\n'.join(rep) + '\n[CARRETERA] No escribo el .map.')
    for z in zb:
        js, is_ = np.nonzero(zb[z] & ~za[z] & ~after.blk)
        if len(js) > 6:
            sys.exit('[CARRETERA] %s: quedan celdas encerradas en %s. No escribo el .map.' % (
                z, sorted({(int(ZL.XS[i]), int(ZL.YS[j])) for j, i in zip(js, is_)})))
    narrow = []                                             # hueco contiguo mas ancho en cada corte de la carretera
    for s in np.arange(250, 5900, 16.0):
        best = run = 0
        for d in np.arange(-300, 300, 4.0):
            (x, y), _yaw = at(s, d)
            j, i = ZL.cell(x, y)
            free = 0 <= j < ZL.NY and 0 <= i < ZL.NX and za['carretera_heli_zone'][j, i]
            run = run + 4 if free else 0
            best = max(best, run)
        narrow.append((best, s))
    print('[CARRETERA] paso libre minimo: %.0f u. en s = %.0f (ya descontado el radio del jugador)' % min(narrow))
    if min(narrow)[0] < CFG['min_paso']:
        sys.exit('[CARRETERA] La carretera queda demasiado estrecha. No escribo el .map.')
    print('[CARRETERA] %d coches, %d karts, %d bidones (%d ardiendo), %d objetos sueltos' % (
        len(CFG['coches']) + 1, len(CFG['karts']), len(CFG['bidones']) + len(CFG['bidones_fuego']), len(CFG['bidones_fuego']), total))
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(new.replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
