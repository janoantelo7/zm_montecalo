#!/usr/bin/env python3
"""Genera los sonidos propios de ambiente y de mecanicas de Montecalo.

The Giant usa alias amb_* / evt_* que viven en el banco de sonido de su propio
mapa: no estan en las Mod Tools y en un usermap no suenan. Por eso aqui se
sintetiza un juego propio (viento, fuego, zumbido, generador, metal, trueno,
teletransporte, trampas, cristales, megafonia...).

Salida: WAV PCM 16 bits, 48 000 Hz, mono, en <BO3_ROOT>\\sound_assets\\zm_montecalo\\.
Los alias estan en sound/aliases/zm_montecalo_aliases.csv. build_and_deploy.ps1
-Link lo ejecuta solo cuando falta algun WAV o cambia este archivo.
Solo usa la biblioteca estandar. Los bucles empalman sin clic.

Uso:
  python tools/sonido/gen_ambience.py [--out C:\\ruta\\de\\prueba]
"""
import argparse
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_kart_engine import RATE, default_out_dir, lowpass, normalize, write_wav  # noqa: E402

TAU = 2 * math.pi


def noise(n, rng):
    return [rng.random() * 2 - 1 for _ in range(n)]


def highpass(buf, cutoff, wrap):
    return [a - b for a, b in zip(buf, lowpass(buf, cutoff, wrap))]


def resonator(buf, freq, q, wrap):
    """Paso banda de 2 polos (biquad)."""
    w = TAU * freq / RATE
    al = math.sin(w) / (2 * q)
    b0, a1, a2 = al / (1 + al), -2 * math.cos(w) / (1 + al), (1 - al) / (1 + al)
    x1 = x2 = y1 = y2 = 0.0
    out = []
    for k in range(2 if wrap else 1):   # 1.a pasada: solo lleva el filtro a su estado final
        out = []
        for x in buf:
            y = b0 * (x - x2) - a1 * y1 - a2 * y2
            x2, x1, y2, y1 = x1, x, y1, y
            out.append(y)
    return out


def mix(*parts):
    n = max(len(b) for b, _ in parts)
    out = [0.0] * n
    for b, g in parts:
        for i, v in enumerate(b):
            out[i] += v * g
    return out


def fade(buf, t_in, t_out):
    n, a, b = len(buf), int(t_in * RATE), int(t_out * RATE)
    for i in range(a):
        buf[i] *= i / a
    for i in range(b):
        buf[n - 1 - i] *= i / b
    return buf


def tone(dur, freq, decay, harm=(1.0,)):
    """Suma de armonicos con caida exponencial. freq puede ser funcion de t."""
    out, ph = [], 0.0
    for i in range(int(dur * RATE)):
        t = i / RATE
        ph += (freq(t) if callable(freq) else freq) / RATE
        env = math.exp(-t / decay) if decay else 1.0
        out.append(env * sum(a * math.sin(TAU * ph * (k + 1)) for k, a in enumerate(harm)))
    return out


def place(dst, src, t0, gain=1.0, wrap=False):
    n, s = len(dst), int(t0 * RATE)
    for i, v in enumerate(src):
        j = s + i
        if wrap:
            j %= n
        elif j >= n:
            break
        dst[j] += v * gain
    return dst


# ---------------------------------------------------------------- bucles

def wind_loop(r):
    d = 12.0
    n = int(d * RATE)
    src = noise(n, r)
    low = lowpass(lowpass(src, 260, True), 260, True)
    whistle = resonator(src, 540, 9, True)
    out = []
    for i in range(n):   # rafagas con periodos divisores de 12 s
        t = i / RATE
        g = 0.62 + 0.24 * math.sin(TAU * t / 12) + 0.14 * math.sin(TAU * t / 4 + 1.1)
        w = max(0.0, math.sin(TAU * t / 12 - 0.6)) ** 3
        out.append(low[i] * 5.0 * g + whistle[i] * 1.6 * w)
    return normalize(out, 0.6)


def fire_loop(r):
    d = 6.0
    n = int(d * RATE)
    roar = lowpass(noise(n, r), 320, True)
    out = [v * 2.2 * (0.8 + 0.2 * math.sin(TAU * i / RATE / 2)) for i, v in enumerate(roar)]
    for _ in range(95):
        k = r.uniform(0.002, 0.012)
        crack = [(r.random() * 2 - 1) * math.exp(-i / (k * RATE)) for i in range(int(0.05 * RATE))]
        place(out, highpass(crack, 900, False), r.uniform(0, d), r.uniform(0.1, 0.8), True)
    return normalize(out, 0.65)


