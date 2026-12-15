"""Geometria compartida de la carretera perimetral norte-oeste (Zona 5).

Define la curva central (Catmull-Rom) que sigue el trazado real de la carretera
de acceso de Karting Montecalo desde el extremo NE junto al Bar (bloqueo de
coches apilados) hasta el extremo NO/Oeste junto al bosque (bloqueo de troncos).

Usado por:
  - tools/blender/generate_playable_ground_and_clips.py (terreno + talud exterior)
  - tools/entorno/gen_north_road.py (asfalto, arcen, pilas de coches/troncos, bosque y clips)
"""
import math
import numpy as np

# Puntos de control de la linea central (NE -> Norte -> Curva NO -> Flanco Oeste).
# El primero y el ultimo son anclas de tangente fuera de los extremos activos.
ROAD_CTRL = [
    (3060.0,  -705.0),  # ancla tangente este
    (2910.0,  -670.0),  # extremo NE (pila de coches centrada en s ~ 75 u.)
    (2500.0,  -575.0),  # zona helicoptero estrellado (2560, -560)
    (1900.0,  -445.0),  # zona aterrizaje helicoptero (1900, -440)
    (1150.0,  -290.0),  # recta norte este
    ( 380.0,  -145.0),  # frente a Puerta 6 (368, -355)
    (-350.0,   -20.0),  # recta norte oeste
    (-1100.0,   65.0),  # vertice curva NO
    (-1630.0,  -15.0),  # entrada curva NO
    (-2030.0, -195.0),  # rodeando esquina valla NO (-2024, -410)
    (-2230.0, -465.0),  # salida curva oeste
    (-2290.0, -810.0),  # tramo oeste (coche abandonado)
    (-2295.0, -1180.0), # extremo oeste/SO (pila de troncos centrada en Y ~ -1135)
    (-2295.0, -1420.0), # ancla tangente sur
]

ROAD_HALF_W = 148.0       # semiancho del asfalto (~7.5 m total)
SHOULDER_IN_W = 90.0      # arcen interior hacia la valla (tierra/hierba)
SHOULDER_OUT_W = 88.0     # arcen exterior hacia el talud (tierra/hierba)
OUTER_CLIP_OFF = 224.0    # distancia desde el eje al muro clip del talud exterior (deja sitio al helipuerto)
BANK_START_OFF = 232.0    # donde empieza a subir el talud arbolado exterior
BANK_MAX_H = 140.0        # altura maxima del talud exterior (+3.5 m)
BANK_RAMP_W = 190.0       # anchura de la rampa del talud

# Posiciones de los dos bloqueos de fin de mapa (distancia s a lo largo del eje)
CAR_PILE_S = 85.0         # extremo NE (cerca de X=2830, detras del heli estrellado)
LOG_PILE_S_FROM_END = 75.0  # extremo Oeste/SO (cerca de Y=-1105)


def sample_centerline(samples_per_seg=32):
    """Devuelve (pts, tang, out_n, s_cum) de la spline Catmull-Rom de la carretera.
    - pts:   (N, 2) coordenadas XY del eje
    - tang:  (N, 2) vector tangente unitario (de NE hacia Oeste/SO)
    - out_n: (N, 2) normal unitaria hacia el exterior (norte / oeste, lado bosque)
    - s_cum: (N,)   distancia acumulada desde el extremo NE (en unidades Radiant)
    """
    pts = []
    for i in range(1, len(ROAD_CTRL) - 2):
        p0, p1, p2, p3 = [np.array(ROAD_CTRL[k], dtype=np.float64) for k in (i - 1, i, i + 1, i + 2)]
        for j in range(samples_per_seg):
            t = j / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            p = 0.5 * (
                2.0 * p1
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            pts.append(p)
    pts.append(np.array(ROAD_CTRL[-2], dtype=np.float64))
    pts = np.asarray(pts, dtype=np.float64)

    diffs = np.gradient(pts, axis=0)
    norms = np.linalg.norm(diffs, axis=1, keepdims=True)
    tang = diffs / np.maximum(norms, 1e-9)
    # Como la curva va de +X a -X y luego hacia -Y, la normal a la derecha (ty, -tx) apunta al exterior (N / O)
    out_n = np.column_stack([tang[:, 1], -tang[:, 0]])

    seg_lens = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s_cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
    return pts, tang, out_n, s_cum


def eval_at_s(pts, tang, out_n, s_cum, s):
    """Interpola (xy, tangent, out_normal) en la distancia de arco s."""
    s_clamped = float(np.clip(s, s_cum[0], s_cum[-1]))
    idx = int(np.searchsorted(s_cum, s_clamped, side='right')) - 1
    idx = max(0, min(len(s_cum) - 2, idx))
    ds = s_cum[idx + 1] - s_cum[idx]
    t = (s_clamped - s_cum[idx]) / ds if ds > 1e-9 else 0.0
    xy = pts[idx] * (1.0 - t) + pts[idx + 1] * t
    tg = tang[idx] * (1.0 - t) + tang[idx + 1] * t
    tg = tg / max(math.hypot(tg[0], tg[1]), 1e-9)
    on = np.array([tg[1], -tg[0]], dtype=np.float64)
    return xy, tg, on


def project_grid_to_road(gx, gy, pts, out_n, s_cum):
    """Para una malla 2D (gx, gy), calcula para cada punto:
      - signed_d: distancia con signo desde el eje (+ exterior/norte/oeste, - interior/valla)
      - abs_d:    distancia euclidea minima al eje
      - nearest_s: coordenada de arco s del punto mas cercano
    """
    # Submuestreo denso para vectorizar rapido (paso ~16 u.)
    step = max(1, len(pts) // 260)
    sp = pts[::step]
    sn = out_n[::step]
    ss = s_cum[::step]

    flat_x = gx.ravel()
    flat_y = gy.ravel()
    n_pts = len(flat_x)
    best_d2 = np.full(n_pts, np.inf, dtype=np.float64)
    best_idx = np.zeros(n_pts, dtype=np.int32)

    # Procesar por bloques para mantener memoria baja
    chunk = 4096
    for a in range(0, n_pts, chunk):
        b = min(n_pts, a + chunk)
        dx = flat_x[a:b, None] - sp[None, :, 0]
        dy = flat_y[a:b, None] - sp[None, :, 1]
        d2 = dx * dx + dy * dy
        idx = np.argmin(d2, axis=1)
        best_idx[a:b] = idx
        best_d2[a:b] = d2[np.arange(b - a), idx]

    dx = flat_x - sp[best_idx, 0]
    dy = flat_y - sp[best_idx, 1]
    signed_d = dx * sn[best_idx, 0] + dy * sn[best_idx, 1]
    abs_d = np.sqrt(best_d2)
    nearest_s = ss[best_idx]
    return (
        signed_d.reshape(gx.shape),
        abs_d.reshape(gx.shape),
        nearest_s.reshape(gx.shape),
    )
