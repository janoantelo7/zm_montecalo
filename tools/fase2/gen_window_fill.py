"""
gen_window_fill.py  (Fase 2.7 - tapar los huecos laterales de las ventanas sur)
==============================================================================
cut_barriers.py abre las 3 ventanas reparables de la valla sur quitando de la malla
`mc_barr_fence_*` los triangulos que tocan el hueco. Esa malla tiene triangulos muy
grandes, asi que tambien desaparecen trozos de valla FUERA del marco: queda un hueco
triangular a cada lado de cada ventana (el derecho de `barricade_south_1` cae justo
bajo el arco de meta).

Este script anade, a cada lado de cada ventana, un panel de tablones de madera
(`core_wood_dark`, igual que el marco) desde el poste hasta donde la valla vuelve a
estar entera, siguiendo el plano real de la valla y a la altura de su pasamanos, mas
un poste de remate en el extremo. Los brushes son `contents detail` (no cortan el vis)
pero si tienen colision, asi que tambien bloquean a jugadores y zombis.

Idempotente: borra y vuelve a escribir el bloque entre BEGIN/END dentro del worldspawn.
Las medidas salen de `window_fills` en `tools/fase2/fase2_config.json`.

Uso (despues se compila con tools/build_and_deploy.ps1 -CompileMap y luz):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase2\\gen_window_fill.py [--dry-run]
"""
import os, sys, re, json, math, uuid, shutil, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'tools', 'bar_interior'))
from xbin_mesh import parse  # noqa: E402

MAP_BO3 = os.path.join(BO3, 'map_source', 'zm', 'zm_montecalo.map')
MAP_REPO = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
LAYER = '000_Global/06_Fase2_Zonas'
TEX = '64 64 0 0 0 0 lightmap_gray 16384 16384 0 0 0 0'
MAT = 'core_wood_dark'
B_MARK = '// === BEGIN_AUTO_MONTECALO_WINDOW_FILL ==='
E_MARK = '// === END_AUTO_MONTECALO_WINDOW_FILL ==='
E_SEALS = '// === END_AUTO_MONTECALO_FASE2_SEALS ==='
FENCES = ['mc_barr_fence_a', 'mc_barr_fence_b', 'mc_barr_fence_c']
POST_OUT = 52.0      # el poste exterior del marco acaba a 52 u del centro (gen_fase2.py)
BOARD_H = 16.0       # alto de cada tablon


def fm(x):
    return ('%.2f' % x).rstrip('0').rstrip('.')


def brush(verts, comment):
    b = verts[:4]; tp = verts[4:]
    cen = [sum(p[k] for p in verts) / 8.0 for k in range(3)]
    quads = [b, tp] + [[b[k], b[(k + 1) % 4], tp[(k + 1) % 4], tp[k]] for k in range(4)]
    out = ['// ' + comment, '{', ' guid "{%s}"' % str(uuid.uuid4()).upper(), ' layer "%s"' % LAYER, '  contents detail;']
    for q in quads:
        p1, p2, p3 = q[0], q[1], q[2]
        u = [p2[k] - p1[k] for k in range(3)]; w = [p3[k] - p1[k] for k in range(3)]
        n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        if sum(n[k] * (cen[k] - p1[k]) for k in range(3)) < 0:
            p2, p3 = p3, p2
        out.append(' ( %s ) ( %s ) ( %s ) %s %s' % tuple([' '.join(fm(c) for c in p) for p in (p1, p2, p3)] + [MAT, TEX]))
    out.append('}')
    return out


def box(a, b, half_w, z0, z1):
    ux, uy = b[0] - a[0], b[1] - a[1]; L = math.hypot(ux, uy); ux, uy = ux / L, uy / L
    nx, ny = -uy * half_w, ux * half_w
    q = [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]
    return [(p[0], p[1], z0) for p in q] + [(p[0], p[1], z1) for p in q]


def pct(vals, q):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, max(0, int(q * (len(vals) - 1))))]


