"""
xbin_import.py - lee un XMODEL_BIN completo (huesos, pesos, normales, UV y materiales).

Complementa a tools/entorno/xbin_write.py. No necesita Blender para leer; `to_blender`
crea la malla y el esqueleto cuando se ejecuta dentro de Blender.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bar_interior"))
from xbin_dump import load  # noqa: E402


def read_model(path):
    d = load(path)
    n = len(d)
    i = 0
    bones, verts, tris, mats, objs = [], [], [], [], []
    cur_bone = None

    def rd_str(p):
        j = d.index(b"\x00", p)
        ln = j - p + 1
        return d[p:j].decode("latin1"), p + ln + ((4 - ln % 4) % 4)

    section = "head"
    while i <= n - 4:
        t, p = struct.unpack_from("<HH", d, i)
        if t == 0xC355:                                   # comentario
            _, i = rd_str(i + 4)
        elif t in (0x46C8, 0x24D1, 0x76BA, 0xEA46):  # MODEL, VERSION, NUMBONES, BONES
            i += 4
        elif t == 0xF099:                                 # declaracion de hueso
            _idx, parent = struct.unpack_from("<ii", d, i + 4)
            name, i = rd_str(i + 12)
            bones.append({"name": name, "parent": parent})
        elif t == 0xDD9A:
            cur_bone = bones[p]
            section = "bone"
            i += 4
        elif t == 0x950D or t == 0x2AEC:
            section = "verts"
            i += 4 if t == 0x950D else 8
        elif t == 0x8F03 or t == 0xB097:
            verts.append([None, []])
            i += 4 if t == 0x8F03 else 8
        elif t == 0x9383:
            co = struct.unpack_from("<3f", d, i + 4)
            if section == "bone":
                cur_bone["co"] = co
            else:
                verts[-1][0] = co
            i += 16
        elif t == 0x1C56:
            i += 16
        elif t in (0xDCFD, 0xCCDC, 0xFCBF):
            cur_bone[{0xDCFD: "x", 0xCCDC: "y", 0xFCBF: "z"}[t]] = [
                c / 32767.0 for c in struct.unpack_from("<3h", d, i + 2)]
            i += 8
        elif t == 0xF1AB:
            verts[-1][1].append((p, struct.unpack_from("<f", d, i + 4)[0]))
            i += 8
        elif t in (0xBE92, 0x7836):                       # NUMFACES, NUMCOSMETICBONES
            i += 8
        elif t in (0x562F, 0x6711):
            if t == 0x562F:
                obj, mat = d[i + 2], d[i + 3]
                i += 4
            else:
                obj, mat = struct.unpack_from("<HH", d, i + 4)
                i += 8
            loops = []
            for _ in range(3):
                t2, vi = struct.unpack_from("<HH", d, i)
                if t2 == 0x8F03:
                    i += 4
                else:
                    assert t2 == 0xB097, hex(t2)
                    vi = struct.unpack_from("<I", d, i + 4)[0]
                    i += 8
                assert struct.unpack_from("<H", d, i)[0] == 0x89EC
                nrm = [c / 32767.0 for c in struct.unpack_from("<3h", d, i + 2)]
                i += 8
                assert struct.unpack_from("<H", d, i)[0] == 0x6DD8
                i += 8
                t2, nuv = struct.unpack_from("<HH", d, i)
                assert t2 == 0x1AD4, hex(t2)
                uv = struct.unpack_from("<2f", d, i + 4)
                i += 4 + 8 * nuv
                loops.append((vi, nrm, uv))
            tris.append((obj, mat, loops))
        elif t == 0x62AF:
            i += 4
        elif t == 0x87D4:
            name, i = rd_str(i + 4)
            objs.append(name)
        elif t == 0xA1B2:
            i += 4
            section = "mats"
        elif t == 0xA700:
            name, i = rd_str(i + 4)
            _typ, i = rd_str(i)
            img, i = rd_str(i)
            mats.append((name, img))
        elif section == "mats":
            i += 4                                        # propiedades del material
        else:
            raise ValueError("bloque desconocido %s en %d de %s" % (hex(t), i, path))
    return {"bones": bones, "verts": verts, "tris": tris, "mats": mats, "objs": objs}


if __name__ == "__main__":
    for f in sys.argv[1:]:
        m = read_model(f)
        xs = [v[0] for v in m["verts"]]
        print(os.path.basename(f), len(m["verts"]), "v", len(m["tris"]), "t", len(m["bones"]), "huesos",
              [[round(g(c[k] for c in xs), 1) for g in (min, max)] for k in range(3)], m["mats"], m["objs"])
