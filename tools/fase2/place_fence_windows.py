"""
place_fence_windows.py  (entradas de zombis integradas en la valla sur, 24-dic-2026)
====================================================================================
Las 3 ventanas reparables estaban en el plano del guardarrail azul, unas 20 u. por delante de la
valla de madera, y parecian puertas sueltas. Ahora van en el plano de la valla: cada barricada de
`cuts` en fase2_config.json tiene `fence_shift` (cuanto se mueve hacia fuera desde su sitio antiguo).

El marco que se ve es el modelo `mc_env_fence_window` (lo genera y coloca tools/entorno/gen_fence_wood.py).
Este script solo pone lo demas, y SOLO toca esas lineas del .map (gen_fase2.py reordena el archivo entero):
  - los 4 brushes de cada marco (postes, alfeizar y dintel), ahora `clip`, detras del modelo;
  - el prefab `barricade_reciever_wood.map` de cada ventana (tablones que se rompen y se reparan);
  - el riser exterior de cada ventana, que se mueve lo mismo que ella;
  - las ventanas de `cuts` que aun no esten en el .map (25-dic-2026: 8 nuevas en la recta y la curva);
  - quita los risers del suelo de las zonas con 0 en `spawners`.
Cada ventana lleva su propio `script_string`, igual en el prefab y en su riser: el juego manda al zombi a la
PRIMERA ventana con ese nombre, asi que con un nombre compartido solo se usa una.
Orden al anadir ventanas: gen_fence_wood.py, gen_fence_low.py (barrera azul y clips) y este script.
gen_fase2.py usa estas mismas funciones, asi que si se vuelve a lanzar sale igual. Se puede repetir.

Sistema local de la ventana = el del prefab: +X a lo largo de la valla, +Y hacia fuera, z=0 en el suelo.
El prefab espera la pared en y 4..12 (los tablones se clavan en y 13..19).

Uso (con el .map cerrado en Radiant y Python de Blender):
  & $py tools\\fase2\\place_fence_windows.py [--dry-run] [--map RUTA]
"""
import os, sys, re, math, uuid, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
PREFAB = '_prefabs/zm/zm_core/barricade_reciever_wood.map'
WALL_Y = 8.0            # centro de la pared en el sistema del prefab
OPEN_HALF = 40.0        # medio hueco entre postes
POST_OUT = 52.0         # cara exterior de los postes
SILL_H = 34.0           # alto del alfeizar
LINTEL_Z = 98.0         # cara inferior del dintel
CLIP_TOP = 180.0        # como los clips de la valla de al lado
RISER_DIST = 90.0


def pose(c):
    """(x, y, yaw) del prefab de una barricada de `cuts`."""
    mx, my = (c['a'][0] + c['b'][0]) / 2.0, (c['a'][1] + c['b'][1]) / 2.0
    yaw = float(c['yaw'])
    r = math.radians(yaw)
    d = float(c.get('fence_shift', 0.0))
    return mx - math.sin(r) * d, my + math.cos(r) * d, yaw


def to_world(p, lx, ly):
    x, y, yaw = p
    r = math.radians(yaw)
    return x + math.cos(r) * lx - math.sin(r) * ly, y + math.sin(r) * lx + math.cos(r) * ly


def frame_parts():
    """(nombre, x0, x1, z0, z1) de los 4 clips del marco. Se solapan 2 u. con los postes."""
    s = OPEN_HALF + 2.0
    return (('poste_izq', OPEN_HALF, POST_OUT, -16.0, CLIP_TOP),
            ('poste_der', -POST_OUT, -OPEN_HALF, -16.0, CLIP_TOP),
            ('alfeizar', -s, s, -16.0, SILL_H),
            ('dintel', -s, s, LINTEL_Z, CLIP_TOP))


def frame_boxes(c, mz):
    """[(nombre, punto a, punto b, z0, z1)] en el mundo, para oriented_box(a, b, 5, z0, z1)."""
    p = pose(c)
    return [(n, to_world(p, x0, WALL_Y), to_world(p, x1, WALL_Y), mz + z0, mz + z1)
            for n, x0, x1, z0, z1 in frame_parts()]


def new_guid(key):
    return '{%s}' % str(uuid.uuid5(uuid.NAMESPACE_DNS, 'zm_montecalo.' + key)).upper()


