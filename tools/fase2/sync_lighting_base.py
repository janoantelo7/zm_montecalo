"""sync_lighting_base.py - sincroniza el volume_sun principal y valida todos los volume_sun del .map.

Idempotente:
  - Actualiza solo las claves y el brush del volume_sun principal (entidad base del circuito)
    a la caja sin solape [-2950..4000, -6400..750, -350..1100], grid_density=32,
    shadowSplitDistance=1500, ssi/ssi1..4=zm_factory y target=mc_sun_probe_circuito.
  - Mantiene el bloque BEGIN/END_AUTO_MONTECALO_SUN_BASE con el info_null del circuito
    en espacio abierto (250, -1450, 320).
  - Valida que ningun par de volume_sun se solape, que todos tengan 6 caras alineadas a ejes,
    grid_density en [4, 64], ssi/ssi1..4=zm_factory y target -> info_null dentro del volumen.

Uso:
  python tools/fase2/sync_lighting_base.py [--map RUTA] [--check-only]
"""
import argparse
import json
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
DEFAULT_MAP = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')

# zm_factory, o la copia con mas luna que hace gen_luna.py
with open(os.path.join(HERE, 'fase2_config.json'), encoding='utf-8-sig') as _fh:
    SSI = json.load(_fh)['lighting'].get('ssi', 'zm_factory')

MAIN_SUN_GUID = '{AEEA1C4F-3791-49C1-A92D-E270FB72CC94}'
MAIN_SUN_BRUSH_GUID = '{576B341E-3B10-4667-8DF7-1AF27BBC9778}'
GIANT_PROBE_GUID = '{DFF2674E-2853-4ED2-BECD-BEEEC244455E}'
LEGACY_PUDDLE_PROBE_GUIDS = {
    '{D33C0001-0001-11F1-9084-50BBB5EE4073}',
    '{D33C0001-0002-11F1-9084-50BBB5EE4073}',
    '{D33C0001-0003-11F1-9084-50BBB5EE4073}',
    '{D33C0001-0004-11F1-9084-50BBB5EE4073}',
}
TECH_LAYER = '000_Global/08_Volumenes_Tecnicos'

CIRCUIT_PLAYABLE_XY = (-2672.0, 2944.0, -2432.0, 448.0)
REQUIRED_INTERIOR_PROBES = (
    'mc_probe_bar_salon',
    'mc_probe_bar_bano',
    'mc_probe_box_west',
    'mc_probe_box_east',
)

# Respaldo reversible de la sonda gigante original por si -ledSilent volviera a dar Invalid Setup
GIANT_PROBE_BACKUP = """// entity backup (giant circuit probe)
{
guid "{DFF2674E-2853-4ED2-BECD-BEEEC244455E}"
layer "000_Global/08_Volumenes_Tecnicos"
"classname" "reflection_probe"
"ao_power" "1"
"ao_range" "16"
"ao_strength_double_sided" "0.2"
"exploderFade" "1"
"origin" "150 -1000 300"
"radius" "2950"
"resolution" "3x"
"adaptive_quality_boost" "Off"
"ao_strength" "1"
"blend_maxs" "64 64 64"
"blend_mins" "64 64 64"
"box" "1"
"client_server" "ClientSide"
"debugColor" "0.2 0.8 0.9"
"grid_density" "0"
"high_detail" "1"
"in_play_space" "1"
"inpaint_occluded_rays" "1"
"name" "probe"
"placement_offset" "72"
"size_max" "2950 1550 600"
"size_min" "2950 1550 450"
}"""

MAIN_SUN_BOX = (-2950, 4000, -6400, 750, -350, 1100)
MAIN_SUN_TARGET = 'mc_sun_probe_circuito'
MAIN_SUN_PROBE_ORIGIN = (250, -1450, 320)
MAIN_SUN_KEYS = {
    'ssi': SSI,
    'ssi1': SSI,
    'ssi2': SSI,
    'ssi3': SSI,
    'ssi4': SSI,
    'grid_density': '32',
    'shadowSplitDistance': '1500',
    'target': MAIN_SUN_TARGET,
}

BEGIN_MARK = '// === BEGIN_AUTO_MONTECALO_SUN_BASE ==='
END_MARK = '// === END_AUTO_MONTECALO_SUN_BASE ==='


def _guid(key):
    return '{%s}' % str(uuid.uuid5(uuid.NAMESPACE_URL, 'zm_montecalo/lighting_base/' + key)).upper()


