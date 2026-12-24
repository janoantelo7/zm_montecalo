#!/usr/bin/env python3
"""Saca del Black Ops 3 instalado las frases de Dempsey, Nikolai, Richtofen y Takeo.

Las zonas comunes de las Mod Tools no traen las voces de los personajes: cada mapa
oficial lleva las suyas. Este script lee el banco de voces de Der Eisendrache
(<juego>\\zone\\snd\\<idioma>\\zm_castle.<idioma>.sabs), copia solo las frases que usa
gamedata/audio/zm/zm_montecalo_vox.csv y las deja como WAV en
<BO3_ROOT>\\sound_assets\\zm_montecalo\\vox\\. Los audios NO se suben a Git: cada PC
los genera desde su propia copia del juego (build_and_deploy.ps1 -Link lo hace solo).

Si el banco no esta en este PC, crea WAV en silencio y avisa: el mapa compila igual,
pero sin dialogos.

Uso:
  python tools/sonido/extract_player_vox.py               # WAV
  python tools/sonido/extract_player_vox.py --write-aliases  # rehace el CSV de alias
"""
import argparse
import csv
import glob
import os
import re
import shutil
import struct
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor

RATE = 48000
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BO3_ROOT = os.path.dirname(os.path.dirname(REPO))
VOX_TABLE = os.path.join(REPO, "gamedata", "audio", "zm", "zm_montecalo_vox.csv")
ALIAS_CSV = os.path.join(REPO, "sound", "aliases", "zm_montecalo_vox_aliases.csv")
BASE_ALIAS_CSV = os.path.join(REPO, "sound", "aliases", "zm_montecalo_aliases.csv")
LANG_ORDER = ["es", "ea", "en"]    # castellano, espanol de America, ingles; despues, cualquiera
# Quejidos al recibir dano: los pide zm_usermap.gsc por nombre, no salen en la tabla
EXTRA_SUFFIXES = ["exert_pain"]
NAME_RE = re.compile(r"vox_cast_plr_([0-3])_(.+)_(\d+)$")


def find_bank(game_dir):
    """Ruta del banco de voces de Der Eisendrache en el primer idioma disponible."""
    found = {}
    for path in glob.glob(os.path.join(game_dir, "zone", "snd", "*", "zm_castle.*.sabs")):
        lang = os.path.basename(path).split(".")[1]
        if lang != "all":
            found[lang] = path
    for lang in LANG_ORDER + sorted(found):
        if lang in found:
            return found[lang]
    return None


def snd_hash(text):
    h = 5381
    for c in text.lower():
        h = (ord(c) + 65599 * h) & 0xFFFFFFFF
    return h


def read_bank(path):
    """{(personaje, sufijo): [(offset, tamano), ...]} con las variantes en orden."""
    with open(path, "rb") as f:
        head = struct.unpack("<16I", f.read(64))
        if head[0] != 0x23585532:    # "2UX#"
            raise SystemExit("Formato de banco desconocido: %s" % path)
        count, entries_off = head[5], head[10]
        f.seek(entries_off)
        entries = {}
        for _ in range(count):
            e = struct.unpack("<9I", f.read(36))
            entries[e[0]] = (e[4], e[2])
        tail = f.read()
    lines = {}
    for raw in re.findall(rb"[\w\\\-. ]+\.pc\.snd", tail):
        name = raw.decode("ascii")
        entry = entries.get(snd_hash(name))
        m = NAME_RE.match(name.split("\\")[-1].split(".")[0].lower())
        if entry and m:
            lines.setdefault((int(m[1]), m[2]), []).append((int(m[3]), entry))
    return {k: [e for _, e in sorted(v)] for k, v in lines.items()}


def wanted_suffixes():
    out = []
    with open(VOX_TABLE, newline="") as f:
        for row in csv.reader(f):
            suffixes = [row[2]]
            if row[4].upper() == "TRUE":
                suffixes += ["%s_resp_%d" % (row[2], i) for i in range(4)]
            out += [s for s in suffixes if s not in out]
    return out + EXTRA_SUFFIXES