def hum_loop(r):
    d = 4.0
    n = int(d * RATE)
    fz = highpass(noise(n, r), 5000, True)
    out = []
    for i in range(n):
        t = i / RATE
        v = sum(a * math.sin(TAU * f * t) for f, a in ((100, 0.6), (200, 0.35), (300, 0.28), (500, 0.12), (700, 0.07)))
        out.append(v * (0.9 + 0.1 * math.sin(TAU * 0.5 * t)) + fz[i] * 0.05 * (0.5 + 0.5 * math.sin(TAU * 100 * t)))
    return normalize(out, 0.5)


def generator_loop(r):
    d = 4.0
    n = int(d * RATE)
    out = [0.0] * n
    hits = 104   # 26 explosiones por segundo, numero entero en el bucle
    for k in range(hits):
        amp = 0.8 + 0.25 * r.random() + (0.2 if k % 4 == 0 else 0.0)
        p = [amp * math.exp(-i / RATE / 0.012) * (math.sin(TAU * 72 * i / RATE) + 0.35 * (r.random() * 2 - 1))
             for i in range(int(0.06 * RATE))]
        place(out, p, k * d / hits, 1.0, True)
    whine = [0.05 * math.sin(TAU * 412 * i / RATE) + 0.09 * math.sin(TAU * 50 * i / RATE) for i in range(n)]
    return normalize(mix((lowpass(out, 1500, True), 1.0), (whine, 1.0)), 0.75)


def trap_elec_loop(r):
    d = 3.0
    n = int(d * RATE)
    src = highpass(noise(n, r), 1400, True)
    out = []
    gate = 1.0
    for i in range(n):
        if i % 480 == 0:
            gate = r.choice((0.15, 0.4, 1.0, 1.0))
        t = i / RATE
        saw = (t * 100) % 1.0 * 2 - 1
        out.append(0.45 * saw + src[i] * 0.9 * gate * abs(math.sin(TAU * 50 * t)))
    return normalize(lowpass(out, 7000, True), 0.75)


def trap_fire_loop(r):
    n = int(4.0 * RATE)
    src = noise(n, r)
    body = lowpass(src, 700, True)
    hiss = resonator(src, 2400, 0.8, True)
    return normalize([body[i] * 2.4 * (0.85 + 0.15 * math.sin(TAU * i / RATE * 1.5)) + hiss[i] * 0.35 for i in range(n)], 0.8)


# ---------------------------------------------------------------- sueltos

def metal_creak(r, base):
    out = [0.0] * int(3.2 * RATE)
    for part in (1.0, 2.76, 4.07, 5.4):
        f0 = base * part
        place(out, tone(2.6, lambda t, f0=f0: f0 * (1 + 0.05 * math.sin(TAU * 0.7 * t) + 0.012 * math.sin(TAU * 23 * t)), 0.9),
              r.uniform(0, 0.12), 0.6 / part)
    return normalize(fade(lowpass(out, 2600, False), 0.12, 0.8), 0.6)


def thunder(r, crack):
    d = 6.5
    n = int(d * RATE)
    low = lowpass(lowpass(noise(n, r), 110, False), 110, False)
    out = [0.0] * n
    bumps = [(r.uniform(0.0, 3.5), r.uniform(0.4, 1.0), r.uniform(0.3, 0.9)) for _ in range(7)]
    for i in range(n):
        t = i / RATE
        env = sum(a * math.exp(-((t - c) / w) ** 2) for c, a, w in bumps) + 0.5 * math.exp(-t / 2.2)
        out[i] = low[i] * 14 * env
    if crack:
        c = [(r.random() * 2 - 1) * math.exp(-i / RATE / 0.09) for i in range(int(0.5 * RATE))]
        place(out, lowpass(c, 2200, False), 0.05, 2.0)
    return normalize(fade(out, 0.02, 1.8), 0.85)


def sweep(r, d, f0, f1, grit):
    k = math.log(f1 / f0) / d
    s = tone(d, lambda t: f0 * math.exp(k * t), None, (1.0, 0.4, 0.2))
    nz = resonator(noise(len(s), r), (f0 + f1) / 2, 1.2, False)
    return normalize(fade(mix((s, 0.5), (nz, grit)), 0.03, d * 0.35), 0.8)