def riser(c):
    p = pose(c)
    return to_world(p, 0.0, RISER_DIST)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map')
    a = ap.parse_args()
    import gen_fase2 as F2
    path = a.map or F2.ZL.MAP_PATH
    raw = open(path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    grid = F2.ZL.Grid(text)
    wins = [c for c in F2.CFG['cuts'] if c['kind'] == 'barricade']

    def sub1(pattern, repl, what, flags=0):
        nonlocal text
        text, n = re.subn(pattern, repl, text, flags=flags)
        if n != 1:
            sys.exit('[VENTANAS] esperaba 1 "%s" en el .map y hay %d; no escribo nada' % (what, n))

    # ventanas nuevas: se crean al lado de las que ya hay, para no mover nada mas del archivo
    fm = F2.fm
    pair = re.compile(r'("classname" "misc_prefab"\n"model" "%s"\n"origin" ")[^"]*("\n"angles" ")[^"]*("\n"script_string" ")[^"]*("\n.*?"classname" "script_struct"\n"origin" ")[^"]*("\n"angles" ")[^"]*("\n"script_noteworthy" "riser_location"\n"script_string" ")[^"]*("\n"targetname" ")[^"]*("\n"_color" "0 1 0"\n\})'
                      % re.escape(PREFAB), re.S)
    for i, c in enumerate(wins):
        if '// fase2_barricade_%s_poste_izq\n' % c['label'] in text:
            continue
        if i == 0:
            sys.exit('[VENTANAS] el .map no tiene ninguna ventana: lanza gen_fase2.py')
        x, y, _ = pose(c)
        lines = []
        for name, qa, qb, z0, z1 in frame_boxes(c, F2.zgr(grid, x, y)):
            tag = 'fase2_barricade_%s_%s' % (c['label'], name)
            br = F2.brush(F2.oriented_box(qa, qb, 5, z0, z1), 'clip', comment=tag)
            br = [re.sub(r'guid "[^"]*"', 'guid "%s"' % new_guid(tag), l) for l in br]
            br.insert(4, '  contents detail;')
            lines += br
        last = re.search(r'// fase2_barricade_%s_dintel\n\{.*?\n\}\n' % re.escape(wins[i - 1]['label']), text, re.S)
        text = text[:last.end()] + '\n'.join(lines) + '\n' + text[last.end():]
        prev = list(pair.finditer(text))[i - 1]
        ents = ['{', 'guid "%s"' % new_guid(c['label'] + '_prefab'), '"classname" "misc_prefab"', '"model" "%s"' % PREFAB,
                '"origin" "0 0 0"', '"angles" "0 0 0"', '"script_string" ""', '}',
                '{', 'guid "%s"' % new_guid(c['label'] + '_riser'), '"classname" "script_struct"', '"origin" "0 0 0"',
                '"angles" "0 0 0"', '"script_noteworthy" "riser_location"', '"script_string" ""', '"targetname" ""',
                '"_color" "0 1 0"', '}']
        text = text[:prev.end()] + '\n' + '\n'.join(ents) + text[prev.end():]

    # prefabs y risers: van por parejas, en el orden de `cuts`
    found = list(pair.finditer(text))
    if len(found) != len(wins):
        sys.exit('[VENTANAS] hay %d prefabs de ventana y %d barricadas en el config' % (len(found), len(wins)))
    if len(set(c['script_string'] for c in wins)) != len(wins):
        sys.exit('[VENTANAS] hay dos ventanas con el mismo script_string: el juego solo usaria la primera')
    for m, c in reversed(list(zip(found, wins))):
        x, y, yaw = pose(c)
        z = F2.zgr(grid, x, y)
        rx, ry = riser(c)
        vals = ['%s %s %s' % (fm(x), fm(y), fm(z)), '0 %s 0' % fm(yaw), c['script_string'],
                '%s %s %s' % (fm(rx), fm(ry), fm(F2.zgr(grid, rx, ry))), '0 %s 0' % fm((yaw - 90) % 360),
                c['script_string'], c['zone'] + '_spawners']
        new = ''.join(g + v for g, v in zip(m.groups(), vals + ['']))
        text = text[:m.start()] + new + text[m.end():]
        print('[VENTANAS] %s: ventana %s %s %s, riser %s %s' % (c['label'], fm(x), fm(y), fm(z), fm(rx), fm(ry)))

    # zonas sin zombis del suelo (`spawners` = [0, perros]): fuera sus risers find_flesh
    for zone, (n, _) in sorted(F2.CFG['spawners'].items()):
        if n == 0:
            text, k = re.subn(r'\{\nguid "[^"]*"\n"classname" "script_struct"\n"origin" "[^"]*"\n"angles" "[^"]*"\n'
                              r'"script_noteworthy" "riser_location"\n"script_string" "find_flesh"\n'
                              r'"targetname" "%s_spawners"\n"_color" "1 0 0"\n\}\n' % re.escape(zone), '', text)
            print('[VENTANAS] %s: quito %d salidas del suelo' % (zone, k))

    for c in wins:
        x, y, _ = pose(c)
        for name, qa, qb, z0, z1 in frame_boxes(c, F2.zgr(grid, x, y)):
            tag = '// fase2_barricade_%s_%s' % (c['label'], name)
            body = [l for l in F2.brush(F2.oriented_box(qa, qb, 5, z0, z1), 'clip') if l.startswith(' (')]
            sub1(r'(%s\n\{\n guid [^\n]*\n layer [^\n]*\n  contents detail;\n)(?: \([^\n]*\n)+(\})' % re.escape(tag),
                 lambda m, b=body: m.group(1) + '\n'.join(b) + '\n' + m.group(2), tag)
    if a.dry_run:
        print('dry-run: no escribo nada')
        return
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print('[MAP] actualizado: %s' % path)


if __name__ == '__main__':
    main()
