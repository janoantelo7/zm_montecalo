r"""Generador de pantalla de carga compatible con Call of Duty: Black Ops III Zombies.

A partir de una imagen fuente de alta resolución (PNG/JPEG), genera en `zone/`:
  - `zone/loadingimage.png` (1920x1080, PNG 24-bit RGB sin canal alfa)
  - `zone/previewimage.png` (600x340, PNG 24-bit RGB sin canal alfa, recorte centrado)
  - `zone/workshop.json` (solo si no existe todavía)
  - `zone/video/<mapa>_load.mkv` (H.264 Main@4.0, 1920x1080, 30 fps, yuv420p, bt709,
    sin pista de audio y remuxado a cabecera Matroska Lavf57 sin CRC32 ni bloque
    Colour 0x55B0 para evitar crashes 0xC0000005 en el demuxer 2015 de BO3).

Uso:
  python tools/entorno/gen_loading_screen.py <ruta_imagen_origen>
  python tools/entorno/gen_loading_screen.py C:\ruta\comic.jpeg --duration 15 --map-name zm_montecalo
"""
import argparse
import json
import os
import struct
import subprocess
import sys
from pathlib import Path


def enc_vint_size(val: int, width: int = 0) -> bytes:
    if width == 0:
        for w in range(1, 9):
            if val < (1 << (7 * w)) - 1:
                width = w
                break
    marker = 1 << (7 * width)
    return (val | marker).to_bytes(width, "big")


def enc_elem(eid: int, payload: bytes, size_width: int = 0) -> bytes:
    eid_len = (eid.bit_length() + 7) // 8
    return eid.to_bytes(eid_len, "big") + enc_vint_size(len(payload), size_width) + payload


