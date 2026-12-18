"""
move_perks.py  (Fase 2 - recolocar solo las perks, sin regenerar el resto)
=========================================================================
Mueve las maquinas de perks del .map a los sitios de `fase2_config.json` ("perks")
usando la misma logica que gen_fase2.py (wall_spot: pegadas a una pared, de espaldas
a ella, con paso libre delante). Solo toca "origin" y "angles" de:

  - los 4 misc_prefab de perks con GUID (Quick Revive, Jugg, Speed, Double Tap 2);
  - el misc_prefab de Stamin-Up (vending_marathon_struct) del bloque FASE2_ENTS.

El PaP NO se mueve (su compuerta de la Fase 3 necesita sitio libre alrededor).
No regenera zonas, escombros ni spawners, asi que no hace falta la cascada de
gen_lighting / gen_fase3_* despues. Las perks evitan los spawners existentes
(100 u.), las puertas (140 u.) y las otras maquinas (120 u.). Avisa si algun spawner, caja, wallbuy u otro
objeto queda a menos de 72 u. de una perk nueva.

Uso (desde la raiz del repo, que vive en <BO3_ROOT>/usermaps/zm_montecalo):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase2\\move_perks.py [--dry-run]
"""
import os, sys, re, math, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_fase2 as G2      # noqa: E402
import zonelib as ZL         # noqa: E402

CFG = ZL.CFG
MARATHON = '_prefabs/zm/zm_core/vending_marathon_struct.map'


def entities(lines):
    """(inicio, fin) de cada entidad de primer nivel."""
    out = []; d = 0; st = None
    for i, l in enumerate(lines):
        s = l.strip()
        if s == '{':
            if d == 0:
                st = i
            d += 1
        elif s == '}':
            d -= 1
            if d == 0:
                out.append((st, i))
    return out


def kv(lines, a, b, key):
    for i in range(a, b + 1):
        m = re.match(r'^"%s" "(.*)"$' % re.escape(key), lines[i])
        if m:
            return i, m.group(1)
    return None, None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    with open(G2.MAP_PATH, 'r', encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    grid = ZL.Grid(text)
    zrep, masks, _, ok = ZL.analyse(grid)
    if not ok:
        print('\n'.join(zrep)); print('[PERKS] El analisis de zonas falla: no escribo nada'); sys.exit(1)

    # puntos de puertas (mitad de cada corte "door" + accesos del puente)
    door_pts = [((c['a'][0] + c['b'][0]) / 2, (c['a'][1] + c['b'][1]) / 2) for c in CFG['cuts'] if c['kind'] == 'door']
    bx, by = math.cos(math.radians(G2.BRIDGE_AXIS[2])), math.sin(math.radians(G2.BRIDGE_AXIS[2]))
    if 'bridge_door' in CFG:
        door_pts.append((G2.BRIDGE_AXIS[0] + CFG['bridge_door']['u'] * bx, G2.BRIDGE_AXIS[1] + CFG['bridge_door']['u'] * by))
    elif 'bridge_power_gates' in CFG:
        bpg = CFG['bridge_power_gates']
        for uk in ('west_u', 'east_u'):
            door_pts.append((G2.BRIDGE_AXIS[0] + bpg[uk] * bx, G2.BRIDGE_AXIS[1] + bpg[uk] * by))

    doc = G2.MapDoc(text)
    L = doc.lines
    # PaP (no se mueve, pero las perks lo evitan)
    placed = []
    for g, p in CFG['perks'].items():
        if not p.get('wall'):
            o = doc.get_kv(g, 'origin')
            if o:
                x, y, _ = [float(v) for v in o.split()]; placed.append((x, y))

    # Stamin-Up: misc_prefab con el modelo vending_marathon dentro del bloque FASE2_ENTS
    f2a = L.index(G2.B_ENTS); f2b = L.index(G2.E_ENTS)
    marathon = [(s, e) for (s, e) in entities(L[f2a:f2b]) if kv(L[f2a:f2b], s, e, 'model')[1] == MARATHON]
    if len(marathon) != 1:
        raise RuntimeError('esperaba 1 Stamin-Up en FASE2_ENTS y hay %d' % len(marathon))

    # spawners de zombis/perros ya colocados por gen_fase2: que no salgan de dentro de una maquina
    spawn_pts = []
    for (s, e) in entities(L):
        _, sn = kv(L, s, e, 'script_noteworthy')
        if sn in ('riser_location', 'dog_location'):
            _, o = kv(L, s, e, 'origin'); x, y = [float(v) for v in o.split()[:2]]
            spawn_pts.append((x, y, 100.0))

    rep = []; moved = []
    for g, p in CFG['perks'].items():
        if not p.get('wall'):
            rep.append('%s: no se mueve' % p['name']); continue
        x, y, face = G2.wall_spot(grid, masks[p['zone']], p['target'], avoid=G2.perk_avoid(placed, door_pts) + spawn_pts)
        yaw = (face + p.get('yaw_off', 90)) % 360
        z = G2.zgr(grid, x, y)
        org = '%s %s %s' % (G2.fm(x), G2.fm(y), G2.fm(z)); ang = '0 %s 0' % G2.fm(yaw)
        if g.startswith('new_'):
            s, e = marathon[0]
            for key, val in (('origin', org), ('angles', ang)):
                i, _ = kv(L, f2a + s, f2a + e, key)
                L[i] = '"%s" "%s"' % (key, val)
        else:
            doc.set_kv(g, 'origin', org); doc.set_kv(g, 'angles', ang)
        placed.append((x, y)); moved.append((p['name'], x, y))
        rep.append('%s -> %s (%s, %s, %s) yaw %s' % (p['name'], p['zone'], G2.fm(x), G2.fm(y), G2.fm(z), G2.fm(yaw)))

    # avisos: objetos con origin demasiado cerca de una perk nueva
    skip = set(g for g in CFG['perks'] if not g.startswith('new_'))
    for (s, e) in entities(L):
        _, cls = kv(L, s, e, 'classname'); _, o = kv(L, s, e, 'origin'); _, gd = kv(L, s, e, 'guid')
        _, mdl = kv(L, s, e, 'model')
        if not o or cls in ('worldspawn', 'info_volume') or mdl == MARATHON:
            continue
        gl = [l for l in L[s:s + 3] if l.startswith('guid ')]
        if gl and gl[0][6:-1] in skip:
            continue
        try:
            ox, oy = [float(v) for v in o.split()[:2]]
        except ValueError:
            continue
        for (n, x, y) in moved:
            if math.hypot(ox - x, oy - y) < 72:
                rep.append('AVISO: %s (%s) a %d u. de %s' % (cls, mdl or '', math.hypot(ox - x, oy - y), n))

    for r in rep:
        print('[PERKS]', r)
    if not a.dry_run:
        with open(G2.MAP_PATH, 'w', encoding='utf-8', newline='') as fh:
            fh.write(doc.text().replace('\n', nl))
        print('[MAP] actualizado: %s' % G2.MAP_PATH)


if __name__ == '__main__':
    main()
