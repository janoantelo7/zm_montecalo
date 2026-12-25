"""place_giant_f5.py - Fase 5 de mejoras inspiradas en The Giant: lo que hace falta en el .map.

Bloque idempotente BEGIN/END_AUTO_MONTECALO_GIANT_F5 en la capa `000_Global/15_Mejoras_Giant`.
NO coloca ninguna luz (las farolas que esperan a la electricidad son las que ya habia y
salen de tools/fase2/gen_lighting.py). Coloca:
  1. Reaparicion por zona: un `player_respawn_point` por zona con 4 puntos cada uno
     (y corrige el `script_noteworthy` del original: `start_room` no era ninguna zona).
  2. Secretos: 3 objetos de la cancion y 4 radios de lore.
  3. 4.a caja misteriosa (Carretera) y 4 armas de pared pegadas a paredes fisicas reales.
  4. Trampa de fuego `road_trap` en el hueco de la puerta 6 y pilotos de las dos trampas.
  5. Altavoces de megafonia y emisores de sonido ambiente.
  6. Volumenes de reverberacion (la niebla y la exposicion se quitaron: tapaban la pista).

Los puntos se piden como objetivo y se mueven a la celda libre mas cercana (rejilla de
zonelib + vertices reales de los modelos + separacion con perks, cajas, spawners...).

Uso (con el .map cerrado en Radiant, despues de gen_fase2/3 y gen_lighting):
  uv run --offline --with numpy python tools/entorno/place_giant_f5.py [--dry-run] [--map RUTA] [--png RUTA]
"""
import argparse
import glob
import math
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'fase2'), os.path.join(REPO, 'tools', 'bar_interior')]

import zonelib as ZL                   # noqa: E402
import gen_fase2 as G2                 # noqa: E402
import gen_bar_interior as BAR         # noqa: E402
import xbin_mesh                       # noqa: E402

LAYER = '000_Global/15_Mejoras_Giant'
B = '// === BEGIN_AUTO_MONTECALO_GIANT_F5 ==='
E = '// === END_AUTO_MONTECALO_GIANT_F5 ==='
OLD_RESPAWN = '{B539AFA5-D7BE-4F06-B0D4-C10677A8A824}'
ZONES = ('start_zone', 'recta_meta_zone', 'curva_sur_zone', 'paddock_central_zone', 'carretera_heli_zone')

# ------------------------------------------------------------------ que se coloca y donde
RESPAWN = {'recta_meta_zone': (900, -640), 'curva_sur_zone': (-1500, -1850),
           'paddock_central_zone': (300, -1330), 'carretera_heli_zone': (900, -250)}

MUSIC = [('start_zone', (2600, -1130)), ('curva_sur_zone', (-1980, -2300)), ('recta_meta_zone', (-1760, -520))]
RADIOS = [(1, 'start_zone', (2250, -900)), (2, 'recta_meta_zone', (300, -470)),
          (3, 'paddock_central_zone', (560, -1010)), (4, 'carretera_heli_zone', (1830, -500))]

CHEST = ('chest_carretera', 'carretera_heli_zone', (-1700, 60))
# Armas de pared pegadas a ras (1.5 u.) de paredes fisicas altas reales (Bar, lona ciega de Boxes y valla de madera).
# Nota: `spawnable_weapon_frag_grenade.map` trae tiza en y=-4 y trigger en y=-2.5, por eso su origen va +6 u. fuera del muro.
# Tupla: (arma, zona, (x, y, z), yaw_deg) o (arma, zona, (x, y, z), yaw_deg, chalk_model, world_model) si no hay prefab nativo.
WALLBUYS = [
    ('frag_grenade', 'start_zone',           (2389.89, -1107.61, 218.03), 257.86),  # pared este exterior del Bar (+4.5 u. para sacar y=-4/-2.5 del muro)
    ('smg_fastfire', 'recta_meta_zone',      (1004.92,  -501.27, 189.79), 168.50),  # valla norte de madera (cara pista)
    ('ar_accurate',  'paddock_central_zone', ( 793.86,  -997.88, 177.74), 168.56, 'mc_prop_wallbuy_icr', 'wpn_t7_ar_isr27_world'),  # ICR-1 en tramo libre de la lona norte (carpa este Boxes)
    ('ar_marksman',  'carretera_heli_zone',  (-221.57,  -247.47, 131.45), 348.46),  # valla norte de madera (cara Carretera)
]

DOOR6 = ((291, -340), (445, -371))
SPEAKER_POLES = ((-1975, -1240), (-260, -190), (740, -375), (520, -2035), (-1100, 265), (2620, -385), (1480, -1730))
HUM_POLES = ((740, -375), (-260, -190), (1480, -1730), (520, -2035))

