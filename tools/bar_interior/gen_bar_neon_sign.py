"""Convierte el cartel exterior del Bar (`mc_bldg_cartel_bar`) en un neon azul ligado a `power_on`.

Que hace (idempotente):
  1. Genera `texture_assets/zm_montecalo/mc_img_bar_neon_blue_c.tif` (32x32 azul neon electrico).
  2. Clona `model_export/zm_montecalo/02_edificios/mc_bldg_cartel_bar.XMODEL_BIN` en
     `mc_bldg_cartel_bar_on.XMODEL_BIN` cambiando solo el material `mc_mat_bar_front` por
     `mc_mat_bar_neon_on` (mismo hueco exacto de 20 bytes alineado a 4 bytes, sin tocar vertices).
  3. Registra `mc_img_bar_neon_blue_c`, `mc_mat_bar_neon_on` (`lit_emissive`, `scaleRGB 5`) y
     `mc_bldg_cartel_bar_on` en `source_data/zm_montecalo_assets.gdt`.
  4. En `map_source/zm/zm_montecalo.map`:
     - Convierte `mc_bldg_cartel_bar` (`{B2020002-...}`) en `script_model` `targetname "mc_power_lamp"`
       (lo cambia a `mc_bldg_cartel_bar_on` `_zm_montecalo_power.gsc` al activar la corriente).
     - Anade una `PRIMARY_SPOT` azul sutil `mc_bar_neon_wash` justo delante de la fachada del
       cartel (`lightingstate1 "1"`, `lightingstate2 "0"`, `spawnflags "68"`, `cut_on "4"`) para
       banar de azul la chapa acanalada sin fugarse al interior del Bar.

Uso (en la raiz del repo):
  uv run --offline --with numpy python tools/bar_interior/gen_bar_neon_sign.py [--only-textures] [--dry-run] [--no-backup] [--map RUTA]
"""
import argparse
import datetime
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, os.path.join(REPO, 'tools', 'entorno')]

import gen_farolas as GF      # noqa: E402
import xbin_dump              # noqa: E402
import xbin_mesh              # noqa: E402
import xbin_write             # noqa: E402

TEX_DIR = GF.TEX_DIR
GDT = GF.GDT
MAP_DEFAULT = os.path.join(REPO, 'map_source', 'zm', 'zm_montecalo.map')
BUILD_DIR = os.path.join(REPO, 'model_export', 'zm_montecalo', '02_edificios')

MODEL_OFF = 'mc_bldg_cartel_bar'
MODEL_ON = 'mc_bldg_cartel_bar_on'
BIN_OFF = os.path.join(BUILD_DIR, MODEL_OFF + '.XMODEL_BIN')
BIN_ON = os.path.join(BUILD_DIR, MODEL_ON + '.XMODEL_BIN')

IMG_NEON = 'mc_img_bar_neon_blue_c'
MAT_OFF = 'mc_mat_bar_front'
MAT_ON = 'mc_mat_bar_neon_on'

SIGN_GUID = '{B2020002-F5B1-11F1-9084-50BBB5EE4073}'
WASH_GUID = '{B202B001-F5B1-11F1-9084-50BBB5EE4073}'
LAYER_LIGHT = '000_Global/07_Iluminacion'
B_MARK = '// === BEGIN_AUTO_MONTECALO_BAR_NEON ==='
E_MARK = '// === END_AUTO_MONTECALO_BAR_NEON ==='


def make_texture(dry=False):
    import numpy as np
    path = os.path.join(TEX_DIR, IMG_NEON + '.tif')
    if not dry:
        os.makedirs(TEX_DIR, exist_ok=True)
        img = np.zeros((32, 32, 3), 'float32')
        img[:] = (28.0, 162.0, 255.0)
        GF.write_tif(path, img)
    print(f'[TEX]   {path}')


def make_model_on(dry=False):
    d = xbin_dump.load(BIN_OFF)
    old_slot = MAT_OFF.encode('ascii') + b'\x00'
    old_slot += b'\x00' * ((4 - len(old_slot) % 4) % 4)
    new_slot = MAT_ON.encode('ascii') + b'\x00'
    new_slot += b'\x00' * ((4 - len(new_slot) % 4) % 4)
    assert len(old_slot) == len(new_slot) == 20, (len(old_slot), len(new_slot))
    assert d.count(old_slot) == 1, f'Se esperaba 1 ocurrencia de {old_slot!r}, hay {d.count(old_slot)}'

    d_new = d.replace(old_slot, new_slot, 1)
    assert len(d_new) == len(d)
    if not dry:
        with open(BIN_ON, 'wb') as fh:
            fh.write(xbin_write.lz4_literal_wrap(d_new))
        v_off, t_off = xbin_mesh.parse(BIN_OFF)
        v_on, t_on = xbin_mesh.parse(BIN_ON)
        assert len(v_off) == len(v_on) and len(t_off) == len(t_on), (len(v_off), len(v_on), len(t_off), len(t_on))
        print(f'[MODEL] {BIN_ON}: {len(v_on)} verts, {len(t_on)} tris, mat={MAT_ON}')
    else:
        print(f'[MODEL] (dry-run) {BIN_ON}')


