"""sim_tyre_pyre.py - deja caer los neumaticos de la gran hoguera del Paddock y guarda como quedan.

Simulacion de cuerpos rigidos de Blender: el suelo es el Terrain Patch real, y las paredes invisibles son
el hueco `pocket` de tools/entorno/tyre_pyre_config.json. Cada neumatico es un cilindro (radio 13, grosor 6,4).
Escribe tools/entorno/tyre_pyre_poses.json: [x, y, altura sobre el suelo, pitch, yaw, roll] por neumatico.
Solo hay que repetirlo si se cambia el hueco o el numero de neumaticos; el .json va en el repo.

Uso: blender.exe --background --factory-startup --python tools/blender/sim_tyre_pyre.py -- [--map RUTA]
"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
ENT = os.path.join(REPO, 'tools', 'entorno')
sys.path.insert(0, os.path.join(REPO, 'tools', 'fase1'))
from mapground import Ground  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
MAP = args[args.index('--map') + 1] if '--map' in args else os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
CFG = json.load(open(os.path.join(ENT, 'tyre_pyre_config.json'), encoding='utf-8'))
S, POCKET = CFG['sim'], CFG['pocket']
U = 0.1                                                      # 1 u. de Radiant = 0,1 en Blender (tamano comodo para Bullet)
CX, CY = S['center']
random.seed(S['seed'])

with open(MAP, encoding='utf-8') as fh:
    ground = Ground(fh.read().replace('\r\n', '\n'))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.rigidbody.world_add()
sc.rigidbody_world.collection = bpy.data.collections.new('RB')
sc.rigidbody_world.substeps_per_frame = 12
sc.rigidbody_world.solver_iterations = 25


def body(ob, kind, shape, **kw):
    sc.collection.objects.link(ob)
    sc.rigidbody_world.collection.objects.link(ob)
    ob.rigid_body.type = kind
    ob.rigid_body.collision_shape = shape
    ob.rigid_body.use_margin = True
    ob.rigid_body.collision_margin = 0.01
    for k, v in kw.items():
        setattr(ob.rigid_body, k, v)


def mesh(name, v, f):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    return bpy.data.objects.new(name, me)


# suelo real
N, STEP = 40, 16
v = []
for j in range(N + 1):
    for i in range(N + 1):
        x, y = CX + (i - N / 2) * STEP, CY + (j - N / 2) * STEP
        v.append(((x - CX) * U, (y - CY) * U, ground.z(x, y) * U))
f = [(j * (N + 1) + i, j * (N + 1) + i + 1, (j + 1) * (N + 1) + i + 1, (j + 1) * (N + 1) + i) for j in range(N) for i in range(N)]
body(mesh('suelo', v, f), 'PASSIVE', 'MESH', friction=1.0, restitution=0.0)

# paredes: cada lado del hueco, metido wall_inset, con 40 u. de grueso hacia fuera
n = len(POCKET)
area = sum(POCKET[k][0] * POCKET[(k + 1) % n][1] - POCKET[(k + 1) % n][0] * POCKET[k][1] for k in range(n))
P = POCKET if area > 0 else POCKET[::-1]
for k in range(n):
    (ax, ay), (bx, by) = P[k], P[(k + 1) % n]
    L = math.hypot(bx - ax, by - ay)
    dx, dy = (bx - ax) / L, (by - ay) / L                    # contrario a las agujas: fuera = (dy, -dx)
    q = []
    for e, w in ((-60, -S['wall_inset']), (L + 60, -S['wall_inset']), (L + 60, 40), (-60, 40)):
        q.append(((ax + dx * e + dy * w - CX) * U, (ay + dy * e - dx * w - CY) * U))
    zs = [ground.z(x / U + CX, y / U + CY) or ground.z(CX, CY) for x, y in q]
    top = S['wall_tops'][POCKET.index(P[k])] if P is POCKET else S['wall_tops'][POCKET.index(P[(k + 1) % n])]
    body(mesh('pared%d' % k, [(x, y, 0) for x, y in q] + [(x, y, (z + top) * U) for (x, y), z in zip(q, zs)],
              [(0, 1, 2, 3), (7, 6, 5, 4)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]),
         'PASSIVE', 'CONVEX_HULL', friction=0.3, restitution=0.0)

# neumaticos: cilindro con el eje en X local, como el modelo nativo
R, H, M = S['tyre_radius'] * U, S['tyre_half'] * U, 20
v = [(s * H, R * math.cos(2 * math.pi * i / M), R * math.sin(2 * math.pi * i / M)) for s in (-1, 1) for i in range(M)]
f = [tuple(range(M))[::-1], tuple(range(M, 2 * M))] + [(i, (i + 1) % M, (i + 1) % M + M, i + M) for i in range(M)]
tyres = []
g0 = ground.z(CX, CY)


def edge_dist(x, y):
    return min(((P[(k + 1) % n][0] - P[k][0]) * (y - P[k][1]) - (P[(k + 1) % n][1] - P[k][1]) * (x - P[k][0]))
               / math.hypot(P[(k + 1) % n][0] - P[k][0], P[(k + 1) % n][1] - P[k][1]) for k in range(n))


# nucleo: pisos de neumaticos tumbados que se van cerrando hacia arriba; los de encima caen sobre el
core = []
for lay in range(S['core_layers']):
    ox, oy = random.uniform(-13, 13), random.uniform(-11, 11)
    for j in range(-8, 9):
        for i in range(-8, 9):
            x, y = CX + ox + (i + (j % 2) / 2) * 27, CY + oy + j * 23.5
            if edge_dist(x, y) < S['core_inset'] + lay * S['core_step']:
                continue
            ob = mesh('nucleo%d_%d_%d' % (lay, i, j), v, f)
            w = lay / S['core_layers']                      # abajo siguen la cuesta, arriba quedan a nivel
            z = ground.z(x, y) * (1 - w) + g0 * w
            ob.matrix_world = (Matrix.Translation(((x - CX) * U, (y - CY) * U, (z + 3.4 + lay * 6.8) * U))
                               @ Matrix.Rotation(random.uniform(0, 6.28), 4, 'Z')
                               @ Matrix.Rotation(math.radians(90 + random.uniform(-9, 9)), 4, 'Y'))
            body(ob, 'PASSIVE', 'CONVEX_HULL', friction=1.0, restitution=0.0)
            core.append(ob)
for k in range(S['tyres']):
    layer, slot = divmod(k, 5)
    a = 2 * math.pi * slot / 5 + layer * 0.7
    rad = S['drop_radius'] * (0.55 + 0.45 * random.random())
    x, y = rad * math.cos(a), rad * math.sin(a)
    if layer % 3 == 0:                                       # una de cada tres tandas cae hacia el pico este del hueco
        x, y = x + 38, y + 6
    ob = mesh('rueda%03d' % k, v, f)
    ob.matrix_world = (Matrix.Translation((x * U, y * U, (g0 + S['drop_height'] + layer * 22) * U))
                       @ Matrix.Rotation(random.uniform(0, 2 * math.pi), 4, 'Z')
                       @ Matrix.Rotation(math.radians(90 + random.uniform(-35, 35)), 4, 'Y')
                       @ Matrix.Rotation(random.uniform(0, 2 * math.pi), 4, 'X'))
    body(ob, 'ACTIVE', 'CONVEX_HULL', mass=8.0, friction=1.0, restitution=0.0, linear_damping=0.25, angular_damping=0.5)
    tyres.append(ob)

FRAMES = 420
sc.frame_end = FRAMES
sc.rigidbody_world.point_cache.frame_end = FRAMES
for fr in range(1, FRAMES + 1):
    sc.frame_set(fr)
    if fr == FRAMES - 10:
        before = [ob.matrix_world.translation.copy() for ob in tyres]
dg = bpy.context.evaluated_depsgraph_get()
out, kept, top, moving, lost = [], [], 0, 0, 0
for ob, b in zip(tyres + core, before + [c.matrix_world.translation.copy() for c in core]):
    m = ob.evaluated_get(dg).matrix_world
    x, y, z = m.translation.x / U + CX, m.translation.y / U + CY, m.translation.z / U
    inside = edge_dist(x, y) > S['wall_inset'] + 3          # ni fuera ni apoyado encima de una pared
    dz = z - (ground.z(x, y) or 0)
    if not inside or not -2 < dz < 200:
        lost += 1
        continue
    moving += (m.translation - b).length / U > 1.0
    q = m.to_3x3()                                           # matriz -> pitch, yaw, roll de Radiant (Rz Ry Rx)
    p = math.degrees(math.asin(max(-1, min(1, -q[2][0]))))
    out.append([round(c, 2) for c in (x, y, dz, p, math.degrees(math.atan2(q[1][0], q[0][0])), math.degrees(math.atan2(q[2][1], q[2][2])))])
    kept.append(ob)
    top = max(top, z - g0)
# los que no se ven desde ningun lado no van al mapa: rayos desde el borde de cada uno hacia fuera
dirs = [(math.cos(t) * math.cos(e), math.sin(t) * math.cos(e), math.sin(e)) for e in (0.1, 0.5, 0.95, 1.45) for t in [2 * math.pi * i / 10 for i in range(10)]]
for ob in sc.objects:
    if ob.name.startswith('pared'):
        ob.hide_viewport = True
dg = bpy.context.evaluated_depsgraph_get()
hidden = 0
keep = []
for ob, e in zip(kept, out):
    m = ob.evaluated_get(dg).matrix_world
    seen = 0
    for i in range(0, 2 * M, 2):
        o = m @ ob.data.vertices[i].co
        c = (o - m.translation).normalized()
        for d in dirs:
            if c.dot(d) > -0.2 and not sc.ray_cast(dg, o + c * 0.03, d, distance=30)[0]:
                seen += 1
    if seen:
        keep.append(e)
    else:
        hidden += 1
out = keep
print('[PIRA] %d ocultos descartados' % hidden)
out.sort(key=lambda e: e[2])
with open(os.path.join(ENT, 'tyre_pyre_poses.json'), 'w', encoding='utf-8', newline='\n') as fh:
    fh.write('[\n' + ',\n'.join(json.dumps(e) for e in out) + '\n]\n')
print('[PIRA] %d neumaticos, %d perdidos, %d aun moviendose, altura %.0f u.' % (len(out), lost, moving, top))
