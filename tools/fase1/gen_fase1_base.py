"""
gen_fase1_base.py  (Fase 1 - base tecnica: cielo, limpieza del template, entidades)
==================================================================================
Edita `<BO3_ROOT>/map_source/zm/zm_montecalo.map` de forma idempotente:

  1. Cielo nocturno nativo: worldspawn + volume_sun -> ssi `zm_factory`,
     skyboxmodel `skybox_zm_factory` (el del bosque no trae xmodel en los Mod Tools).
  2. Quita la geometria vieja de la sala de pruebas del template (14 brushes
     `script_wall` / `script_floor_ceiling` alrededor de 0,0,0) y la barricada
     de ventana que no tiene pared.
  3. Recoloca las entidades del template dentro del circuito (alturas reales
     del suelo jugable, sitios libres de clips):
       - spawns de jugador junto al Bar, al sur del puente (el puente ahora es
         transitable y su tablero estaba encima de los spawns antiguos);
       - puntos de aparicion de zombis (risers) y de perros repartidos;
       - Quick Revive, Caja y escopeta de pared junto al spawn; Juggernog,
         Speed Cola, Double Tap, PaP e interruptor en sus zonas aproximadas del GDD;
       - intermission / intermission_b mirando al Bar y al Paddock;
       - un reflection probe en caja que cubre todo el circuito.

Todas las posiciones salen de tablas al principio del archivo. Ejecutar despues
de gen_fase1_clips.py (usa sus clips para comprobar que los sitios estan libres).

Uso:
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" tools\\fase1\\gen_fase1_base.py [--dry-run]
"""
import os, sys, re, math, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_fase1_clips as CL  # noqa: E402
from mapground import Ground  # noqa: E402

MAP_PATH = CL.MAP_PATH

# Alvaro eligio el del bosque (cp_mi_cairo_infection_bastogne_night), pero su xmodel
# skybox_infection_bastogne_night NO viene en los Mod Tools (el Linker da 'xmodel is missing').
# El unico cielo nocturno que si trae su xmodel es el de Der Riese:
SKY_SSI = 'zm_factory'
SKY_MODEL = 'skybox_zm_factory'

TEMPLATE_BRUSHES = [
    '{A37877BD-04FE-48C8-AA2A-6596D6AC6921}', '{A70F6937-D1D0-4BA5-89D7-1C0F38D604FD}',
    '{0915409C-D0BA-4891-8805-89093B14DDAC}', '{158FFBA6-08E9-4660-B868-10A0CA9267A8}',
    '{867142DB-8BAF-4AB6-B167-C2B483551A30}', '{7376838C-FC72-4A70-968F-ED2D2E292AFA}',
    '{07FAB098-E131-4CE2-A798-143F88E01589}', '{C29638B3-5C46-499C-8EA9-42FE3533BD6A}',
    '{CD09D999-CDF4-454B-9DE8-3BB764D4A9BE}', '{0CC7049F-ED4C-4683-AC24-85888618668E}',
    '{4B675F86-8E59-45D7-87A4-16D19B07560C}', '{78450A89-EA95-4F67-8534-8E821DCB14B1}',
    '{CB8243DD-895C-4ED6-99B7-284C0A399324}', '{B48C0F00-0A6F-48A8-9AE7-AED4728C8DFA}',
]
REMOVE_ENTS = ['{CF481DE2-656D-43B6-9D2B-E623D9C423E6}']  # barricade_reciever_wood (sin pared)

