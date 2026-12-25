"""gen_decorado.py - lleva a BO3 el castillo de Vimianzo y la nacional AC-432 (decorado sin colision).

Es un lanzador: con Python normal busca Blender y se ejecuta dentro. Alli corre gen_castillo.py y gen_nacional.py en una
carpeta temporal y escribe, sin guardar ningun .blend:
  model_export/zm_montecalo/05_entorno/mc_env_castillo*.XMODEL_BIN           4 piezas (murallas, _torres, _patio, _foso) con el origen
                                                                             en el patio, y su version lejana *_lod1
  model_export/zm_montecalo/05_entorno/mc_env_nacional.XMODEL_BIN            calzada, marcas y explanada (coordenadas del mapa)
  model_export/zm_montecalo/05_entorno/mc_env_nacional_detalles.XMODEL_BIN   bionda, hitos y senales
  texture_assets/zm_montecalo/mc_img_{castillo,nacional}_*.tif               (no van a Git)
  source_data/zm_montecalo_assets.gdt                                        imagenes, materiales y modelos
Las entidades y las luces del .map las escribe gen_vista.py: ejecutarlo despues.

Uso: python tools/entorno/gen_decorado.py [--no-bo3]
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
try:
    import bpy
except ImportError:
    bpy = None


def launch():
    import glob
    import re
    steam = os.path.join(os.path.abspath(os.path.join(HERE, *['..'] * 5)), 'Blender', 'blender.exe')
    exe = os.environ.get('BLENDER_EXE') or (steam if os.path.exists(steam) else None)
    if not exe:
        found = glob.glob(r'C:\Program Files\Blender Foundation\*\blender.exe')
        if not found:
            sys.exit('No encuentro blender.exe. Instala Blender o define BLENDER_EXE con su ruta.')
        exe = max(found, key=lambda p: [int(n) for n in re.findall(r'\d+', os.path.basename(os.path.dirname(p)))])
    return subprocess.call([exe, '-b', '--factory-startup', '--python-exit-code', '1', '--python',
                            os.path.abspath(__file__), '--'] + sys.argv[1:], stderr=subprocess.STDOUT)


UP = ('mc_nacional_asfalto', 'mc_nacional_pintura', 'mc_nacional_arcen', 'mc_nacional_amarillo')     # se ven desde arriba
THIN = ('mc_nacional_bionda', 'mc_castillo_palma')                                                    # laminas: dos caras
CASTILLO = {'mc_env_castillo': ('torre_homenaje', 'muralla_', 'entrada_'), 'mc_env_castillo_torres': ('torre_este', 'torre_norte', 'torre_oeste'),
            'mc_env_castillo_patio': ('alas_', 'patio', 'hierbajos'), 'mc_env_castillo_foso': ('foso_', 'puente_', 'palmera')}
MODELS = {**{k: ('castillo', lambda n, v=v: n.startswith(v)) for k, v in CASTILLO.items()},
          'mc_env_nacional': ('nacional', lambda n: n in ('nacional_calzada', 'nacional_marcas', 'nacional_explanada', 'nacional_raqueta',
                                                              'txt_BUS')),
          'mc_env_nacional_detalles': ('nacional', lambda n: n in ('nacional_bionda', 'nacional_hitos_y_senales')
                                       or n.startswith('txt_') and n != 'txt_BUS')}


def uv_text(c):
    """Los textos traen las UV vacias: color liso, vale una proyeccion simple en metros."""
    return ((c.x + c.y) / 2, (c.z + c.y - c.x) / 2)


def texturas_castillo(G, bo3):
    """Texturas propias del castillo (color, normal y brillo) y sus bloques de GDT. Los demas materiales son de las Mod Tools."""
    import numpy as np
    import castillo_texturas as CT
    new, hechas = {}, {}

    def img(name, a, sem=None, core=None):
        a = np.repeat(a[..., None], 3, 2) if a.ndim == 2 else a
        if bo3:
            os.makedirs(G.TEX_DIR, exist_ok=True)
            G.write_tif_rgba(os.path.join(G.TEX_DIR, name + '.tif'), np.dstack([a, np.full(a.shape[:2], 255.)])[::-1] + .5)
        b = G.IMG_BLOCK.format(name=name, comp='compressed' if sem else 'compressed no alpha')
        new[name] = b.replace('"diffuseMap"', '"%s"' % sem).replace('"sRGB3chAlpha"', '"%s"' % core) if sem else b

    for k, (c, n, g, _tam) in CT.todas().items():
        r = 1 if k.startswith('sillar') else 8 if k in ('hueco', 'palma') else 2       # las lisas, mas pequenas
        mat = 'mc_mat_castillo_' + k
        img('mc_img_castillo_%s_c' % k, c[::r, ::r])
        new[mat] = G.MAT_LIT_BLOCK.format(name=mat, img='mc_img_castillo_%s_c' % k).replace(
            '"surfaceType" "dirt"', '"surfaceType" "%s"' % ({'hierro': 'metal', 'carpinteria': 'wood', 'tronco': 'wood', 'palma': 'foliage'}.get(k, 'rock')))
        if r < 8:
            if id(n) not in hechas:
                hechas[id(n)] = k
                dx = n[::r, ::r].copy()
                dx[..., 1] = 255 - dx[..., 1]                              # BO3 usa normales DirectX
                img('mc_img_castillo_%s_n' % k, dx, 'normalMap', 'Normal')
                img('mc_img_castillo_%s_g' % k, g[::r, ::r], 'glossMap', 'Linear1ch')
            q = hechas[id(n)]
            new[mat] = new[mat].replace('\t\t"glossSurfaceType"', '\t\t"cosinePowerMap" "mc_img_castillo_%s_g"\n\t\t"glossSurfaceType"' % q).replace(
                '\t\t"surfaceType"', '\t\t"normalMap" "mc_img_castillo_%s_n"\n\t\t"surfaceType"' % q)
        if 'mc_castillo_' + k in THIN:
            new[mat] = new[mat].replace('\t\t"colorMap"', '\t\t"cullFace" "None"\n\t\t"colorMap"')
    return new


VIEJOS = [p % k for k in ('mampuesto', 'teja', 'empedrado', 'cantos', 'hierba', 'losas', 'madera') for p in ('mc_mat_castillo_%s', 'mc_img_castillo_%s_c')]


def collect(pick):
    """Junta los objetos en un solo modelo: vertices en unidades de BO3, triangulos con normal y UV por esquina."""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris, mats = [], [], []
    for o in bpy.context.scene.objects:
        if o.type not in ('MESH', 'FONT') or not pick(o.name):
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        me.transform(o.matrix_world)
        me.calc_loop_triangles()
        base = len(verts)
        verts += [tuple(c * 39.37007874 for c in v.co) for v in me.vertices]
        uvs = me.uv_layers.active.data if me.uv_layers and o.type == 'MESH' else None
        nrm = me.corner_normals
        for t in me.loop_triangles:
            p = [me.vertices[i].co for i in t.vertices]                    # astillas: el conversor las rechaza
            if t.area * 2 < .002 * max((p[0] - p[1]).length, (p[1] - p[2]).length, (p[2] - p[0]).length):
                continue
            name = me.materials[t.material_index].name.split('.')[0]
            if name not in mats:
                mats.append(name)
            flip = name in UP and t.normal.z < 0 and abs(t.normal.z) > .3
            c = []
            for vi, li in zip(t.vertices, t.loops):
                n = np.array(nrm[li].vector) * (-1 if flip else 1)
                uv = (uvs[li].uv[0], 1 - uvs[li].uv[1]) if uvs else uv_text(me.vertices[vi].co)
                c.append((base + vi, tuple(n), uv))
            if not flip:                                                   # mismo sentido que Mesh.add de gen_vista.py
                c = [c[0], c[2], c[1]]
            tris.append((mats.index(name), c))
    return verts, tris, mats


def export():
    import numpy as np
    import runpy
    argv = sys.argv[sys.argv.index('--') + 1:]
    bo3 = '--no-bo3' not in argv
    import gen_vista as G
    out, imgs = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for k, lod in (('castillo', True), ('castillo', False), ('nacional', False)):
            sys.argv = ['blender', '--', '--out', os.path.join(tmp, k + '.blend')] + ['--simple'] * lod
            for m in [m for m in sys.modules if m.startswith('castillo_sillares')]:     # guarda listas entre pasadas
                del sys.modules[m]
            runpy.run_path(os.path.join(HERE, 'gen_%s.py' % k), run_name='__main__')
            for name, (src, pick) in MODELS.items():
                if src == k:
                    out[name + '_lod1' * lod] = collect(pick)
                    if k == 'castillo':
                        continue
                    for m in out[name][2]:
                        im = next(n.image for n in bpy.data.materials[m].node_tree.nodes if n.type == 'TEX_IMAGE')
                        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
                        im.pixels.foreach_get(a)
                        a = a.reshape(im.size[1], im.size[0], 4)[::-1]
                        imgs[m] = np.clip(a * 255 + .5, 0, 255).astype(np.uint8)
    new = texturas_castillo(G, bo3)
    for m, a in imgs.items():
        img, mat = m.replace('mc_', 'mc_img_', 1) + '_c', m.replace('mc_', 'mc_mat_', 1)
        if bo3:
            os.makedirs(G.TEX_DIR, exist_ok=True)
            G.write_tif_rgba(os.path.join(G.TEX_DIR, img + '.tif'), a)
        new[img] = G.IMG_BLOCK.format(name=img, comp='compressed no alpha')
        new[mat] = G.MAT_LIT_BLOCK.format(name=mat, img=img)
        if m in THIN:
            new[mat] = new[mat].replace('\t\t"colorMap"', '\t\t"cullFace" "None"\n\t\t"colorMap"')
    todos = {n: list(dict.fromkeys(o[2] + out.get(n + '_lod1', o)[2])) for n, o in out.items()}
    for name, (v, t, mats) in out.items():
        mats = [m.replace('mc_', 'mc_mat_', 1) if m.startswith('mc_') else m for m in mats]
        for root in ([G.REPO, G.BO3] if bo3 else [G.REPO]):
            folder = os.path.join(root, 'model_export', 'zm_montecalo', G.FOLDER)
            os.makedirs(folder, exist_ok=True)
            G.write_xmodel_bin(os.path.join(folder, name + '.XMODEL_BIN'), v, t, mats, name)
        if not name.endswith('_lod1'):
            lista = [m.replace('mc_', 'mc_mat_', 1) if m.startswith('mc_') else m for m in todos[name]]
            new[name] = G.XM_BLOCK.format(name=name, folder=G.FOLDER, mats=''.join(x + '\\r\\n' for x in lista)).replace(
                '"noCastShadow" "0"', '"noCastShadow" "1"')
            if name + '_lod1' in out:
                new[name] = new[name].replace('\t\t"noCastShadow"', '\t\t"mediumLod" "zm_montecalo\\\\%s\\\\%s_lod1.XMODEL_BIN"\n\t\t"noCastShadow"' % (G.FOLDER, name))
        print('[MODELO]   %s: %d verts, %d tris, %d materiales' % (name, len(v), len(t), len(mats)))
    G.put_gdt(new, VIEJOS)
    print('[GDT]      %d bloques' % len(new))


if __name__ == '__main__':
    if bpy is None:
        sys.exit(launch())
    export()
