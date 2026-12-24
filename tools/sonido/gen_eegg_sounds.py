#!/usr/bin/env python3
"""Genera los WAV del Easter Egg "Gran Premio de Montecalo" (issue #39).

Salida (WAV PCM 16 bits, 48 000 Hz, mono, como pide snd_convert.exe):
  mc_eegg_light_red.wav    pitido grave de semaforo + chispazo (alias mc_eegg_light_red)
  mc_eegg_light_green.wav  pitido agudo largo de salida + chispazo (alias mc_eegg_light_green)
  mc_eegg_tube.wav         fluorescente que falla y zumba, 2,5 s (alias mc_eegg_tube)

Por defecto escribe en <BO3_ROOT>\\sound_assets\\zm_montecalo\\. Solo usa la
biblioteca estandar y los ayudantes de gen_kart_engine.py.

Uso:
  python tools/sonido/gen_eegg_sounds.py [--out C:\\ruta\\de\\prueba]
"""
import argparse
import math
import os
import random

from gen_kart_engine import RATE, default_out_dir, normalize, write_wav


def silence(duration):
    return [0.0] * int(duration * RATE)


def add_beep(buf, t0, duration, freq, amp):
    """Pitido electronico: fundamental + armonicos impares, con bordes suaves."""
    start = int(t0 * RATE)
    n = int(duration * RATE)
    for i in range(min(n, len(buf) - start)):
        t = i / RATE
        env = min(1.0, t / 0.005, (duration - t) / 0.03)
        w = 2 * math.pi * freq * t
        buf[start + i] += amp * env * (math.sin(w) + 0.3 * math.sin(3 * w) + 0.12 * math.sin(5 * w))


def add_sparks(buf, t0, duration, amp, rng):
    """Chisporroteo: rafagas cortas de ruido que se van espaciando."""
    t = t0
    while t < t0 + duration:
        fade = 1.0 - (t - t0) / duration
        length = int(rng.uniform(0.002, 0.012) * RATE)
        start = int(t * RATE)
        for i in range(min(length, len(buf) - start)):
            buf[start + i] += amp * fade * math.exp(-4.0 * i / length) * rng.uniform(-1.0, 1.0)
        t += rng.uniform(0.004, 0.05) * (1.5 - fade)


def make_red(rng):
    buf = silence(1.1)
    add_sparks(buf, 0.0, 0.5, 0.8, rng)
    add_beep(buf, 0.12, 0.45, 440.0, 0.7)
    return normalize(buf, 0.8)


def make_green(rng):
    buf = silence(1.7)
    add_sparks(buf, 0.0, 0.7, 0.9, rng)
    add_beep(buf, 0.12, 1.1, 880.0, 0.7)
    return normalize(buf, 0.85)


def make_tube(rng):
    duration = 2.5
    buf = silence(duration)
    t = 0.0
    while t < duration - 0.3:
        burst = rng.uniform(0.08, 0.35)
        start = int(t * RATE)
        for i in range(min(int(burst * RATE), len(buf) - start)):
            x = i / RATE
            env = min(1.0, x / 0.004, (burst - x) / 0.01)
            hum = math.sin(2 * math.pi * 100 * x) + 0.6 * math.sin(2 * math.pi * 300 * x) + 0.4 * math.sin(2 * math.pi * 700 * x)
            buf[start + i] += 0.35 * env * hum
        add_sparks(buf, t, 0.15, 0.9, rng)
        t += burst + rng.uniform(0.08, 0.3)
    return normalize(buf, 0.8)


MAKERS = (
    ("mc_eegg_light_red.wav", make_red),
    ("mc_eegg_light_green.wav", make_green),
    ("mc_eegg_tube.wav", make_tube),
)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=default_out_dir(), help="Carpeta de salida de los .wav")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    for name, maker in MAKERS:
        path = os.path.join(args.out, name)
        write_wav(path, maker(random.Random(name)))
        print("OK", path)


if __name__ == "__main__":
    main()