G_WORLD = '{63796985-F5B1-11F1-9084-50BBB5EE4073}'
G_SUN = '{AEEA1C4F-3791-49C1-A92D-E270FB72CC94}'
G_PROBE = '{DFF2674E-2853-4ED2-BECD-BEEEC244455E}'
G_PLAYER_START = '{A461D6F4-EB4F-41A1-96E0-12917846D930}'
G_RESPAWN = '{B539AFA5-D7BE-4F06-B0D4-C10677A8A824}'
G_INITIAL = ['{765AF289-2015-4E05-B15F-47A9B76EB8FB}', '{E9F9D28C-42C4-45FC-BEA2-41A04DFBE7EB}',
             '{F3B58547-7A7F-4762-9E71-9CA4F4D4D28A}', '{FF7DD7CB-6064-4B64-9736-69A57893A0EF}',
             '{D20AB367-4935-4B05-8351-1EA616F240FA}', '{41A2AF19-DADF-47CD-B57C-A41B8659E244}',
             '{76EC74E1-1879-49C5-AD6D-C68795605325}', '{5A279C37-5418-4ECF-A990-A011F983269A}']
G_RISERS = ['{C568EE3B-A898-4679-98BF-E7B1777BD9BB}', '{F2E1084E-7959-4D2B-9172-52811C47A53C}',
            '{471A2013-2994-4F17-B4E6-90D5F613FE87}']
G_DOG = '{1B2A5C7F-822D-4588-9CC9-4E9E3C742D28}'
G_INTER = '{CDC42D12-2EB7-48AA-93FB-00340CFDCB0A}'
G_INTER_B = '{D9EBDBA4-823D-40D1-8C64-3FA529E9207D}'
G_ZSPAWNER = '{ED7CB945-587E-48DC-B750-951D4BCBCF3F}'

# Spawns de jugador: 2 filas de 4 al sur del puente, junto al Bar (z = suelo + 2)
SPAWN_XS = [1460, 1524, 1588, 1652]
SPAWN_YS = [-1300, -1370]
SPAWN_LOOK = (2050, -990)            # miran hacia el Bar

# Prefabs: guid -> (etiqueta, objetivo x, y, desfase de yaw del prefab, mirar a)
# desfase = yaw - direccion_frontal, deducido de como estaban en la sala del template.
PREFABS = {
    '{C928822F-A511-4A5B-8917-315DD36C441E}': ('quick_revive (start_zone, junto al spawn)', (1150, -1300), 90, (1556, -1335)),
    '{E7DD248F-D4E2-495B-9B61-754A7209105C}': ('caja_misteriosa (start_zone, junto al spawn)', (1150, -990), -90, (1556, -1335)),
    '{857BDCD7-4531-4F22-9810-7BAFA84FDF40}': ('juggernog (Zona 2 oeste, muro de neumaticos)', (-1650, -1350), 90, (300, -1200)),
    '{3EEF199B-E31C-4B4E-AEE5-4CA29115A060}': ('speed_cola (Zona 3 recta principal)', (200, -420), 90, (300, -1200)),
    '{B312D909-A6A6-4351-8775-370135DD09A2}': ('double_tap (a repartir: lado este)', (2500, -1700), 90, (300, -1200)),
    '{1127C9B4-8853-4BC7-A81D-DD7CB0A50EBB}': ('pack_a_punch (Zona 4 paddock, junto a las carpas)', (480, -1350), 180, (480, -1000)),
}
# Prefabs pegados a pared
G_WALLBUY = '{CB6324B4-1C5C-4D35-B839-4FD6490D111F}'   # escopeta: pared sur exterior del Bar
BAR_SOUTH_FACE = ((1839.783, -1130.655), (2355.548, -1238.762))   # cara de chapa, hacia fuera = sur
WALLBUY_T = 0.25
G_POWER = '{03FC8C4D-0512-4201-97AA-1B07B23EC1DC}'      # interruptor: pared oeste de la carpa oeste

# Puntos de aparicion de zombis (riser) y de perros: objetivos aproximados
RISER_TARGETS = [(900, -450), (2600, -700), (2600, -1750), (800, -1650), (-300, -900), (-1200, -2100), (-1700, -700), (300, -2100)]
DOG_TARGETS = [(2300, -1900), (-600, -1500), (1000, -400)]

