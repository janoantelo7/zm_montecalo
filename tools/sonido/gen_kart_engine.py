#!/usr/bin/env python3
"""Genera los WAV del motor de "El Piloto" (mini-jefe kart) de forma procedural.

BO3 Mod Tools no trae ningun sonido nativo de coche, kart ni motor de
combustion que este cargado en los mapas de Zombies (revisado share\\raw\\scripts
en el PC de Alvaro, 20-dic-2026), asi que el motor se sintetiza aqui:
un dos tiempos ronco y oxidado (explosiones de escape con resonancia, ruido,
fallos de encendido y petardeos).

Salida (WAV PCM 16 bits, 48 000 Hz, mono, como pide snd_convert.exe):
  mc_kart_engine_loop.wav   bucle sin cortes de 4 s (alias mc_kart_boss_engine_loop)
  mc_kart_engine_start.wav  arranque + acelerón de 1,8 s (alias mc_kart_boss_engine_start)
  mc_kart_engine_death.wav  motor que se ahoga + petardazo, 2 s (alias mc_kart_boss_engine_death)

Por defecto escribe en <BO3_ROOT>\\sound_assets\\zm_montecalo\\ (dos carpetas por
encima del repo, como el resto de generadores). Solo usa la biblioteca estandar.

Uso:
  python tools/sonido/gen_kart_engine.py
  python tools/sonido/gen_kart_engine.py --out C:\\ruta\\de\\prueba
"""
import argparse
import math
import os
import random
import struct
import wave

RATE = 48000
FILES = ("mc_kart_engine_loop.wav", "mc_kart_engine_start.wav", "mc_kart_engine_death.wav")


def default_out_dir():
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    bo3_root = os.path.dirname(os.path.dirname(repo))
    return os.path.join(bo3_root, "sound_assets", "zm_montecalo")


def add_pulse(buf, t0, amp, rng, wrap):
    """Una explosion del escape: golpe grave + resonancia del tubo + ruido."""
    n = len(buf)
    length = int(0.022 * RATE)
    start = int(t0 * RATE)
    f_low = 140.0 * (0.9 + 0.2 * rng.random())
    f_res = 620.0 * (0.85 + 0.3 * rng.random())
    for i in range(length):
        t = i / RATE
        env = math.exp(-t / 0.0035)
        s = (0.9 * math.sin(2 * math.pi * f_low * t) * math.exp(-t / 0.006)
             + 0.45 * math.sin(2 * math.pi * f_res * t) * env
             + 0.55 * (rng.random() * 2 - 1) * env)
        j = start + i
        if wrap:
            j %= n
        elif j >= n:
            break
        buf[j] += amp * s


def lowpass(buf, cutoff, wrap):
    a = 1.0 - math.exp(-2 * math.pi * cutoff / RATE)
    y = 0.0
    if wrap:
        # Primera pasada solo para llevar el filtro a su estado final: asi el
        # final del bucle empalma con el principio sin clic
        for v in buf:
            y += a * (v - y)
    out = []
    for v in buf:
        y += a * (v - y)
        out.append(y)
    return out


def engine(duration, freq_at, amp_at, misfire, rng, wrap):
    """Sintetiza un motor cuya frecuencia de encendido sigue freq_at(t)."""
    n = int(duration * RATE)
    buf = [0.0] * n
    # Integrar la fase para colocar cada explosion
    times = []
    phase = 0.0
    dt = 1.0 / RATE
    for i in range(n):
        f = freq_at(i * dt)
        phase += f * dt
        if phase >= 1.0:
            phase -= 1.0
            times.append(i * dt)
    for t in times:
        if rng.random() < misfire:
            continue  # fallo de encendido (motor oxidado)
        amp = amp_at(t) * (0.75 + 0.5 * rng.random())
        add_pulse(buf, t, amp, rng, wrap)
    # Zumbido mecanico (cadena y embrague) con fase integrada: en el bucle,
    # se redondea a un numero entero de ciclos para que empalme sin clic
    hum_cycles = sum(2.0 * freq_at(i * dt) * dt for i in range(n))
    hum_scale = 1.0
    if wrap and hum_cycles > 0:
        hum_scale = round(hum_cycles) / hum_cycles
    hum = 0.0
    for i in range(n):
        t = i * dt
        buf[i] += 0.04 * amp_at(t) * math.sin(2 * math.pi * hum + 0.3 * math.sin(2 * math.pi * 7 * t))
        hum += 2.0 * freq_at(t) * dt * hum_scale
    return buf


def add_backfire(buf, t0, amp, rng):
    n = len(buf)
    start = int(t0 * RATE)
    for i in range(int(0.12 * RATE)):
        j = start + i
        if j >= n:
            break
        t = i / RATE
        env = math.exp(-t / 0.025)
        buf[j] += amp * env * (0.8 * (rng.random() * 2 - 1) + 0.7 * math.sin(2 * math.pi * 75 * t))


def normalize(buf, peak=0.7):
    m = max(abs(v) for v in buf) or 1.0
    return [v * peak / m for v in buf]


def write_wav(path, buf):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767)) for v in buf))


def make_loop(rng):
    dur = 4.0
    # Bamboleo de vueltas periodico en el bucle (2 y 3 ciclos en 4 s)
    def freq(t):
        return 92.0 + 6.0 * math.sin(2 * math.pi * 0.5 * t) + 3.0 * math.sin(2 * math.pi * 0.75 * t + 1.0)

    def amp(t):
        return 1.0 + 0.1 * math.sin(2 * math.pi * 0.25 * t)

    buf = engine(dur, freq, amp, 0.06, rng, wrap=True)
    for t in (0.9, 2.6, 3.3):
        add_backfire(buf, t, 0.9, rng)
    buf = lowpass(buf, 3200, wrap=True)
    return normalize(buf, 0.88)


def make_start(rng):
    dur = 1.8

    def freq(t):
        if t < 0.5:
            return 18.0 + 30.0 * t  # tirones del arranque
        x = min(1.0, (t - 0.5) / 0.6)
        return 33.0 + (125.0 - 33.0) * (x ** 0.6) - (20.0 * max(0.0, t - 1.2))

    def amp(t):
        return 0.6 + 0.4 * min(1.0, t / 0.6)

    buf = engine(dur, freq, amp, 0.15, rng, wrap=False)
    add_backfire(buf, 1.15, 1.2, rng)
    buf = lowpass(buf, 3500, wrap=False)
    fade = int(0.15 * RATE)
    for i in range(fade):
        buf[-1 - i] *= i / fade
    return normalize(buf, 0.92)


def make_death(rng):
    dur = 2.0

    def freq(t):
        return max(8.0, 95.0 * (1.0 - t / 1.4))

    def amp(t):
        return max(0.0, 1.0 - t / 1.6)

    buf = engine(dur, freq, amp, 0.35, rng, wrap=False)
    add_backfire(buf, 0.35, 1.0, rng)
    add_backfire(buf, 1.45, 1.6, rng)  # petardazo final
    buf = lowpass(buf, 3000, wrap=False)
    fade = int(0.2 * RATE)
    for i in range(fade):
        buf[-1 - i] *= i / fade
    return normalize(buf, 0.95)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=default_out_dir(), help="Carpeta de salida de los .wav")
    ap.add_argument("--seed", type=int, default=7, help="Semilla (mismo sonido en cada PC)")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    rng = random.Random(args.seed)
    for name, maker in zip(FILES, (make_loop, make_start, make_death)):
        path = os.path.join(args.out, name)
        write_wav(path, maker(rng))
        print("OK", path)


if __name__ == "__main__":
    main()