def update_gdt(dry=False):
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    entries = {
        IMG_NEON: GF.IMG_BLOCK.format(name=IMG_NEON) + '\n',
        MAT_ON: GF.MAT_EMISSIVE_BLOCK.format(name=MAT_ON, img=IMG_NEON, scale_rgb='5') + '\n',
        MODEL_ON: (
            f'\t"{MODEL_ON}" ( "xmodel.gdf" )\n'
            f'\t{{\n'
            f'\t\t"BulletCollisionLOD" "None"\n'
            f'\t\t"ShadowLOD" "None"\n'
            f'\t\t"dropLOD" "Auto"\n'
            f'\t\t"filename" "zm_montecalo\\\\02_edificios\\\\{MODEL_ON}.XMODEL_BIN"\n'
            f'\t\t"highLodDist" "0"\n'
            f'\t\t"lodPresets" "custom"\n'
            f'\t\t"materials" "{MAT_ON}\\r\\n"\n'
            f'\t\t"noCastShadow" "1"\n'
            f'\t\t"scale" "1"\n'
            f'\t\t"type" "rigid"\n'
            f'\t}}\n'
        ),
    }

    for name, block in entries.items():
        pat = re.compile(rf'\t"{re.escape(name)}"\s*\(\s*"[^"]+"\s*\)\s*\{{.*?\}}\n', re.S)
        if pat.search(text):
            text = pat.sub(lambda _m, b=block: b, text, count=1)
        else:
            idx = text.rfind('\n}')
            assert idx != -1, 'No se encontro cierre final de GDT'
            text = text[:idx + 1] + block + text[idx + 1:]

    if not dry:
        open(GDT, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print(f'[GDT]   actualizado {GDT}')


def update_map(map_path, dry=False, no_backup=False):
    raw = open(map_path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')

    # 1. Convertir entidad mc_bldg_cartel_bar en script_model ligado a power_on
    pat = re.compile(r'\{\nguid "' + re.escape(SIGN_GUID) + r'".*?\n\}', re.S)
    m = pat.search(text)
    assert m, f'No se encontro {MODEL_OFF} ({SIGN_GUID}) en {map_path}'
    new_sign_ent = (
        '{\n'
        f'guid "{SIGN_GUID}"\n'
        'layer "000_Global/02_Edificios"\n'
        '"classname" "script_model"\n'
        f'"model" "{MODEL_OFF}"\n'
        '"targetname" "mc_power_lamp"\n'
        '"client_server" "ServerSide"\n'
        '"modelscale" "1"\n'
        '}'
    )
    text = text[:m.start()] + new_sign_ent + text[m.end():]

    # 2. Bloque idempotente con PRIMARY_SPOT azul sutil bajo el cartel (solo con power_on)
    text = re.sub(r'\n?' + re.escape(B_MARK) + r'.*?' + re.escape(E_MARK) + r'\n?', '\n', text, flags=re.S)
    assert f'"{LAYER_LIGHT}" flags' in text, f'Capa ausente: {LAYER_LIGHT}'
    last_ent = max(int(x) for x in re.findall(r'^// entity (\d+)$', text, flags=re.M)) + 1

    wash_lines = [
        B_MARK,
        f'// entity {last_ent}',
        '{',
        f'guid "{WASH_GUID}"',
        f'layer "{LAYER_LIGHT}"',
        '"classname" "light"',
        '"PRIMARY_NOSHADOWMAP" "0"',
        '"_color" "0.14 0.58 1.0"',
        '"animmode" "loop"',
        '"animscale" "1"',
        '"bulbRadius" "0.01"',
        '"cut_on" "4"',
        '"def" "white_light"',
        '"def_tile" "1 1"',
        '"dirSpan" "100 100 100"',
        '"exploderFade" "1"',
        '"name" "mc_bar_neon_wash"',
        '"origin" "1741.3 -923.9 349"',
        '"radius" "260"',
        '"shadowUpdate" "Never"',
        '"stops" "8.5"',
        '"ENABLE_FALLOFF" "1"',
        '"PRIMARY_TYPE" "PRIMARY_SPOT"',
        '"client_server" "ClientSide"',
        '"excludeDedicated" "Off"',
        '"falloffdistance" "12"',
        '"far_edge" "0.5"',
        '"fov_outer" "112"',
        '"fov_inner" "48"',
        '"lightingstate1" "1"',
        '"lightingstate2" "0"',
        '"lightingstate3" "1"',
        '"lightingstate4" "1"',
        '"penumbraRadius" "2.0"',
        '"roundness" "1"',
        '"shadowmapScale" "1"',
        '"superellipse" "0.1 1 0.1 1"',
        '"volumetricSampleCount" "1"',
        '"spawnflags" "68"',
        '}',
        E_MARK,
    ]
    if not text.endswith('\n'):
        text += '\n'
    text += '\n'.join(wash_lines) + '\n'

    if dry:
        print(f'[MAP]   (dry-run) {map_path}')
        return
    if not no_backup:
        bdir = os.path.join(os.path.expanduser('~'), 'Documents', 'zm_montecalo_backups')
        os.makedirs(bdir, exist_ok=True)
        bk = os.path.join(bdir, 'zm_montecalo_pre_bar_neon_%s.map' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(map_path, bk)
        print(f'[BACKUP] {bk}')
    open(map_path, 'w', encoding='utf-8', newline='').write(text.replace('\n', nl))
    print(f'[MAP]   actualizado {map_path}')


def main():
    ap = argparse.ArgumentParser(description='Convierte el cartel exterior del Bar en neon azul ligado a power_on.')
    ap.add_argument('--only-textures', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-backup', action='store_true')
    ap.add_argument('--map', dest='map_path', default=MAP_DEFAULT)
    args = ap.parse_args()

    make_texture(dry=args.dry_run)
    if args.only_textures:
        return
    make_model_on(dry=args.dry_run)
    update_gdt(dry=args.dry_run)
    update_map(args.map_path, dry=args.dry_run, no_backup=args.no_backup)


if __name__ == '__main__':
    main()
