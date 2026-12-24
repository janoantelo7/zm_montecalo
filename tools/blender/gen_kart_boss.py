"""
gen_kart_boss.py - genera los modelos, animaciones y texturas del mini-jefe "El Piloto" en este PC.

Lo llama tools/build_and_deploy.ps1 cuando faltan. Es un lanzador: busca Blender y ejecuta en segundo
plano create_kart_pilot_boss.py --export (unos minutos con GPU). Necesita Blender y los modelos de zombi de las
Mod Tools (model_export/t7_characters/zombies). Si Blender esta en otra ruta: variable de entorno BLENDER_EXE.
"""
import glob
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def find_blender():
    if os.environ.get("BLENDER_EXE"):
        return os.environ["BLENDER_EXE"]
    bo3_common = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
    found = glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe") \
        + glob.glob(r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe") \
        + glob.glob(os.path.join(bo3_common, "Blender", "blender.exe"))
    if not found:
        sys.exit("No encuentro blender.exe. Instala Blender o define BLENDER_EXE con su ruta.")
    return max(found, key=lambda p: [int(n) for n in re.findall(r"\d+", os.path.basename(os.path.dirname(p)))])


sys.exit(subprocess.call([find_blender(), "-b", "--python-exit-code", "1", "--python",
                          os.path.join(HERE, "create_kart_pilot_boss.py"), "--", "--export"] + sys.argv[1:]))
