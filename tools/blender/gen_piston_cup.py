"""
gen_piston_cup.py - genera los modelos y texturas de las copas piston (sustituyen a los cristales de Eter).

Lo llama tools/build_and_deploy.ps1 cuando faltan texturas. Es un lanzador: busca Blender (carpeta de Steam del
juego, Archivos de programa o variable de entorno BLENDER_EXE) y ejecuta create_piston_cup.py --export (segundos).
"""
import glob
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STEAM = os.path.abspath(os.path.join(HERE, *[".."] * 5))           # steamapps/common


def find_blender():
    if os.environ.get("BLENDER_EXE"):
        return os.environ["BLENDER_EXE"]
    steam = [p for p in (os.path.join(STEAM, "Blender", "blender.exe"),
                         r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe") if os.path.exists(p)]
    if steam:
        return steam[0]
    found = glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe")
    if not found:
        sys.exit("No encuentro blender.exe. Instala Blender o define BLENDER_EXE con su ruta.")
    return max(found, key=lambda p: [int(n) for n in re.findall(r"\d+", os.path.basename(os.path.dirname(p)))])


sys.exit(subprocess.call([find_blender(), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                          os.path.join(HERE, "create_piston_cup.py"), "--", "--export"] + sys.argv[1:],
                         stderr=subprocess.STDOUT))   # un aviso de Blender por stderr pararia build_and_deploy.ps1
