"""
gen_fase3_2.py  (Fase 3.2 - Issue #16: trampa electrica de la chicane y terminal de Desafios)
=========================================================================================
Edita `<BO3_ROOT>/map_source/zm/zm_montecalo.map` de forma idempotente (se puede
ejecutar las veces que haga falta: borra lo que genero la vez anterior y lo vuelve
a crear). Todo sale de `tools/fase3/fase3_2_config.json`.

Requisitos: haber ejecutado antes la Fase 2 (usa las zonas de tools/fase2/zonelib.py)
y tener el .map CERRADO en Radiant. No depende de la Fase 3.1 (gen_fase3_1.py): se
pueden ejecutar en cualquier orden.

Que coloca (capa `000_Global/10_Fase3_Trampa_Trials`):
  a) Trampa electrica de la chicane (-> _zm_montecalo_traps.gsc):
     - `trigger_multiple` `chicane_trap_damage`: el pasillo del Paddock pegado a la
       barrera de plastico de la chicane (mc_barr_plastic_chicane), desde la puerta 5
       hacia dentro. Hecho de cajas de 32 u. que siguen el pasillo.
     - 2 paneles: caja electrica roja nativa (`misc_model`) + `trigger_use`
       `chicane_trap_trigger` (uno en la Recta junto a la puerta 5 y otro a la salida
       norte de la chicane).
     - Arcos electricos (`script_model` `chicane_trap_arc`, modelos FX nativos sin
       colision): el script los esconde y los hace parpadear mientras la trampa esta
       activa.
  b) Desafios del Circuito / Trials (-> _zm_montecalo_trials.gsc):
     - Terminal: kiosco nativo (`misc_model`) + `trigger_use` `montecalo_trial_terminal`
       en la Recta.
     - `trigger_multiple` `montecalo_trial_zone` (con `script_string` = nombre que sale
       en pantalla) para el reto "Control de curva".

El exploder `fx_montecalo_trap_active` (chispas) es opcional y se coloca a mano
(RADIANT_CHECKLIST.md seccion 8).

Uso (en la raiz del repo, dentro de la carpeta de BO3):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase3\\gen_fase3_2.py --dry-run
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase3\\gen_fase3_2.py
Opciones: --dry-run (no escribe), --map <ruta> (otro .map), --png <ruta> (dibujo).
"""
import os, sys, re, math, json, argparse

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase2'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
import zonelib as ZL                     # noqa: E402
import gen_fase2 as G2                   # noqa: E402
import xbin_mesh                         # noqa: E402

CFG = json.load(open(os.path.join(HERE, 'fase3_2_config.json'), encoding='utf-8-sig'))
LAYER = '000_Global/10_Fase3_Trampa_Trials'
B_ENTS = '// === BEGIN_AUTO_MONTECALO_FASE3_2_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_FASE3_2_ENTS ==='
COL = 32.0          # ancho de las cajas de los volumenes

# GUIDs propios (Fase 2: F2E0, Fase 3.1: F3E1, esta: F3E2)
_gid = [0]


def guid3():
    _gid[0] += 1
    return '{F3E2%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


G2.guid = guid3
fm, brush, aabb, yaw_of = G2.fm, G2.brush, G2.aabb, G2.yaw_of


def ent(kv, brushes=None):
    """Entidad en la capa de la Fase 3.2 (la linea layer va justo detras del guid)."""
    out = ['{', 'guid "%s"' % guid3(), 'layer "%s"' % LAYER]
    out += ['"%s" "%s"' % (k, v) for k, v in kv]
    for i, br in enumerate(brushes or []):
        out.append('// brush %d' % i)
        out += br
    out.append('}')
    return out


def dilate(a, n):
    a = a.copy()
    for _ in range(n):
        b = a.copy()
        b[1:] |= a[:-1]; b[:-1] |= a[1:]; b[:, 1:] |= a[:, :-1]; b[:, :-1] |= a[:, 1:]
        a = b
    return a


def near_wall_cells(grid, mask):
    f = mask & ~grid.blk
    return f & (np.roll(grid.blk, 3, 0) | np.roll(grid.blk, -3, 0) | np.roll(grid.blk, 3, 1) | np.roll(grid.blk, -3, 1))


def mask_boxes(grid, mask, z_below, z_above):
    """Cubre la mascara con cajas de COL u. de ancho (columnas en X, tramos seguidos en Y)."""
    step = int(COL / ZL.C)
    out = []
    js_all, is_all = np.nonzero(mask)
    if len(js_all) == 0:
        return out
    for i0 in range(is_all.min() - is_all.min() % step, is_all.max() + 1, step):
        col = mask[:, i0:i0 + step]
        rows = np.nonzero(col.any(1))[0]
        if len(rows) == 0:
            continue
        runs = []
        st = pr = rows[0]
        for r in rows[1:]:
            if r != pr + 1:
                runs.append((st, pr)); st = r
            pr = r
        runs.append((st, pr))
        x0 = ZL.X0 + i0 * ZL.C
        x1 = x0 + COL
        for (a, b) in runs:
            y0 = ZL.Y0 + a * ZL.C
            y1 = ZL.Y0 + (b + 1) * ZL.C
            sub = grid.gz[a:b + 1, i0:i0 + step][col[a:b + 1]]
            sub = sub[~np.isnan(sub)]
            if len(sub):
                zlo, zhi = float(sub.min()), float(sub.max())
            else:
                zlo = zhi = 0.0
            out.append((x0, y0, x1, y1, zlo - z_below, zhi + z_above))
    return out