def frame_floor(text, label):
    """Suelo del marco = z minima del poste izquierdo + 16 (gen_fase2 lo entierra 16 u)."""
    m = re.search(r'// fase2_barricade_%s_poste_izq\n\{(.*?)\n\}' % re.escape(label), text, re.S)
    if not m:
        raise SystemExit('No encuentro el marco de %s en el .map' % label)
    zs = [float(z) for z in re.findall(r'\( [-\d.]+ [-\d.]+ ([-\d.]+) \)', m.group(1))]
    return min(zs) + 16.0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, 'fase2_config.json'), encoding='utf-8-sig'))
    cuts = {c['label']: c for c in cfg['cuts']}
    fence_v = []
    for name in FENCES:
        p = os.path.join(BO3, 'model_export', 'zm_montecalo', '03_barreras', name + '.XMODEL_BIN')
        if os.path.exists(p):
            v, _ = parse(p)
            fence_v += v
    text = open(MAP_BO3, encoding='utf-8').read()
    text = re.sub(re.escape(B_MARK) + r'.*?' + re.escape(E_MARK) + r'\n', '', text, flags=re.S)
    lines = [B_MARK]
    for wf in cfg['window_fills']:
        c = cuts[wf['barricade']]
        (ax, ay), (bx, by) = c['a'], c['b']
        L = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / L, (by - ay) / L
        mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
        mz = frame_floor(text, c['label'])

        def local(x, y):
            return (x - mx) * ux + (y - my) * uy, (x - mx) * -uy + (y - my) * ux

        def world(s, n):
            return mx + ux * s - uy * n, my + uy * s + ux * n

        for side, length in (('izq', wf['left']), ('der', wf['right'])):
            sg = -1.0 if side == 'izq' else 1.0
            s_in, s_out = sg * (POST_OUT - 6.0), sg * (POST_OUT + length)   # 6 u metidos en el poste
            lo, hi = min(s_in, s_out), max(s_in, s_out)
            near = []; far = []; zs = []
            for (x, y, z) in fence_v:
                s, n = local(x, y)
                if abs(n) > 40 or z < mz + 20:
                    continue
                if lo - 40 <= s <= hi + 40:
                    zs.append(z)
                    (near if abs(s - s_in) < abs(s - s_out) else far).append(n)
            n_near = pct(near, 0.5) if near else 0.0
            n_far = pct(far, 0.5) if far else n_near
            top = (pct(zs, 0.9) if zs else mz + 80.0) + 2.0
            pa, pb = world(s_in, n_near), world(s_out, n_far)
            nb = max(1, int(math.ceil((top - (mz - 16.0)) / BOARD_H)))
            dz = (top - (mz - 16.0)) / nb
            for k in range(nb):
                hw = 6.0 if k % 2 == 0 else 5.0          # tablones alternos con un poco de relieve
                lines += brush(box(pa, pb, hw, mz - 16.0 + k * dz, mz - 16.0 + (k + 1) * dz),
                               'fase2_window_fill_%s_%s_tablon_%d' % (c['label'], side, k + 1))
            # junta entre el poste del marco (n -5..5) y el panel, que va en el plano de la valla
            ja, jb = world(sg * (POST_OUT - 3.0), 5.0), world(sg * (POST_OUT - 3.0), n_near - 6.0)
            if abs(n_near) > 6.0:
                lines += brush(box(ja, jb, 4.0, mz - 16.0, top), 'fase2_window_fill_%s_%s_junta' % (c['label'], side))
            # poste de remate en el extremo exterior
            pe0, pe1 = world(s_out - sg * 8.0, n_far), world(s_out + sg * 2.0, n_far)
            lines += brush(box(pe0, pe1, 7.0, mz - 16.0, top + 6.0), 'fase2_window_fill_%s_%s_poste' % (c['label'], side))
            print('%s %s: %d u, %d tablones, suelo %.0f, tope %.0f, plano valla n=%.1f..%.1f'
                  % (c['label'], side, length, nb, mz, top, n_near, n_far))
    lines.append(E_MARK)
    i = text.index(E_SEALS)
    i = text.index('\n', i) + 1
    text = text[:i] + '\n'.join(lines) + '\n' + text[i:]
    if a.dry_run:
        print('dry-run: no escribo nada'); return
    open(MAP_BO3, 'w', encoding='utf-8', newline='\n').write(text)
    shutil.copy2(MAP_BO3, MAP_REPO)
    print('OK: escrito %s y copiado al repo' % MAP_BO3)


if __name__ == '__main__':
    main()
