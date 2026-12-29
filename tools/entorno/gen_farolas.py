"""
gen_farolas.py  (Entorno - farolas reales de Karting Montecalo + focos LED fisicos)
===================================================================================
Genera los XMODEL_BIN, texturas .tif y entradas GDT de las luminarias exteriores de
zm_montecalo inspiradas en la farola real del circuito (mastil metalico recto con
brazo inclinado y proyector LED rectangular arriba):

  1. `mc_env_farola_on`      -> farola completa con panel LED emisivo encendido
  2. `mc_env_farola_off`     -> farola completa con cristal oscuro apagado
  3. `mc_env_foco_led_on`    -> proyector LED compacto con soporte de pared/alero (Bar y carpas)
  4. `mc_env_foco_puente_on` -> baliza/farola compacta montada en barandilla del puente
  3b/4b. `mc_env_foco_led_off` y `mc_env_foco_puente_off` -> los mismos focos con el cristal apagado
  5. `mc_env_farola_calle_on` -> la farola del MONTECALO.blend original (malla en `farola_blend.json`);
                                es la de las 26 del circuito. Punto de luz local: `(73, 0, 247)`.
                                `mc_env_farola_calle_off` es la misma con el cristal apagado.

Sistema de coordenadas local de los modelos:
  - `+X` apunta hacia delante (hacia la pista / zona iluminada), de modo que en Radiant
    basta con `angles "0 <face_deg> 0"`.
  - Origen `(0, 0, 0)`:
    * `mc_env_farola_on/off`: base sobre el terreno (el mastil baja hasta z=-24 u. para no flotar en taludes).
      Punto de luz local: `(56, 0, 331)`.
    * `mc_env_foco_led_on`: placa de anclaje a ras de pared/alero (`x=0`).
      Punto de luz local: `(18, 0, -4)`.
    * `mc_env_foco_puente_on`: abrazadera en el borde superior de la barandilla (`z=0`, baja a `-40`).
      Punto de luz local: `(22, 0, 58)`.

No necesita Blender: escribe los `.XMODEL_BIN` con `tools/entorno/xbin_write.py`,
genera las texturas `.tif` en `<BO3_ROOT>\\texture_assets\\zm_montecalo\\` y fusiona
los assets en `source_data\\zm_montecalo_assets.gdt`.

Uso:
  uv run --offline --with numpy python tools\\entorno\\gen_farolas.py [--only-textures] [--dry-run] [--no-bo3]
"""
import os, sys, re, json, math, struct, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
BO3 = os.path.abspath(os.path.join(REPO, '..', '..'))
sys.path.insert(0, HERE)
from xbin_write import write_xmodel_bin  # noqa: E402

FOLDER = '05_entorno'
GDT = os.path.join(REPO, 'source_data', 'zm_montecalo_assets.gdt')
TEX_DIR = os.path.join(BO3, 'texture_assets', 'zm_montecalo')

MAT_STEEL = 'mc_mat_farola_steel'
MAT_HOUSING = 'mc_mat_farola_housing'
MAT_LED_ON = 'mc_mat_farola_led_on'
MAT_LED_OFF = 'mc_mat_farola_led_off'

# Offsets locales exactos del punto de emision de luz (justo delante del panel LED)
FAROLA_LIGHT_LOCAL = (56.0, 0.0, 331.0)
FOCO_WALL_LIGHT_LOCAL = (18.0, 0.0, -4.0)
FOCO_BRIDGE_LIGHT_LOCAL = (22.0, 0.0, 58.0)


# --------------------------------------------------------------------------- geometria
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    L = math.sqrt(dot(a, a))
    return (a[0] / L, a[1] / L, a[2] / L) if L > 1e-9 else (0.0, 0.0, 1.0)