def write_aliases(lines):
    """Dos filas por frase, como Treyarch: 2D para quien habla y 3D para los demas."""
    with open(BASE_ALIAS_CSV, newline="") as f:
        header = next(csv.reader(f))
    common = {"Storage": "streamed", "Template": "UIN_MOD", "Bus": "BUS_VOICE", "VolumeGroup": "grp_voice", "DuckGroup": "snp_voice",
              "LimitCount": "4", "LimitType": "oldest", "EntityLimitCount": "1", "EntityLimitType": "oldest",
              "Looping": "nonlooping", "ContextType": "perspective", "Pauseable": "yes"}
    views = [
        {"ContextValue": "player", "PanType": "2d", "VolMin": "86", "VolMax": "86"},
        {"ContextValue": "npc", "PanType": "3d", "VolMin": "96", "VolMax": "96",
         "DistMin": "100", "DistMaxDry": "1500", "DistMaxWet": "2000"},
    ]
    with open(ALIAS_CSV, "w", newline="") as f:
        out = csv.DictWriter(f, header, restval="", lineterminator="\n")
        out.writeheader()
        for suffix in wanted_suffixes():
            for plr in range(4):
                for i in range(len(lines.get((plr, suffix), []))):
                    name = "vox_plr_%d_%s_%d" % (plr, suffix, i)
                    for view in views:
                        out.writerow(dict(common, Name=name, FileSpec="zm_montecalo\\vox\\%s.wav" % name, **view))


def alias_names():
    with open(ALIAS_CSV, newline="") as f:
        return list(dict.fromkeys(row["Name"] for row in csv.DictReader(f)))


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    uv = shutil.which("uv")
    if uv:
        code = "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
        r = subprocess.run([uv, "run", "--with", "imageio-ffmpeg", "python", "-c", code],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout.strip().splitlines()[-1]
    raise SystemExit("Falta ffmpeg para convertir las voces. Instalalo con: winget install Gyan.FFmpeg")


def write_silence(path):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"\0\0" * (RATE // 10))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", help="carpeta de Call of Duty Black Ops III (el juego, no las Mod Tools)")
    parser.add_argument("--out", default=os.path.join(BO3_ROOT, "sound_assets", "zm_montecalo", "vox"))
    parser.add_argument("--write-aliases", action="store_true", help="rehacer el CSV de alias y salir")
    args = parser.parse_args()

    game = args.game or os.path.join(os.path.dirname(BO3_ROOT), "Call of Duty Black Ops III")
    bank = find_bank(game)
    lines = read_bank(bank) if bank else {}
    if args.write_aliases:
        if not lines:
            raise SystemExit("No se encuentra zm_castle.<idioma>.sabs en %s" % game)
        write_aliases(lines)
        print("Alias escritos: %d frases en %s" % (len(alias_names()), ALIAS_CSV))
        return

    os.makedirs(args.out, exist_ok=True)
    names = alias_names()
    if not lines:
        print("AVISO: no hay banco de voces de Der Eisendrache en %s; los personajes quedaran mudos." % game)
        for name in names:
            write_silence(os.path.join(args.out, name + ".wav"))
        return

    print("Voces: %s" % bank)
    ffmpeg = find_ffmpeg()
    with open(bank, "rb") as f:
        def load(name):
            plr, suffix, i = re.match(r"vox_plr_(\d)_(.+)_(\d+)$", name).groups()
            takes = lines.get((int(plr), suffix))
            if not takes:
                return None
            offset, size = takes[int(i) % len(takes)]    # otro idioma puede tener menos variantes
            f.seek(offset)
            return f.read(size)

        def convert(name, flac):
            path = os.path.join(args.out, name + ".wav")
            if flac is None:
                write_silence(path)
                return "sin audio: " + name
            # bitexact: cabecera WAV minima, sin bloque LIST
            r = subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "flac", "-i", "pipe:0", "-ac", "1",
                                "-ar", str(RATE), "-c:a", "pcm_s16le", "-fflags", "+bitexact",
                                "-map_metadata", "-1", path], input=flac, capture_output=True)
            return None if r.returncode == 0 else "%s: %s" % (name, r.stderr.decode(errors="replace").strip())

        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 4)) as pool:
            jobs = [pool.submit(convert, n, load(n)) for n in names]
            problems = [p for p in (j.result() for j in jobs) if p]
    for p in problems[:20]:
        print("AVISO:", p)
    if any(not p.startswith("sin audio") for p in problems):
        sys.exit(1)
    print("Listo: %d frases en %s" % (len(names), args.out))


if __name__ == "__main__":
    main()
