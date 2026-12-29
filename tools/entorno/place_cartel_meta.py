"""
place_cartel_meta.py - coloca en el .map el cartel de meta oxidado (FINISH + videomarcador).

Los modelos salen de tools/blender/create_cartel_meta.py --export, que tambien escribe cartel_meta_piezas.json
con el sitio de cada pieza encendida. Las mueve scripts/zm/_zm_montecalo_marcador.gsc.

Que escribe (capa 000_Global/13_Kartodromo, bloques BEGIN/END_AUTO_MONTECALO_CARTEL_META_*; se puede repetir):
  - dos `misc_model` fijos: la estructura y los paneles apagados;
  - un `script_model` por pieza que cambia: pantalla encendida, letrero alumbrado y las 39 cifras;
  - un clip por columna. Quita los dos de la Fase 1 que correspondian al portico viejo.
La altura sale del suelo jugable: hay que repetirlo si cambia 01_Suelo_Jugable.

Uso (con el .map cerrado en Radiant y Python de Blender):
  & $py tools\\entorno\\place_cartel_meta.py [--dry-run] [--map RUTA]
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

XY, YAW = (1372.0, -1532.0), 198.4       # centro entre columnas; YAW mira a los karts que llegan
COLUMN_Y, COLUMN_HALF, COLUMN_TOP = 139.0, 9.0, 180.0
OLD_BOX = (1310, 1435, -1685, -1385)     # portico viejo: el mismo hueco que `mesh_removes` en fase2_config.json
LAYER = '000_Global/13_Kartodromo'
MARK = '// === %s_AUTO_MONTECALO_CARTEL_META_%s ==='
TARGETS = {'mc_env_cartel_meta_leds': 'mc_meta_leds', 'mc_env_cartel_meta_foco': 'mc_meta_foco'}
_gid = [0]


def guid():
    _gid[0] += 1
    return '{CA7E%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


F2.guid = guid                           # GUID propios: los de la Fase 2 empiezan por F2E0


def to_world(p, z0):
    c, s = math.cos(math.radians(YAW)), math.sin(math.radians(YAW))
    return XY[0] + p[0] * c - p[1] * s, XY[1] + p[0] * s + p[1] * c, z0 + p[2]


def entity(kv):
    """La capa va como `layer "..."`, sin comillas en la clave."""
    return [re.sub(r'^"layer" ', 'layer ', s) for s in F2.ent([('layer', LAYER)] + kv)]


def place(pos):
    return [('origin', ' '.join(F2.fm(c) for c in pos)), ('angles', '0 %s 0' % F2.fm(YAW))]


def static(model, pos):
    return entity([('classname', 'misc_model'), ('model', model)] + place(pos) +
                  [('lightingstate%d' % i, '1') for i in range(1, 5)] + [('modelscale', '1'), ('static', '1')])


def dynamic(model, target, pos, extra=()):
    return entity([('classname', 'script_model'), ('model', model), ('targetname', target)] + list(extra) + place(pos) +
                  [('client_server', 'ServerSide'), ('modelscale', '1')])


def drop_old_clips(text):
    """Quita los clips de la Fase 1 de las columnas viejas: altos (hasta la viga) y dentro de OLD_BOX."""
    lines, out, i, gone = text.split('\n'), [], 0, 0
    while i < len(lines):
        if lines[i].startswith('// fase1_clip') and '(mc_barr_props_guardrails)' in lines[i]:
            j = i + 1
            while lines[j].strip() != '}':
                j += 1
            pts = [tuple(map(float, p)) for s in lines[i:j] for p in re.findall(r'\( (\S+) (\S+) (\S+) \)', s)]
            x0, x1, y0, y1 = OLD_BOX
            if all(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in pts) and max(p[2] for p in pts) - min(p[2] for p in pts) > 150:
                gone += 1
                i = j + 1
                continue
        out.append(lines[i])
        i += 1
    return '\n'.join(out), gone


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
        sys.exit('[CARTEL META] No encuentro la capa %s en la cabecera del .map.' % LAYER)
    text, gone = drop_old_clips(text)

    grid = ZL.Grid(text)
    feet = [to_world((0, s * COLUMN_Y, 0), 0)[:2] for s in (-1, 1)]
    zs = [grid.ground.z(*p) for p in feet + [XY]]
    if None in zs:
        sys.exit('[CARTEL META] Una columna cae fuera del suelo jugable: %s' % (feet,))
    z0 = max(zs)                         # las columnas bajan 24 u. mas; asi se respeta la altura libre
    print('[CARTEL META] suelo en columnas y centro: %s; clips viejos quitados: %d' % (['%.1f' % z for z in zs], gone))

    world = [MARK % ('BEGIN', 'WORLD')]
    c, s = math.cos(math.radians(YAW)) * COLUMN_HALF, math.sin(math.radians(YAW)) * COLUMN_HALF
    for (x, y), z in zip(feet, zs):
        world += F2.brush(F2.oriented_box((x - c, y - s), (x + c, y + s), COLUMN_HALF, z - 16, z0 + COLUMN_TOP), 'clip', layer=LAYER,
                          comment='cartel de meta clip columna')
    world.append(MARK % ('END', 'WORLD'))

    with open(os.path.join(HERE, 'cartel_meta_piezas.json'), encoding='utf-8') as fh:
        parts = json.load(fh)
    ents = [MARK % ('BEGIN', 'ENTS')]
    for m in ('mc_env_cartel_meta', 'mc_env_cartel_meta_paneles'):
        ents += static(m, to_world((0, 0, 0), z0))
    for m, pos in parts['encendidas'].items():
        ents += dynamic(m, TARGETS[m], to_world(pos, z0))
    for d in parts['cifras']:
        # BO3 no soporta script_count: fila y orden van juntos en script_int (fila * 10 + orden)
        ents += dynamic(d['modelo'] + '8', 'mc_meta_cifra', to_world(d['pos'], z0),
                        [('script_noteworthy', d['campo']), ('script_int', d['fila'] * 10 + d['orden'])])
    ents.append(MARK % ('END', 'ENTS'))

    doc = F2.MapDoc(text)
    end = doc.find(F2.G_WORLD)[1]
    doc.lines[end:end] = world
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += ents + ['']
    out = doc.text()
    rep, _, _, ok = ZL.analyse(ZL.Grid(out))
    print('[CARTEL META] ' + rep[0])
    if not ok:
        sys.exit('\n'.join(rep) + '\n[CARTEL META] No escribo el .map.')
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(out.replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
