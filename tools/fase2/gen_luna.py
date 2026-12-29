"""gen_luna.py - luz de luna mas fuerte sin tocar el cielo: copia el SSI `zm_factory` con mas `stops`.

En BO3 la luz de la luna es el "sol" del mapa y su fuerza va en el SSI (Sun & Sky Info). El de The Giant,
`zm_factory`, lleva la luna a `stops -2`: tan floja que donde no llega una farola no se ve nada. Este script
hace una copia propia (`mc_ssi_montecalo`) con otro valor de `stops` y la pone en el `worldspawn` y en todos los
`volume_sun`. Al ser la luna de verdad (no una farola invisible) da sombras y no entra en el Bar ni en las carpas.

Solo funciona en el PC con las Mod Tools, porque lee `<BO3_ROOT>\\source_data\\ssi.gdt`, que no esta en el repo.

  python tools\\fase2\\gen_luna.py              # luna a -1 (el doble que The Giant)
  python tools\\fase2\\gen_luna.py --stops -0.5  # mas clara (cada +1 dobla la luz)
  python tools\\fase2\\gen_luna.py --off         # vuelve a la luna de The Giant

Edita en el repo: el GDT, `lighting.ssi` de fase2_config.json (de ahi lo leen gen_lighting.py y
sync_lighting_base.py) y el .map. Despues: `-UpdateGdt -SyncMap ToBO3 -CompileMap`, pasada de luz `-ledSilent` y `-Link -Deploy`.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
GDT = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
CONFIG = os.path.join(HERE, 'fase2_config.json')
MAP = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
BASE, NAME = 'zm_factory', 'mc_ssi_montecalo'


def read(path):
    raw = open(path, encoding='utf-8', errors='surrogateescape', newline='').read()
    return raw.replace('\r\n', '\n'), '\r\n' if '\r\n' in raw else '\n'


def write(path, text, nl):
    with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as fh:
        fh.write(text.replace('\n', nl))


def asset(text, name):
    """Bloque completo de un asset del GDT, con cabecera ( "tipo.gdf" ) o [ "padre" ]."""
    return re.search(r'^[ \t]*"%s"[ \t]*[(\[][^\n]*\n[ \t]*\{\n.*?\n[ \t]*\}(?:\n|$)' % re.escape(name), text, re.S | re.M)


def moon_asset(src, stops):
    text, _ = read(src)
    m = asset(text, BASE)
    if not m:
        sys.exit('[LUNA] No encuentro "%s" en %s. No se ha tocado nada.' % (BASE, src))
    keys = re.findall(r'^\s*"([^"]+)"\s+"([^"]*)"\s*$', m.group(0), re.M)
    if 'stops' not in dict(keys):
        sys.exit('[LUNA] "%s" no tiene la clave "stops" en %s; no se ha tocado nada. Claves que trae:\n  %s'
                 % (BASE, src, '\n  '.join('%s = %s' % k for k in keys)))
    print('[LUNA] %s: stops %s -> %s: stops %g' % (BASE, dict(keys)['stops'], NAME, stops))
    b = m.group(0).rstrip('\n').replace('"%s"' % BASE, '"%s"' % NAME, 1)
    return re.sub(r'^(\s*"stops"\s+)"[^"]*"', lambda k: k.group(1) + '"%g"' % stops, b, count=1, flags=re.M)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stops', type=float, default=-1.0)
    ap.add_argument('--off', action='store_true')
    ap.add_argument('--ssi-gdt', default=os.path.join(BO3, 'source_data', 'ssi.gdt'))
    ap.add_argument('--map', default=MAP)
    a = ap.parse_args()
    if not a.off and not -2 <= a.stops <= 0.5:
        sys.exit('[LUNA] --stops va de -2 (The Giant) a 0.5; mas alto deja de parecer de noche.')
    if not a.off and not os.path.isfile(a.ssi_gdt):
        sys.exit('[LUNA] No existe %s. Hay que ejecutarlo en el PC con las Mod Tools.' % a.ssi_gdt)
    new = '' if a.off else moon_asset(a.ssi_gdt, a.stops)
    ssi = BASE if a.off else NAME

    gdt, gnl = read(GDT)
    old = asset(gdt, NAME)
    if old:
        gdt = gdt[:old.start()] + gdt[old.end():]
    if new:
        end = gdt.rstrip().rindex('}')
        gdt = gdt[:end] + new + '\n' + gdt[end:]
    cfg, cnl = read(CONFIG)
    cfg, nc = re.subn(r'("lighting": \{\s*"ssi": )"[^"]*"', lambda m: m.group(1) + '"%s"' % ssi, cfg)
    mp, mnl = read(a.map)
    pat = r'^"(ssi[1-4]?)" "(?:%s|%s)"$' % (BASE, NAME)
    mp, nm = re.subn(pat, lambda m: '"%s" "%s"' % (m.group(1), ssi), mp, flags=re.M)
    if nc != 1 or not nm:
        sys.exit('[LUNA] fase2_config.json (%d) o el .map (%d) no tienen las claves ssi esperadas. No se ha tocado nada.' % (nc, nm))
    write(GDT, gdt, gnl)
    write(CONFIG, cfg, cnl)
    write(a.map, mp, mnl)
    print('[LUNA] ssi = %s en %d claves del .map, en el GDT y en fase2_config.json' % (ssi, nm))


if __name__ == '__main__':
    main()
