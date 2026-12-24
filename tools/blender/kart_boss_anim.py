"""
kart_boss_anim.py - esqueletos y animaciones de "El Piloto" (la usa create_kart_pilot_boss.py --export).

Las animaciones se calculan aqui, sin fotogramas a mano: para cambiar un movimiento se toca un numero de
"Ajustes" y se vuelve a ejecutar tools/blender/gen_kart_boss.py. Kart y piloto son dos modelos con el mismo
origen (suelo, centro del kart, +X = morro) y comparten los movimientos de `kart_base`, por eso el piloto
sigue sentado y con las manos en el volante mientras el kart se inclina.

Todos los huesos estan sin rotar en reposo. Una pose es {hueso: matriz 4x4 que lleva del reposo a la pose}.
Giros: +Z = izquierda, +Y = cabecear hacia delante, +X = tumbar hacia la derecha.
"""
import math

from mathutils import Matrix, Quaternion, Vector

import kart_boss_mesh as K

FPS = 30
# --- Ajustes ----------------------------------------------------------------
DRIVE_FRAMES = 60               # duracion del bucle de marcha (2 s a velocidad 1)
PILOT_LOOPS = 2                 # el bucle del piloto dura 2 del kart (4 s), para que no se note que se repite
REV_REAR, REV_FRONT = 10, 11    # vueltas enteras por bucle; 10 traseras en 2 s = 198 u/s (KART_ANIM_SPEED del .gsc)
STEER_TYRES = 22                # grados que giran las ruedas delanteras en curva
STEER_WHEEL = 38                # grados que gira el volante en curva
SLIP = 7                        # el morro se mete en la curva
KART_ROLL = 3.5                 # el chasis se tumba hacia fuera en curva
VIBRATION = 0.16                # sacudida del chasis, en pulgadas
LEAN = 9                        # el piloto se echa hacia dentro de la curva
LOOK = 20                       # la cabeza mira hacia dentro de la curva
POSSESSED = 1.0                 # sacudidas de cabeza de poseido: 0 = ninguna, 1 = violentas
EJECT_DIST = 125                # distancia a la que cae el piloto (KART_EJECT_DIST del .gsc)

KART_ANIMS = ("mc_xa_kart_drive", "mc_xa_kart_drive_l", "mc_xa_kart_drive_r", "mc_xa_kart_death")
PILOT_ANIMS = ("mc_xa_kart_pilot_drive", "mc_xa_kart_pilot_drive_l", "mc_xa_kart_pilot_drive_r",
               "mc_xa_kart_pilot_pain", "mc_xa_kart_pilot_attack", "mc_xa_kart_pilot_eject",
               "mc_xa_kart_pilot_slump")
LOOPING = KART_ANIMS[:3] + PILOT_ANIMS[:3]

# Hueso del zombi de las Mod Tools -> hueso del piloto. Sus posiciones son las del
# esqueleto nuevo; en los pesos (SKIN_FROM_ZOMBIE), los huesos que no salen aqui siguen a su padre.
PILOT_FROM_ZOMBIE = {"J_MainRoot": "j_hips", "J_SpineLower": "j_spine", "J_SpineUpper": "j_chest",
                     "J_Neck": "j_neck", "J_Neck2": "j_head"}
for _s, _d in (("LE", "l"), ("RI", "r")):
    for _a, _b in (("Hip", "hip"), ("Knee", "knee"), ("Shoulder", "shoulder"), ("Elbow", "elbow"), ("Wrist", "wrist")):
        PILOT_FROM_ZOMBIE["J_%s_%s" % (_a, _s)] = "j_%s_%s" % (_b, _d)
SKIN_FROM_ZOMBIE = dict(PILOT_FROM_ZOMBIE, J_Head="j_head")

UP, SIDE, FWD = Vector((0, 0, 1)), Vector((0, 1, 0)), Vector((1, 0, 0))
CHASSIS = Vector((0, 0, 6))


