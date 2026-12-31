"""Coloca luces PRIMARY_OMNI calibradas y FX de parpadeo en todos los bidones, karts ardiendo y la hoguera SO.

Detecta automaticamente las fuentes de fuego reales en el `.map` (ignorando la gran pira del Paddock,
que ya tiene `mc_light_tyre_pyre`):
  - Bidones ardiendo: `montecalo_ambient_fx` / `kart_engine_fire` a > 40 u. de cualquier `tyre_fire` (7).
  - Karts ardiendo: `kart_engine_fx` / `fire` (3).
  - Hoguera SO: `montecalo_ambient_fx` / `tyre_fire` (1).

Para cada fuente:
  - Emite una entidad `light` `PRIMARY_OMNI` calibrada para `zm_factory` (siempre encendida,
    `lightingstate1..4 = 1`, `falloffdistance = 12`, `bulbRadius = 0.01`, `spawnflags = 66`,
    `shadowUpdate = Never`, `cut_on = 6`, sin `culling_*`).
  - Si no existe ya un `script_struct` `barrel_fire_light` a < 30 u., emite uno en la capa
    `000_Global/14_Ambientacion` para que `_zm_montecalo_fx.csc` reproduzca el parpadeo dinamico.

Bloque idempotente: BEGIN/END_AUTO_MONTECALO_FIRE_LIGHTS.

Uso (con el .map cerrado en Radiant):
  uv run --offline --with numpy python tools/entorno/place_fire_lights.py [--dry-run] [--no-backup] [--map RUTA]
"""
import argparse
import datetime
import math
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')

LAYER_LIGHT = '000_Global/07_Iluminacion'
LAYER_FX = '000_Global/14_Ambientacion'

B_MARK = '// === BEGIN_AUTO_MONTECALO_FIRE_LIGHTS ==='
E_MARK = '// === END_AUTO_MONTECALO_FIRE_LIGHTS ==='