def enc_uint(eid: int, val: int, min_bytes: int = 1) -> bytes:
    n = max(min_bytes, (val.bit_length() + 7) // 8)
    return enc_elem(eid, val.to_bytes(n, "big"))


def enc_float64(eid: int, val: float) -> bytes:
    return enc_elem(eid, struct.pack(">d", val))


def enc_str(eid: int, s: str) -> bytes:
    return enc_elem(eid, s.encode("ascii"))


def read_vint(buf: bytes, pos: int, is_id: bool = False):
    b0 = buf[pos]
    mask = 0x80
    length = 1
    while length <= 8 and not (b0 & mask):
        mask >>= 1
        length += 1
    val = b0 if is_id else (b0 & (mask - 1))
    for i in range(1, length):
        val = (val << 8) | buf[pos + i]
    return val, pos + length


def extract_avcc_and_packets(src_mkv: Path):
    """Extrae CodecPrivate (avcC) y todos los SimpleBlock de un MKV temporal de ffmpeg."""
    buf = src_mkv.read_bytes()
    tracks_pos = buf.find(b"\x16\x54\xae\x6b")
    if tracks_pos == -1:
        raise RuntimeError("No se encontró el elemento Tracks en el MKV temporal.")
    _, p = read_vint(buf, tracks_pos, True)
    tsz, tstart = read_vint(buf, p, False)
    tracks_buf = buf[tstart : tstart + tsz]
    cp_idx = tracks_buf.find(b"\x63\xa2")
    if cp_idx == -1:
        raise RuntimeError("No se encontró CodecPrivate (avcC) en el MKV temporal.")
    cp_sz, cp_start = read_vint(tracks_buf, cp_idx + 2, False)
    codec_private = tracks_buf[cp_start : cp_start + cp_sz]

    seg_pos = buf.find(b"\x18\x53\x80\x67")
    _, p = read_vint(buf, seg_pos, True)
    seg_sz, pos = read_vint(buf, p, False)
    seg_end = min(len(buf), pos + seg_sz)

    clusters = []
    while pos < seg_end - 2:
        eid, p2 = read_vint(buf, pos, True)
        sz, p3 = read_vint(buf, p2, False)
        if eid == 0x1F43B675:  # Cluster
            c_end = min(len(buf), p3 + sz)
            cpos = p3
            tc = 0
            blocks = []
            while cpos < c_end - 1:
                ceid, cp2 = read_vint(buf, cpos, True)
                csz, cp3 = read_vint(buf, cp2, False)
                if ceid == 0xE7:  # Timecode
                    tc = int.from_bytes(buf[cp3 : cp3 + csz], "big")
                elif ceid == 0xA3:  # SimpleBlock
                    blocks.append(buf[cp3 : cp3 + csz])
                cpos = cp3 + csz
            clusters.append((tc, blocks))
        pos = p3 + sz
    return codec_private, clusters


def write_bo3_mkv(
    out_path: Path,
    width: int,
    height: int,
    fps: int,
    duration_ms: float,
    codec_private: bytes,
    clusters,
):
    """Escribe un MKV con estructura EBML Lavf57 compatible con el demuxer 2015 de BO3."""
    ebml_body = (
        enc_uint(0x4286, 1)
        + enc_uint(0x42F7, 1)
        + enc_uint(0x42F2, 4)
        + enc_uint(0x42F3, 8)
        + enc_str(0x4282, "matroska")
        + enc_uint(0x4287, 4)
        + enc_uint(0x4285, 2)
    )
    ebml = enc_elem(0x1A45DFA3, ebml_body)

    info_body = (
        enc_uint(0x2AD7B1, 1000000)
        + enc_str(0x4D80, "Lavf57.37.100")
        + enc_str(0x5741, "Lavf57.37.100")
        + enc_elem(0x73A4, os.urandom(16))
        + enc_float64(0x4489, duration_ms)
    )
    info = enc_elem(0x1549A966, info_body)

    video_body = (
        enc_uint(0xB0, width)
        + enc_uint(0xBA, height)
        + enc_uint(0x9A, 0)  # FlagInterlaced = 0
        + enc_uint(0x54B0, width)
        + enc_uint(0x54BA, height)
    )
    track_entry_body = (
        enc_uint(0xD7, 1)
        + enc_uint(0x73C5, 1)  # TrackUID de 1 byte
        + enc_uint(0x9C, 0)  # FlagLacing = 0
        + enc_str(0x22B59C, "und")
        + enc_str(0x86, "V_MPEG4/ISO/AVC")
        + enc_uint(0x83, 1)
        + enc_uint(0x23E383, int(round(1_000_000_000 / fps)), min_bytes=4)
        + enc_elem(0xE0, video_body)
        + enc_elem(0x63A2, codec_private)
    )
    tracks = enc_elem(0x1654AE6B, enc_elem(0xAE, track_entry_body))

    def build_seekhead(info_off: int, tracks_off: int, cues_off: int) -> bytes:
        def seek_entry(target_id: int, pos: int) -> bytes:
            return enc_elem(
                0x4DBB,
                enc_elem(0x53AB, target_id.to_bytes(4, "big")) + enc_uint(0x53AC, pos),
            )

        sh_body = (
            seek_entry(0x1549A966, info_off)
            + seek_entry(0x1654AE6B, tracks_off)
            + seek_entry(0x1C53BB6B, cues_off)
        )
        sh = enc_elem(0x114D9B74, sh_body)
        pad = 96 - len(sh)
        if pad < 2:
            raise RuntimeError(f"SeekHead excede reserva de 96 bytes ({len(sh)}).")
        return sh + enc_elem(0xEC, b"\x00" * (pad - 2))

    info_off = 96
    tracks_off = info_off + len(info)
    cur_off = tracks_off + len(tracks)

    cluster_blobs = []
    cue_entries = []
    for tc, blocks in clusters:
        c_body = enc_uint(0xE7, tc) + b"".join(enc_elem(0xA3, b) for b in blocks)
        c_elem = enc_elem(0x1F43B675, c_body)
        cue_entries.append((tc, cur_off))
        cluster_blobs.append(c_elem)
        cur_off += len(c_elem)

    cues_off = cur_off
    cue_points = [
        enc_elem(0xBB, enc_uint(0xB3, tc) + enc_elem(0xB7, enc_uint(0xF7, 1) + enc_uint(0xF1, coff)))
        for tc, coff in cue_entries
    ]
    cues = enc_elem(0x1C53BB6B, b"".join(cue_points))

    seekhead = build_seekhead(info_off, tracks_off, cues_off)
    seg_body = seekhead + info + tracks + b"".join(cluster_blobs) + cues
    segment = enc_elem(0x18538067, seg_body, size_width=8)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as f:
        f.write(ebml)
        f.write(segment)


def generate_pngs(source: Path, loading_png: Path, preview_png: Path):
    """Genera loadingimage.png (1920x1080) y previewimage.png (600x340) en 24-bit RGB."""
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(source),
            "-vf", "scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int",
            "-pix_fmt", "rgb24", str(loading_png),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(source),
            "-vf", "scale=600:340:force_original_aspect_ratio=increase:flags=lanczos,crop=600:340",
            "-pix_fmt", "rgb24", str(preview_png),
        ],
        check=True,
    )