# ---------------------------------------------------------------------------
# Esqueletos: [(nombre, indice del padre, posicion)]
# ---------------------------------------------------------------------------
def skeleton(tree, pos):
    names = [n for n, _ in tree]
    return [(n, names.index(p) if p else -1, tuple(pos[n])) for n, p in tree]


def kart_skeleton():
    pos = {"tag_origin": Vector(), "j_root": Vector(), "j_chassis": CHASSIS, "j_steer_wheel": K.WHEEL_C}
    tree = [("tag_origin", None), ("j_root", "tag_origin"), ("j_chassis", "j_root"), ("j_steer_wheel", "j_chassis")]
    for s, y in (("l", 1), ("r", -1)):
        pos["j_wheel_b" + s] = Vector((K.AX_R, y * 20.6, 6.3))
        pos["j_steer_f" + s] = Vector((K.AX_F, y * 16.8, 5.5))
        pos["j_wheel_f" + s] = Vector((K.AX_F, y * 20.0, 5.5))
        tree += [("j_wheel_b" + s, "j_root"), ("j_steer_f" + s, "j_root"), ("j_wheel_f" + s, "j_steer_f" + s)]
    return skeleton(tree, pos)


def pilot_skeleton(pose):
    """`pose` es la pose sentada (kart_boss_mesh.Pose): sus articulaciones son el reposo de este esqueleto."""
    pos = {"tag_origin": Vector(), "j_root": Vector(), "j_chassis": CHASSIS}
    pos.update({b: pose.pos(z) for z, b in PILOT_FROM_ZOMBIE.items()})
    tree = [("tag_origin", None), ("j_root", "tag_origin"), ("j_chassis", "j_root"), ("j_hips", "j_chassis"),
            ("j_spine", "j_hips"), ("j_chest", "j_spine"), ("j_neck", "j_chest"), ("j_head", "j_neck")]
    for s in "lr":
        tree += [("j_shoulder_" + s, "j_chest"), ("j_elbow_" + s, "j_shoulder_" + s), ("j_wrist_" + s, "j_elbow_" + s),
                 ("j_hip_" + s, "j_hips"), ("j_knee_" + s, "j_hip_" + s)]
    return skeleton(tree, pos)


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def T(v):
    return Matrix.Translation(v)


def rot(axis, deg):
    return Quaternion(axis, math.radians(deg))


def about(p, q):
    """Giro `q` alrededor del punto `p`."""
    return T(p) @ q.to_matrix().to_4x4() @ T(-Vector(p))


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def keys(t, *kv):
    """Interpolacion suave entre claves (tiempo, valor); el valor puede ser numero o Vector."""
    if t <= kv[0][0]:
        return kv[0][1]
    for (a, va), (b, vb) in zip(kv, kv[1:]):
        if t <= b:
            return va + (vb - va) * ease((t - a) / (b - a))
    return kv[-1][1]


def shake(p, *hz):
    """Sacudida que encaja en el bucle: `hz` son ciclos enteros por bucle, p va de 0 a 1."""
    return sum(math.sin(2 * math.pi * (h * p + .37 * i)) / (i + 1) for i, h in enumerate(hz))


