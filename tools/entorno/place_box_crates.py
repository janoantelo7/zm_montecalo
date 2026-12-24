"""
place_box_crates.py  (Entorno - cajas viejas del box oeste)
===========================================================
Coloca en el .map `mc_env_box_crates` (generado por gen_paddock_tents.py) y un clip por caja del suelo.
Idempotente: solo reescribe sus dos bloques BEGIN/END_AUTO_MONTECALO_BOX_CRATES_WORLD y _ENTS.
Las carpas no se tocan: conservan nombre, origen y clips.

Uso:  & $py tools\\entorno\\place_box_crates.py [--map RUTA] [--dry-run]     (por defecto, el .map del repo)
"""
import argparse
import math
import re

from gen_paddock_tents import CRATES, MAP_REPO, YAW_DEG, ground, st_to_xy

LAYER = '000_Global/02_Edificios'
W0, W1, E0, E1 = ('// === %s_AUTO_MONTECALO_BOX_CRATES_%s ===' % (a, b) for b in ('WORLD', 'ENTS') for a in ('BEGIN', 'END'))
AFTER = {W0: '// === END_AUTO_MONTECALO_NORTH_ROAD_CLIPS ===', E0: '// === END_AUTO_MONTECALO_FASE3_2_ENTS ==='}
GUID = '{B0CA%04X-F5B4-11F1-9084-50BBB5EE4073}'
TEX = 'clip 64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'


def clip(i, s, t, w, d, a, z0, z1):
    ca, sa = math.cos(a), math.sin(a)
    q = [st_to_xy(s + x * ca - y * sa, t + x * sa + y * ca) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
    P = lambda k, z: '( %.2f %.2f %.2f )' % (q[k % 4] + (z,))
    faces = [(P(0, z0), P(1, z0), P(2, z0)), (P(2, z1), P(1, z1), P(0, z1))] + [(P(k, z1), P(k + 1, z1), P(k + 1, z0)) for k in (2, 3, 0, 1)]
    return ['// box_crate_clip %d' % i, '{', ' guid "%s"' % (GUID % i), ' layer "000_Global/01_Colisiones_Clip"'] + [' %s %s %s %s' % (f + (TEX,)) for f in faces] + ['}']


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--map', default=MAP_REPO); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    world = []
    for i, (s, t, z, w, d, h, rot, _) in enumerate(CRATES, 1):
        if z:
            continue                                   # la caja de arriba entra en el clip de la de abajo
        top = max([h] + [c[2] + c[5] for c in CRATES if c[2] and math.hypot(c[0] - s, c[1] - t) < 10])
        g = ground(s, t); world += clip(i, s, t, w + 3, d + 3, rot, round(g - 8), round(g + top + 1))
    x, y = 0, 0                                        # el modelo ya esta en coordenadas de mundo
    ents = ['{', 'guid "%s"' % (GUID % 0x100), 'layer "%s"' % LAYER, '"classname" "misc_model"', '"model" "mc_env_box_crates"', '"origin" "%d %d 0"' % (x, y)] + \
           ['"lightingstate%d" "1"' % k for k in (1, 2, 3, 4)] + ['"modelscale" "1"', '"static" "1"', '}']
    raw = open(a.map, encoding='utf-8', newline='').read(); nl = '\r\n' if '\r\n' in raw else '\n'; text = raw.replace('\r\n', '\n')
    for b, e, body in ((W0, W1, world), (E0, E1, ents)):
        block = '\n'.join([b] + body + [e])
        if b in text:
            text = re.sub(re.escape(b) + '.*?' + re.escape(e), lambda m: block, text, count=1, flags=re.S)
        else:
            if text.count(AFTER[b]) != 1:
                raise SystemExit('No encuentro el ancla ' + AFTER[b])
            text = text.replace(AFTER[b], AFTER[b] + '\n' + block)
    print('[CAJAS] 1 modelo y %d clips%s' % (sum('guid' in l for l in world), ' (dry-run)' if a.dry_run else ' -> ' + a.map))
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(text.replace('\n', nl))


if __name__ == '__main__':
    main()
