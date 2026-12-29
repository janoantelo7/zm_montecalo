"""
cut_barriers.py  (Fase 2 - huecos en las barreras para las puertas "breach")
===========================================================================
Algunas puertas de la Fase 2 atraviesan una barrera (la valla norte para ir a la
Carretera, el muro de neumaticos entre la Recta y la Curva Sur). Para que el hueco
se vea y se pueda cruzar, este script quita del XMODEL_BIN de la barrera los
triangulos que caen dentro del rectangulo de la puerta (`breach` en fase2_config.json).

Como gen_fase1_clips.py genera los clips a partir de esos mismos XMODEL_BIN,
despues de cortar hay que volver a ejecutar gen_fase1_clips.py y el hueco
tampoco tendra clip (lo cierra el escombro comprable hasta que se compra).

Valla de madera (13-dic-2026): `strip_materials` en fase2_config.json quita ademas todos
los triangulos de esos materiales (la malla y los postes metalicos de mc_barr_fence_a/b/c),
porque la valla la pone ahora tools/entorno/gen_fence_wood.py.

Cartel de meta (29-dic-2026): `mesh_removes` quita el portico viejo de mc_barr_props_guardrails; el nuevo lo
coloca tools/entorno/place_cartel_meta.py.

Idempotente: siempre parte del modelo ORIGINAL, que se guarda la primera vez en
Documentos\\zm_montecalo_backups\\model_originals\\. Escribe el resultado en la
carpeta de BO3 (model_export) y en la copia del repo.

Uso:
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase2\\cut_barriers.py [--dry-run]
"""
import os, sys, json, math, shutil, struct, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
from xbin_mesh import parse          # noqa: E402
from xbin_dump import load, lz4_block  # noqa: E402
sys.path.insert(0, os.path.join(REPO, 'tools', 'entorno'))
from xbin_write import material_names  # noqa: E402

FOLDER = '03_barreras'
MODELS = ['mc_barr_plastic_curves', 'mc_barr_plastic_blocks',
          'mc_barr_plastic_chicane', 'mc_barr_fence_a', 'mc_barr_fence_b', 'mc_barr_fence_c', 'mc_barr_props_guardrails']
ORIG_DIR = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups', 'model_originals')


def save_modified(src_bytes, drop, lifts, dst):
    """Guarda un XMODEL_BIN eliminando triangulos `drop` y elevando vertices segun `lifts`."""
    d = bytearray(src_bytes)
    cnt_off = None; tris = []; lifted = 0
    i = 0; v_idx = 0
    while i < len(d) - 8:
        t, p = struct.unpack_from('<HH', d, i)
        if t == 0x9383 and p == 0:
            if v_idx > 0 and lifts:
                vx, vy, vz = struct.unpack_from('<3f', d, i + 4)
                for lf in lifts:
                    if lf['x0'] <= vx <= lf['x1'] and lf['y0'] <= vy <= lf['y1'] and vz >= lf['z_min']:
                        struct.pack_into('<f', d, i + 12, vz + lf['dz'])
                        lifted += 1
                        break
            v_idx += 1
            i += 16; continue
        if t == 0xBE92 and p == 0 and cnt_off is None:
            cnt_off = i + 4
        if t == 0x562F and struct.unpack_from('<H', d, i + 4)[0] == 0x8F03:
            tris.append(i); i += 100; continue
        i += 4
    n = struct.unpack_from('<I', d, cnt_off)[0]
    assert n == len(tris), (n, len(tris))
    for k in sorted(drop, reverse=True):
        del d[tris[k]:tris[k] + 100]
    struct.pack_into('<I', d, cnt_off, n - len(drop))
    L = len(d); out = bytearray()
    if L >= 15:
        out.append(0xF0); r = L - 15
        while r >= 255:
            out.append(255); r -= 255
        out.append(r)
    else:
        out.append(L << 4)
    out += d
    assert lz4_block(bytes(out), L) == bytes(d)
    with open(dst, 'wb') as fh:
        fh.write(b'*LZ4*' + struct.pack('<I', L) + bytes(out))
    return n, n - len(drop), lifted


def load_cfg():
    return json.load(open(os.path.join(HERE, 'fase2_config.json'), encoding='utf-8-sig'))