def snap(x, k=2.4):
    """Onda periodica en [-1, 1] con latigazos bruscos en vez de un vaiven suave."""
    return math.tanh(k * math.sin(x)) / math.tanh(k)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def possessed(t):
    """Cabeza de poseido: (cabeceo, ladeo, giro) en grados. Bucle de 4 s sin costuras.

    Alterna 4 ataques violentos sin pausa: latigazos freneticos de lado a lado, cuello partido a un hombro y
    al otro con temblor bloqueado, cabezazo hacia el cielo y golpe contra el volante, y giro erratico de
    oreja a oreja. Todos los armonicos son ciclos enteros por bucle de 4 s."""
    t %= 4.0
    w4 = 2 * math.pi * t / 4.0                                                          # 1 ciclo = 4 s exactos
    thrash = keys(t, (0, 1), (.80, 1), (.92, 0), (3.48, 0), (3.60, 1), (4.0, 1))        # latigazos freneticos
    tilt = keys(t, (.88, 0), (.96, 1), (1.32, 1), (1.41, -1), (1.78, -1), (1.88, 0))    # cuello partido doble
    back = keys(t, (1.85, 0), (1.95, 1), (2.32, 1), (2.41, -.78), (2.60, -.72), (2.72, 0))  # al cielo y al volante
    whirl = keys(t, (2.65, 0), (2.75, 1), (3.42, 1), (3.55, 0))                         # sacudida erratica en 8
    hold = abs(tilt)

    # Latigazos bruscos (snap) + temblor continuo irregular para romper la sensacion mecanica
    trem_p = 5.5 * math.sin(19 * w4) + 2.5 * math.sin(29 * w4 + .7)
    trem_r = 6.5 * math.sin(23 * w4 + 1.1) + 9.5 * hold * math.sin(27 * w4 + .4)
    trem_y = 7.5 * math.sin(21 * w4 + 2.0) + 10.5 * hold * math.sin(26 * w4 + 1.5)

    pitch = (-56 * back
             + 15 * tilt
             + 24 * thrash * snap(10 * w4 + .4, 2.0)
             + 36 * whirl * snap(13 * w4 + math.pi / 2, 1.9)
             + trem_p)
    roll = (64 * tilt
            + 42 * thrash * snap(15 * w4 + .85, 2.1)
            + 34 * abs(back) * snap(14 * w4 + .5, 2.2)
            + 58 * whirl * snap(13 * w4, 2.2)
            + trem_r)
    yaw = (66 * thrash * snap(15 * w4, 2.4)
           - 34 * tilt
           + 48 * abs(back) * snap(14 * w4 + 1.3, 2.3)
           + 46 * whirl * snap(11 * w4 + .6, 2.0)
           + trem_y)
    return (clamp(POSSESSED * pitch, -62, 50),
            clamp(POSSESSED * roll, -68, 68),
            clamp(POSSESSED * yaw, -76, 76))


def kart_base(p, s):
    """(raiz, chasis) en marcha. p = fase del bucle, s = +1 curva a izquierdas, -1 a derechas, 0 recta."""
    root = about((K.AX_R, 0, 0), rot(UP, SLIP * s))         # sobre el eje trasero: el escape (FX) casi no se mueve
    q = rot(FWD, KART_ROLL * s + .30 * shake(p, 17, 23)) @ rot(SIDE, .35 * shake(p, 13, 19))
    return root, root @ T((0, 0, VIBRATION * shake(p, 14, 25, 9))) @ about(CHASSIS, q)


# ---------------------------------------------------------------------------
# Kart
# ---------------------------------------------------------------------------
def steer(ch, s):
    """Volante girado: el eje apunta al piloto, asi que + es a izquierdas."""
    return ch @ about(K.WHEEL_C, rot(K.steer_frame()[0], STEER_WHEEL * s))


def kart_drive(p, s):
    root, ch = kart_base(p, s)
    m = {"tag_origin": Matrix(), "j_root": root, "j_chassis": ch, "j_steer_wheel": steer(ch, s)}
    for b, y in (("l", 1), ("r", -1)):
        m["j_wheel_b" + b] = root @ about((K.AX_R, y * 20.6, 6.3), rot(SIDE, 360 * REV_REAR * p))
        m["j_steer_f" + b] = root @ about((K.AX_F, y * 16.8, 5.5), rot(UP, STEER_TYRES * s))
        m["j_wheel_f" + b] = m["j_steer_f" + b] @ about((K.AX_F, y * 20.0, 5.5), rot(SIDE, 360 * REV_FRONT * p))
    return m