_gid = [0]


def guid():
    _gid[0] += 1
    return '{F5A1%04X-F5B1-11F1-9084-50BBB5EE4073}' % _gid[0]


G2.guid = guid
fm = G2.fm


def ent(kv, brushes=None):
    out = ['{', 'guid "%s"' % guid(), 'layer "%s"' % LAYER]
    out += ['"%s" "%s"' % (k, v) for k, v in kv]
    for i, br in enumerate(brushes or []):
        out += ['// brush %d' % i] + br
    return out + ['}']


def v3(p):
    return ' '.join(fm(c) for c in p)


def struct(tn, p, yaw=None, **kw):
    kv = [('classname', 'script_struct'), ('targetname', tn), ('origin', v3(p))]
    if yaw is not None:
        kv.append(('angles', '0 %s 0' % fm(yaw % 360)))
    return ent(kv + [(k, str(v)) for k, v in kw.items()])


def prop(model, p, yaw):
    return ent([('classname', 'misc_model'), ('model', model), ('origin', v3(p)), ('angles', '0 %s 0' % fm(yaw % 360)),
                ('lightingstate1', '1'), ('lightingstate2', '1'), ('lightingstate3', '1'), ('lightingstate4', '1'),
                ('modelscale', '1'), ('static', '1')])


def use_trigger(tn, p, half=34, h=84, **kw):
    kv = [('classname', 'trigger_use'), ('targetname', tn), ('spawnflags', '0')] + [(k, str(v)) for k, v in kw.items()]
    x, y, z = p
    return ent(kv, [G2.brush(G2.aabb(x - half, y - half, x + half, y + half, z - 8, z + h), 'trigger', layer=LAYER)])


