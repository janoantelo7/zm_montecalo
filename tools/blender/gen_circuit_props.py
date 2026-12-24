"""
gen_circuit_props.py - genera los modelos y texturas del kartodromo (torres de focos, torre de vigilancia y carteles).

Lo llama tools/build_and_deploy.ps1 cuando faltan texturas. Busca Blender y ejecuta en segundo plano
create_circuit_props.py --export. Si Blender esta en otra ruta: variable de entorno BLENDER_EXE.
Los rotulos usan fuentes de Windows (Impact, Arial, Georgia, Bahnschrift).
Colocarlos en el .map: tools/entorno/place_circuit_props.py y tools/fase3/gen_fase3_1.py (torre de vigilancia).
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
    found = glob.glob(r"C:\Program Files\Blender Foundation\*\blender.exe") \
        + glob.glob(r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe")
    if not found:
        sys.exit("No encuentro blender.exe. Instala Blender o define BLENDER_EXE con su ruta.")
    return max(found, key=lambda p: [int(n) for n in re.findall(r"\d+", os.path.basename(os.path.dirname(p)))])


sys.exit(subprocess.call([find_blender(), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                          os.path.join(HERE, "create_circuit_props.py"), "--", "--export"] + sys.argv[1:]))