INTERMISSION = ((1000, -1650, 520), (2050, -990, 280))     # camara -> mira al Bar
INTERMISSION_B = ((2750, -450, 500), (700, -1150, 220))    # camara -> mira al puente/paddock

# Un unico reflection_probe en caja (box=1, como exige Radiant) que cubre todo el circuito.
# El del template (caja de 144 u en 4,4,132) daba 'Invalid Setup' y abortaba la iluminacion.
PROBE_ORIGIN = (150, -1000, 300)
PROBE_SIZE_MIN = (2950, 1550, 450)   # hacia -X, -Y, -Z desde el origen
PROBE_SIZE_MAX = (2950, 1550, 600)   # hacia +X, +Y, +Z
PROBES = []                          # probes extra (x, y) si hicieran falta
PROBE_HEIGHT = 128

BEGIN_ENTS = '// === BEGIN_AUTO_MONTECALO_FASE1_ENTS ==='
END_ENTS = '// === END_AUTO_MONTECALO_FASE1_ENTS ==='


# ------------------------------------------------------------------ helpers .map
class MapDoc:
    def __init__(self, text):
        self.nl = '\r\n' if '\r\n' in text else '\n'
        self.lines = text.split(self.nl)

    def text(self):
        return self.nl.join(self.lines)

    def _block_end(self, start):
        depth = 0
        for i in range(start, len(self.lines)):
            s = self.lines[i].strip()
            if s == '{':
                depth += 1
            elif s == '}':
                depth -= 1
                if depth == 0:
                    return i
        raise RuntimeError('bloque sin cerrar en linea %d' % start)

    def find_entity(self, guid):
        for i, l in enumerate(self.lines):
            if l == 'guid "%s"' % guid and self.lines[i - 1].strip() == '{':
                return i - 1, self._block_end(i - 1)
        return None

    def find_brush(self, guid):
        for i, l in enumerate(self.lines):
            if l.strip() == 'guid "%s"' % guid and l.startswith(' ') and self.lines[i - 1].strip() == '{':
                return i - 1, self._block_end(i - 1)
        return None

    def remove_block(self, rng):
        a, b = rng
        if a > 0 and self.lines[a - 1].startswith('// '):
            a -= 1
        del self.lines[a:b + 1]

    def set_kv(self, guid, key, value):
        rng = self.find_entity(guid)
        if rng is None:
            raise RuntimeError('No encuentro la entidad %s' % guid)
        a, b = rng
        depth = 0
        cls = None
        for i in range(a, b + 1):
            s = self.lines[i].strip()
            if s == '{':
                depth += 1; continue
            if s == '}':
                depth -= 1; continue
            if depth == 1:
                m = re.match(r'^"([^"]+)" ', s)
                if m and m.group(1) == key:
                    self.lines[i] = '"%s" "%s"' % (key, value); return
                if m and m.group(1) == 'classname':
                    cls = i
        self.lines.insert(cls + 1, '"%s" "%s"' % (key, value))

    def get_kv(self, guid, key):
        a, b = self.find_entity(guid)
        for i in range(a, b + 1):
            m = re.match(r'^"%s" "(.*)"$' % re.escape(key), self.lines[i])
            if m:
                return m.group(1)
        return None


def fmt(x):
    return ('%.2f' % x).rstrip('0').rstrip('.')


def yaw_to(src, dst):
    return math.degrees(math.atan2(dst[1] - src[1], dst[0] - src[0])) % 360


def look_angles(cam, tgt):
    dx, dy, dz = tgt[0] - cam[0], tgt[1] - cam[1], tgt[2] - cam[2]
    pitch = math.degrees(math.atan2(-dz, math.hypot(dx, dy)))
    return '%s %s 0' % (fmt(pitch), fmt(yaw_to(cam, tgt)))


