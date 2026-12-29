#!/usr/bin/env python3
"""Genera el chasquido electrico del foco del cartel de meta (alias mc_cartel_chispa).

Salida: mc_cartel_chispa.wav (WAV PCM 16 bits, 48 000 Hz, mono), por defecto en
<BO3_ROOT>\\sound_assets\\zm_montecalo\\. Solo usa la biblioteca estandar.

Uso:
  python tools/sonido/gen_cartel_chispa.py [--out C:\\ruta\\de\\prueba]
"""
import argparse
import math
import os
import random

from gen_eegg_sounds import add_sparks, silence
from gen_kart_engine import RATE, default_out_dir, normalize, write_wav

NAME = "mc_cartel_chispa.wav"


def make(rng):
    buf = silence(0.55)
    # Golpe seco del rele y zumbido de 100 Hz que muere enseguida, bajo el chisporroteo
    for i in range(len(buf)):
        t = i / RATE
        buf[i] += 0.5 * math.exp(-t * 260.0) * math.sin(2 * math.pi * 1900.0 * t)
        buf[i] += 0.16 * math.exp(-t * 9.0) * math.sin(2 * math.pi * 100.0 * t)
    add_sparks(buf, 0.01, 0.38, 0.55, rng)
    return normalize(buf, 0.6)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=default_out_dir(), help="Carpeta de salida del .wav")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, NAME)
    write_wav(path, make(random.Random(NAME)))
    print("OK", path)


if __name__ == "__main__":
    main()