def model_origin(text, model):
    """Origen del misc_model en el .map (los de Blender estan en 0 0 0)."""
    m = re.search(r'"model" "%s"(.*?)\n\}' % re.escape(model), text, flags=re.S)
    if m:
        o = re.search(r'"origin" "([-\d.e]+) ([-\d.e]+) ([-\d.e]+)"', m.group(0))
        if o:
            return [float(v) for v in o.groups()]
    return [0.0, 0.0, 0.0]


def chicane_mask(text, model):
    path = None
    for root, _, files in os.walk(os.path.join(REPO, 'model_export')):
        if model + '.XMODEL_BIN' in files:
            path = os.path.join(root, model + '.XMODEL_BIN')
            break
    if path is None:
        sys.exit('[FASE3.2] No encuentro %s.XMODEL_BIN en model_export/.' % model)
    v, _ = xbin_mesh.parse(path)
    ox, oy, _ = model_origin(text, model)
    m = np.zeros((ZL.NY, ZL.NX), bool)
    for (x, y, _) in v:
        j, i = ZL.cell(x + ox, y + oy)
        if 0 <= j < ZL.NY and 0 <= i < ZL.NX:
            m[j, i] = True
    return m


def spread(cands, n):
    """n celdas repartidas por la mascara (farthest point sampling)."""
    js, is_ = np.nonzero(cands)
    if len(js) == 0:
        return []
    P = np.stack([ZL.X0 + (is_ + .5) * ZL.C, ZL.Y0 + (js + .5) * ZL.C], 1)
    c = P.mean(0)
    pick = [int(np.argmin(((P - c) ** 2).sum(1)))]
    d = ((P - P[pick[0]]) ** 2).sum(1)
    while len(pick) < min(n, len(P)):
        k = int(np.argmax(d))
        pick.append(k)
        d = np.minimum(d, ((P - P[k]) ** 2).sum(1))
    return [tuple(P[k]) for k in pick]


def wall_prop(grid, mask, target, avoid):
    """Sitio pegado a una barrera dentro de `mask`, fuera de `avoid`, mirando hacia fuera de la pared."""
    ok = G2.free_spots(grid, mask, 16) & near_wall_cells(grid, mask) & ~avoid
    x, y = G2.nearest_cell(ok, *target)
    face = G2.away_from_wall(grid, x, y)
    if face is None:
        face = 0.0
    return x, y, G2.zgr(grid, x, y), face