class Mesh:
    def __init__(self, uv_tile=24.0):
        self.verts = []
        self.tris = []
        self.uv_tile = float(uv_tile)

    def _add_quad(self, q, mi, uvs=None, outward_ref=None):
        n = norm(cross(sub(q[1], q[0]), sub(q[2], q[0])))
        if outward_ref is not None and dot(n, sub(q[0], outward_ref)) < 0:
            q = q[::-1]
            if uvs is not None:
                uvs = uvs[::-1]
            n = mul(n, -1.0)
        if uvs is None:
            a1 = norm(sub(q[1], q[0]))
            a2 = cross(n, a1)
            uvs = [(dot(p, a1) / self.uv_tile, dot(p, a2) / self.uv_tile) for p in q]
        base = len(self.verts)
        for p in q:
            self.verts.append(p)
        for (i0, i1, i2) in ((0, 1, 2), (0, 2, 3)):
            # Orden horario visto desde fuera (convencion pv_blender_cod / xbin_write)
            self.tris.append((mi, [(base + i0, n, uvs[i0]), (base + i2, n, uvs[i2]), (base + i1, n, uvs[i1])]))

    def box_local(self, center, ax, ay, az, sx, sy, sz, mi, face_mats=None):
        """Caja orientada: ax/ay/az ejes unitarios, sx/sy/sz dimensiones totales.
        face_mats opcional: dict con claves '-z', '+z', '-x', '+x', '-y', '+y' -> (mi, fit_uv_01).
        """
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5

        def pt(ix, iy, iz):
            return add(add(add(center, mul(ax, ix * hx)), mul(ay, iy * hy)), mul(az, iz * hz))

        faces = [
            ('-z', [pt(-1, -1, -1), pt(-1,  1, -1), pt( 1,  1, -1), pt( 1, -1, -1)]),
            ('+z', [pt(-1, -1,  1), pt( 1, -1,  1), pt( 1,  1,  1), pt(-1,  1,  1)]),
            ('-x', [pt(-1, -1, -1), pt(-1, -1,  1), pt(-1,  1,  1), pt(-1,  1, -1)]),
            ('+x', [pt( 1, -1, -1), pt( 1,  1, -1), pt( 1,  1,  1), pt( 1, -1,  1)]),
            ('-y', [pt(-1, -1, -1), pt( 1, -1, -1), pt( 1, -1,  1), pt(-1, -1,  1)]),
            ('+y', [pt(-1,  1, -1), pt(-1,  1,  1), pt( 1,  1,  1), pt( 1,  1, -1)]),
        ]
        fm = face_mats or {}
        for key, q in faces:
            fmi, fit_uv = fm.get(key, (mi, False))
            uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)] if fit_uv else None
            self._add_quad(q, fmi, uvs=uvs, outward_ref=center)

    def tube(self, p0, p1, r0, r1, sides, mi, cap0=True, cap1=True):
        """Tubo poligonal (tronco de prisma de `sides` lados) entre p0 y p1."""
        d = norm(sub(p1, p0))
        ref = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
        u = norm(cross(d, ref))
        v = norm(cross(d, u))
        ring0, ring1 = [], []
        for k in range(sides):
            ang = 2.0 * math.pi * k / sides
            ca, sa = math.cos(ang), math.sin(ang)
            off = add(mul(u, ca), mul(v, sa))
            ring0.append(add(p0, mul(off, r0)))
            ring1.append(add(p1, mul(off, r1)))
        mid = mul(add(p0, p1), 0.5)
        L = math.sqrt(dot(sub(p1, p0), sub(p1, p0)))
        for k in range(sides):
            kn = (k + 1) % sides
            q = [ring0[k], ring0[kn], ring1[kn], ring1[k]]
            uvs = [(k / sides, 0.0), ((k + 1) / sides, 0.0), ((k + 1) / sides, L / self.uv_tile), (k / sides, L / self.uv_tile)]
            self._add_quad(q, mi, uvs=uvs, outward_ref=mid)
        if cap0:
            c0 = p0
            for k in range(1, sides - 1):
                q = [ring0[0], ring0[k + 1], ring0[k], ring0[k]]
                n = mul(d, -1.0)
                base = len(self.verts)
                for p in (ring0[0], ring0[k + 1], ring0[k]):
                    self.verts.append(p)
                self.tris.append((mi, [(base, n, (0.5, 0.5)), (base + 2, n, (0.5, 0.5)), (base + 1, n, (0.5, 0.5))]))
        if cap1:
            for k in range(1, sides - 1):
                n = d
                base = len(self.verts)
                for p in (ring1[0], ring1[k], ring1[k + 1]):
                    self.verts.append(p)
                self.tris.append((mi, [(base, n, (0.5, 0.5)), (base + 2, n, (0.5, 0.5)), (base + 1, n, (0.5, 0.5))]))


