"""place_castillo_zombis.py - mete en el .map los zombis, los perros y la Thundergun del castillo, y quita la del Bar.

Va despues de place_autobus.py. Solo toca su bloque, el `target` de castillo_zone y las 3 entidades de la Thundergun de los
aseos, asi que se puede lanzar sobre cualquier version del .map (por ejemplo, una con luces nuevas) y repetir.
  bloque CASTILLO_ZOMBIS (capa 16_Autobus)
    script_struct castillo_zone_spawners      salidas del suelo de zombis (riser_location) y de perros (dog_location)
    actor_spawner y node_pathnode             semillas: cod2map64 borra el NavMesh de las zonas aisladas que no tienen ninguna
    misc_model + script_struct                silueta de tiza y sitio de la Thundergun (_zm_montecalo_castillo.gsc)
Posiciones en castillo_zombis_config.json. Tras compilar, comprobar el NavMesh con check_navmesh.py.
Uso: python tools/entorno/place_castillo_zombis.py [--map <ruta>]      (sin --map, el .map del repo)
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
LAYER = '000_Global/16_Autobus'
B, E = '// === BEGIN_AUTO_MONTECALO_CASTILLO_ZOMBIS ===', '// === END_AUTO_MONTECALO_CASTILLO_ZOMBIS ==='
AFTER = '// === END_AUTO_MONTECALO_AUTOBUS_ENTS ==='
MARGEN = 3                                                                 # celdas de 8 u libres alrededor de cada punto


def fm(*c):
    return ' '.join(('%.2f' % k).rstrip('0').rstrip('.') if k else '0' for k in (round(float(q), 2) + 0.0 for q in c))


def ent(key, kv):
    g = str(uuid.uuid5(uuid.NAMESPACE_URL, 'zm_montecalo/castillo_zombis/' + key)).upper()
    return '\n'.join(['// castillo ' + key, '{', 'guid "{%s}"' % g, 'layer "%s"' % LAYER] + ['"%s" "%s"' % k for k in kv] + ['}'])


def floor_z(lev, x, y, piso='bajo'):
    """Cota del suelo pisable en ese punto; falla si no hay sitio para un zombi."""
    r, c = int((y - CC.Y0) / CC.C), int((x - CC.X0) / CC.C)
    pick = max if piso == 'alto' else min
    if (r, c) not in lev:
        sys.exit('[CASTILLO] (%s, %s) no es suelo pisable' % (x, y))
    z = pick(lev[(r, c)])
    for i in range(-MARGEN, MARGEN + 1):
        for j in range(-MARGEN, MARGEN + 1):
            if not any(abs(q - z) <= 18 for q in lev.get((r + i, c + j), [])):
                sys.exit('[CASTILLO] (%s, %s) esta demasiado cerca de un muro o de un borde' % (x, y))
    return z


def entities(cfg, S, lev):
    world = lambda x, y: S.c * CC.M + S.rot @ np.array([x, y], float)
    org = lambda x, y, z: ('origin', fm(*world(x, y), S.z0 * CC.M + z))
    spot = lambda kind: [('script_noteworthy', kind), ('targetname', 'castillo_zone_spawners')]
    out, center = [], np.array([330.0, 60.0])
    for i, p in enumerate(cfg['zombis']):
        x, y = p['xy']
        d = S.rot @ (center - (x, y))
        out.append(ent('zombi_%d (%s)' % (i, p['sitio']), [
            ('classname', 'script_struct'), org(x, y, floor_z(lev, x, y, p.get('piso', 'bajo')) + 1),
            ('angles', '0 %s 0' % fm(math.degrees(math.atan2(d[1], d[0])) % 360)), ('script_string', 'find_flesh'), ('_color', '1 0 0')] + spot('riser_location')))
    for i, (x, y) in enumerate(cfg['perros']):
        out.append(ent('perro_%d' % i, [('classname', 'script_struct'), org(x, y, floor_z(lev, x, y) + 1), ('_color', '1 0.5 0')] + spot('dog_location')))
    # Semillas. El spawner no se usa en partida: el juego solo coge los de script_noteworthy zombie_spawner
    for i, (x, y) in enumerate(cfg['semillas_navmesh']):
        z = floor_z(lev, x, y)
        out.append(ent('semilla_spawner_%d' % i, [
            ('classname', 'actor_spawner_zm_factory_zombie'), org(x, y, z + 1), ('angles', '0 0 0'), ('ALERTONSPAWN', 0), ('MAKEROOM', 1), ('SPAWNER', 1),
            ('count', 1), ('export', 20 + i), ('model', 'c_zom_test_body1'), ('script_noteworthy', 'castillo_navmesh_seed')]))
        out.append(ent('semilla_nodo_%d' % i, [('classname', 'node_pathnode'), org(x + 24, y, z + 1), ('angles', '0 0 0')]))
    # Thundergun
    g = cfg['thundergun']
    a, b = np.array(g['a'], float), np.array(g['b'], float)
    p = a + (b - a) * (g['x'] - a[0]) / (b - a)[0]
    u = (b - a) / np.hypot(*(b - a))
    n = np.array([-u[1], u[0]])                                            # hacia el patio
    z = floor_z(lev, *(p + n * 45)) + g['altura']
    yaw = math.degrees(math.atan2(*(S.rot @ n)[::-1])) % 360
    out.append(ent('thundergun_silueta', [('classname', 'misc_model'), ('model', 'mc_prop_wallbuy_thundergun'), org(*(p + n * .4), z), ('angles', '0 %s 0' % fm(yaw))]
                   + [('lightingstate%d' % i, 1) for i in (1, 2, 3, 4)] + [('modelscale', 1), ('static', 1)]))
    gun = p + n * g['separacion'] + np.array([-n[1], n[0]]) * g['atras']   # el canon apunta a -90 grados de la normal
    out.append(ent('thundergun', [('classname', 'script_struct'), ('targetname', 'castillo_thundergun'), org(*gun, z), ('angles', '0 %s 0' % fm((yaw - 90) % 360))]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--map', default=os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map'))
    path = ap.parse_args().map
    S = CS.Sitio(json.load(open(os.path.join(HERE, 'vista_config.json'), encoding='utf-8')))
    _, lev = CC.build(S, os.path.join(REPO, 'model_export', 'zm_montecalo', '05_entorno'))
    out = entities(json.load(open(os.path.join(HERE, 'castillo_zombis_config.json'), encoding='utf-8')), S, lev)

    raw = open(path, encoding='utf-8', newline='').read()
    text = re.sub(re.escape(B) + '.*?' + re.escape(E) + '\n', '', raw.replace('\r\n', '\n'), flags=re.S)
    if AFTER not in text:
        sys.exit('[CASTILLO] Este .map no tiene el autobus: lanzar antes place_autobus.py')
    # la Thundergun de los aseos: silueta, sitio del arma y fluorescente
    text, gone = re.subn(r'\{\nguid "[^"]+"\nlayer "000_Global/15_Easter_Egg"\n"classname" "(?:misc_model"\n"model" "mc_prop_wallbuy_thundergun|'
                         r'script_struct"\n"targetname" "eegg_gp_(?:thundergun|tube))"\n(?:"[^\n]*\n)*\}\n', '', text)
    if '"targetname" "eegg_gp_t' in text:
        sys.exit('[CASTILLO] No he podido quitar la Thundergun de los aseos: no escribo nada')
    if '"target" "castillo_zone_spawners"' not in text:
        text, n = re.subn(r'("script_noteworthy" "player_volume"\n)("targetname" "castillo_zone"\n)', r'\1"target" "castillo_zone_spawners"\n\2', text)
        if n != 1:
            sys.exit('[CASTILLO] No encuentro el volumen castillo_zone')
    text = text.replace(AFTER + '\n', AFTER + '\n' + '\n'.join([B] + out + [E]) + '\n', 1)
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', '\r\n' if '\r\n' in raw else '\n'))
    print('[MAP] %s: %d entidades del castillo, %d quitadas de los aseos' % (path, len(out), gone))


if __name__ == '__main__':
    main()