def kart_death(t):
    """Salta por la explosion, cae torcido sin la rueda delantera izquierda, que sale rodando. t en segundos."""
    z = 0.0
    for a, b, h in ((0, .62, 15), (.62, .92, 3.5), (.92, 1.08, .8)):
        if a <= t < b:
            u = (t - a) / (b - a)
            z = 4 * h * u * (1 - u)
    land = ease((t - .45) / .25)                                # cuando toca el suelo ya no tiene la rueda
    q = rot(UP, keys(t, (0, 0), (1.1, 34))) \
        @ rot(FWD, keys(t, (0, 0), (.28, 17), (.62, -7), (.78, -4), (.92, -6.5))) \
        @ rot(SIDE, keys(t, (0, 0), (.25, -14), (.62, 5), (.78, 2.5), (.92, 4.5)))
    root = T((0, 0, z - .8 * land)) @ about((0, 0, 0), q)
    m = {"tag_origin": Matrix(), "j_root": root, "j_chassis": root}
    m["j_steer_wheel"] = steer(root, keys(t, (0, 0), (.3, 1.6), (.9, .7)))
    spin = 360 * 2.2 * (1 - (1 - min(1, t / 1.5)) ** 2)         # las ruedas se van parando
    for b, y in (("l", 1), ("r", -1)):
        m["j_wheel_b" + b] = root @ about((K.AX_R, y * 20.6, 6.3), rot(SIDE, spin))
        m["j_steer_f" + b] = root @ about((K.AX_F, y * 16.8, 5.5), rot(UP, keys(t, (0, 0), (.6, -28))))
        m["j_wheel_f" + b] = m["j_steer_f" + b] @ about((K.AX_F, y * 20.0, 5.5), rot(SIDE, spin))
    # rueda suelta: sale por el aire, bota, rueda y acaba tumbada
    c = Vector((K.AX_F, 20.0, 5.5))
    d = Vector((.80, .60, 0))
    run = 52 * (1 - (1 - min(1, t / 1.9)) ** 1.8)
    hop = 0.0
    for a, b, h in ((0, .70, 24), (.70, 1.05, 6), (1.05, 1.25, 1.5)):
        if a <= t < b:
            u = (t - a) / (b - a)
            hop = 4 * h * u * (1 - u)
    flat = ease((t - 1.35) / .6)
    yaw = math.degrees(math.atan2(d.y, d.x))
    q = rot(UP, yaw * ease(t / .3)) @ rot(FWD, 90 * flat) @ rot(SIDE, math.degrees(run / 5.5))
    m["j_wheel_fl"] = T(c + d * run + Vector((0, 0, hop - 2.7 * flat))) @ q.to_matrix().to_4x4() @ T(-c)
    return m