# ------------------------------------------------------------------ espacio libre
class FreeSpace:
    def __init__(self, ground, clip_brushes):
        self.g = ground
        self.rects = [[(p[0], p[1]) for p in vv[:4]] for n, vv in clip_brushes]

    def blocked(self, x, y, m):
        if 1640 <= x <= 2470 and -1280 <= y <= -700:      # Bar
            return True
        for poly in self.rects:
            ok = True
            for k in range(4):
                a = poly[k]; b = poly[(k + 1) % 4]
                ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey) or 1
                if (ex * (y - a[1]) - ey * (x - a[0])) / L < -m:
                    ok = False; break
            if ok:
                return True
        return False

    def free(self, x, y, m=48):
        return self.g.z(x, y) is not None and not self.blocked(x, y, m)

    def nearest(self, x, y, m=48, step=16, rmax=600):
        if self.free(x, y, m):
            return (x, y)
        for r in range(step, rmax, step):
            best = None
            for k in range(int(2 * math.pi * r / step) + 1):
                a = k * step / float(r)
                px, py = x + r * math.cos(a), y + r * math.sin(a)
                if self.free(px, py, m):
                    return (round(px), round(py))
        raise RuntimeError('Sin sitio libre cerca de %s' % ((x, y),))


# ------------------------------------------------------------------ main
def struct_text(guid, kv):
    out = ['{', 'guid "%s"' % guid]
    out += ['"%s" "%s"' % (k, v) for k, v in kv]
    out.append('}')
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    with open(MAP_PATH, 'r', encoding='utf-8', newline='') as fh:
        text = fh.read()
    if 'BEGIN_AUTO_MONTECALO_FASE2_ENTS' in text:
        # La Fase 2 (tools/fase2/gen_fase2.py) ya recoloco perks, caja, spawners y zonas:
        # volver a ejecutar este script desharia ese trabajo.
        sys.exit('[BASE] El .map ya tiene la Fase 2. No ejecutes gen_fase1_base.py; usa tools/fase2/gen_fase2.py.')
    doc = MapDoc(text)
    ground = Ground(text)
    clips, _ = CL.build('walkable')
    fs = FreeSpace(ground, clips)
    report = []

    def z_at(x, y, up=0.0):
        return round(ground.z(x, y) + up, 1)

    # 1. cielo
    doc.set_kv(G_WORLD, 'skyboxmodel', SKY_MODEL)
    doc.set_kv(G_WORLD, 'ssi', SKY_SSI)
    doc.set_kv(G_SUN, 'ssi', SKY_SSI)
    doc.set_kv(G_SUN, 'ssi1', SKY_SSI)
    report.append('cielo: %s / %s' % (SKY_MODEL, SKY_SSI))

    # 2. limpieza del template
    n = 0
    for gd in TEMPLATE_BRUSHES:
        r = doc.find_brush(gd)
        if r:
            doc.remove_block(r); n += 1
    for gd in REMOVE_ENTS:
        r = doc.find_entity(gd)
        if r:
            doc.remove_block(r); n += 1
    report.append('quitados del template: %d bloques' % n)

    # 3a. spawns de jugador
    spots = [(x, y) for y in SPAWN_YS for x in SPAWN_XS]
    for gd, (x, y) in zip(G_INITIAL, spots):
        if not fs.free(x, y, 40):
            raise RuntimeError('spawn %s bloqueado' % ((x, y),))
        doc.set_kv(gd, 'origin', '%s %s %s' % (x, y, fmt(z_at(x, y, 2))))
        doc.set_kv(gd, 'angles', '0 %s 0' % fmt(yaw_to((x, y), SPAWN_LOOK)))
    cx = sum(s[0] for s in spots) / len(spots); cy = sum(s[1] for s in spots) / len(spots)
    for gd in (G_RESPAWN, G_PLAYER_START):
        doc.set_kv(gd, 'origin', '%s %s %s' % (fmt(cx), fmt(cy), fmt(z_at(cx, cy, 2))))
        doc.set_kv(gd, 'angles', '0 %s 0' % fmt(yaw_to((cx, cy), SPAWN_LOOK)))
    report.append('spawns jugador: x %s, y %s (centro %s,%s)' % (SPAWN_XS, SPAWN_YS, fmt(cx), fmt(cy)))

    # 3b. prefabs exentos
    for gd, (label, (tx, ty), off, look) in PREFABS.items():
        x, y = fs.nearest(tx, ty, 56)
        face = yaw_to((x, y), look)
        doc.set_kv(gd, 'origin', '%s %s %s' % (x, y, fmt(z_at(x, y))))
        doc.set_kv(gd, 'angles', '0 %s 0' % fmt((face + off) % 360))
        report.append('%s -> %s,%s z=%s' % (label, x, y, fmt(z_at(x, y))))

    # 3c. escopeta en la pared sur del Bar
    (ax, ay), (bx, by) = BAR_SOUTH_FACE
    dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy); nx, ny = dy / L, -dx / L   # normal hacia fuera (sur)
    px, py = ax + dx * WALLBUY_T + nx * 1.5, ay + dy * WALLBUY_T + ny * 1.5
    face = math.degrees(math.atan2(ny, nx)) % 360
    doc.set_kv(G_WALLBUY, 'origin', '%s %s %s' % (fmt(px), fmt(py), fmt(z_at(px + nx * 24, py + ny * 24))))
    doc.set_kv(G_WALLBUY, 'angles', '0 %s 0' % fmt((face - 90) % 360))
    report.append('escopeta de pared -> %s,%s (pared sur del Bar)' % (fmt(px), fmt(py)))

    # 3d. interruptor en la cara oeste de la lona oeste de la carpa oeste
    wb = [vv for nme, vv in clips if nme == 'mc_bldg_box_west']
    # la pieza mas al oeste con al menos 48 u de largo, y su arista mas al oeste
    best = None
    for vv in wb:
        pts = [(p[0], p[1]) for p in vv[:4]]
        for k in range(4):
            p, q = pts[k], pts[(k + 1) % 4]
            Ln = math.hypot(q[0] - p[0], q[1] - p[1])
            mxx = (p[0] + q[0]) / 2
            if Ln >= 48 and (best is None or mxx < best[0]):
                best = (mxx, p, q)
    _, p, q = best
    ex, ey = q[0] - p[0], q[1] - p[1]; Ln = math.hypot(ex, ey)
    nx, ny = -ey / Ln, ex / Ln
    if nx > 0:
        nx, ny = -nx, -ny                                  # hacia el oeste (fuera)
    sx, sy = (p[0] + q[0]) / 2 + nx * 1.5, (p[1] + q[1]) / 2 + ny * 1.5
    face = math.degrees(math.atan2(ny, nx)) % 360
    doc.set_kv(G_POWER, 'origin', '%s %s %s' % (fmt(sx), fmt(sy), fmt(z_at(sx + nx * 24, sy + ny * 24))))
    doc.set_kv(G_POWER, 'angles', '0 %s 0' % fmt((face + 90) % 360))
    report.append('interruptor -> %s,%s (lona oeste de la carpa oeste)' % (fmt(sx), fmt(sy)))

    # 3e. risers y perros
    riser_pts = [fs.nearest(x, y, 48) for x, y in RISER_TARGETS]
    for gd, (x, y) in zip(G_RISERS, riser_pts[:3]):
        doc.set_kv(gd, 'origin', '%s %s %s' % (x, y, fmt(z_at(x, y))))
        doc.set_kv(gd, 'script_string', 'find_flesh')
    dog_pts = [fs.nearest(x, y, 48) for x, y in DOG_TARGETS]
    doc.set_kv(G_DOG, 'origin', '%s %s %s' % (dog_pts[0][0], dog_pts[0][1], fmt(z_at(*dog_pts[0]))))
    sx, sy = riser_pts[0]
    doc.set_kv(G_ZSPAWNER, 'origin', '%s %s %s' % (sx, sy, fmt(z_at(sx, sy, 16))))
    report.append('risers: %s' % riser_pts)
    report.append('perros: %s' % dog_pts)

    # 3f. intermission
    cam, tgt = INTERMISSION
    doc.set_kv(G_INTER, 'origin', '%s %s %s' % cam)
    doc.set_kv(G_INTER, 'angles', look_angles(cam, tgt))
    cam, tgt = INTERMISSION_B
    doc.set_kv(G_INTER_B, 'origin', '%s %s %s' % cam)
    doc.set_kv(G_INTER_B, 'angles', look_angles(cam, tgt))

    # 3g. reflection probe del template -> primer punto, esferico
    doc.set_kv(G_PROBE, 'origin', '%s %s %s' % PROBE_ORIGIN)
    doc.set_kv(G_PROBE, 'box', '1')
    doc.set_kv(G_PROBE, 'size_min', '%s %s %s' % PROBE_SIZE_MIN)
    doc.set_kv(G_PROBE, 'size_max', '%s %s %s' % PROBE_SIZE_MAX)
    doc.set_kv(G_PROBE, 'blend_mins', '64 64 64')
    doc.set_kv(G_PROBE, 'blend_maxs', '64 64 64')
    doc.set_kv(G_PROBE, 'in_play_space', '0')   # no disponible con lados > 1000
    pa, pb = doc.find_entity(G_PROBE)
    probe_kv = []
    for i in range(pa + 2, pb):
        m = re.match(r'^"([^"]+)" "(.*)"$', doc.lines[i])
        if m and m.group(1) not in ('origin',):
            probe_kv.append((m.group(1), m.group(2)))

    # 4. entidades nuevas (bloque regenerado)
    txt = doc.text()
    pat = re.compile(re.escape(BEGIN_ENTS) + r'.*?' + re.escape(END_ENTS) + r'(\r?\n)?', re.DOTALL)
    txt = pat.sub('', txt)
    doc = MapDoc(txt)
    new = [BEGIN_ENTS]
    k = 0
    for (x, y) in riser_pts[3:]:
        new += struct_text('{F1E0%04X-F5B1-11F1-9084-50BBB5EE4073}' % k, [
            ('classname', 'script_struct'), ('origin', '%s %s %s' % (x, y, fmt(z_at(x, y)))), ('angles', '0 0 0'),
            ('script_noteworthy', 'riser_location'), ('script_string', 'find_flesh'),
            ('targetname', 'start_zone_spawners'), ('_color', '1 0 0')]); k += 1
    for (x, y) in dog_pts[1:]:
        new += struct_text('{F1E0%04X-F5B1-11F1-9084-50BBB5EE4073}' % k, [
            ('classname', 'script_struct'), ('origin', '%s %s %s' % (x, y, fmt(z_at(x, y)))),
            ('script_noteworthy', 'dog_location'), ('targetname', 'start_zone_spawners'), ('_color', '1 0 0')]); k += 1
    for (x, y) in PROBES:
        new += struct_text('{F1E0%04X-F5B1-11F1-9084-50BBB5EE4073}' % k,
                           [('classname', 'reflection_probe'), ('origin', '%s %s %s' % (x, y, fmt(z_at(x, y, PROBE_HEIGHT))))] + probe_kv); k += 1
    new.append(END_ENTS)
    while doc.lines and doc.lines[-1] == '':
        doc.lines.pop()
    doc.lines += new + ['']
    report.append('entidades nuevas: %d (risers %d, perros %d, probes %d)' % (k, len(riser_pts) - 3, len(dog_pts) - 1, len(PROBES)))

    for r in report:
        print('[BASE]', r)
    if not a.dry_run:
        with open(MAP_PATH, 'w', encoding='utf-8', newline='') as fh:
            fh.write(doc.text())
        print('[MAP] actualizado: %s' % MAP_PATH)


if __name__ == '__main__':
    main()
