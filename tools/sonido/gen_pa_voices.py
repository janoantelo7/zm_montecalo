#!/usr/bin/env python3
"""Genera las voces PROVISIONALES de la megafonia del kartodromo (alias mc_pa_*).

Usa la voz en espanol de Windows (System.Speech) y le pone un "din-don" delante y
filtro de altavoz. Si el PC no tiene ninguna voz en espanol, el aviso se queda
solo con el din-don: la compilacion nunca se para por esto.

Para poner voces grabadas: deja los WAV definitivos (48 kHz, mono, 16 bits) con el
mismo nombre en sound_assets\\zm_montecalo\\ y quita este generador de
tools/build_and_deploy.ps1.

Uso:
  python tools/sonido/gen_pa_voices.py [--out C:\\ruta\\de\\prueba]
"""
import argparse
import os
import random
import struct
import subprocess
import sys
import tempfile
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_kart_engine import RATE, default_out_dir, lowpass, normalize, write_wav  # noqa: E402
from gen_ambience import highpass, place, tone  # noqa: E402

LINES = {
    "mc_pa_power": "Atención. Corriente restablecida en el circuito.",
    "mc_pa_teleport": "Enlace completado. Teletransporte listo en la carpa oeste.",
    "mc_pa_trap": "Peligro. Barrera activada. Despejen la pista.",
    "mc_pa_kart": "Bandera roja. Vehículo no autorizado en pista.",
    "mc_pa_blood_moon": "Aviso a todos los pilotos. Visibilidad reducida en el circuito.",
    "mc_pa_exfil": "Evacuación solicitada. Diríjanse a la carretera nacional.",
    "mc_pa_heli": "El helicóptero ha aterrizado. Embarquen de inmediato.",
}

PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'es' } | Select-Object -First 1
if ($null -eq $v) { exit 3 }
$s.SelectVoice($v.VoiceInfo.Name)
$s.Rate = -1
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(48000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($l in [System.IO.File]::ReadAllLines($env:MC_PA_LIST, [System.Text.Encoding]::UTF8)) {
    $p = $l.Split('|', 2)
    $s.SetOutputToWaveFile((Join-Path $env:MC_PA_DIR ($p[0] + '.wav')), $f)
    $s.Speak($p[1])
}
$s.Dispose()
"""


def speak(tmp):
    """Deja en tmp un WAV por frase. False si no hay voz en espanol."""
    lst = os.path.join(tmp, "lines.txt")
    with open(lst, "w", encoding="utf-8") as fh:
        fh.write("\n".join("%s|%s" % kv for kv in LINES.items()))
    env = dict(os.environ, MC_PA_LIST=lst, MC_PA_DIR=tmp)
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", PS],
                           env=env, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def read_wav(path):
    with wave.open(path, "rb") as w:
        n = w.getnframes()
        return [v / 32768.0 for v in struct.unpack("<%dh" % n, w.readframes(n))]


def megaphone(buf):
    """Banda estrecha, saturacion y un eco corto de recinto abierto."""
    b = normalize(lowpass(highpass(highpass(buf, 420, False), 420, False), 3000, False), 1.0)
    b = [max(-0.55, min(0.55, v * 2.2)) for v in b]
    out = b + [0.0] * int(0.9 * RATE)
    for t0, g in ((0.17, 0.32), (0.36, 0.18), (0.61, 0.09)):
        place(out, b, t0, g)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=default_out_dir())
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rng = random.Random(61)
    with tempfile.TemporaryDirectory() as tmp:
        ok = speak(tmp)
        if not ok:
            print("[PA] Sin voz en espanol en este Windows: los avisos se quedan solo con el din-don.")
        for name in LINES:
            chime = [0.0] * int(1.0 * RATE)
            place(chime, tone(0.9, 784, 0.3, (1.0, 0.3)), 0.0, 0.7)
            place(chime, tone(0.7, 622, 0.3, (1.0, 0.3)), 0.35, 0.7)
            voice = read_wav(os.path.join(tmp, name + ".wav")) if ok else []
            buf = megaphone(chime + voice)
            buf = [v + 0.006 * (rng.random() * 2 - 1) for v in buf]
            write_wav(os.path.join(a.out, name + ".wav"), normalize(buf, 0.85))
            print("[PA] %s.wav  %.1f s" % (name, len(buf) / RATE))


if __name__ == "__main__":
    main()
