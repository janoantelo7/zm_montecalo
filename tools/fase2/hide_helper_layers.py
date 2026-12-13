"""
hide_helper_layers.py
=====================
Oculta en Radiant (solo a la vista, se siguen compilando) las capas de ayuda que
tapan la camara con brushes rojos "VOLUME":
  - 000_Global/06_Fase2_Zonas          (volumenes de zona, sellos y triggers de escombros)
  - 000_Global/08_Volumenes_Tecnicos   (volume_sun, umbra_volume, volume_fpstool)
  - 000_Global/01_Colisiones_Clip      (clips naranjas)

Los brushes de volume_sun / umbra_volume / volume_fpstool se pasan a la capa 08.
Para volver a verlas: ventana Layers de Radiant, o ejecutar con --show.
Cerrar Radiant SIN guardar antes de ejecutarlo.
"""
import os, sys, re

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import zonelib as ZL  # noqa: E402

TECH = '000_Global/08_Volumenes_Tecnicos'
HIDE = ['000_Global/06_Fase2_Zonas', TECH, '000_Global/01_Colisiones_Clip']


def main():
    show = '--show' in sys.argv
    with open(ZL.MAP_PATH, 'r', encoding='utf-8', newline='') as fh:
        raw = fh.read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    L = raw.replace('\r\n', '\n').split('\n')
    # 1) brushes de los volumenes tecnicos -> capa 08
    depth = 0; ent_start = None; tech_ent = False; moved = 0
    for k, l in enumerate(L):
        s = l.strip()
        if s == '{':
            depth += 1
            if depth == 1:
                tech_ent = False
            elif depth == 2 and tech_ent:
                # linea siguiente es guid; poner/actualizar layer justo despues
                j = k + 1
                if L[j].startswith(' guid'):
                    j += 1
                if L[j].startswith(' layer '):
                    L[j] = ' layer "%s"' % TECH
                else:
                    L.insert(j, ' layer "%s"' % TECH)
                moved += 1
            continue
        if s == '}':
            depth -= 1; continue
        if depth == 1 and re.match(r'^"classname" "(volume_sun|umbra_volume|volume_fpstool)"$', s):
            tech_ent = True
    text = '\n'.join(L)
    # las kv de entidad van antes que los brushes, asi que tech_ent ya esta puesto al llegar a ellos
    if '"%s" flags' % TECH not in text:
        text = text.replace('"000_Global/06_Fase2_Zonas" flags', '"%s" flags \n"000_Global/06_Fase2_Zonas" flags' % TECH, 1)
    for lay in HIDE:
        text = re.sub(r'(?m)^"%s" flags.*$' % re.escape(lay), '"%s" flags %s' % (lay, '' if show else 'hidden '), text)
    with open(ZL.MAP_PATH, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text.replace('\n', nl))
    print('brushes movidos a %s: %d; capas %s' % (TECH, moved, 'visibles' if show else 'ocultas'))


if __name__ == '__main__':
    main()