# ---------------------------------------------------------------------------
# Piloto
# ---------------------------------------------------------------------------
class Pilot:
    def __init__(self, bones):
        self.p = {n: Vector(c) for n, _, c in bones}
        for s, y in (("l", 1), ("r", -1)):
            self.p["ankle_" + s] = Vector((K.ANKLE.x, y * K.ANKLE.y, K.ANKLE.z))

    def torso(self, ch, pitch, roll, yaw, h_pitch, h_roll, h_yaw):
        """Cadera pegada al chasis; el giro se reparte entre lumbares y pecho, y la cabeza lleva el suyo."""
        m = {"j_hips": ch}
        half = rot(UP, yaw / 2) @ rot(FWD, roll / 2) @ rot(SIDE, pitch / 2)
        m["j_spine"] = m["j_hips"] @ about(self.p["j_spine"], half)
        m["j_chest"] = m["j_spine"] @ about(self.p["j_chest"], half)
        hq = rot(UP, h_yaw / 2) @ rot(FWD, h_roll / 2) @ rot(SIDE, h_pitch / 2)
        m["j_neck"] = m["j_chest"] @ about(self.p["j_neck"], hq)
        m["j_head"] = m["j_neck"] @ about(self.p["j_head"], hq)
        return m

    def limb(self, m, parent, a, b, c, target, pole):
        """Dos huesos a->b->c por cinematica inversa hasta `target`. Rellena m[a], m[b] y devuelve la punta."""
        pa, pb, pc = (self.p[x] for x in (a, b, c))
        root = m[parent] @ pa
        mid, end = K.ik(root, target, (pb - pa).length, (pc - pb).length, pole)
        self.aim2(m, parent, a, b, c, mid - root, end - mid)
        return end

    def aim2(self, m, parent, a, b, c, d1, d2):
        """Orienta a->b segun d1 y b->c segun d2 con el minimo giro respecto al padre."""
        pa, pb, pc = (self.p[x] for x in (a, b, c))
        q = m[parent].to_quaternion()
        root = m[parent] @ pa
        q1 = K.aim(q @ (pb - pa), d1) @ q
        m[a] = T(root) @ q1.to_matrix().to_4x4() @ T(-pa)
        mid = m[a] @ pb
        q2 = K.aim(q1 @ (pc - pb), d2) @ q1
        m[b] = T(mid) @ q2.to_matrix().to_4x4() @ T(-pb)

    def hand_on_wheel(self, m, ch, s, side):
        """La mano va rigida con el aro del volante y el brazo la sigue."""
        w = "j_wrist_" + side
        sh, el, wr = "j_shoulder_" + side, "j_elbow_" + side, w
        hold = steer(ch, s)
        pole = m["j_chest"].to_quaternion() @ self.elbow_pole(side)
        end = self.limb(m, "j_chest", sh, el, wr, hold @ self.p[w], pole)
        m[w] = T(end) @ hold.to_quaternion().to_matrix().to_4x4() @ T(-self.p[w])

    def elbow_pole(self, side):
        a, b, c = (self.p[x + side] for x in ("j_shoulder_", "j_elbow_", "j_wrist_"))
        d = (c - a).normalized()
        return (b - a) - d * (b - a).dot(d)

    def legs(self, m):
        for s in "lr":
            m["j_hip_" + s] = m["j_knee_" + s] = m["j_hips"]

    def seated(self, root, ch, torso, s):
        m = {"tag_origin": Matrix(), "j_root": root, "j_chassis": ch}
        m.update(self.torso(ch, *torso))
        for side in "lr":
            self.hand_on_wheel(m, ch, s, side)
        self.legs(m)
        return m

    def drive(self, t, s):
        """Marcha, t en segundos. Recta y curvas arrancan en golpes distintos del ataque de posesion."""
        p = t * FPS / DRIVE_FRAMES
        root, ch = kart_base(p, s)
        hp, hr, hy = possessed(t + {0: 0.0, 1: 0.90, -1: 1.86}[s])
        # Los hombros y el tronco se sacuden con la cabeza sin arrancar las manos del volante
        tp = 2.4 * shake(p, 3, 7) + clamp(.20 * hp, -8.0, 12.0)
        tr = -LEAN * s + 2.6 * shake(p, 2, 5) + .24 * hr
        ty = 5 * s + .18 * hy
        lean = (tp, tr, ty, hp, clamp(5 * s + hr, -70, 70), clamp(LOOK * s + hy, -84, 84))
        return self.seated(root, ch, lean, s)

    def pain(self, t):
        """Latigazo violento hacia atras al recibir dano. 0,6 s, sin soltar el volante."""
        root, ch = kart_base(t / 2, 0)
        k = keys(t, (0, 0), (.09, 1), (.24, .80), (.60, 0))
        j = snap(t * 36, 2.2) * k
        return self.seated(root, ch, (-12 * k, 9 * k + 4 * j, -8 * k,
                                      -46 * k + 10 * j, 34 * k + 18 * j, 38 * k - 16 * j), .25 * k)

    def attack(self, t):
        """Embestida: se echa encima del volante con espasmos de cabeza y lanza zarpazo con la derecha. 1 s."""
        root, ch = kart_base(t / 2, 0)
        k = keys(t, (0, 0), (.25, -.35), (.50, 1), (.68, .9), (1.0, 0))
        wind = keys(t, (0, 0), (.27, 1), (.50, 0))
        fit = POSSESSED * keys(t, (0, 0), (.08, 1), (.86, 1), (1.0, 0))     # convulsion violenta de cabeza al atacar
        hp = -20 * k + 26 * fit * snap(t * 24 + .5, 2.0)
        hr = 14 * wind + 46 * fit * snap(t * 28, 2.3)
        hy = -10 * k + 54 * fit * snap(t * 28 + .95, 2.4)
        m = self.seated(root, ch, (17 * k, -4 * k + .18 * hr, 14 * k - 12 * wind + .12 * hy,
                                   clamp(hp, -55, 45), clamp(hr, -65, 65), clamp(hy, -72, 72)), 0)
        grip = m["j_wrist_r"] @ self.p["j_wrist_r"]
        up, hit = ch @ Vector((-4, -15, 47)), ch @ Vector((16, -4, 36))
        side = ch @ Vector((13, 8, 27))
        tgt = keys(t, (0, grip), (.27, up), (.48, hit), (.66, side), (1.0, grip))
        free = keys(t, (0, 0), (.12, 1), (.80, 1), (1.0, 0))
        held = m["j_wrist_r"].to_quaternion()
        pole = (ch.to_quaternion() @ Vector((-.3, -1, .1))) * free + self.elbow_pole("r").normalized() * (1 - free)
        end = self.limb(m, "j_chest", "j_shoulder_r", "j_elbow_r", "j_wrist_r", tgt, pole)
        q = held.slerp(m["j_elbow_r"].to_quaternion() @ rot(SIDE, -25), free)
        m["j_wrist_r"] = T(end) @ q.to_matrix().to_4x4() @ T(-self.p["j_wrist_r"])
        return m

    def limp(self, m, side, arm, leg, k):
        """Mueve brazo (y pierna, si `leg`) desde la postura sentada (k = 0) hacia direcciones del tronco (k = 1)."""
        for par, abc, want in (("j_chest", ("j_shoulder_", "j_elbow_", "j_wrist_"), arm),
                               ("j_hips", ("j_hip_", "j_knee_", None), leg)):
            if want is None:
                continue
            q = m[par].to_quaternion()
            a, b = abc[0] + side, abc[1] + side
            c = abc[2] + side if abc[2] else "ankle_" + side
            rest = (self.p[b] - self.p[a], self.p[c] - self.p[b])
            d = [q @ (Quaternion().slerp(K.aim(r, w), k) @ r) for r, w in zip(rest, want)]
            self.aim2(m, par, a, b, c, *d)
        w = "j_wrist_" + side
        end = m["j_elbow_" + side] @ self.p[w]
        m[w] = T(end) @ m["j_elbow_" + side].to_quaternion().to_matrix().to_4x4() @ T(-self.p[w])

    def keep_above_ground(self, m, k):
        """Sube el cuerpo lo justo para que nada atraviese el suelo (k = peso, 0 mientras sigue en el kart)."""
        pts = [("j_head", self.p["j_head"] + Vector((1, 0, 6)), 6.3), ("j_hips", self.p["j_hips"], 4.2),
               ("j_chest", self.p["j_chest"], 4.9)]
        for s in "lr":
            pts += [("j_elbow_" + s, self.p["j_elbow_" + s], 1.8), ("j_wrist_" + s, self.p["j_wrist_" + s], 1.4),
                    ("j_knee_" + s, self.p["j_knee_" + s], 2.4), ("j_knee_" + s, self.p["ankle_" + s], 2.2)]
        up = max(0.0, max(r - (m[b] @ p).z for b, p, r in pts)) * k
        return {b: (x if b == "tag_origin" else T((0, 0, up)) @ x) for b, x in m.items()}

    def eject(self, t):
        """Sale despedido por encima del morro, da una voltereta y queda tumbado boca arriba. 2,4 s."""
        air = min(1.0, t / 1.05)
        x = EJECT_DIST * (.80 * air + .20 * (1 - (1 - max(0, min(1, (t - 1.05) / .75))) ** 2))
        z = 4 * 46 * air * (1 - air) - 5 * air
        if 1.05 < t < 1.40:
            u = (t - 1.05) / .35
            z += 4 * 6 * u * (1 - u)
        turn = keys(t, (0, 0), (.12, 18), (1.05, 262), (1.40, 281), (1.75, 277))
        hip = self.p["j_hips"]
        roll = keys(t, (0, 0), (.6, 14), (1.3, -8), (1.8, 0))
        root = T((x, 0, max(z, 5 - hip.z))) @ about(hip, rot(FWD, roll) @ rot(SIDE, turn))
        flail = math.sin(t * 17) * keys(t, (0, 0), (.2, 1), (1.05, .8), (1.7, 0))
        limp = ease(t / .30)
        m = {"tag_origin": Matrix(), "j_root": root, "j_chassis": root}
        m.update(self.torso(root, keys(t, (0, 0), (.3, -14), (1.05, 12), (1.8, 2)), 6 * flail, 0,
                            keys(t, (0, 0), (.25, -20), (1.05, 24), (1.8, 6)), 10 * flail, keys(t, (1.0, 0), (1.8, 26))))
        for s, y in (("l", 1), ("r", -1)):
            w = flail * y
            rest = ease((t - 1.0) / .7)
            arm = (Vector((.35 * (1 - rest) + .3 * w - .14 * rest, y * (.9 + .1 * w), .55 * w + (.45 if y > 0 else -.35) * rest)),
                   Vector((.5 * (1 - rest) - .16 * rest, y * .7, .5 * w + (.9 if y > 0 else -.5) * rest + .2)))
            air_bend = (.45 + .35 * w) * (1 - rest)             # tumbado: una pierna doblada y la otra estirada
            leg = (Vector((air_bend + (.30 if y > 0 else -.09) * rest, y * .30, -1)),
                   Vector((-.6 * air_bend - (.46 if y > 0 else .02) * rest, y * .12, -1)))
            self.limp(m, s, arm, leg, limp)
        return self.keep_above_ground(m, ease((t - .55) / .4))

    def slump(self, t):
        """Si no hay sitio para salir despedido: se desploma sobre el volante y se queda en el kart. 1,3 s."""
        k = keys(t, (0, 0), (.14, -.45), (.55, 1.08), (.75, .94), (.95, 1))
        root = kart_death(t)["j_root"]                          # va montado: salta con el kart
        m = {"tag_origin": Matrix(), "j_root": root, "j_chassis": root}
        m.update(self.torso(root, 25 * k, 9 * k, 0, 30 * k, 13 * k, 12 * k))
        self.legs(m)
        a = ease((t - .10) / .55)
        for s, y in (("l", 1), ("r", -1)):
            self.limp(m, s, (Vector((.55, y * .62, -.75)), Vector((.40, y * .22, -1))), None, a)
        return m