def tp_travel(r):
    a = sweep(r, 0.9, 120, 1800, 1.4)
    out = [0.0] * int(2.4 * RATE)
    place(out, a, 0.0)
    boom = tone(1.5, lambda t: 70 * math.exp(-t * 0.8) + 30, 0.45, (1.0, 0.5))
    place(out, boom, 0.75, 1.1)
    place(out, resonator(noise(int(1.4 * RATE), r), 900, 0.9, False), 0.8, 0.5)
    return normalize(fade(out, 0.01, 0.9), 0.9)


def chord(notes, step, decay, harm=(1.0, 0.35, 0.12), tail=1.0, peak=0.7):
    out = [0.0] * int((step * len(notes) + tail) * RATE)
    for i, f in enumerate(notes):
        place(out, tone(tail + step, f, decay, harm), i * step)
    return normalize(fade(out, 0.004, 0.25), peak)


def crystal_break(r):
    """Copa Piston rota: golpe de campana, rebotes de metal y tornillos (conserva el nombre antiguo del .wav)."""
    out = [0.0] * int(1.8 * RATE)
    for t0, f, g in ((0.0, 430, 1.0), (0.26, 515, 0.55), (0.46, 480, 0.35), (0.60, 560, 0.22)):
        for ratio, dec, a in ((1.0, 0.34, 0.5), (2.76, 0.22, 0.45), (5.40, 0.12, 0.35), (8.93, 0.06, 0.25)):
            place(out, tone(1.1, f * ratio * r.uniform(0.99, 1.01), dec), t0, g * a)
    for _ in range(9):
        place(out, tone(0.2, r.uniform(2400, 5200), r.uniform(0.02, 0.05)), 0.1 + r.random() * 0.8, r.uniform(0.05, 0.18))
    burst = [(r.random() * 2 - 1) * math.exp(-i / RATE / 0.05) for i in range(int(0.4 * RATE))]
    place(out, burst, 0.0, 1.3)
    place(out, tone(1.2, lambda t: 95 - 25 * t, 0.35), 0.0, 1.2)
    return normalize(fade(out, 0.001, 0.5), 0.9)


def gate_open(r):
    out = [0.0] * int(2.9 * RATE)
    motor = [0.35 * (((i / RATE * 55) % 1.0) * 2 - 1) for i in range(int(2.4 * RATE))]
    place(out, fade(lowpass(motor, 900, False), 0.2, 0.3), 0.1)
    place(out, metal_creak(r, 140), 0.2, 0.35)
    for t0 in (0.0, 2.45):
        place(out, tone(0.4, 170, 0.06, (1.0, 0.7, 0.5)), t0, 0.9)
        place(out, [(r.random() * 2 - 1) * math.exp(-i / RATE / 0.02) for i in range(4000)], t0, 0.7)
    return normalize(fade(out, 0.001, 0.2), 0.85)


def power_on(r):
    out = [0.0] * int(3.6 * RATE)
    for k in range(3):   # contactores que se cierran uno tras otro
        place(out, tone(0.5, 88, 0.09, (1.0, 0.8, 0.5)), k * 0.28, 1.2)
        place(out, [(r.random() * 2 - 1) * math.exp(-i / RATE / 0.012) for i in range(3000)], k * 0.28, 0.9)
    up = tone(2.6, lambda t: 100 * min(1.0, 0.35 + t / 1.6), None, (0.7, 0.4, 0.3, 0.1))
    place(out, fade(up, 0.3, 1.2), 0.7, 0.5)
    return normalize(fade(out, 0.001, 0.4), 0.9)


def trap_start(r):
    zap = [(r.random() * 2 - 1) * math.exp(-i / RATE / 0.14) for i in range(int(0.7 * RATE))]
    return normalize(fade(mix((highpass(zap, 700, False), 1.0), (tone(0.7, lambda t: 420 - 300 * t, 0.25, (1, 0.6, 0.5)), 0.8)), 0.001, 0.2), 0.9)


def craft_build(r):
    out = [0.0] * int(2.3 * RATE)
    for t0 in (0.0, 0.34, 0.62):   # martillazos
        for f in (820, 1390, 2210):
            place(out, tone(0.35, f * r.uniform(0.97, 1.03), 0.06), t0, 0.5)
        place(out, [(r.random() * 2 - 1) * math.exp(-i / RATE / 0.008) for i in range(2500)], t0, 0.8)
    for k in range(9):             # carraca
        place(out, [(r.random() * 2 - 1) * math.exp(-i / RATE / 0.004) for i in range(1200)], 1.0 + k * 0.055, 0.55)
    place(out, chord((784, 1175), 0.1, 0.3, tail=0.5), 1.6, 0.7)
    return normalize(out, 0.8)