def _sun_brush_lines(x0, x1, y0, y1, z0, z1, brush_guid, layer):
    """Devuelve las lineas de un brush axis-aligned de 6 caras con normales salientes."""
    faces = [
        ((x1, y1, z0), (x0, y1, z0), (x0, y0, z0)),  # -Z
        ((x0, y0, z1), (x0, y1, z1), (x1, y1, z1)),  # +Z
        ((x0, y0, z1), (x1, y0, z1), (x1, y0, z0)),  # -Y
        ((x1, y0, z1), (x1, y1, z1), (x1, y1, z0)),  # +X
        ((x1, y1, z1), (x0, y1, z1), (x0, y1, z0)),  # +Y
        ((x0, y1, z1), (x0, y0, z1), (x0, y0, z0)),  # -X
    ]
    out = [
        '// brush 0',
        '{',
        f' guid "{brush_guid}"',
        f' layer "{layer}"',
    ]
    for p0, p1, p2 in faces:
        out.append(
            f' ( {p0[0]} {p0[1]} {p0[2]} ) ( {p1[0]} {p1[1]} {p1[2]} ) ( {p2[0]} {p2[1]} {p2[2]} )'
            ' sun_volume 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'
        )
    out.append('}')
    return out


def _parse_entities(text):
    """Itera entidades de nivel superior contando solo llaves en linea propia."""
    lines = text.split('\n')
    depth = 0
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s == '{':
            if depth == 0:
                start = i
            depth += 1
        elif s == '}':
            depth -= 1
            if depth == 0 and start is not None:
                yield start, i, lines[start:i + 1]
                start = None


def _entity_kv_and_brushes(ent_lines):
    kv = {}
    guid = None
    brushes = []
    depth = 0
    cur_brush = None
    for line in ent_lines:
        s = line.strip()
        if s == '{':
            depth += 1
            if depth == 2:
                cur_brush = []
        elif s == '}':
            if depth == 2 and cur_brush is not None:
                brushes.append(cur_brush)
                cur_brush = None
            depth -= 1
        elif depth == 1:
            mg = re.match(r'^guid\s+"([^"]+)"$', s)
            if mg:
                guid = mg.group(1)
            else:
                mk = re.match(r'^"([^"]+)"\s+"([^"]*)"$', s)
                if mk:
                    kv[mk.group(1)] = mk.group(2)
        elif depth == 2 and cur_brush is not None:
            if s.startswith('('):
                cur_brush.append(s)
    return guid, kv, brushes


def _brush_bbox_and_axis_aligned(planes):
    """Comprueba que el brush tenga exactamente 6 caras alineadas a ejes y devuelve su bbox."""
    if len(planes) != 6:
        return None, f'tiene {len(planes)} caras (debe ser 6)'
    pts = []
    for pl in planes:
        tri = [tuple(map(float, m.groups())) for m in re.finditer(r'\(\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*\)', pl)]
        if len(tri) != 3:
            return None, 'plano mal formado'
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = tri
        # Al menos una coordenada constante en los 3 puntos -> plano alineado a un eje
        same = (abs(x0 - x1) < 1e-3 and abs(x0 - x2) < 1e-3) or \
               (abs(y0 - y1) < 1e-3 and abs(y0 - y2) < 1e-3) or \
               (abs(z0 - z1) < 1e-3 and abs(z0 - z2) < 1e-3)
        if not same:
            return None, 'plano inclinado (no alineado a ejes)'
        pts.extend(tri)
    xs, ys, zs = zip(*pts)
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)), None


