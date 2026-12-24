"""
gen_fase3_1.py  (Fase 3.1 - Issue #15: Copas Piston, torre con foco y compuerta del PaP)
====================================================================================
Edita `<BO3_ROOT>/map_source/zm/zm_montecalo.map` de forma idempotente (se puede
ejecutar las veces que haga falta: borra lo que genero la vez anterior y lo vuelve
a crear). Todo sale de `tools/fase3/fase3_1_config.json`.

Requisitos: haber ejecutado antes la Fase 2 (usa las zonas de tools/fase2/zonelib.py)
y tener el .map CERRADO en Radiant.

Que coloca (capa `000_Global/09_Fase3_Mecanicas`):
  a) Copas Piston (antes cristales de Eter Oscuro): `script_model` con `targetname aether_crystal`,
     `script_int` (vida) y `script_count` (id del exploder de rotura). Pegados a una
     barrera, dentro de la zona pedida. -> _zm_montecalo_crystals.gsc
  b) Torre de vigilancia: `misc_model` mc_mech_watchtower (tools/blender/gen_circuit_props.py)
     con un clip alrededor, y en su peana el foco `script_model` con `targetname
     watchtower_spotlight` mirando a la pista. -> _zm_montecalo_power.gsc
  c) Compuerta del Pack-a-Punch: anillo cuadrado alrededor del PaP con un
     `script_brushmodel` de clip (DYNAMICPATH) y barreras de hormigon visuales
     (`script_model`), todo con `targetname pap_gate` y `script_vector 0 0 -<sink>`:
     se hunde en el suelo con power_on + pap_unlocked. -> _zm_montecalo_power.gsc

Los exploders de rotura (`fx_montecalo_crystal_break_<id>`) son opcionales y se
colocan a mano en Radiant (ver RADIANT_CHECKLIST.md seccion 8).

Uso (en la raiz del repo, dentro de la carpeta de BO3):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase3\\gen_fase3_1.py --dry-run
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase3\\gen_fase3_1.py
Opciones: --dry-run (no escribe), --map <ruta> (otro .map), --png <ruta> (dibujo).
"""
import os, sys, re, math, json, argparse

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase2'))
import zonelib as ZL                     # noqa: E402
import gen_fase2 as G2                   # noqa: E402

CFG3 = json.load(open(os.path.join(HERE, 'fase3_1_config.json'), encoding='utf-8-sig'))
LAYER = '000_Global/09_Fase3_Mecanicas'
B_WORLD = '// === BEGIN_AUTO_MONTECALO_FASE3_1_WORLD ==='
E_WORLD = '// === END_AUTO_MONTECALO_FASE3_1_WORLD ==='
B_ENTS = '// === BEGIN_AUTO_MONTECALO_FASE3_1_ENTS ==='
E_ENTS = '// === END_AUTO_MONTECALO_FASE3_1_ENTS ==='
G_PAP = '{1127C9B4-8853-4BC7-A81D-DD7CB0A50EBB}'

# GUIDs propios (los de la Fase 2 empiezan por F2E0; estos por F3E1)
_gid = [0]


def guid3():
    _gid[0] += 1
    return '{F3E1%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


G2.guid = guid3
fm, brush, aabb, oriented_box, yaw_of = G2.fm, G2.brush, G2.aabb, G2.oriented_box, G2.yaw_of


def ent(kv, brushes=None):
    """Entidad en la capa de la Fase 3 (la linea layer va justo detras del guid, como en el Bar)."""
    out = ['{', 'guid "%s"' % guid3(), 'layer "%s"' % LAYER]
    out += ['"%s" "%s"' % (k, v) for k, v in kv]
    for i, br in enumerate(brushes or []):
        out.append('// brush %d' % i)
        out += br
    out.append('}')
    return out


CUP_HALF = 18.0         # medio hueco de una Copa Piston (asas incluidas)
SPAWN_CLEAR = 48.0      # distancia minima a los puntos por donde salen zombis y perros


def away_from_spawns(ok, text):
    """Quita de la mascara las celdas pegadas a un spawner: el zombi saldria a traves de la copa."""
    ok = ok.copy()
    px = ZL.X0 + (np.arange(ok.shape[1]) + .5) * ZL.C
    py = (ZL.Y0 + (np.arange(ok.shape[0]) + .5) * ZL.C)[:, None]
    for m in re.finditer(r'^\{\n(?:(?![{}]).*\n)*?\}', text, re.M):
        kv = dict(re.findall(r'^"([^"]+)" "([^"]*)"', m.group(0), re.M))
        if 'spawner' in kv.get('targetname', '') and 'origin' in kv:
            x, y = [float(v) for v in kv['origin'].split()[:2]]
            ok &= (px - x) ** 2 + (py - y) ** 2 >= SPAWN_CLEAR ** 2
    return ok