def ensure_workshop_json(zone_dir: Path, map_name: str, title: str):
    ws_path = zone_dir / "workshop.json"
    if ws_path.exists():
        return
    data = {
        "Description": "Circuito de Karting de Montecalo (Vimianzo) - Zombies.",
        "FolderName": map_name,
        "PublisherID": "0",
        "Tags": "Map,Zombies",
        "Thumbnail": "",
        "Title": title,
        "Type": "map",
    }
    ws_path.write_text(json.dumps(data, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Genera pantalla de carga BO3 Zombies (PNG 24-bit + MKV Lavf57).")
    parser.add_argument("source", type=Path, help="Ruta de la imagen original (PNG/JPEG, preferiblemente >=1920x1080).")
    parser.add_argument("--map-name", default="zm_montecalo", help="Nombre interno del mapa (default: zm_montecalo).")
    parser.add_argument("--title", default="MONTECALO", help="Título para workshop.json si se crea nuevo.")
    parser.add_argument("--duration", type=int, default=15, help="Duración del vídeo _load.mkv en segundos (default: 15).")
    parser.add_argument("--crf", type=int, default=22, help="Calidad x264 CRF (default: 22; menor = mayor bitrate/paquete).")
    parser.add_argument("--zone-dir", type=Path, default=None, help="Directorio zone/ destino (default: <repo>/zone).")
    args = parser.parse_args()

    if not args.source.is_file():
        sys.exit(f"ERROR: no existe la imagen origen: {args.source}")

    repo_root = Path(__file__).resolve().parents[2]
    zone_dir = args.zone_dir or (repo_root / "zone")
    zone_dir.mkdir(parents=True, exist_ok=True)

    loading_png = zone_dir / "loadingimage.png"
    preview_png = zone_dir / "previewimage.png"
    out_mkv = zone_dir / "video" / f"{args.map_name}_load.mkv"
    tmp_mkv = zone_dir / "video" / f".{args.map_name}_load.tmp.mkv"
    out_mkv.parent.mkdir(parents=True, exist_ok=True)

    generate_pngs(args.source, loading_png, preview_png)
    ensure_workshop_json(zone_dir, args.map_name, args.title)

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-loop", "1", "-framerate", "30", "-i", str(loading_png),
        "-t", str(args.duration),
        "-vf", "fade=t=in:st=0:d=0.15,format=yuv420p",
        "-c:v", "libx264", "-preset", "medium",
        "-profile:v", "main", "-level:v", "4.0",
        "-crf", str(args.crf),
        "-x264-params", f"cabac=1:ref=2:bframes=2:keyint=60:min-keyint=30:qpmin={args.crf}",
        "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
        "-an", "-write_crc32", "0", "-f", "matroska", str(tmp_mkv),
    ]
    subprocess.run(cmd, check=True)
    try:
        cp, clusters = extract_avcc_and_packets(tmp_mkv)
        write_bo3_mkv(out_mkv, 1920, 1080, 30, float(args.duration * 1000), cp, clusters)
    finally:
        if tmp_mkv.exists():
            tmp_mkv.unlink()

    # Validación rápida de decodificación
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(out_mkv), "-f", "null", "-"], check=True)
    print(f"[OK] loadingimage.png : {loading_png.stat().st_size:,} B")
    print(f"[OK] previewimage.png : {preview_png.stat().st_size:,} B")
    print(f"[OK] {out_mkv.name} : {out_mkv.stat().st_size:,} B ({len(clusters)} clusters, Lavf57 sin CRC32/Colour)")
    print("Ejecuta .\\tools\\build_and_deploy.ps1 -Deploy para copiar zone\\ al juego real.")


if __name__ == "__main__":
    main()