def prism(poly, z0, z1, tex):
    return G2.brush([(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly], tex, layer=LAYER)


# ------------------------------------------------------------------ sitio libre
class Spots:
    def __init__(self, text):
        self.grid = ZL.Grid(text)
        rep, self.masks, _, ok = ZL.analyse(self.grid)
        if not ok:
            sys.exit('[GIANT_F5] zonas con problemas:\n' + '\n'.join(rep))
        self.busy = self.grid.blk.copy()
        self._stamp_models(text)
        self._stamp_entities(text)
        for c in ZL.CFG['cuts']:
            if c['kind'] == 'door':              # paso de las puertas siempre despejado
                (ax, ay), (bx, by) = c['a'], c['b']
                for t in np.linspace(0, 1, 9):
                    self.block(ax + (bx - ax) * t, ay + (by - ay) * t, 75)
        self.marks = []

    def block(self, x, y, r):
        self.busy |= (ZL.GX - x) ** 2 + (ZL.GY - y) ** 2 <= r * r

    def _stamp_models(self, text):
        """Vertices de los modelos propios (origen 0 0 0) a la altura del cuerpo."""
        used = set(re.findall(r'"model" "(mc_[^"]+)"', text))
        for path in glob.glob(os.path.join(REPO, 'model_export', 'zm_montecalo', '**', '*.XMODEL_BIN'), recursive=True):
            name = os.path.basename(path)[:-11]
            m = re.search(r'"model" "%s"\n(?:"[^\n]*\n)*?"origin" "0 0 0"' % re.escape(name), text)
            if name not in used or not (m or re.search(r'"origin" "0 0 0"\n(?:"[^\n]*\n)*?"model" "%s"' % re.escape(name), text)):
                continue
            v = np.array(xbin_mesh.parse(path)[0])
            i = ((v[:, 0] - ZL.X0) / ZL.C).astype(int); j = ((v[:, 1] - ZL.Y0) / ZL.C).astype(int)
            ok = (i >= 0) & (i < ZL.NX) & (j >= 0) & (j < ZL.NY)
            i, j, z = i[ok], j[ok], v[ok, 2]
            h = z - np.nan_to_num(self.grid.gz[j, i], nan=-9999)
            k = (h > 8) & (h < 80)
            self.busy[j[k], i[k]] = True

    def _stamp_entities(self, text):
        for m in re.finditer(r'^\{\n(?:(?!\{|\}).*\n)*?\}', text, re.M):
            kv = dict(re.findall(r'^"([^"]+)" "([^"]*)"', m.group(0), re.M))
            if 'origin' not in kv or kv.get('classname') in ('light', 'reflection_probe', 'misc_volume_decal'):
                continue
            x, y, z = [float(c) for c in kv['origin'].split()[:3]]
            if (x, y) == (0, 0):
                continue
            md, tn, sn = kv.get('model', ''), kv.get('targetname', ''), kv.get('script_noteworthy', '')
            g = self.grid.ground.z(x, y)
            if g is not None and z > g + 90:
                continue                        # colgado o en la cabina
            if 'barricade_reciever' in md:
                r = 110
            elif 'vending_' in md or 'magic_box' in md or 'power_switch' in md or tn == 'treasure_chest_use' or tn.startswith('mc_tp'):
                r = 75
            elif 'spawnable_weapon' in md or 'aether' in tn or 'electrical_box' in md or 'kiosk' in md:
                r = 60
            elif 'location' in sn or 'initial_spawn' in tn or tn.startswith('heli_exfil'):
                r = 48
            elif 'fx' in tn or tn == 'kart_engine_fx':
                r = 30
            elif md:
                r = 34
            else:
                continue
            self.block(x, y, r)

    def find(self, what, zone, target, clear=24, wall=False, keep=40):
        mask = self.masks[zone] & ~self.busy
        ok = G2.free_spots(self.grid, mask, clear)
        if wall:                                 # pegado a una barrera: el fondo del mueble hacia ella
            near = np.zeros_like(ok); b = self.grid.blk
            r = int(math.ceil((clear + 14) / ZL.C))
            for dj, di in ((r, 0), (-r, 0), (0, r), (0, -r)):
                near |= np.roll(np.roll(b, dj, 0), di, 1)
            ok = ok & near
        x, y = G2.nearest_cell(ok, *target)
        d = math.hypot(x - target[0], y - target[1])
        face = G2.away_from_wall(self.grid, x, y)
        self.block(x, y, keep)
        self.marks.append((x, y, what))
        print('[GIANT_F5] %-26s %-21s %5.0f %6.0f%s' % (what, zone, x, y, '   (movido %d u)' % d if d > 90 else ''))
        return (x, y, G2.zgr(self.grid, x, y)), (0.0 if face is None else face)


def build(text):
    s = Spots(text)
    new = []

    # 1) reaparicion por zona
    for zone, tgt in RESPAWN.items():
        c, _ = s.find('respawn ' + zone[:10], zone, tgt, clear=64, keep=80)
        yaw = G2.yaw_of(ZL.CFG['seeds'][zone][0] - c[0], ZL.CFG['seeds'][zone][1] - c[1])
        tn = zone + '_respawns'
        new += struct('player_respawn_point', c, yaw, script_noteworthy=zone, script_int=2000, radius=2000, target=tn)
        for k, (dx, dy) in enumerate(((-28, -28), (28, -28), (-28, 28), (28, 28)), 1):
            x, y = c[0] + dx, c[1] + dy
            new += struct(tn, (x, y, G2.zgr(s.grid, x, y) + 2), yaw, script_int=k, script_noteworthy='player_%d' % k)

    # 2) secretos (sin taller ni construibles en Boxes)
    for zone, tgt in MUSIC:
        p, face = s.find('montecalo_music_ee', zone, tgt, clear=16, wall=True)
        new += prop('p7_zm_teddybear_sitting', (p[0], p[1], p[2] + 1), face + 90) + use_trigger('montecalo_music_ee', p, h=48)
    for n, zone, tgt in RADIOS:
        p, face = s.find('montecalo_lore_radio %d' % n, zone, tgt, clear=16, wall=n != 4)
        new += prop('p7_zm_der_radio_receiver', p, face) + use_trigger('montecalo_lore_radio', p, h=48, script_int=n)

    # 4) caja y armas de pared (mismo criterio que gen_fase2.py)
    name, zone, tgt = CHEST
    p, face = s.find(name, zone, tgt, clear=48, wall=True, keep=80)
    yaw = ('angles', '0 %s 0' % fm((face - 90) % 360))
    new += ent(G2.ZBARRIER_KV[:1] + [('origin', v3(p)), yaw, ('script_noteworthy', name + '_zbarrier')] + G2.ZBARRIER_KV[1:])
    new += ent([('classname', 'script_struct'), ('origin', v3(p)), yaw, ('script_noteworthy', name),
                ('targetname', 'treasure_chest_use'), ('zombie_cost', '950')])
    for wb in WALLBUYS:
        wname, zone, (x, y, z), yaw_deg = wb[:4]
        s.marks.append((x, y, wname)); s.block(x, y, 60)
        print('[GIANT_F5] %-26s %-21s %5.0f %6.0f (yaw %.1f)' % ('arma ' + wname, zone, x, y, yaw_deg))
        if len(wb) == 6:
            chalk_model, world_model = wb[4], wb[5]
            tgt_name = 'mc_wb_' + wname
            new += prop(chalk_model, (x, y, z + 55.0), yaw_deg)
            new += struct('weapon_upgrade', (x, y, z + 56.0), yaw_deg,
                          zombie_weapon_upgrade=wname, target=tgt_name, _color='1 0 0')
            new += struct(tgt_name, (x, y, z + 54.0), yaw_deg, model=world_model, _color='1 0 0')
        else:
            new += ent([('classname', 'misc_prefab'), ('model', '_prefabs/zm/zm_core/spawnable_weapon_%s.map' % wname),
                        ('origin', v3((x, y, z))), ('angles', '0 %s 0' % fm(yaw_deg))])

    # 5) trampa de fuego de la puerta 6
    (ax, ay), (bx, by) = DOOR6
    L = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / L, (by - ay) / L; nx, ny = -uy, ux
    if ny < 0:
        nx, ny = -nx, -ny                        # n apunta a la Carretera (norte)
    at = lambda t, d: (ax + ux * t + nx * d, ay + uy * t + ny * d)
    zs = [G2.zgr(s.grid, *at(t, d)) for t in (0, L / 2, L) for d in (-60, 0, 60)]
    new += ent([('classname', 'trigger_multiple'), ('targetname', 'road_trap_damage'), ('spawnflags', '0')],
               [prism([at(4, -56), at(L - 4, -56), at(L - 4, 56), at(4, 56)], min(zs) - 16, max(zs) + 110, 'trigger')])
    for t in np.linspace(22, L - 22, 4):
        x, y = at(t, 0)
        new += struct('road_trap_fx', (x, y, G2.zgr(s.grid, x, y) + 2))
    for zone, d in (('recta_meta_zone', -110), ('carretera_heli_zone', 110)):
        p, face = s.find('road_trap_trigger', zone, at(L + 50, d), clear=20, wall=True, keep=60)
        back = math.radians(face)                # el armario va pegado a la valla, con el frente (+Y) hacia fuera
        q = (p[0] - 16 * math.cos(back), p[1] - 16 * math.sin(back), p[2])
        new += prop('p7_electrical_box_tall_red', q, face - 90) + use_trigger('road_trap_trigger', p, half=36)
        new += struct('road_trap_light', (q[0], q[1], q[2] + 86))
    for m in re.finditer(r'"targetname" "chicane_trap_trigger"\n(?:"[^\n]*\n)*// brush 0\n\{\n(.*?)\n\}', text, re.S):
        P = np.array([[float(c) for c in g] for g in re.findall(r'\( ([-\d.]+) ([-\d.]+) ([-\d.]+) \)', m.group(1))])
        c = (P.min(0) + P.max(0)) / 2
        new += struct('chicane_trap_light', (c[0], c[1], G2.zgr(s.grid, c[0], c[1]) + 86))

    # 6) megafonia y sonido ambiente
    poles = {tuple(int(round(v)) for v in p['xy']): float(p['face']) for p in ZL.CFG['lighting']['poles']}
    for xy in SPEAKER_POLES:
        a = math.radians(poles[xy]); z = (s.grid.ground.z(*xy) or 0.0) + 190
        new += prop('p7_wall_mounted_loud_speaker', (xy[0] + 5 * math.cos(a), xy[1] + 5 * math.sin(a), z), poles[xy])
        new += struct('mc_pa_speaker', (xy[0] + 24 * math.cos(a), xy[1] + 24 * math.sin(a), z))
    on_power = {tuple(int(round(v)) for v in p['xy']): p.get('power') for p in ZL.CFG['lighting']['poles']}
    for xy in HUM_POLES:
        z = (s.grid.ground.z(*xy) or 0.0) + 120
        kw = {'script_string': 'power'} if on_power[xy] else {}
        new += struct('mc_snd_emitter', (xy[0], xy[1], z), script_sound='mc_amb_hum_loop', **kw)
    fires = re.findall(r'"script_string" "barrel_fire_light"\n"origin" "([^"]+)"', text)
    if not fires:
        sys.exit('[GIANT_F5] No encuentro los fuegos de place_giant_f3.py')
    for o in fires:
        new += struct('mc_snd_emitter', [float(c) for c in o.split()], script_sound='mc_amb_fire_loop')
    for o in ((1385, -1160, 330), (1956, -428, 260), (-1500, -1160, 90)):   # puente, helicoptero, puerta 3
        new += struct('mc_snd_emitter', o, script_sound='mc_amb_metal', script_string='oneshot')
    new += struct('mc_snd_emitter', (0, -1000, 300), script_sound='mc_amb_wind_loop')

    # 7) volumenes
    # Sin niebla (volume_worldfog / volume_litfog) ni volume_exposure: el 24-dic dejaron la pista tapada por
    # un gris uniforme en partida. No volver a ponerlos sin probarlos antes en el juego.
    sx = [((x - BAR.P0[0]) * BAR.ux + (y - BAR.P0[1]) * BAR.uy, (x - BAR.P0[0]) * BAR.nx + (y - BAR.P0[1]) * BAR.ny) for x, y in BAR.OUTLINE]
    s0, s1 = min(p[0] for p in sx), max(p[0] for p in sx); t0, t1 = min(p[1] for p in sx), max(p[1] for p in sx)
    bar = [BAR.W2(s0, t0), BAR.W2(s1, t0), BAR.W2(s1, t1), BAR.W2(s0, t1)]
    print('[GIANT_F5] Bar %s' % [tuple(round(c) for c in p) for p in bar])
    a = math.radians(-11.838); ca, sa = math.cos(a), math.sin(a)     # cabina PaP sobre el Bar
    cab = [(2020 + dx * ca - dy * sa, -970 + dx * sa + dy * ca) for dx, dy in ((-140, -156), (88, -156), (88, 156), (-140, 156))]
    for poly, z0, z1, room in ((bar, 216, 362, 'mc_room_bar'), (cab, 374, 494, 'mc_room_cabin')):
        new += room_trigger(room, [prism(poly, z0, z1, 'trigger')])
    a = math.radians(-11.443); ca, sa = math.cos(a), math.sin(a)    # carpas de Boxes (gen_paddock_tents.py)
    tents = [prism([(105.20 + dx * ca - dy * sa, -972.25 + dx * sa + dy * ca) for dx, dy in ((0, -94), (765, -94), (765, 114), (0, 114))],
                   120, 300, 'trigger')]
    new += room_trigger('mc_room_tent', tents)
    return new, s


def room_trigger(room, brushes):
    return ent([('classname', 'trigger_multiple'), ('targetname', 'ambient_package'), ('script_ambientroom', room),
                ('script_ambientpriority', '1'), ('CLIENTSIDE_TRIGGER', '1'), ('AI_ALLIES', '1'), ('AI_AXIS', '1'),
                ('AI_NEUTRAL', '1'), ('spawnflags', '135')], brushes)


def preview(path, s):
    img = np.zeros((ZL.NY, ZL.NX, 3), np.uint8) + 30
    for zn, m in s.masks.items():
        img[m] = (np.array(ZL.COL[zn]) * 0.45).astype(np.uint8)
    img[s.busy] = (img[s.busy] * 0.5).astype(np.uint8)
    img[s.grid.blk] = (200, 200, 200)
    for x, y, what in s.marks:
        col = (255, 255, 0) if '_' in what and what.split('_')[0] in ('sentry', 'overdrive') else (255, 60, 60)
        j, i = ZL.cell(x, y)
        img[max(0, j - 3):j + 4, max(0, i - 3):i + 4] = col
    ZL.png(path, img[::-1])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--map', default=ZL.MAP_PATH)
    ap.add_argument('--png')
    a = ap.parse_args()
    with open(a.map, encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    text = re.sub(re.escape(B) + r'.*?' + re.escape(E) + r'\n?', '', text, flags=re.S)
    if '"%s" flags' % LAYER not in text:
        text, n = re.subn(r'^("000_Global/14_Ambientacion" flags[^\n]*\n)', r'\1"%s" flags \n' % LAYER, text, count=1, flags=re.M)
        if n != 1:
            sys.exit('[GIANT_F5] No encuentro la capa 000_Global/14_Ambientacion en la cabecera del .map.')
    doc = G2.MapDoc(text)
    doc.set_kv(OLD_RESPAWN, 'script_noteworthy', 'start_zone')
    text = doc.text()

    new, s = build(text)
    block = '\n'.join([B] + new + [E]) + '\n'
    bad = [g for g in re.findall(r'guid "\{([^}]+)\}"', block) if not re.fullmatch(r'[0-9A-Fa-f-]+', g)]
    assert not bad, bad[:3]
    assert '"classname" "light"' not in block
    if a.png:
        preview(a.png, s)
    print('[GIANT_F5] %d entidades' % sum(1 for l in new if l.startswith('"classname"')))
    if a.dry_run:
        return
    with open(a.map, 'w', encoding='utf-8', newline='') as fh:
        fh.write((text.rstrip('\n') + '\n' + block).replace('\n', nl))
    print('[GIANT_F5] actualizado: %s' % a.map)


if __name__ == '__main__':
    main()