def sync_main_sun(text, restore_giant_probe=False):
    """Actualiza el volume_sun principal, retira la sonda gigante legada y mantiene info_null."""
    # Quitar bloque anterior si existe
    text = re.sub(re.escape(BEGIN_MARK) + r'.*?' + re.escape(END_MARK) + r'\n?', '', text, flags=re.S)

    lines = text.split('\n')
    found = False
    removed_giant = False
    new_lines = []
    idx = 0
    for start, end, ent_lines in _parse_entities(text):
        guid, kv, _ = _entity_kv_and_brushes(ent_lines)
        if kv.get('classname') == 'reflection_probe' and guid in LEGACY_PUDDLE_PROBE_GUIDS:
            # Retirar las 4 sondas duplicadas de gen_road_puddles_fx.py sin tocar neumaticos tumbados
            cut = start
            if cut > idx and lines[cut - 1].strip().startswith('// entity'):
                cut -= 1
            new_lines.extend(lines[idx:cut])
            idx = end + 1
            continue
        if kv.get('classname') == 'reflection_probe' and guid == GIANT_PROBE_GUID and not restore_giant_probe:
            # Retirar la sonda gigante (5900x3100) que tapaba a la sonda global del volume_sun
            cut = start
            if cut > idx and lines[cut - 1].strip().startswith('// entity'):
                cut -= 1
            new_lines.extend(lines[idx:cut])
            idx = end + 1
            removed_giant = True
            continue
        if kv.get('classname') == 'volume_sun' and guid == MAIN_SUN_GUID:
            found = True
            new_lines.extend(lines[idx:start])
            # Reconstruir cabecera manteniendo el orden y actualizando MAIN_SUN_KEYS
            header = []
            seen = set()
            depth = 0
            for ln in ent_lines:
                s = ln.strip()
                if s == '{':
                    depth += 1
                    if depth == 1:
                        header.append(ln)
                    elif depth == 2:
                        break
                    continue
                if depth == 1:
                    if s.startswith('// brush'):
                        break
                    mk = re.match(r'^"([^"]+)"\s+"([^"]*)"$', s)
                    if mk:
                        k = mk.group(1)
                        if k in MAIN_SUN_KEYS:
                            if k not in seen:
                                header.append(f'"{k}" "{MAIN_SUN_KEYS[k]}"')
                                seen.add(k)
                        else:
                            header.append(ln)
                    else:
                        header.append(ln)
            for k, v in MAIN_SUN_KEYS.items():
                if k not in seen:
                    header.append(f'"{k}" "{v}"')
            brush = _sun_brush_lines(*MAIN_SUN_BOX, MAIN_SUN_BRUSH_GUID, TECH_LAYER)
            new_lines.extend(header + brush + ['}'])
            idx = end + 1
    if not found:
        raise RuntimeError(f'No se encontro el volume_sun principal con guid {MAIN_SUN_GUID}')
    new_lines.extend(lines[idx:])

    ox, oy, oz = MAIN_SUN_PROBE_ORIGIN
    extra_lines = [
        BEGIN_MARK,
        '// info_null sonda global del volume_sun principal (circuito)',
        '{',
        f'guid "{_guid(MAIN_SUN_TARGET)}"',
        f'layer "{TECH_LAYER}"',
        '"classname" "info_null"',
        f'"origin" "{ox} {oy} {oz}"',
        f'"targetname" "{MAIN_SUN_TARGET}"',
        '"_color" "0 0.5 0"',
        '}',
    ]
    if restore_giant_probe and GIANT_PROBE_GUID not in '\n'.join(new_lines):
        extra_lines.append(GIANT_PROBE_BACKUP)
    extra_lines.extend([END_MARK, ''])
    out = '\n'.join(new_lines)
    if not out.endswith('\n'):
        out += '\n'
    if removed_giant:
        print(f'[SUN_BASE] Retirada sonda gigante {GIANT_PROBE_GUID} (reversible con --restore-giant-probe)')
    return out + '\n'.join(extra_lines)


def validate_sun_volumes(text):
    """Valida todos los volume_sun del .map. Devuelve lista de errores y resumen."""
    suns = []
    info_nulls = {}
    for idx, (_, _, ent_lines) in enumerate(_parse_entities(text)):
        guid, kv, brushes = _entity_kv_and_brushes(ent_lines)
        cn = kv.get('classname', '')
        if cn == 'info_null' and kv.get('targetname'):
            try:
                info_nulls[kv['targetname']] = tuple(map(float, kv['origin'].split()))
            except Exception:
                pass
        elif cn == 'volume_sun':
            suns.append((idx, guid, kv, brushes))

    errors = []
    parsed = []
    if not suns:
        errors.append('No hay ninguna entidad volume_sun en el mapa.')
        return errors, parsed

    for idx, guid, kv, brushes in suns:
        label = f'volume_sun ent={idx} ({kv.get("target") or guid})'
        if len(brushes) != 1:
            errors.append(f'{label}: tiene {len(brushes)} brushes (debe ser 1).')
            continue
        bbox, berr = _brush_bbox_and_axis_aligned(brushes[0])
        if berr:
            errors.append(f'{label}: brush invalido ({berr}).')
            continue
        # grid_density in [4, 64]
        try:
            gd = int(kv.get('grid_density', '0'))
        except ValueError:
            gd = 0
        if gd < 4 or gd > 64:
            errors.append(f'{label}: grid_density={kv.get("grid_density")} fuera de rango [4..64].')
        # ssi & ssi1..4 == zm_factory
        for sk in ('ssi', 'ssi1', 'ssi2', 'ssi3', 'ssi4'):
            if kv.get(sk) != SSI:
                errors.append(f'{label}: {sk}={kv.get(sk)!r} (esperado "{SSI}").')
        # target -> info_null dentro de su bbox
        tgt = kv.get('target')
        if not tgt:
            errors.append(f'{label}: sin clave "target" hacia un info_null.')
        elif tgt not in info_nulls:
            errors.append(f'{label}: target "{tgt}" no apunta a ningun info_null.')
        else:
            px, py, pz = info_nulls[tgt]
            x0, x1, y0, y1, z0, z1 = bbox
            if not (x0 < px < x1 and y0 < py < y1 and z0 < pz < z1):
                errors.append(f'{label}: info_null "{tgt}" ({px},{py},{pz}) fuera de su caja {bbox}.')
        parsed.append((label, bbox, gd, kv.get('shadowSplitDistance'), tgt, info_nulls.get(tgt)))

    # Comprobar solapes 3D (interiores estrictamente disjuntos; caras tocando se permiten)
    eps = 1e-3
    for i in range(len(parsed)):
        la, ba = parsed[i][0], parsed[i][1]
        for j in range(i + 1, len(parsed)):
            lb, bb = parsed[j][0], parsed[j][1]
            ox = min(ba[1], bb[1]) - max(ba[0], bb[0])
            oy = min(ba[3], bb[3]) - max(ba[2], bb[2])
            oz = min(ba[5], bb[5]) - max(ba[4], bb[4])
            if ox > eps and oy > eps and oz > eps:
                errors.append(f'Solape 3D entre {la} y {lb}: solape=({ox:.1f} x {oy:.1f} x {oz:.1f}) u.')

    return errors, parsed


