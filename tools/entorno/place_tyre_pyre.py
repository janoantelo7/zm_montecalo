"""place_tyre_pyre.py - gran hoguera de neumaticos del Paddock (la zona amarilla de la captura de Alvaro).

Que hace en el .map (se puede repetir; solo toca sus bloques BEGIN/END_AUTO_MONTECALO_TYRE_PYRE_*):
  - los neumaticos de tyre_pyre_poses.json, apoyados en el suelo real;
  - un unico clip con la planta de `pocket`, que cierra todo el hueco: nadie entra ni se sube a la hoguera;
  - la mancha de suelo quemado y los script_struct montecalo_pyre_fx (fuego y humo: _zm_montecalo_tyre_pyre.csc).
Antes de escribir comprueba que zonas y puertas siguen igual, que no queda ningun rincon encerrado y que no hay
spawns, perks ni armas dentro del hueco. Todo se ajusta en tyre_pyre_config.json.

Uso (con el .map cerrado en Radiant):
  uv run --with numpy python tools/entorno/place_tyre_pyre.py [--dry-run] [--map RUTA]
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'fase1'), os.path.join(REPO, 'tools', 'fase2'), os.path.join(REPO, 'tools', 'bar_interior')]
import zonelib as ZL                     # noqa: E402
import gen_road_puddles_fx as RP         # noqa: E402
from gen_fase1_clips import poly_brush_text   # noqa: E402
from place_kerbs import terrain_grid     # noqa: E402

CFG = json.load(open(os.path.join(HERE, 'tyre_pyre_config.json'), encoding='utf-8'))
POSES = json.load(open(os.path.join(HERE, 'tyre_pyre_poses.json'), encoding='utf-8'))
LAYER, POCKET = CFG['layer'], CFG['pocket']
MARK = '// === %s_AUTO_MONTECALO_TYRE_PYRE_%s ==='
# en medio del archivo, lejos de los bloques que tocan otras ramas
AFTER = {'WORLD': '// === END_AUTO_MONTECALO_FASE1_CLIPS ===', 'ENTS': '// === END_AUTO_MONTECALO_FENCE_LOW ==='}
_gid = [0]


def guid():
    _gid[0] += 1
    return '{A3B2%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


def in_pocket(x, y, pad=0.0):
    n = len(POCKET)
    ds = []
    for k in range(n):
        (ax, ay), (bx, by) = POCKET[k], POCKET[(k + 1) % n]
        ds.append(((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / math.hypot(bx - ax, by - ay))
    return all(d < pad for d in ds) or all(d > -pad for d in ds)


def enclosed(grid, seeds):
    """Celdas libres a las que no se llega desde ninguna zona, con todas las puertas abiertas."""
    free = ~grid.blk
    for s in seeds.values():
        free &= ~ZL.flood(grid.blk, s)
    return free


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    a = ap.parse_args()
    with open(a.map, encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    for k in AFTER:
        text = re.sub(re.escape(MARK % ('BEGIN', k)) + r'.*?' + re.escape(MARK % ('END', k)) + r'\n', '', text, flags=re.S)
    if '"%s" flags' % LAYER not in text or any(text.count(m) != 1 for m in AFTER.values()):
        sys.exit('[PIRA] Al .map le falta la capa %s o un bloque de referencia.' % LAYER)
    grid = ZL.Grid(text)
    ground = grid.ground.z

    for m in re.finditer(r'^\{\n(?:(?!\{|\}).*\n)*?\}', text, re.M):
        kv = dict(re.findall(r'^"([^"]+)" "([^"]*)"', m.group(0), re.M))
        if 'origin' in kv and kv.get('classname') not in ('misc_model', 'light', 'reflection_probe'):
            x, y = [float(v) for v in kv['origin'].split()[:2]]
            if in_pocket(x, y, 16):
                sys.exit('[PIRA] %s esta dentro del hueco de la hoguera (%.0f, %.0f)' % (kv.get('targetname') or kv.get('model'), x, y))

    fm = RP.fm
    ents, tops = [], []

    def ent(cls, pos, ang, **kv):
        ents.extend(['{', 'guid "%s"' % guid(), 'layer "%s"' % LAYER, '"classname" "%s"' % cls,
                     '"origin" "%s"' % ' '.join(fm(v) for v in pos), '"angles" "%s"' % ' '.join(fm(v % 360) for v in ang)]
                    + ['"%s" "%s"' % i for i in kv.items()] + ['}'])

    for x, y, dz, *ang in POSES:
        z = ground(x, y) + dz
        tops.append((x, y, z))
        ent('misc_model', (x, y, z), ang, model=CFG['tire_model'], modelscale='1', static='1')
    for key, x, y, up, yaw in CFG['fx']:
        z = max([tz for tx, ty, tz in tops if math.hypot(tx - x, ty - y) < 18] or [ground(x, y)])
        ent('script_struct', (x, y, z + up), (0, yaw, 0), targetname='montecalo_pyre_fx', script_string='pyre_' + key)

    # Luz calida real para que la gran hoguera ilumine el asfalto, los pianos y la carpa cercana
    cx, cy = CFG['sim']['center']
    top_z = max([tz for tx, ty, tz in tops if math.hypot(tx - cx, ty - cy) < 30] or [ground(cx, cy)])
    ents.extend([
        '{', 'guid "%s"' % guid(), 'layer "%s"' % LAYER, '"classname" "light"',
        '"name" "mc_light_tyre_pyre"', '"origin" "%s"' % ' '.join(fm(v) for v in (cx, cy, top_z + 24)),
        '"_color" "1.0 0.42 0.10"', '"stops" "9.6"', '"radius" "460"',
        '"falloffdistance" "12"', '"bulbRadius" "0.01"',
        '"PRIMARY_TYPE" "PRIMARY_OMNI"', '"PRIMARY_NOSHADOWMAP" "1"', '"ENABLE_FALLOFF" "1"',
        '"spawnflags" "82"', '"def" "white_light"', '"animmode" "loop"', '"animscale" "1"',
        '"dirSpan" "100 100 100"', '"exploderFade" "1"', '"shadowUpdate" "Never"',
        '"client_server" "ClientSide"', '"def_tile" "1 1"', '"excludeDedicated" "Off"',
        '"far_edge" "0.95"', '"fov_outer" "115"', '"fov_inner" "50"',
        '"lightingstate1" "1"', '"lightingstate2" "1"', '"lightingstate3" "1"', '"lightingstate4" "1"',
        '"penumbraRadius" "1.5"', '"roundness" "0.5"', '"shadowmapScale" "1"',
        '"superellipse" "0.75 1 0.75 1"', '"volumetricSampleCount" "1"',
        '}',
    ])

    gs = [ground(*p) for p in POCKET]
    z0, z1 = round(min(gs) - 16), round(max(gs) + CFG['clip_top'] - (max(gs) - min(gs)))
    clip = poly_brush_text(0, 'gran_hoguera', [(x, y, z0) for x, y in POCKET] + [(x, y, z1) for x, y in POCKET])
    clip = re.sub(r'guid "[^"]+"', 'guid "%s"' % guid(), clip).replace(LAYER_CLIPS, LAYER).replace('// fase1_clip 0', '// tyre_pyre clip')
    RP.LAYER = LAYER
    s = CFG['stain']
    decal = RP.build_decal_mesh(guid(), s['mat'], *s['xy'], *s['size'], s['yaw'], *terrain_grid(text), sort_layer='Grunge')

    new = text
    for k, body in (('WORLD', [clip, decal]), ('ENTS', ents)):
        block = '\n'.join([MARK % ('BEGIN', k)] + body + [MARK % ('END', k)])
        new = new.replace(AFTER[k] + '\n', AFTER[k] + '\n' + block + '\n')
    after = ZL.Grid(new)
    rep, _, _, ok = ZL.analyse(after)
    print('[PIRA] ' + rep[0])
    if not ok:
        sys.exit('\n'.join(rep) + '\n[PIRA] No escribo el .map.')
    pocket = int((enclosed(after, ZL.CFG['seeds']) & ~enclosed(grid, ZL.CFG['seeds'])).sum())
    if pocket:
        sys.exit('[PIRA] quedan %d celdas encerradas. No escribo el .map.' % pocket)
    print('[PIRA] %d neumaticos, cima a %.0f u. del suelo, clip %d-%d, %d FX, %d celdas cerradas al paso'
          % (len(POSES), max(z - ground(x, y) for x, y, z in tops), z0, z1, len(CFG['fx']), int((after.blk & ~grid.blk).sum())))
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(new.replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map)


LAYER_CLIPS = '000_Global/01_Colisiones_Clip'
if __name__ == '__main__':
    main()
