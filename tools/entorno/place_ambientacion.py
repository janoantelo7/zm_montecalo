"""place_ambientacion.py - ambiente zombi: neumaticos tirados, hoguera, bidones, garrafas y botellas rotas.

Que hace en el .map (donde va cada cosa: ambientacion_config.json; se puede repetir):
  1. Tumba los p7_tire_rubber_worn que esten de pie. El modelo nativo tiene el centro en el eje y viene
     vertical: con angles 0 y z = suelo se ve solo medio neumatico. Tumbado es pitch 90 y +3,2 u.
  2. Escribe los bloques BEGIN/END_AUTO_MONTECALO_AMBIENTACION_* en su propia capa: props, manchas (decals),
     clips de la hoguera y los bidones, y los script_struct montecalo_ambient_fx que enciende _zm_montecalo_fx.gsc.
     No pone ninguna luz.
Antes de escribir comprueba que nada cae fuera del suelo, dentro de un clip, ni cerca de spawns, perks,
puertas, ventanas, cofres o barreras bajas, y que las zonas y puertas siguen igual. Si algo falla, no escribe.

Uso (con el .map cerrado en Radiant y Python de Blender):
  & $py tools\\entorno\\place_ambientacion.py [--dry-run] [--map RUTA]
"""
import argparse
import glob
import json
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'fase2'), os.path.join(REPO, 'tools', 'bar_interior')]
import zonelib as ZL                     # noqa: E402
import gen_fase2 as F2                   # noqa: E402
import gen_road_puddles_fx as RP         # noqa: E402
from place_kerbs import terrain_grid     # noqa: E402
from xbin_mesh import parse              # noqa: E402

CFG = json.load(open(os.path.join(HERE, 'ambientacion_config.json'), encoding='utf-8'))
LAYER, TIRE = CFG['layer'], CFG['tire_model']
MARK = '// === %s_AUTO_MONTECALO_AMBIENTACION_%s ==='
TIRE_HALF, DRUM_R, DRUM_H, CAN_HALF = 3.2, 11.8, 34.6, 3.0
_gid = [0]


def guid():
    _gid[0] += 1
    return '{A3B1%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


F2.guid = guid


