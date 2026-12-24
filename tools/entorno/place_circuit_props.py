"""
place_circuit_props.py - coloca en el .map las torres de focos, las lonas y los carteles del kartodromo.

Los modelos salen de tools/blender/gen_circuit_props.py. Donde va cada uno: circuit_props_config.json.
La torre de vigilancia no esta aqui: la coloca tools/fase3/gen_fase3_1.py (con su foco giratorio).

Que escribe (capa del config, bloques BEGIN/END_AUTO_MONTECALO_CIRCUIT_PROPS_*; se puede repetir):
  - un `misc_model` por pieza, sin colision propia;
  - un clip en la base de cada torre de focos y otro fino en cada cartel con postes (van pegados a las
    barreras, casi todo dentro de sus clips). Las lonas cuelgan de la valla y no llevan;
  - una luz PRIMARY_SPOT hacia abajo por torre encendida.
Antes de escribir comprueba que las zonas y puertas de la Fase 2 siguen igual; si no, no toca nada.

Uso (con el .map cerrado en Radiant y Python de Blender):
  & $py tools\\entorno\\place_circuit_props.py [--dry-run] [--map RUTA]
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase2'))
import zonelib as ZL                     # noqa: E402
import gen_fase2 as F2                   # noqa: E402
import gen_lighting as GL                # noqa: E402

CFG = json.load(open(os.path.join(HERE, 'circuit_props_config.json'), encoding='utf-8'))
LAYER = CFG['layer']
MARK = '// === %s_AUTO_MONTECALO_CIRCUIT_PROPS_%s ==='
_gid = [0]


def guid():
    _gid[0] += 1
    return '{C1DC%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


F2.guid = guid                           # GUID propios: los de la Fase 2 empiezan por F2E0


def misc(model, x, y, z, yaw, roll=0.0):
    kv = [('layer', LAYER), ('classname', 'misc_model'), ('model', model),
          ('origin', ' '.join(F2.fm(c) for c in (x, y, z))), ('angles', '0 %s %s' % (F2.fm(yaw % 360), F2.fm(roll))),
          ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
          ('modelscale', '1'), ('static', '1')]
    return layered(F2.ent(kv))


def layered(lines):
    """La capa va como `layer "..."`, sin comillas en la clave."""
    return [re.sub(r'^"layer" ', 'layer ', s) for s in lines]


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
            sys.exit('[KARTODROMO] No encuentro la capa 000_Global/07_Iluminacion en la cabecera del .map.')

    grid = ZL.Grid(text)

    def ground(p):
        z = grid.ground.z(*p)
        if z is None:
            sys.exit('[KARTODROMO] %s cae fuera del suelo jugable' % (p,))
        return z

    world, ents = [MARK % ('BEGIN', 'WORLD')], [MARK % ('BEGIN', 'ENTS')]
    h, top, lt = CFG['tower_clip']['half'], CFG['tower_clip']['height'], CFG['tower_light']
    for t in CFG['towers']:
        (x, y), yaw = t['xy'], t['yaw']
        z = ground((x, y))
        ents += misc(t['model'], x, y, z, yaw)
        c, s = math.cos(math.radians(yaw)) * h, math.sin(math.radians(yaw)) * h
        world += F2.brush(F2.oriented_box((x - c, y - s), (x + c, y + s), h, z - 24, z + top), 'clip', layer=LAYER,
                          comment='kartodromo clip torre ' + t['name'])
        if t['light']:
            lx, ly, lz = GL.local_to_world(x, y, z, yaw, lt['offset'])
            ents += layered(F2.ent(GL.light('torre_' + t['name'], lx, ly, lz, lt['color'], lt['radius'], lt['stops'], spot=True,
                                            fov_outer=lt['fov_outer'], fov_inner=lt['fov_inner'])))
        print('[KARTODROMO] torre %s en %s %s z %.1f%s' % (t['name'], x, y, z, ' con luz' if t['light'] else ''))
    sc = CFG['sign_clip']
    for p in CFG['props']:
        x, y, z = p['xyz'] if 'xyz' in p else (*p['xy'], ground(p['xy']))
        ents += misc(p['model'], x, y, z, p['yaw'], p.get('roll', 0))
        for pre, w in sc['widths'].items():
            if p['model'].startswith(pre):
                c, s = math.cos(math.radians(p['yaw'])), math.sin(math.radians(p['yaw']))
                cx, cy = x - 2.5 * c, y - 2.5 * s        # los postes van 3 u. detras de la chapa
                world += F2.brush(F2.oriented_box((cx + s * w / 2, cy - c * w / 2), (cx - s * w / 2, cy + c * w / 2), sc['depth'] / 2,
                                                  z - 24, z + sc['height']), 'clip', layer=LAYER, comment='kartodromo clip ' + p['model'])
        print('[KARTODROMO] %-24s %s %s z %.1f' % (p['model'], x, y, z))
    world.append(MARK % ('END', 'WORLD'))
    ents.append(MARK % ('END', 'ENTS'))

    doc = F2.MapDoc(text)
    end = doc.find(F2.G_WORLD)[1]
    doc.lines[end:end] = world
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += ents + ['']
    out = doc.text()
    rep, _, _, ok = ZL.analyse(ZL.Grid(out))
    print('[KARTODROMO] ' + rep[0])
    if not ok:
        sys.exit('\n'.join(rep) + '\n[KARTODROMO] No escribo el .map.')
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(out.replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()