def nitro(r):
    n = int(1.6 * RATE)
    gas = highpass(noise(n, r), 1800, False)
    return normalize(fade([v * math.exp(-i / RATE / 0.6) for i, v in enumerate(gas)], 0.02, 0.4), 0.7)


def radio_static(r):
    n = int(1.4 * RATE)
    s = resonator(noise(n, r), 1500, 0.7, False)
    t = tone(1.4, lambda t: 900 + 500 * math.sin(TAU * 1.7 * t), None)
    return normalize(fade([s[i] * (0.4 + 0.6 * (math.sin(TAU * 9 * i / RATE) > -0.3)) + 0.05 * t[i] for i in range(n)], 0.02, 0.15), 0.55)


def secret_song(r):
    """Caja de musica original en la menor, 26 s: provisional hasta tener cancion."""
    A = 440.0
    n = lambda s: A * 2 ** (s / 12.0)
    beat = 0.4
    bars = [(0, 3, 7, 12, 7, 3, 7, 10), (-4, 0, 3, 8, 3, 0, 3, 7), (-7, -4, 0, 5, 0, -4, 3, 5), (-5, -1, 2, 7, 2, -1, 8, 7)]
    seq = bars + [tuple(x + (12 if i % 4 == 3 else 0) for i, x in enumerate(b)) for b in bars]
    out = [0.0] * int((len(seq) * 8 * beat + 1.5) * RATE)
    for b, bar in enumerate(seq):
        place(out, tone(2.4, n(bar[0] - 24), 1.1, (1.0, 0.3)), b * 8 * beat, 0.5)
        for k, s in enumerate(bar):
            place(out, tone(1.1, n(s) * 1.003, 0.35, (1.0, 0.0, 0.35, 0.0, 0.12)), (b * 8 + k) * beat, 0.6)
    return normalize(fade(resonator(out, 1300, 0.45, False), 0.01, 1.4), 0.75)   # timbre de altavoz


SOUNDS = [
    ("mc_amb_wind_loop", wind_loop), ("mc_amb_fire_loop", fire_loop), ("mc_amb_hum_loop", hum_loop),
    ("mc_amb_generator_loop", generator_loop), ("mc_trap_elec_loop", trap_elec_loop), ("mc_trap_fire_loop", trap_fire_loop),
    ("mc_amb_metal_1", lambda r: metal_creak(r, 210)), ("mc_amb_metal_2", lambda r: metal_creak(r, 165)),
    ("mc_amb_thunder_1", lambda r: thunder(r, True)), ("mc_amb_thunder_2", lambda r: thunder(r, False)),
    ("mc_tp_link_start", lambda r: sweep(r, 1.1, 180, 720, 0.5)),
    ("mc_tp_link_done", lambda r: chord((523, 659, 784, 1047), 0.11, 0.35)),
    ("mc_tp_travel", tp_travel), ("mc_crystal_break", crystal_break), ("mc_gate_open", gate_open),
    ("mc_power_on", power_on), ("mc_trap_start", trap_start),
    ("mc_trap_ready", lambda r: chord((880, 1320), 0.12, 0.2, tail=0.4)),
    ("mc_trap_denied", lambda r: chord((196, 147), 0.13, 0.14, (1.0, 0.8, 0.6, 0.4), tail=0.3)),
    ("mc_reward", lambda r: chord((659, 784, 988, 1319), 0.09, 0.4)),
    ("mc_craft_build", craft_build), ("mc_nitro", nitro),
    ("mc_secret_found", lambda r: chord((740, 880, 740, 1109), 0.16, 0.5, (1.0, 0.0, 0.3))),
    ("mc_radio_static", radio_static), ("mc_secret_song", secret_song),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=default_out_dir())
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for k, (name, fn) in enumerate(SOUNDS):
        buf = fn(random.Random(2400 + k))
        write_wav(os.path.join(a.out, name + ".wav"), buf)
        print("[SND] %s.wav  %.1f s" % (name, len(buf) / RATE))


if __name__ == "__main__":
    main()
