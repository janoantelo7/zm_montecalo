"""
place_perk_nooks.py  (Fase 2 - perks integradas en vallas y lonas)
==================================================================
Coloca las perks con "nook" en `fase2_config.json` con la espalda contra un muro
VISIBLE (valla de madera o lona de la carpa) y, si "booth" es true, construye
alrededor una caseta de madera con fondo, laterales y techo, para que nunca se vea
la trasera de la maquina. Es la misma idea que el nicho de Quick Revive en el Bar.

Las cotas se miden sobre la malla visible, no sobre los clips: los clips de las
barreras son mas anchos que la valla y dejaban las maquinas a 1-3 m de ella.

"nook":
  anchor  punto (x, y) de la linea del muro donde se centra la maquina
  face    direccion (grados) hacia la que mira la maquina, perpendicular al muro
  wall    distancia de "anchor" a la cara visible del muro que da a la maquina
  step    altura de la tarima sobre el suelo (tapa el bordillo que hay junto a la valla)
  booth   true = caseta completa; false = solo tarima (el muro ya tapa la espalda)

Las entradas "new_*" de "perks" que aun no estan en el .map las crea este script: con
"prefab", un misc_prefab (maquina de chicles); con "model" y "entity", una entidad con esas
claves: el script_struct "zm_perk_machine" que lee zm_perks::perk_machine_spawn_init (Mule
Kick) o un script_model (Wunderfizz, que no tiene prefab en las Mod Tools). "clip" [ancho,
fondo atras, fondo delante, alto] anade una colision; las de Treyarch ya traen la suya.

Solo toca "origin"/"angles" de esas perks y sus propios bloques (PERK_NOOKS en el
worldspawn y PERK_NOOKS_ENTS al final), asi que se puede repetir sin regenerar la Fase 2
ni las luces. Repetirlo despues de gen_fase2.py o si se mueve la valla.

Uso (el repo vive en <BO3_ROOT>/usermaps/zm_montecalo):
  uv run --with numpy python tools\\fase2\\place_perk_nooks.py [--dry-run]
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase1'))
from mapground import Ground  # noqa: E402

MAP_PATH = os.path.abspath(os.path.join(REPO, '..', '..', 'map_source', 'zm', 'zm_montecalo.map'))
LAYER = '000_Global/06_Fase2_Zonas'
BEGIN = '// === BEGIN_AUTO_MONTECALO_PERK_NOOKS ==='
END = '// === END_AUTO_MONTECALO_PERK_NOOKS ==='
ENTS_BEGIN = '// === BEGIN_AUTO_MONTECALO_PERK_NOOKS_ENTS ==='
ENTS_END = '// === END_AUTO_MONTECALO_PERK_NOOKS_ENTS ==='
SEALS_END = '// === END_AUTO_MONTECALO_FASE2_SEALS ==='

# Medidas tomadas del nicho de Quick Revive, donde la maquina encaja: origen a 27 u. del fondo
BACK = 27.0
PANEL = 4.0
HALF_IN = 42.0      # media anchura interior (el nicho del Bar tiene 38)
POST = 6.0
ROOF_Z = 130.0      # el dintel baja hasta 127; colisiones: Speed Cola 124 u., Juggernog 120, Stamin-Up 108
FLOOR_FRONT = 30.0  # la tarima acaba a ras del frontal de la maquina

WOOD = 'core_wood_dark'
ROOF = 't7_metal_corrugated_rust'
FLOOR = 't7_metal_diamond_plate_worn'
RED = 't7_acrylic_red_flake'
TEX = '64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'


def fm(v):
    return ('%.3f' % v).rstrip('0').rstrip('.')


class Frame:
    """Ejes locales: u a lo largo del muro, v desde el muro hacia el jugador."""

    def __init__(self, nook):
        r = math.radians(nook['face'])
        self.ax, self.ay = nook['anchor']
        self.n = (math.cos(r), math.sin(r))
        self.u = (self.n[1], -self.n[0])

    def xy(self, u, v):
        return (self.ax + self.u[0] * u + self.n[0] * v, self.ay + self.u[1] * u + self.n[1] * v)


def layout(nook, ground):
    """(frame, v del origen de la maquina, cota de la tarima, suelo mas bajo)."""
    f = Frame(nook)
    v0 = nook['wall'] + (PANEL if nook['booth'] else 0.0) + BACK
    half = HALF_IN + POST
    zs = [ground.z(*f.xy(u, v)) for u in (-half, 0, half) for v in (nook['wall'], v0, v0 + FLOOR_FRONT)]
    if None in zs:
        raise RuntimeError('perk fuera del suelo jugable: %s' % nook)
    return f, v0, max(zs) + max(nook['step'], 1.0), min(zs)


def machine_pose(nook, ground):
    f, v0, z, _ = layout(nook, ground)
    x, y = f.xy(0, v0)
    return round(x, 2), round(y, 2), round(z, 2), round((nook['face'] + 90) % 360, 2)


class Brushes:
    def __init__(self):
        self.lines = []
        self.count = 0

    def box(self, f, u0, u1, v0, v1, z0, z1, mat, z1_back=None):
        """Caja en ejes locales. z1_back = cota superior en v0 (techo inclinado)."""
        zb = z1 if z1_back is None else z1_back
        q = [f.xy(u0, v0), f.xy(u1, v0), f.xy(u1, v1), f.xy(u0, v1)]
        top = [zb, zb, z1, z1]
        cx, cy = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
        area = sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4))
        if area < 0:
            q.reverse(); top.reverse()
        cen = (cx, cy, (z0 + (z1 + zb) / 2) / 2)
        faces = [[(q[i][0], q[i][1], z0) for i in range(3)], [(q[i][0], q[i][1], top[i]) for i in range(3)]]
        for i in range(4):
            a, b = q[i], q[(i + 1) % 4]
            faces.append([(a[0], a[1], z0), (a[0], a[1], top[i]), (b[0], b[1], z0)])
        self.count += 1
        out = ['{', ' guid "{F2E9%04X-F5B1-11F1-9084-50BBB5EE4073}"' % self.count, ' layer "%s"' % LAYER] + ([] if mat == 'clip' else ['  contents detail;'])
        for p1, p2, p3 in faces:
            a = [p2[k] - p1[k] for k in range(3)]; b = [p3[k] - p1[k] for k in range(3)]
            n = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
            if sum(n[k] * (cen[k] - p1[k]) for k in range(3)) < 0:      # normales hacia dentro, como el resto del .map
                p2, p3 = p3, p2
            out.append(' ' + ' '.join('( %s )' % ' '.join(fm(c) for c in p) for p in (p1, p2, p3)) + ' %s %s' % (mat, TEX))
        self.lines += out + ['}']


def build_nook(br, nook, ground):
    f, v0, z, low = layout(nook, ground)
    base = low - 8.0
    if not nook['booth']:
        br.box(f, -HALF_IN, HALF_IN, nook['wall'], v0 + FLOOR_FRONT, base, z, FLOOR)
        return
    w = nook['wall']; back = w + PANEL; out = HALF_IN + POST; front = v0 + 2.0
    br.box(f, -HALF_IN, HALF_IN, back, v0 + FLOOR_FRONT, base, z, FLOOR)
    # fondo: panel continuo y tablones por fuera de altura irregular, como la valla
    br.box(f, -out, out, back - 2.0, back, base, z + ROOF_Z, WOOD)
    n = 7; step = 2 * out / n
    for k in range(n):
        br.box(f, -out + k * step, -out + (k + 1) * step, w, back - 2.0, base,
               z + ROOF_Z - (4, 9, 2, 7, 3, 10, 5)[k], WOOD)
    for s in (-1, 1):
        a, b = sorted((s * HALF_IN, s * out))
        br.box(f, a, b, front - POST, front, base, z + ROOF_Z, WOOD)                            # poste
        a, b = sorted((s * (HALF_IN + 2), s * (out - 1)))
        br.box(f, a, b, back, front - POST, base, z + ROOF_Z, WOOD)                             # lateral
    br.box(f, -out, out, front, front + 2.0, z + ROOF_Z - 3, z + ROOF_Z + 2, RED)               # dintel rojo, como en el Bar
    br.box(f, -out - 5, out + 5, w - 2.0, front + 10.0, z + ROOF_Z, z + ROOF_Z + 7, ROOF, z1_back=z + ROOF_Z + 2)


def set_pose(lines, start, end, pose):
    x, y, z, yaw = pose
    for key, val in (('origin', '%s %s %s' % (fm(x), fm(y), fm(z))), ('angles', '0 %s 0' % fm(yaw))):
        hits = [i for i in range(start, end) if lines[i].startswith('"%s" ' % key)]
        if len(hits) != 1:
            raise RuntimeError('esperaba un "%s" en la entidad de la linea %d' % (key, start + 1))
        lines[hits[0]] = '"%s" "%s"' % (key, val)


def machine_key(guid, perk):
    if guid.startswith('new_'):
        return '"model" "%s"' % (perk.get('prefab') or perk['model'])
    return 'guid "%s"' % guid


def new_machine(n, perk, pose):
    """Entidad de una maquina "new_*" que no esta en el .map."""
    x, y, z, yaw = pose
    kv = [('origin', '%s %s %s' % (fm(x), fm(y), fm(z))), ('angles', '0 %s 0' % fm(yaw))]
    if 'prefab' in perk:
        kv = [('classname', 'misc_prefab'), ('model', perk['prefab'])] + kv
    else:
        kv = list(perk['entity'].items()) + [('model', perk['model'])] + kv
    return ['{', 'guid "{F2EA%04X-F5B1-11F1-9084-50BBB5EE4073}"' % n, 'layer "%s"' % LAYER] + ['"%s" "%s"' % p for p in kv] + ['}']


def find_machine(lines, guid, perk):
    """Rango de lineas de la entidad: por GUID, o por prefab si la crea gen_fase2.py."""
    key = machine_key(guid, perk)
    hits = [i for i, l in enumerate(lines) if l == key]
    if len(hits) != 1:
        raise RuntimeError('%s: esperaba 1 entidad y hay %d' % (perk['name'], len(hits)))
    a = b = hits[0]
    while lines[a].strip() != '{':
        a -= 1
    while lines[b].strip() != '}':
        b += 1
    return a, b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=MAP_PATH, help='ruta del .map (por defecto, el de BO3_ROOT)')
    args = ap.parse_args()
    with open(os.path.join(HERE, 'fase2_config.json'), encoding='utf-8-sig') as fh:
        perks = json.load(fh)['perks']
    with open(args.map, 'r', encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    text = re.sub(re.escape(ENTS_BEGIN) + r'.*?' + re.escape(ENTS_END) + r'\n?', '', text, flags=re.S)
    # el bloque de brushes se queda donde estaba, para no ensuciar el diff
    text = re.sub(re.escape(BEGIN) + r'.*?' + re.escape(END) + r'\n', BEGIN + '\n', text, flags=re.S)
    ground = Ground(text)
    lines = text.split('\n')

    br = Brushes()
    ents = []
    for guid, p in perks.items():
        if 'nook' not in p:
            continue
        pose = machine_pose(p['nook'], ground)
        if guid.startswith('new_') and machine_key(guid, p) not in lines:
            ents += new_machine(int(ents.count('{')) + 1, p, pose)
        else:
            a, b = find_machine(lines, guid, p)
            set_pose(lines, a, b, pose)
        build_nook(br, p['nook'], ground)
        if 'clip' in p:
            f, v0, z, _ = layout(p['nook'], ground)
            w, back, front, h = p['clip']
            br.box(f, -w / 2, w / 2, v0 - back, v0 + front, z, z + h, 'clip')
        print('[PERKS] %s -> %s (%s, %s, %s) yaw %s' % ((p['name'], p['zone']) + tuple(fm(v) for v in pose)))
    if BEGIN in lines:
        at = lines.index(BEGIN)
        lines[at:at + 1] = [BEGIN] + br.lines + [END]
    else:
        at = lines.index(SEALS_END) + 1
        lines[at:at] = [BEGIN] + br.lines + [END]
    if ents:
        while lines and lines[-1] == '':
            lines.pop()
        lines += [ENTS_BEGIN] + ents + [ENTS_END, '']
    print('[PERKS] %d brushes de casetas y tarimas' % br.count)
    if not args.dry_run:
        with open(args.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write('\n'.join(lines).replace('\n', nl))
        print('[MAP] actualizado: %s' % args.map)


if __name__ == '__main__':
    main()