def validate_probes(text):
    """Valida todas las reflection_probe: ao_power=1, sin evcomp, nacional fuera del circuito y targetPlane* interiores."""
    errors = []
    probes = []
    cx0, cx1, cy0, cy1 = CIRCUIT_PLAYABLE_XY
    seen_interiors = set()
    for idx, (_, _, ent_lines) in enumerate(_parse_entities(text)):
        guid, kv, _ = _entity_kv_and_brushes(ent_lines)
        if kv.get('classname') != 'reflection_probe':
            continue
        nm = kv.get('targetname') or kv.get('name') or guid
        probes.append((idx, nm, kv))
        if kv.get('ao_power') != '1':
            errors.append(f'reflection_probe {nm} (ent={idx}): ao_power={kv.get("ao_power")!r} (esperado "1").')
        if 'evcomp' in kv:
            errors.append(f'reflection_probe {nm} (ent={idx}): tiene clave desaconsejada evcomp={kv["evcomp"]!r}.')
        if nm.startswith('probe_nac_'):
            ox, oy, _ = map(float, kv['origin'].split())
            mnx, mny, _ = map(float, kv['size_min'].split())
            mxx, mxy, _ = map(float, kv['size_max'].split())
            if min(ox + mxx, cx1) - max(ox - mnx, cx0) > 1e-3 and min(oy + mxy, cy1) - max(oy - mny, cy0) > 1e-3:
                errors.append(f'reflection_probe {nm} (ent={idx}) invade el circuito jugable.')
        if nm in REQUIRED_INTERIOR_PROBES:
            seen_interiors.add(nm)
            ox, oy, oz = map(float, kv['origin'].split())
            for ti in range(6):
                tk = f'targetPlane{ti}'
                if tk not in kv:
                    errors.append(f'reflection_probe interior {nm}: falta {tk}.')
                    continue
                nx, ny, nz, w = map(float, kv[tk].split())
                if nx * ox + ny * oy + nz * oz - w <= 0.5:
                    errors.append(f'reflection_probe interior {nm}: {tk} invertido o en el origen.')
    for req in REQUIRED_INTERIOR_PROBES:
        if req not in seen_interiors:
            errors.append(f'Falta reflection_probe interior requerida: {req}.')
    return errors, probes


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--map', default=DEFAULT_MAP)
    ap.add_argument('--check-only', action='store_true', help='Solo valida volume_sun y reflection_probe sin modificar el .map')
    ap.add_argument('--restore-giant-probe', action='store_true', help='Conserva/restaura la sonda gigante legada (fallback si Invalid Setup)')
    args = ap.parse_args()

    raw = open(args.map, encoding='utf-8', newline='').read()
    text = raw.replace('\r\n', '\n')

    if not args.check_only:
        text = sync_main_sun(text, restore_giant_probe=args.restore_giant_probe)
        with open(args.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text.replace('\n', '\r\n' if '\r\n' in raw else '\n'))
        print(f'[SUN_BASE] Actualizado {args.map}')

    errors, parsed = validate_sun_volumes(text)
    probe_errors, probes = validate_probes(text)
    errors.extend(probe_errors)
    print(f'[SUN_CHECK] {len(parsed)} volume_sun y {len(probes)} reflection_probe analizados en {args.map}:')
    for label, bbox, gd, ssd, tgt, pos in parsed:
        print(f'  - {label}: X[{bbox[0]:.0f}..{bbox[1]:.0f}] Y[{bbox[2]:.0f}..{bbox[3]:.0f}] Z[{bbox[4]:.0f}..{bbox[5]:.0f}] '
              f'grid_density={gd} shadowSplit={ssd} target={tgt}@{pos}')
    if errors:
        print('[SUN_CHECK] ERRORES:')
        for e in errors:
            print('  !', e)
        sys.exit(1)
    print('[SUN_CHECK] OK: 0 solapes de sol, grid_density <= 64, targets validos, sondas ao_power=1 sin intrusiones ni evcomp.')


if __name__ == '__main__':
    main()