def near_wall_cells(grid, mask):
    f = mask & ~grid.blk
    return f & (np.roll(grid.blk, 2, 0) | np.roll(grid.blk, -2, 0) | np.roll(grid.blk, 2, 1) | np.roll(grid.blk, -2, 1))


def rot(cx, cy, yaw, u, v):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return cx + u * c - v * s, cy + u * s + v * c


def seg_blocked(grid, a, b):
    n = 0
    for (j, i) in grid.seg_cells(a, b, 8.0):
        if grid.blk[j, i]:
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    ap.add_argument('--png', default=os.path.join(HERE, 'fase3_1_preview.png'))
    a = ap.parse_args()

    if not all(c.get('model') for c in CFG3['crystals']):
        sys.exit('[FASE3.1] A alguna copa de "crystals" le falta "model" en tools/fase3/fase3_1_config.json.')

    with open(a.map, 'r', encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    if 'BEGIN_AUTO_MONTECALO_FASE2_ENTS' not in text:
        sys.exit('[FASE3.1] El .map no tiene la Fase 2 (zonas). Ejecuta antes tools/fase2/gen_fase2.py.')

    # limpiar la generacion anterior
    text = re.sub(re.escape(B_WORLD) + r'.*?' + re.escape(E_WORLD) + r'\n', '', text, flags=re.S)
    text = re.sub(re.escape(B_ENTS) + r'.*?' + re.escape(E_ENTS) + r'\n?', '', text, flags=re.S)
    if '"%s" flags' % LAYER not in text:
        text, n = re.subn(r'^("000_Global/06_Fase2_Zonas" flags[^\n]*\n)', r'\1"%s" flags \n' % LAYER, text, count=1, flags=re.M)
        if n != 1:
            sys.exit('[FASE3.1] No encuentro la capa 000_Global/06_Fase2_Zonas en la cabecera del .map.')

    grid = ZL.Grid(text)
    _, masks, _, _ = ZL.analyse(grid)
    doc = G2.MapDoc(text)
    rep = []
    world = [B_WORLD]
    new = [B_ENTS]
    marks = []      # (x, y, color) para el dibujo

    # a) Copas Piston
    for k, c in enumerate(CFG3['crystals']):
        x, y = G2.nearest_cell(near_wall_cells(grid, masks[c['zone']]), *c['target'])
        x, y = G2.nearest_cell(away_from_spawns(G2.free_spots(grid, masks[c['zone']], CUP_HALF), text), x, y)   # separada de la barrera: que las asas no la atraviesen
        face = G2.away_from_wall(grid, x, y)
        if face is None:
            face = 0.0
        z = G2.zgr(grid, x, y) + c.get('z_off', 0)
        new += ent([('classname', 'script_model'), ('model', c['model']), ('targetname', 'aether_crystal'),
                    ('script_int', str(c.get('hp', 100))), ('script_count', str(k + 1)),
                    ('origin', '%s %s %s' % (fm(x), fm(y), fm(z))), ('angles', '0 %s 0' % fm(face)),
                    ('client_server', 'ServerSide'), ('modelscale', '1'), ('shadow_casting', '1')])
        marks.append((x, y, (170, 60, 255)))
        rep.append('copa %s -> %s (%s, %s, z %s) -> %s' % (c['label'], c['zone'], fm(x), fm(y), fm(z), c['model']))

    # b) torre de vigilancia + foco (desactivable desde fase3_1_config.json)
    w = CFG3['watchtower']
    if w.get('enabled', True):
        hf, ch, H = w['half'], w['clip_half'], w['height']
        ok = G2.free_spots(grid, masks[w['zone']], hf + 24)
        tx, ty = G2.nearest_cell(ok, *w['target'])
        tz = G2.zgr(grid, tx, ty)
        sx, sy = ZL.CFG['seeds'][w['zone']]
        look = yaw_of(sx - tx, sy - ty)
        # el modelo no tiene colision propia: la da este clip, girado igual que la torre
        world += brush(oriented_box(rot(tx, ty, look, -ch, 0), rot(tx, ty, look, ch, 0), ch, tz - 24, tz + H), 'clip', layer=LAYER,
                       comment='fase3_torre clip')
        new += ent([('classname', 'misc_model'), ('model', w['model']), ('origin', '%s %s %s' % (fm(tx), fm(ty), fm(tz))),
                    ('angles', '0 %s 0' % fm(look)), ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'),
                    ('lightingstate4', '1'), ('modelscale', '1'), ('static', '1')])
        px, py = rot(tx, ty, look, *w['spotlight_offset'][:2])
        new += ent([('classname', 'script_model'), ('model', w['spotlight_model']), ('targetname', 'watchtower_spotlight'),
                    ('origin', '%s %s %s' % (fm(px), fm(py), fm(tz + w['spotlight_offset'][2]))), ('angles', '%s %s 0' % (fm(w['spotlight_pitch']), fm(look))),
                    ('client_server', 'ServerSide'), ('modelscale', '1'), ('shadow_casting', '1')])
        marks.append((tx, ty, (255, 255, 255)))
        rep.append('torre de vigilancia -> %s (%s, %s), altura %s, foco mirando a %s grados' % (w['zone'], fm(tx), fm(ty), H, fm(look)))
    else:
        rep.append('torre de vigilancia: desactivada en fase3_1_config.json')

    # c) compuerta del PaP (desactivable desde fase3_1_config.json cuando el PaP va en cabina por teletransporte)
    g = CFG3.get('pap_gate', {})
    if g.get('enabled', True):
        px, py, pz = [float(v) for v in doc.get_kv(G_PAP, 'origin').split()]
        pyaw = float(doc.get_kv(G_PAP, 'angles').split()[1])
        clip_br = []
        visuals = []
        blocked = 0
        if g.get('mode') == 'front_barricade':
            # PaP yaw = frente + 180 -> frente = pyaw + 180
            front_yaw = (pyaw + 180.0) % 360.0
            fx, fy = math.cos(math.radians(front_yaw)), math.sin(math.radians(front_yaw))
            rx, ry = -fy, fx
            off = float(g.get('front_offset', 40))
            hw = float(g.get('width', 96)) * 0.5
            cx, cy = px + fx * off, py + fy * off
            A = (cx - rx * hw, cy - ry * hw)
            B = (cx + rx * hw, cy + ry * hw)
            clip_br.append(brush(oriented_box(A, B, 8, pz - 16, pz + g['height']), 'clip', layer=LAYER))
            L = math.hypot(B[0] - A[0], B[1] - A[1])
            n = max(1, int(math.ceil(L / g['step'])))
            yaw = yaw_of(B[0] - A[0], B[1] - A[1])
            for k in range(n):
                t = (k + .5) / n
                visuals.append((A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, yaw))
        else:
            hh = g['half']
            corners = [rot(px, py, pyaw, u * hh, v * hh) for (u, v) in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
            for s in range(4):
                A, B = corners[s], corners[(s + 1) % 4]
                blocked += seg_blocked(grid, A, B)
                clip_br.append(brush(oriented_box(A, B, 6, pz - 16, pz + g['height']), 'clip', layer=LAYER))
                L = math.hypot(B[0] - A[0], B[1] - A[1])
                n = max(1, int(math.ceil(L / g['step'])))
                yaw = yaw_of(B[0] - A[0], B[1] - A[1])
                for k in range(n):
                    t = (k + .5) / n
                    visuals.append((A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, yaw))
        vec = '0 0 %s' % fm(-g['sink'])
        new += ent([('classname', 'script_brushmodel'), ('DYNAMICPATH', '1'), ('targetname', 'pap_gate'), ('script_vector', vec),
                    ('spawnflags', '1')], clip_br)
        for (vx, vy, yaw) in visuals:
            new += ent([('classname', 'script_model'), ('model', g['model']), ('targetname', 'pap_gate'), ('script_vector', vec),
                        ('origin', '%s %s %s' % (fm(vx), fm(vy), fm(pz))), ('angles', '0 %s 0' % fm(yaw)),
                        ('client_server', 'ServerSide'), ('modelscale', '1'), ('shadow_casting', '1')])
        marks.append((px, py, (255, 200, 0)))
        rep.append('compuerta PaP (%s): en (%s, %s), %d barreras, se hunde %s u.' % (g.get('mode', 'ring'), fm(px), fm(py), len(visuals), g['sink']))
        if blocked:
            rep.append('AVISO: el anillo del PaP pisa %d celdas ocupadas (carpa o barrera). Revisalo en Radiant o baja "half".' % blocked)
    else:
        rep.append('compuerta PaP: desactivada (PaP en Cabina de Direccion de Carrera via teletransporte)')

    new.append(E_ENTS)
    world.append(E_WORLD)

    wa, wb = doc.find(G2.G_WORLD)
    doc.lines[wb:wb] = world
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += new + ['']

    # dibujo de comprobacion
    try:
        img = np.zeros((ZL.NY, ZL.NX, 3), np.uint8) + 30
        for z, m in masks.items():
            img[m] = ZL.COL.get(z, (120, 120, 120))
            img[m] = (img[m] * 0.45).astype(np.uint8)
        img[grid.blk] = (200, 200, 200)
        for (x, y, col) in marks:
            j, i = ZL.cell(x, y)
            img[max(0, j - 4):j + 5, max(0, i - 4):i + 5] = col
        ZL.png(a.png, img[::-1])
        rep.append('dibujo: %s' % a.png)
    except Exception as e:  # el dibujo es solo ayuda
        rep.append('dibujo no generado (%s)' % e)

    for r in rep:
        print('[FASE3.1]', r)
    if not a.dry_run:
        with open(a.map, 'w', encoding='utf-8', newline='') as fh:
            fh.write(doc.text().replace('\n', nl))
        print('[MAP] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
