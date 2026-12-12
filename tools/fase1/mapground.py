"""Altura del suelo jugable (Terrain Patches de 000_Global/01_Suelo_Jugable) en (x, y).

Lee los parches `mesh` 9x9 del .map y hace interpolacion bilineal en la celda
que contiene el punto. Uso como modulo: Ground(map_text).z(x, y).
"""
import re


class Ground:
    def __init__(self, text):
        self.patches = []
        for m in re.finditer(r'mesh\s*\{(.*?)\n\s*\}', text, re.DOTALL):
            body = m.group(1)
            if '01_Suelo_Jugable' not in body:
                continue
            rows = []
            for rm in re.finditer(r'\((.*?)\n\s*\)', body, re.DOTALL):
                pts = [tuple(float(a) for a in vm.groups()) for vm in re.finditer(r'v (\S+) (\S+) (\S+) t', rm.group(1))]
                if pts:
                    rows.append(pts)
            if rows:
                xs = [p[0] for r in rows for p in r]; ys = [p[1] for r in rows for p in r]
                self.patches.append((min(xs), max(xs), min(ys), max(ys), rows))

    def z(self, x, y):
        for x0, x1, y0, y1, rows in self.patches:
            if x0 <= x <= x1 and y0 <= y <= y1:
                # rows[col][row]: col recorre Y (de y1 a y0), row recorre X (de x0 a x1)
                nc = len(rows); nr = len(rows[0])
                fy = (y1 - y) / (y1 - y0) * (nc - 1); fx = (x - x0) / (x1 - x0) * (nr - 1)
                c = min(int(fy), nc - 2); r = min(int(fx), nr - 2)
                ty = fy - c; tx = fx - r
                z00 = rows[c][r][2]; z01 = rows[c][r + 1][2]; z10 = rows[c + 1][r][2]; z11 = rows[c + 1][r + 1][2]
                return (z00 * (1 - tx) + z01 * tx) * (1 - ty) + (z10 * (1 - tx) + z11 * tx) * ty
        return None