def add_led_projector(mesh, center, tilt_deg, width_y, depth_x, thick_z, mi_housing, mi_led):
    """Proyector LED rectangular industrial mirando hacia abajo (-Z) e inclinado `tilt_deg` hacia +X."""
    rad = math.radians(tilt_deg)
    # Ejes locales del proyector: al inclinar +tilt_deg hacia +X, la cara emisiva (-az) apunta hacia (+sin, 0, -cos)
    ax = (math.cos(rad), 0.0, math.sin(rad))
    ay = (0.0, 1.0, 0.0)
    az = (-math.sin(rad), 0.0, math.cos(rad))

    # Carcasa principal de aluminio fundido
    mesh.box_local(center, ax, ay, az, depth_x, width_y, thick_z, mi_housing)

    # Aletas de refrigeracion traseras (en la cara +az)
    for k in (-2, -1, 0, 1, 2):
        fin_c = add(add(center, mul(ax, k * (depth_x * 0.17))), mul(az, thick_z * 0.5 + 0.55))
        mesh.box_local(fin_c, ax, ay, az, 0.7, width_y * 0.88, 1.1, mi_housing)

    # Marco frontal ligeramente saliente + panel LED emisivo/apagado en la cara -az
    lens_c = add(center, mul(az, -(thick_z * 0.5 + 0.25)))
    mesh.box_local(
        lens_c, ax, ay, az,
        depth_x * 0.84, width_y * 0.86, 0.5,
        mi_housing,
        face_mats={'-z': (mi_led, True)},
    )

    # Estribo en U trasero/lateral para anclaje al brazo
    yoke_top = add(center, mul(az, thick_z * 0.5 + 2.4))
    mesh.box_local(yoke_top, ax, ay, az, 2.2, width_y + 2.2, 1.1, mi_housing)
    for side in (-1.0, 1.0):
        leg_c = add(add(center, mul(ay, side * (width_y * 0.5 + 0.75))), mul(az, 1.4))
        mesh.box_local(leg_c, ax, ay, az, 2.2, 1.0, thick_z + 2.2, mi_housing)