def use_trigger(x, y, z, half=36, h=96):
    return brush(aabb(x - half, y - half, x + half, y + half, z - 8, z + h), 'trigger', layer=LAYER)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    ap.add_argument('--png', default=os.path.join(HERE, 'fase3_2_preview.png'))
    a = ap.parse_args()

    with open(a.map, 'r', encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    if 'BEGIN_AUTO_MONTECALO_FASE2_ENTS' not in text:
        sys.exit('[FASE3.2] El .map no tiene la Fase 2 (zonas). Ejecuta antes tools/fase2/gen_fase2.py.')

    # limpiar la generacion anterior
    text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)
    if '"%s" flags' % LAYER not in text:
        after = '000_Global/07_Fase3_Mecanicas'
        if '"%s" flags' % after not in text:
            after = '000_Global/06_Fase2_Zonas'
        text, n = re.subn(r'^("%s" flags[^\n]*\n)' % re.escape(after), r'\1"%s" flags \n' % LAYER, text, count=1, flags=re.M)
        if n != 1:
            sys.exit('[FASE3.2] No encuentro la capa %s en la cabecera del .map.' % after)

    grid = ZL.Grid(text)
    _, masks, _, _ = ZL.analyse(grid)
    doc = G2.MapDoc(text)
    rep = []
    new = [B_ENTS]
    marks = []          # (x, y, color) para el dibujo
    paint = []          # (mascara, color)

    # ------------------------------------------------ a) trampa de la chicane
    t = CFG['trap']
    free = masks[t['zone']] & ~grid.blk
    ch = chicane_mask(text, t['chicane_model'])
    near = dilate(ch, int(t['reach'] / ZL.C))
    cand = free & near & (ZL.GX > t['x_min'])
    lane = ZL.flood(~cand, tuple(t['lane_seed']))
    if lane is None or lane.sum() < 50:
        sys.exit('[FASE3.2] "lane_seed" no cae dentro del pasillo de la chicane. Revisa fase3_2_config.json.')
    boxes = mask_boxes(grid, lane, 16, t['height'])
    new += ent([('classname', 'trigger_multiple'), ('targetname', 'chicane_trap_damage'), ('spawnflags', '0')],
               [brush(aabb(*b), 'trigger', layer=LAYER) for b in boxes])
    paint.append((lane, (255, 220, 0)))
    xs = ZL.GX[lane]; ys = ZL.GY[lane]
    rep.append('trampa: volumen chicane_trap_damage de %d cajas, x %s..%s, y %s..%s (%d m2 aprox.)'
               % (len(boxes), fm(xs.min()), fm(xs.max()), fm(ys.min()), fm(ys.max()), int(lane.sum() * 64 * 0.000645)))

    avoid = dilate(lane, 3)
    for p in t['panels']:
        x, y, z, face = wall_prop(grid, masks[p['zone']] & ~grid.blk, p['target'], avoid)
        new += ent([('classname', 'misc_model'), ('model', t['panel_model']),
                    ('origin', '%s %s %s' % (fm(x), fm(y), fm(z))), ('angles', '0 %s 0' % fm(face)),
                    ('modelscale', '1'), ('static', '1')])
        new += ent([('classname', 'trigger_use'), ('targetname', 'chicane_trap_trigger'), ('spawnflags', '0')],
                   [use_trigger(x, y, z)])
        marks.append((x, y, (255, 60, 60)))
        rep.append('trampa: panel %s -> %s (%s, %s, z %s), mira a %s grados' % (p['label'], p['zone'], fm(x), fm(y), fm(z), fm(face)))

    core = lane & ~dilate(~lane, 3)          # lejos de los bordes del pasillo
    if core.sum() == 0:
        core = lane
    pts = spread(core, int(t['arcs']))
    for k, (x, y) in enumerate(pts):
        z = G2.zgr(grid, x, y) + t['arc_z']
        new += ent([('classname', 'script_model'), ('model', t['arc_models'][k % len(t['arc_models'])]),
                    ('targetname', 'chicane_trap_arc'), ('origin', '%s %s %s' % (fm(x), fm(y), fm(z))),
                    ('angles', '0 %s 0' % fm((k * 67) % 360)), ('client_server', 'ServerSide'), ('modelscale', '1')])
        marks.append((x, y, (120, 200, 255)))
    rep.append('trampa: %d arcos electricos chicane_trap_arc' % len(pts))

    # ------------------------------------------------ b) Trials
    tr = CFG['trials']
    x, y, z, face = wall_prop(grid, masks[tr['terminal_zone']] & ~grid.blk, tr['terminal_target'], np.zeros_like(lane))
    new += ent([('classname', 'misc_model'), ('model', tr['terminal_model']),
                ('origin', '%s %s %s' % (fm(x), fm(y), fm(z))), ('angles', '0 %s 0' % fm(face)),
                ('modelscale', '1'), ('static', '1')])
    new += ent([('classname', 'trigger_use'), ('targetname', 'montecalo_trial_terminal'), ('spawnflags', '0')],
               [use_trigger(x, y, z, half=40)])
    marks.append((x, y, (255, 255, 255)))
    rep.append('trials: terminal -> %s (%s, %s, z %s), mira a %s grados' % (tr['terminal_zone'], fm(x), fm(y), fm(z), fm(face)))

    cx, cy = tr['control_center']
    ring = ((ZL.GX - cx) ** 2 + (ZL.GY - cy) ** 2) <= tr['control_radius'] ** 2
    zone = masks[tr['control_zone']] & ~grid.blk & ring
    if zone.sum() < 50:
        sys.exit('[FASE3.2] La zona de control sale vacia: revisa control_center / control_radius.')
    zb = mask_boxes(grid, zone, 16, 160)
    new += ent([('classname', 'trigger_multiple'), ('targetname', 'montecalo_trial_zone'),
                ('script_string', tr['control_name']), ('spawnflags', '0')],
               [brush(aabb(*b), 'trigger', layer=LAYER) for b in zb])
    paint.append((zone, (60, 255, 120)))
    rep.append('trials: zona de control "%s" de %d cajas alrededor de (%s, %s)' % (tr['control_name'], len(zb), fm(cx), fm(cy)))

    new.append(E_ENTS)
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += new + ['']

    # dibujo de comprobacion
    try:
        img = np.zeros((ZL.NY, ZL.NX, 3), np.uint8) + 30
        for zn, m in masks.items():
            img[m] = (np.array(ZL.COL.get(zn, (120, 120, 120))) * 0.45).astype(np.uint8)
        img[grid.blk] = (200, 200, 200)
        img[ch] = (255, 120, 0)
        for (m, col) in paint:
            img[m] = col
        for (x, y, col) in marks:
            j, i = ZL.cell(x, y)
            img[max(0, j - 3):j + 4, max(0, i - 3):i + 4] = col
        ZL.png(a.png, img[::-1])
        rep.append('dibujo: %s' % a.png)
    except Exception as e:  # el dibujo es solo ayuda
        rep.append('dibujo no generado (%s)' % e)

    for r in rep:
        print('[FASE3.2]', r)
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(doc.text().replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