def fm(v):
    s = ('%.2f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def parse_entities(text):
    """Parsea entidades de primer nivel contando solo llaves en linea propia."""
    ents = []
    cur = None
    depth = 0
    for line in text.splitlines():
        s = line.strip()
        if s == '{':
            if depth == 0:
                cur = []
            depth += 1
        elif s == '}':
            depth -= 1
            if depth == 0 and cur is not None:
                ents.append(cur)
                cur = None
        elif depth == 1 and cur is not None:
            m = re.match(r'^"([^"]+)"\s+"([^"]*)"$', s)
            if m:
                cur.append((m.group(1), m.group(2)))
    return [dict(kv) for kv in ents]


def dist_xy(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def format_entity(ent_num, guid, layer, kv_pairs):
    lines = [f'// entity {ent_num}', '{', f'guid "{guid}"', f'layer "{layer}"']
    for k, v in kv_pairs:
        lines.append(f'"{k}" "{v}"')
    lines.append('}')
    return lines


def make_fire_light(name, origin, color, stops, radius):
    x, y, z = origin
    return [
        ('classname', 'light'),
        ('PRIMARY_NOSHADOWMAP', '0'),
        ('_color', color),
        ('animmode', 'loop'),
        ('animscale', '1'),
        ('bulbRadius', '0.01'),
        ('cut_on', '6'),
        ('def', 'white_light'),
        ('def_tile', '1 1'),
        ('dirSpan', '100 100 100'),
        ('exploderFade', '1'),
        ('name', name),
        ('origin', f'{fm(x)} {fm(y)} {fm(z)}'),
        ('radius', str(radius)),
        ('shadowUpdate', 'Never'),
        ('stops', str(stops)),
        ('ENABLE_FALLOFF', '1'),
        ('PRIMARY_TYPE', 'PRIMARY_OMNI'),
        ('client_server', 'ClientSide'),
        ('excludeDedicated', 'Off'),
        ('falloffdistance', '12'),
        ('lightingstate1', '1'),
        ('lightingstate2', '1'),
        ('lightingstate3', '1'),
        ('lightingstate4', '1'),
        ('penumbraRadius', '2.0'),
        ('shadowmapScale', '1'),
        ('volumetricSampleCount', '1'),
        ('spawnflags', '66'),
    ]


def main():
    ap = argparse.ArgumentParser(description='Anade luces de fuego y parpadeo a bidones, karts y hoguera SO.')
    ap.add_argument('--dry-run', action='store_true', help='No escribe archivos; solo informa.')
    ap.add_argument('--no-backup', action='store_true', help='No guarda copia previa del .map.')
    ap.add_argument('--map', dest='map_path', default=MAP_DEFAULT, help='Ruta al .map a actualizar.')
    args = ap.parse_args()

    raw = open(args.map_path, 'r', encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    # Retirar bloque previo antes de detectar entidades para idempotencia 100%
    text = re.sub(r'\n?' + re.escape(B_MARK) + r'.*?' + re.escape(E_MARK) + r'\n?', '\n', text, flags=re.S)

    assert f'"{LAYER_LIGHT}" flags' in text, f'Capa ausente en cabecera del .map: {LAYER_LIGHT}'
    assert f'"{LAYER_FX}" flags' in text, f'Capa ausente en cabecera del .map: {LAYER_FX}'

    ents = parse_entities(text)

    existing_flicker = []
    bonfires = []
    barrels_raw = []
    karts = []

    for kv in ents:
        orig_s = kv.get('origin')
        if not orig_s:
            continue
        parts = orig_s.split()
        if len(parts) < 3:
            continue
        pos = (float(parts[0]), float(parts[1]), float(parts[2]))
        tn = kv.get('targetname', '')
        ss = kv.get('script_string', '')

        if tn == 'montecalo_ambient_fx' and ss == 'barrel_fire_light':
            existing_flicker.append(pos)
        elif tn == 'montecalo_ambient_fx' and ss == 'tyre_fire':
            bonfires.append(pos)
        elif tn == 'montecalo_ambient_fx' and ss == 'kart_engine_fire':
            barrels_raw.append(pos)
        elif tn == 'kart_engine_fx' and ss == 'fire':
            karts.append(pos)

    barrels = [p for p in barrels_raw if all(dist_xy(p, b) > 40.0 for b in bonfires)]

    print(f'[DETECT] bidones ardiendo: {len(barrels)} | karts ardiendo: {len(karts)} | hogueras SO: {len(bonfires)} | flicker existente: {len(existing_flicker)}')

    gid_n = 0

    def next_guid():
        nonlocal gid_n
        gid_n += 1
        return '{F4F1%04X-F5B1-11F1-9084-50BBB5EE4073}' % gid_n

    last_ent = max(int(m) for m in re.findall(r'^// entity (\d+)$', text, flags=re.M))
    lines = [B_MARK]
    n_lights = 0
    n_flicker = 0

    def maybe_add_flicker(pos):
        nonlocal last_ent, n_flicker
        if any(dist_xy(pos, f) < 30.0 for f in existing_flicker):
            return
        last_ent += 1
        fx_pos = (pos[0], pos[1], pos[2] + 13.0)
        lines.extend(format_entity(last_ent, next_guid(), LAYER_FX, [
            ('classname', 'script_struct'),
            ('targetname', 'montecalo_ambient_fx'),
            ('script_string', 'barrel_fire_light'),
            ('origin', f'{fm(fx_pos[0])} {fm(fx_pos[1])} {fm(fx_pos[2])}'),
            ('angles', '0 0 0'),
        ]))
        existing_flicker.append(fx_pos)
        n_flicker += 1

    # 1) Bidones ardiendo
    for i, pos in enumerate(barrels, 1):
        name = f'mc_fire_barrel_{i}'
        lpos = (pos[0], pos[1], pos[2] + 16.0)
        last_ent += 1
        lines.extend(format_entity(last_ent, next_guid(), LAYER_LIGHT,
                                   make_fire_light(name, lpos, '1.0 0.48 0.14', '8.5', 260)))
        n_lights += 1
        maybe_add_flicker(pos)
        print(f'  [BARREL]  {name:18s} pos=({fm(lpos[0])}, {fm(lpos[1])}, {fm(lpos[2])})')

    # 2) Karts ardiendo
    for i, pos in enumerate(karts, 1):
        name = f'mc_fire_kart_{i}'
        lpos = (pos[0], pos[1], pos[2] + 16.0)
        last_ent += 1
        lines.extend(format_entity(last_ent, next_guid(), LAYER_LIGHT,
                                   make_fire_light(name, lpos, '1.0 0.46 0.12', '8.4', 230)))
        n_lights += 1
        maybe_add_flicker(pos)
        print(f'  [KART]    {name:18s} pos=({fm(lpos[0])}, {fm(lpos[1])}, {fm(lpos[2])})')

    # 3) Hoguera SO
    for i, pos in enumerate(bonfires, 1):
        name = f'mc_fire_bonfire_{i}'
        lpos = (pos[0], pos[1], pos[2] + 30.0)
        last_ent += 1
        lines.extend(format_entity(last_ent, next_guid(), LAYER_LIGHT,
                                   make_fire_light(name, lpos, '1.0 0.44 0.12', '8.7', 300)))
        n_lights += 1
        maybe_add_flicker(pos)
        print(f'  [BONFIRE] {name:18s} pos=({fm(lpos[0])}, {fm(lpos[1])}, {fm(lpos[2])})')

    lines.append(E_MARK)
    block = '\n'.join(lines)

    bad_guids = [g for g in re.findall(r'guid "\{([^}]+)\}"', block) if not re.fullmatch(r'[0-9A-Fa-f-]+', g)]
    assert not bad_guids, f'GUIDs no hexadecimales: {bad_guids}'

    print(f'[SUMMARY] {n_lights} luces PRIMARY_OMNI ({len(barrels)} bidones, {len(karts)} karts, {len(bonfires)} hogueras) + {n_flicker} structs barrel_fire_light nuevos')

    if args.dry_run:
        print('--dry-run: no se escribe ningun archivo')
        return

    if not text.endswith('\n'):
        text += '\n'
    text += block + '\n'

    if not args.no_backup:
        bdir = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups')
        os.makedirs(bdir, exist_ok=True)
        bk = os.path.join(bdir, 'zm_montecalo_pre_fire_lights_%s.map' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(args.map_path, bk)
        print(f'[BACKUP] {bk}')

    open(args.map_path, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print(f'[MAP] actualizado {args.map_path}')


if __name__ == '__main__':
    main()