def axis_drop(name, v, t):
    """Triangulos de los tramos que sustituye la valla baja (`remove_axes` de tools/entorno/fence_low_config.json)."""
    cfg = json.load(open(os.path.join(REPO, 'tools', 'entorno', 'fence_low_config.json'), encoding='utf-8-sig'))
    segs = [(a, b) for r in cfg['remove_axes'].get(name, []) for a, b in zip(r['axis'], r['axis'][1:])]
    r2 = float(cfg['remove_radius_u']) ** 2
    out = []
    for k, (idx, o, m) in enumerate(t):
        x = sum(v[i][0] for i in idx) / 3.0
        y = sum(v[i][1] for i in idx) / 3.0
        for (ax, ay), (bx, by) in segs:
            dx, dy = bx - ax, by - ay
            s = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            if (x - ax - s * dx) ** 2 + (y - ay - s * dy) ** 2 <= r2:
                out.append(k)
                break
    return out


def box_drop(name, v, t, cfg):
    """Triangulos de las piezas que sustituye otro modelo (`mesh_removes`): los que tienen el centro en la caja."""
    boxes = [b for b in cfg.get('mesh_removes', []) if b['model'] == name]
    out = set()
    for k, (idx, o, m) in enumerate(t):
        x = sum(v[i][0] for i in idx) / 3.0
        y = sum(v[i][1] for i in idx) / 3.0
        if any(b['x0'] <= x <= b['x1'] and b['y0'] <= y <= b['y1'] for b in boxes):
            out.add(k)
    return out


def breaches():
    return [c for c in load_cfg()['cuts'] if c.get('breach')]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    os.makedirs(ORIG_DIR, exist_ok=True)
    cfg = load_cfg()
    lifts_by_model = {}
    for lf in cfg.get('mesh_lifts', []):
        lifts_by_model.setdefault(lf['model'], []).append(lf)
    rects = []
    # keep_walls: ventanas que no necesitan recortar el muro (queda por debajo del alfeizar)
    for c in [c for c in cfg['cuts'] if c.get('breach') and not c.get('keep_walls')]:
        (ax, ay), (bx, by) = c['a'], c['b']
        L = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / L, (by - ay) / L
        rects.append((c['label'], ax, ay, ux, uy, L, c['breach'], set(c['models']) if c.get('models') else None))
    for name in MODELS:
        live = os.path.join(BO3, 'model_export', 'zm_montecalo', FOLDER, name + '.XMODEL_BIN')
        orig = os.path.join(ORIG_DIR, name + '.XMODEL_BIN')
        if not os.path.exists(orig):
            shutil.copy2(live, orig)
        v, t = parse(orig)
        drop = []
        axis_idx = set(axis_drop(name, v, t)) | box_drop(name, v, t, cfg)
        strip = set(cfg.get('strip_materials', {}).get(name, []))
        strip_idx = set(i for i, mn in enumerate(material_names(load(orig))) if mn in strip) if strip else set()
        for k, (idx, o, m) in enumerate(t):
            if m in strip_idx or k in axis_idx:
                drop.append(k); continue
            P = [v[i] for i in idx]
            hit = False
            for lbl, ax, ay, ux, uy, L, d, only_models in rects:
                if only_models is not None and name not in only_models:
                    continue
                # muestreo del triangulo: quita tambien los triangulos largos que cruzan el hueco
                for w0 in (0, .25, .5, .75, 1):
                    for w1 in (0, .25, .5, .75, 1):
                        if w0 + w1 > 1:
                            continue
                        w2 = 1 - w0 - w1
                        x = P[0][0] * w0 + P[1][0] * w1 + P[2][0] * w2
                        y = P[0][1] * w0 + P[1][1] * w1 + P[2][1] * w2
                        s = (x - ax) * ux + (y - ay) * uy; n = (x - ax) * -uy + (y - ay) * ux
                        if 4 <= s <= L - 4 and abs(n) <= d:
                            hit = True; break
                    if hit:
                        break
                if hit:
                    drop.append(k); break
        model_lifts = lifts_by_model.get(name, [])
        if not drop and not model_lifts:
            if not a.dry_run:
                for dst in (live, os.path.join(REPO, 'model_export', 'zm_montecalo', FOLDER, name + '.XMODEL_BIN')):
                    shutil.copy2(orig, dst)
            continue
        if not a.dry_run:
            raw = load(orig)
            _, _, lifted = save_modified(raw, drop, model_lifts, live)
            shutil.copy2(live, os.path.join(REPO, 'model_export', 'zm_montecalo', FOLDER, name + '.XMODEL_BIN'))
            print('[CUT] %s: quito %d de %d triangulos, elevo %d vertices' % (name, len(drop), len(t), lifted))
        else:
            print('[CUT] %s: quitaria %d de %d triangulos (lifts=%d)' % (name, len(drop), len(t), len(model_lifts)))


if __name__ == '__main__':
    main()