def build_farola(lit=True):
    """Farola real de Karting Montecalo (foto 3): mastil recto, refuerzo inferior, brazo inclinado y foco LED."""
    mesh = Mesh(uv_tile=32.0)
    mi_steel, mi_housing, mi_led = 0, 1, 2

    # 1) Mastil principal vertical galvanizado (entra -24 u. bajo tierra para adaptarse a taludes)
    mesh.tube((0.0, 0.0, -24.0), (0.0, 0.0, 282.0), 2.5, 2.0, 8, mi_steel, cap0=False, cap1=True)
    # Base collar metalico en el suelo
    mesh.tube((0.0, 0.0, -4.0), (0.0, 0.0, 10.0), 4.0, 3.4, 8, mi_steel, cap0=False, cap1=True)

    # 2) Tubo auxiliar/refuerzo inferior adosado detras del mastil (detalle caracteristico de la foto 3)
    mesh.tube((-3.6, 0.0, -24.0), (-3.0, 0.0, 132.0), 2.1, 1.8, 8, mi_steel, cap0=False, cap1=True)
    for cz in (48.0, 118.0):
        mesh.box_local((-1.6, 0.0, cz), (1, 0, 0), (0, 1, 0), (0, 0, 1), 7.6, 5.4, 2.6, mi_housing)

    # 3) Brazo inclinado superior (~57 deg sobre la horizontal, de z=248 a (50, 344))
    arm_p0 = (0.0, 0.0, 248.0)
    arm_p1 = (50.0, 0.0, 344.0)
    mesh.tube(arm_p0, arm_p1, 1.65, 1.45, 6, mi_steel, cap0=True, cap1=True)
    # Cartela/abrazadera en el nudo mastil-brazo
    mesh.box_local((2.5, 0.0, 250.0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 6.5, 4.6, 6.0, mi_housing)
    # Remate superior del brazo + bucle de cable fino encima del foco (como en la foto 3)
    mesh.tube((44.0, 0.0, 336.0), (50.0, 0.0, 349.0), 0.55, 0.55, 5, mi_housing)
    mesh.tube((50.0, 0.0, 349.0), (55.0, 0.0, 343.0), 0.55, 0.55, 5, mi_housing)

    # 4) Proyector LED rectangular inclinado 20 deg hacia la pista
    add_led_projector(
        mesh,
        center=(54.0, 0.0, 338.0),
        tilt_deg=20.0,
        width_y=22.0,
        depth_x=15.5,
        thick_z=4.8,
        mi_housing=mi_housing,
        mi_led=mi_led,
    )
    mats = [MAT_STEEL, MAT_HOUSING, MAT_LED_ON if lit else MAT_LED_OFF]
    return mesh, mats


def build_farola_calle(lit=True):
    """Farola del MONTECALO.blend original (objetos `light*`): se lee la malla tal cual de farola_blend.json."""
    src = json.load(open(os.path.join(HERE, 'farola_blend.json'), encoding='utf-8'))
    # la base se alarga 24 u. bajo tierra, como en las otras farolas, para que no flote en los taludes
    V = [tuple(v) if v[2] > 1.0 else (v[0], v[1], -24.0) for v in src['verts']]
    mesh = Mesh(uv_tile=32.0)
    mesh.verts = V
    faces = [(f[0], f[1:]) for f in src['faces']]
    fn = []
    for _, vi in faces:                       # normal de Newell: vale para caras de mas de 3 lados
        n = (0.0, 0.0, 0.0)
        for k in range(len(vi)):
            n = add(n, cross(V[vi[k]], V[vi[(k + 1) % len(vi)]]))
        fn.append(n)
    around = {}
    for k, (_, vi) in enumerate(faces):
        for i in vi:
            around.setdefault(i, []).append(k)
    gx = [V[i][0] for m, vi in faces if m for i in vi]
    gy = [V[i][1] for m, vi in faces if m for i in vi]
    x0, x1, y0, y1 = min(gx), max(gx), min(gy), max(gy)
    for k, (glass, vi) in enumerate(faces):
        n0 = norm(fn[k])

        def corner(i):
            acc = (0.0, 0.0, 0.0)             # suavizado por debajo de 45 grados
            for j in around[i]:
                if dot(norm(fn[j]), n0) > 0.707:
                    acc = add(acc, fn[j])
            p = V[i]
            if glass:                         # el panel LED de la textura, sin su marco oscuro
                uv = (0.16 + 0.68 * (p[0] - x0) / (x1 - x0), 0.16 + 0.68 * (p[1] - y0) / (y1 - y0))
            elif p[0] < 5.0 and abs(n0[2]) < 0.7:
                uv = ((math.atan2(n0[1], n0[0]) / (2 * math.pi)) % 1.0, p[2] / mesh.uv_tile)
            else:
                uv = (p[0] / mesh.uv_tile, (p[1] + p[2]) / mesh.uv_tile)
            return (i, norm(acc), uv)

        for t in range(1, len(vi) - 1):       # orden horario desde fuera, como _add_quad
            mesh.tris.append((1 if glass else 0, [corner(vi[0]), corner(vi[t + 1]), corner(vi[t])]))
    return mesh, [MAT_STEEL, MAT_LED_ON if lit else MAT_LED_OFF]


def build_foco_wall(lit=True):
    """Proyector LED compacto con soporte de pared/alero (fachada Bar y aleros de las carpas)."""
    mesh = Mesh(uv_tile=24.0)
    mi_steel, mi_housing, mi_led = 0, 1, 2

    # Placa base empotrada a ras de pared/alero (x=-2..1)
    mesh.box_local((-0.5, 0.0, 0.0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 3.0, 8.0, 8.0, mi_housing)
    # Brazo metalico saliente hacia +X
    mesh.tube((0.0, 0.0, 0.0), (15.0, 0.0, 3.0), 1.0, 0.9, 6, mi_steel)
    # Proyector LED compacto inclinado 32 deg hacia delante/abajo
    add_led_projector(
        mesh,
        center=(16.0, 0.0, 0.0),
        tilt_deg=32.0,
        width_y=14.0,
        depth_x=10.5,
        thick_z=3.6,
        mi_housing=mi_housing,
        mi_led=mi_led,
    )
    return mesh, [MAT_STEEL, MAT_HOUSING, MAT_LED_ON if lit else MAT_LED_OFF]


def build_foco_bridge(lit=True):
    """Poste compacto de barandilla para el puente peatonal (anclado a la barandilla, brazo hacia la pasarela)."""
    mesh = Mesh(uv_tile=24.0)
    mi_steel, mi_housing, mi_led = 0, 1, 2

    # Montante vertical de acero anclado a la barandilla (baja hasta z=-40 hasta el tablero, sube a z=+60)
    mesh.tube((0.0, 0.0, -40.0), (0.0, 0.0, 60.0), 1.4, 1.2, 6, mi_steel, cap0=True, cap1=True)
    # Dos abrazaderas sobre la barandilla (z=0 y z=-20)
    for cz in (-20.0, -1.0):
        mesh.box_local((0.0, 0.0, cz), (1, 0, 0), (0, 1, 0), (0, 0, 1), 4.2, 4.2, 2.4, mi_housing)
    # Brazo inclinado corto sobre la pasarela (+X)
    mesh.tube((0.0, 0.0, 50.0), (18.0, 0.0, 66.0), 1.05, 0.95, 6, mi_steel)
    # Proyector LED compacto mirando hacia el suelo del puente
    add_led_projector(
        mesh,
        center=(20.0, 0.0, 62.5),
        tilt_deg=22.0,
        width_y=13.0,
        depth_x=9.5,
        thick_z=3.4,
        mi_housing=mi_housing,
        mi_led=mi_led,
    )
    return mesh, [MAT_STEEL, MAT_HOUSING, MAT_LED_ON if lit else MAT_LED_OFF]


# --------------------------------------------------------------------------- texturas TIF
def write_tif(path, rgb):
    import numpy as np
    h, w, _ = rgb.shape
    data = np.ascontiguousarray(rgb).astype('uint8').tobytes()
    entries = [(256, 4, 1, w), (257, 4, 1, h), (258, 3, 3, None), (259, 3, 1, 1), (262, 3, 1, 2),
               (273, 4, 1, None), (277, 3, 1, 3), (278, 4, 1, h), (279, 4, 1, len(data)),
               (282, 5, 1, None), (283, 5, 1, None), (284, 3, 1, 1), (296, 3, 1, 2)]
    ifd_off = 8
    ifd_len = 2 + 12 * len(entries) + 4
    bps_off = ifd_off + ifd_len
    res_off = bps_off + 8
    data_off = res_off + 16
    out = bytearray(b'II*\x00' + struct.pack('<I', ifd_off))
    out += struct.pack('<H', len(entries))
    for tag, typ, cnt, val in entries:
        if tag == 258:
            val = bps_off
        elif tag == 273:
            val = data_off
        elif tag == 282:
            val = res_off
        elif tag == 283:
            val = res_off + 8
        if typ == 3 and cnt == 1:
            out += struct.pack('<HHIHH', tag, typ, cnt, val, 0)
        else:
            out += struct.pack('<HHII', tag, typ, cnt, val)
    out += struct.pack('<I', 0)
    out += struct.pack('<4H', 8, 8, 8, 0)
    out += struct.pack('<4I', 72, 1, 72, 1)
    out += data
    with open(path, 'wb') as fh:
        fh.write(bytes(out))


def make_textures(dry=False):
    import numpy as np
    rs = np.random.RandomState(42)
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype('float32') / S

    def smooth_noise(cy, cx):
        g = rs.rand(cy + 1, cx + 1).astype('float32')
        gy = np.linspace(0, cy, S, endpoint=False)
        gx = np.linspace(0, cx, S, endpoint=False)
        iy, ix = gy.astype(int), gx.astype(int)
        fy, fx = (gy - iy)[:, None], (gx - ix)[None, :]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        a = g[iy][:, ix]; b = g[iy][:, ix + 1]; c = g[iy + 1][:, ix]; d = g[iy + 1][:, ix + 1]
        return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy

    # 1) Acero galvanizado envejecido (mastil y brazo)
    n1 = smooth_noise(12, 6)
    n2 = smooth_noise(32, 8)
    streak = np.sin(xx * math.pi * 2 * 18 + n1 * 3.0) * 0.5 + 0.5
    lum_s = 0.68 + 0.16 * (n1 - 0.5) + 0.10 * (n2 - 0.5) + 0.05 * streak
    steel = np.clip(np.array((122, 126, 130), 'float32')[None, None, :] * lum_s[..., None], 0, 255)

    # 2) Aluminio fundido antracita oscuro (carcasa del proyector y soportes)
    nh = smooth_noise(20, 20)
    grain_h = rs.rand(S, S).astype('float32') * 0.08
    lum_h = 0.80 + 0.22 * (nh - 0.5) + grain_h
    housing = np.clip(np.array((44, 47, 52), 'float32')[None, None, :] * lum_h[..., None], 0, 255)

    # 3) Panel LED encendido (matriz de diodos LED calida ambar para reflejos nocturnos sobre charcos)
    border = (xx < 0.07) | (xx > 0.93) | (yy < 0.09) | (yy > 0.91)
    # Matriz 6x4 de celdas LED suaves dentro del difusor
    gx = np.abs(np.sin((xx - 0.07) / 0.86 * math.pi * 6.0))
    gy = np.abs(np.sin((yy - 0.09) / 0.82 * math.pi * 4.0))
    cell = np.clip(0.78 + 0.22 * (gx * gy) ** 0.35, 0.0, 1.0)
    led_on = np.zeros((S, S, 3), 'float32')
    led_on[..., 0] = 255.0 * cell
    led_on[..., 1] = 212.0 * cell
    led_on[..., 2] = 146.0 * cell
    led_on[border] = (82.0, 72.0, 62.0)

    # 4) Panel LED apagado (cristal oscuro con celdas inactivas tenues)
    led_off = np.zeros((S, S, 3), 'float32')
    cell_off = 0.65 + 0.35 * (gx * gy) ** 0.6
    led_off[..., 0] = 30.0 * cell_off
    led_off[..., 1] = 33.0 * cell_off
    led_off[..., 2] = 38.0 * cell_off
    led_off[border] = (24.0, 26.0, 30.0)

    out = {
        'mc_img_farola_steel_c': steel,
        'mc_img_farola_housing_c': housing,
        'mc_img_farola_led_on_c': led_on,
        'mc_img_farola_led_off_c': led_off,
    }
    if not dry:
        os.makedirs(TEX_DIR, exist_ok=True)
        for name, img in out.items():
            write_tif(os.path.join(TEX_DIR, name + '.tif'), img)
    return list(out)


# --------------------------------------------------------------------------- GDT
IMG_BLOCK = '''\t"{name}" ( "image.gdf" )
\t{{
\t\t"arabicUnsafe" "0"
\t\t"baseImage" "texture_assets\\\\zm_montecalo\\\\{name}.tif"
\t\t"clampU" "0"
\t\t"clampV" "0"
\t\t"colorSRGB" "0"
\t\t"compressionMethod" "compressed no alpha"
\t\t"coreSemantic" "sRGB3chAlpha"
\t\t"doNotResize" "0"
\t\t"forceStreaming" "0"
\t\t"fromAlpha" "0"
\t\t"germanUnsafe" "0"
\t\t"glossVarianceScale" "1"
\t\t"himipStreaming" "0"
\t\t"imageType" "Texture"
\t\t"japaneseUnsafe" "0"
\t\t"legallyApproved" "0"
\t\t"matureContent" "0"
\t\t"mipBase" "1/1"
\t\t"mipMask" ""
\t\t"mipMode" "Average"
\t\t"mipNorm" "0"
\t\t"noMipMaps" "0"
\t\t"noPicMip" "0"
\t\t"premulAlpha" "0"
\t\t"semantic" "diffuseMap"
\t\t"streamable" "1"
\t\t"textureAtlasColumnCount" "1"
\t\t"textureAtlasRowCount" "1"
\t\t"type" "image"
\t}}'''

MAT_LIT_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit"
\t\t"surfaceType" "{surf}"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

MAT_EMISSIVE_BLOCK = '''\t"{name}" ( "material.gdf" )
\t{{
\t\t"colorMap" "{img}"
\t\t"colorMap00" "{img}"
\t\t"glossSurfaceType" "<custom>"
\t\t"materialCategory" "Geometry"
\t\t"materialType" "lit_emissive"
\t\t"scaleRGB" "{scale_rgb}"
\t\t"surfaceType" "glass"
\t\t"template" "material.template"
\t\t"usage" "<not in editor>"
\t}}'''

XM_BLOCK = '''\t"{name}" ( "xmodel.gdf" )
\t{{
\t\t"BulletCollisionLOD" "None"
\t\t"ShadowLOD" "Auto"
\t\t"dropLOD" "Auto"
\t\t"filename" "zm_montecalo\\\\{folder}\\\\{name}.XMODEL_BIN"
\t\t"highLodDist" "0"
\t\t"lodPresets" "custom"
\t\t"materials" "{mats}"
\t\t"noCastShadow" "0"
\t\t"scale" "1"
\t\t"type" "rigid"
\t}}'''


def update_gdt(model_specs):
    raw = open(GDT, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    text = raw.replace('\r\n', '\n')
    blocks = [(m.group(2), m.group(1)) for m in re.finditer(r'(\t"([^"]+)"\s*\(\s*"[^"]+"\s*\)\s*\{.*?\n\t\})', text, re.S)]
    new = {}
    for img in ('mc_img_farola_steel_c', 'mc_img_farola_housing_c', 'mc_img_farola_led_on_c', 'mc_img_farola_led_off_c'):
        new[img] = IMG_BLOCK.format(name=img)
    new[MAT_STEEL] = MAT_LIT_BLOCK.format(name=MAT_STEEL, img='mc_img_farola_steel_c', surf='metal')
    new[MAT_HOUSING] = MAT_LIT_BLOCK.format(name=MAT_HOUSING, img='mc_img_farola_housing_c', surf='metal')
    new[MAT_LED_ON] = MAT_EMISSIVE_BLOCK.format(name=MAT_LED_ON, img='mc_img_farola_led_on_c', scale_rgb='7')
    new[MAT_LED_OFF] = MAT_LIT_BLOCK.format(name=MAT_LED_OFF, img='mc_img_farola_led_off_c', surf='glass')
    for mname, mats in model_specs:
        new[mname] = XM_BLOCK.format(name=mname, folder=FOLDER, mats='\\r\\n'.join(mats) + '\\r\\n')

    seen = set()
    out = []
    for name, blk in blocks:
        out.append(new.get(name, blk))
        seen.add(name)
    for name, blk in new.items():
        if name not in seen:
            out.append(blk)
    with open(GDT, 'w', encoding='utf-8', newline=nl) as fh:
        fh.write('{\n' + '\n'.join(out) + '\n}\n')
    return len(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--only-textures', action='store_true',
                    help='genera solo las texturas .tif en texture_assets sin tocar modelos ni GDT')
    ap.add_argument('--no-bo3', action='store_true',
                    help='no escribe en BO3_ROOT (solo repo)')
    a = ap.parse_args()

    if a.only_textures:
        texs = make_textures(a.dry_run)
        print('[TEX] %s' % ', '.join(t + '.tif' for t in texs))
        return

    specs = [
        ('mc_env_farola_on', build_farola(lit=True)),
        ('mc_env_farola_off', build_farola(lit=False)),
        ('mc_env_farola_calle_on', build_farola_calle()),
        ('mc_env_foco_led_on', build_foco_wall()),
        ('mc_env_foco_puente_on', build_foco_bridge()),
        ('mc_env_farola_calle_off', build_farola_calle(lit=False)),
        ('mc_env_foco_led_off', build_foco_wall(lit=False)),
        ('mc_env_foco_puente_off', build_foco_bridge(lit=False)),
    ]
    roots = [REPO] if a.no_bo3 else [REPO, BO3]
    gdt_specs = []
    for name, (mesh, mats) in specs:
        print('[FAROLA] %s: %d verts, %d tris, mats=%s' % (name, len(mesh.verts), len(mesh.tris), ', '.join(mats)))
        gdt_specs.append((name, mats))
        if not a.dry_run:
            for root in roots:
                d = os.path.join(root, 'model_export', 'zm_montecalo', FOLDER)
                os.makedirs(d, exist_ok=True)
                write_xmodel_bin(os.path.join(d, name + '.XMODEL_BIN'), mesh.verts, mesh.tris, mats, name,
                                 'Generated by tools/entorno/gen_farolas.py (zm_montecalo)')
    if not a.no_bo3:
        texs = make_textures(a.dry_run)
        print('[TEX] %s' % ', '.join(t + '.tif' for t in texs))
    if not a.dry_run:
        print('[GDT] %d assets en %s' % (update_gdt(gdt_specs), GDT))


if __name__ == '__main__':
    main()