def rx(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def angles(R):
    """Matriz -> (pitch, yaw, roll) de Radiant: Rz(yaw) Ry(pitch) Rx(roll)."""
    p = math.degrees(math.asin(max(-1.0, min(1.0, -R[2, 0]))))
    if abs(R[2, 0]) > 0.99999:
        return p, math.degrees(math.atan2(-R[0, 1], R[1, 1])), 0.0
    return p, math.degrees(math.atan2(R[1, 0], R[0, 0])), math.degrees(math.atan2(R[2, 1], R[2, 2]))


def avoid_list(text):
    """[(x, y, distancia, que es)] de lo que no se puede tapar: spawns, perks, cajas, ventanas, armas, teletransporte."""
    avoid = []
    for m in re.finditer(r'^\{\n(?:(?!\{|\}).*\n)*?\}', text, re.M):
        kv = dict(re.findall(r'^"([^"]+)" "([^"]*)"', m.group(0), re.M))
        if 'origin' not in kv:
            continue
        x, y = [float(v) for v in kv['origin'].split()[:2]]
        md, tn, sn = kv.get('model', ''), kv.get('targetname', ''), kv.get('script_noteworthy', '')
        if 'location' in sn:
            avoid.append((x, y, 56, 'spawn ' + sn))
        elif 'vending_' in md or 'magic_box' in md or 'power_switch' in md or tn == 'treasure_chest_use':
            avoid.append((x, y, 90, md.split('/')[-1] or tn))
        elif 'barricade_reciever' in md:
            avoid.append((x, y, 110, 'ventana'))
        elif 'spawnable_weapon' in md or 'aether' in tn or 'electrical_box' in md or 'kiosk' in md:
            avoid.append((x, y, 60, md.split('/')[-1] or tn))
        elif tn.startswith(('mc_tp', 'heli_exfil_land')):
            avoid.append((x, y, 90, tn))
    return avoid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    a = ap.parse_args()
    with open(a.map, encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    for k in ('WORLD', 'ENTS'):
        text = re.sub(re.escape(MARK % ('BEGIN', k)) + r'.*?' + re.escape(MARK % ('END', k)) + r'\n?', '', text, flags=re.S)
    if '"%s" flags' % LAYER not in text:
        text, n = re.subn(r'^("000_Global/07_Iluminacion" flags[^\n]*\n)', r'\1"%s" flags \n' % LAYER, text, count=1, flags=re.M)
        if n != 1:
            sys.exit('[AMBIENTACION] No encuentro la capa 000_Global/07_Iluminacion en la cabecera del .map.')
    grid = ZL.Grid(text)

    def ground(x, y):
        z = grid.ground.z(x, y)
        if z is None:
            sys.exit('[AMBIENTACION] %.0f %.0f cae fuera del suelo jugable' % (x, y))
        return z

    def tilt(x, y, d=10.0):
        """Rotacion que lleva +Z a la normal del suelo."""
        n = np.array([ground(x - d, y) - ground(x + d, y), ground(x, y - d) - ground(x, y + d), 2 * d])
        n /= np.linalg.norm(n)
        v, c = np.cross([0, 0, 1.0], n), n[2]
        K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        return np.eye(3) + K + K @ K / (1 + c), n

    def pose(model, x, y, spin, how='pie', up=0.0, lean=0.0):
        T, n = tilt(x, y)
        lift, local = up, np.eye(3)
        if model == TIRE:
            local, lift = ry(90), lift + TIRE_HALF
        elif how == 'tumbado':
            if model.startswith('p7_barrel'):
                local, lift = ry(90), lift + DRUM_R
            else:                                            # garrafa: sobre una de sus caras grandes
                local, lift = rx(90), lift + CAN_HALF + .4
        R = T @ rz(spin) @ ry(lean) @ local
        o = np.array([x, y, ground(x, y)]) + n * lift
        return o, angles(R)

    # ---------------------------------------------------------------- 1) neumaticos de pie -> tumbados
    out, seen, fixed, pos = [], {}, 0, 0
    for m in re.finditer(r'^\{\n(?:(?!\{|\}).*\n)*?\}', text, re.M):
        e = m.group(0)
        if '"model" "%s"' % TIRE not in e:
            continue
        o = [float(v) for v in re.search(r'"origin" "([^"]+)"', e).group(1).split()]
        g = re.search(r'"angles" "([^"]+)"', e)
        ang = [float(v) for v in g.group(1).split()] if g else [0, 0, 0]
        if abs(ang[0]) > 60:
            continue
        key = (round(o[0]), round(o[1]))
        k = seen[key] = seen.get(key, -1) + 1
        s = re.search(r'"modelscale" "([^"]+)"', e)
        s = float(s.group(1)) if s else 1.0
        x, y = o[0], o[1]
        for (px, py), dist in [(p, 26.0) for p in seen if p != key]:
            d = math.hypot(x - px, y - py)                  # dos juntos: separarlos lo justo para que no se crucen
            if d < dist:
                x, y = px + (x - px) * dist / d, py + (y - py) * dist / d
        x, y = x + (4.0 if k % 2 else 0.0), y + (2.5 if k % 2 else 0.0)
        p, an = pose(TIRE, x, y, ang[1], up=k * 2 * TIRE_HALF * s - (1 - s) * TIRE_HALF)
        ne = re.sub(r'"origin" "[^"]+"', '"origin" "%s"' % ' '.join(RP.fm(v) for v in p), e)
        av = '"angles" "%s"' % ' '.join(RP.fm(v) for v in an)
        ne = re.sub(r'"angles" "[^"]+"', av, ne) if g else ne[:-1] + av + '\n}'
        out += [text[pos:m.start()], ne]
        pos, fixed = m.end(), fixed + 1
    text = ''.join(out) + text[pos:]
    print('[AMBIENTACION] neumaticos de pie tumbados: %d' % fixed)

    # ---------------------------------------------------------------- 2) que hay que respetar
    avoid = avoid_list(text)
    segs = [(c['a'], c['b'], 'puerta ' + c['label']) for c in ZL.CFG['cuts'] if c['kind'] == 'door']
    low = np.concatenate([np.array(parse(f)[0])[:, :2] for f in glob.glob(os.path.join(REPO, 'model_export', 'zm_montecalo', '03_barreras', 'mc_barr_plastic_*.XMODEL_BIN'))])
    bad = []

    def check(name, x, y, r):
        j, i = ZL.cell(x, y)
        if grid.blk[j, i]:
            bad.append('%s (%.0f, %.0f) cae dentro de una colision' % (name, x, y))
        for ax, ay, d, what in avoid:
            if math.hypot(x - ax, y - ay) < d + r:
                bad.append('%s (%.0f, %.0f) a %.0f u. de %s' % (name, x, y, math.hypot(x - ax, y - ay), what))
        for p, q, what in segs:
            p, q, c = np.array(p, float), np.array(q, float), np.array([x, y], float)
            t = max(0, min(1, (c - p) @ (q - p) / ((q - p) @ (q - p))))
            if np.linalg.norm(p + t * (q - p) - c) < 70 + r:
                bad.append('%s (%.0f, %.0f) tapa la %s' % (name, x, y, what))
        d = np.hypot(low[:, 0] - x, low[:, 1] - y).min()
        if d < 24 + r:
            bad.append('%s (%.0f, %.0f) pegado a una barrera baja (%.0f u.)' % (name, x, y, d))

    # ---------------------------------------------------------------- 3) lo nuevo
    world, ents = [MARK % ('BEGIN', 'WORLD')], [MARK % ('BEGIN', 'ENTS')]

    def misc(model, p, an, scale=1.0):
        ents.extend(['{', 'guid "%s"' % guid(), 'layer "%s"' % LAYER, '"classname" "misc_model"', '"model" "%s"' % model,
                     '"origin" "%s"' % ' '.join(RP.fm(v) for v in p), '"angles" "%s"' % ' '.join(RP.fm(v % 360) for v in an),
                     '"modelscale" "%s"' % RP.fm(scale), '"static" "1"', '}'])

    def clip(x, y, yaw, hx, hy, h, what):
        c, s = math.cos(math.radians(yaw)) * hx, math.sin(math.radians(yaw)) * hx
        z = ground(x, y)
        world.extend(F2.brush(F2.oriented_box((x - c, y - s), (x + c, y + s), hy, z - 16, z + h), 'clip', layer=LAYER, comment='ambientacion clip ' + what))

    def fx(key, x, y, z):
        ents.extend(['{', 'guid "%s"' % guid(), 'layer "%s"' % LAYER, '"classname" "script_struct"', '"targetname" "montecalo_ambient_fx"',
                     '"script_string" "%s"' % key, '"origin" "%s %s %s"' % (RP.fm(x), RP.fm(y), RP.fm(z)), '"angles" "0 0 0"', '}'])

    B = CFG['bonfire']
    bx, by = B['xy']
    check('hoguera', bx, by, 0)
    put = lambda model, dx, dy, spin, up=0.0, lean=0.0: misc(model, *pose(model, bx + dx, by + dy, spin, up=up, lean=lean))
    put('p7_zm_der_burn_pile_01', 0, 0, 20)
    put('p7_zm_der_burn_pile_03', 6, 12, 200)
    put('p7_debris_wood_board_cluster_burn_01', -10, 20, 60, up=4)
    put('p7_debris_coal_loose_03', 24, 24, 0)
    put('p7_debris_coal_loose_01', -30, 22, 90)
    h = 2 * TIRE_HALF
    for k in range(4):                                      # cuatro abajo, tres encima, una torcida arriba y una apoyada
        t = math.radians(45 + 90 * k)
        put(TIRE, 18.5 * math.cos(t), 18.5 * math.sin(t), 37 * k, lean=(3, -2, 2, -3)[k])
    for k in range(3):
        t = math.radians(100 + 120 * k)
        put(TIRE, 14.6 * math.cos(t), 14.6 * math.sin(t), 51 * k, up=h, lean=(-4, 5, 3)[k])
    put(TIRE, 2, -1, 15, up=2 * h + 1, lean=9)
    put(TIRE, 4, 39, 262, up=6, lean=52)
    clip(bx, by, 0, B['clip_half'], B['clip_half'], B['clip_height'], 'hoguera')
    for key, dx, dy, dz in B['fx']:
        fx(key, bx + dx, by + dy, ground(bx, by) + dz)
    fires = {tuple(f['xy']) for f in CFG['fire_barrels']}
    drums = 0
    for p in CFG['props']:
        (x, y), md, how = p['xy'], p['model'], p.get('pose', 'pie')
        drum = md.startswith('p7_barrel')
        ex = DRUM_H / 2 if drum and how == 'tumbado' else 0
        cx, cy = x + ex * math.cos(math.radians(p['spin'])), y + ex * math.sin(math.radians(p['spin']))
        check(md, cx, cy, 14 if drum else 0)
        misc(md, *pose(md, x, y, p['spin'], how))
        if drum:
            drums += 1
            clip(cx, cy, p['spin'], ex + 1 if ex else DRUM_R - 1, DRUM_R - 1, 24 if ex else 48, 'bidon')
        if (x, y) in fires:
            z = ground(x, y) + DRUM_H - 4
            fx('kart_engine_fire', x, y, z)
            fx('kart_engine_embers', x, y, z)
            fires.discard((x, y))
    if fires:
        bad.append('fire_barrels sin bidon de pie en props: %s' % fires)
    xs, ys, g = terrain_grid(text)
    RP.LAYER = LAYER
    for s in CFG['stains']:
        world.append(RP.build_decal_mesh(guid(), s['mat'], *s['xy'], *s['size'], s['yaw'], xs, ys, g, sort_layer='Grunge' if 'blood' not in s['mat'] else 'Water'))
    if bad:
        sys.exit('\n'.join(sorted(set(bad))) + '\n[AMBIENTACION] No escribo el .map.')
    world.append(MARK % ('END', 'WORLD'))
    ents.append(MARK % ('END', 'ENTS'))

    doc = F2.MapDoc(text)
    end = doc.find(F2.G_WORLD)[1]
    doc.lines[end:end] = '\n'.join(world).split('\n')
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += ents + ['']
    new = doc.text()
    before, zb = ZL.analyse(grid)[:2]
    after, za, _, ok = ZL.analyse(ZL.Grid(new))
    print('[AMBIENTACION] ' + after[0])
    if not ok:
        sys.exit('\n'.join(after) + '\n[AMBIENTACION] No escribo el .map.')
    for z in zb:                                            # los clips no pueden dejar rincones encerrados
        lost = int(zb[z].sum() - za[z].sum())
        print('[AMBIENTACION] %-22s celdas libres %d -> %d' % (z, zb[z].sum(), za[z].sum()))
        pocket = int((zb[z] & ~za[z] & ~ZL.Grid(new).blk).sum()) if lost else 0
        if pocket > 6:
            sys.exit('[AMBIENTACION] %s: quedan %d celdas encerradas. No escribo el .map.' % (z, pocket))
    print('[AMBIENTACION] %d props, %d bidones con clip, %d manchas, %d fuegos en bidon' % (len(CFG['props']), drums, len(CFG['stains']), len(CFG['fire_barrels'])))
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(new.replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