# ---------------------------------------------------------------------------
# Salida
# ---------------------------------------------------------------------------
def build(kart_bones, pilot_bones):
    """{nombre: (modelo, esqueleto, [pose por fotograma])} con todas las animaciones."""
    P = Pilot(pilot_bones)
    loop = [i / DRIVE_FRAMES for i in range(DRIVE_FRAMES + 1)]  # el ultimo fotograma repite el primero

    def once(secs):
        return [i / FPS for i in range(int(round(secs * FPS)) + 1)]
    out = {}
    for n, s in zip(KART_ANIMS[:3], (0, 1, -1)):
        out[n] = [kart_drive(p, s) for p in loop]
    out["mc_xa_kart_death"] = [kart_death(t) for t in once(2.2)]
    for n, s in zip(PILOT_ANIMS[:3], (0, 1, -1)):
        out[n] = [P.drive(i / FPS, s) for i in range(PILOT_LOOPS * DRIVE_FRAMES + 1)]
    for n, f, secs in (("pain", P.pain, .6), ("attack", P.attack, 1.0), ("eject", P.eject, 2.4), ("slump", P.slump, 1.3)):
        out["mc_xa_kart_pilot_" + n] = [f(t) for t in once(secs)]
    return {n: (("mc_prop_kart_boss", kart_bones) if n in KART_ANIMS else ("mc_char_kart_pilot", pilot_bones)) + (fr,)
            for n, fr in out.items()}


def to_parts(bones, pose):
    """Pose -> [(posicion, (eje_x, eje_y, eje_z))] global, en el orden del esqueleto."""
    r = []
    for name, _, co in bones:
        m = pose[name]
        q = m.to_3x3()
        r.append((tuple(m @ Vector(co)), tuple(tuple(q.col[i]) for i in range(3))))
    return r
