#!/usr/bin/env python3
"""Liste les vidéos probablement non lisibles sur un LG 64SM8600PLA (webOS).

Dépendance : ffprobe (paquet ffmpeg). Python 3.8+, bibliothèque standard uniquement.
Les règles de compatibilité sont des HYPOTHÈSES (voir RULES) à ajuster.
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

VIDEO_EXT = {".mkv", ".mp4", ".m4v", ".avi", ".mov", ".ts", ".m2ts", ".mts", ".wmv",
             ".asf", ".mpg", ".mpeg", ".vob", ".flv", ".webm", ".3gp", ".ogv", ".divx", ".rm", ".rmvb"}

RULES = {
    "containers": {"matroska", "webm", "mov", "mp4", "m4a", "3gp", "3g2", "mj2",
                   "avi", "mpegts", "mpeg", "asf", "vob"},
    "video_codecs": {"h264", "hevc", "mpeg2video", "mpeg1video", "mpeg4",
                     "vp8", "vp9", "vc1", "wmv3", "msmpeg4v3"},
    "audio_codecs": {"aac", "ac3", "eac3", "mp3", "mp2", "mp1", "pcm_s16le", "pcm_s16be",
                     "pcm_s24le", "pcm_s24be", "pcm_u8", "flac", "vorbis", "opus",
                     "wmav2", "wmapro", "dts", "amr_nb", "amr_wb"},
    "h264_profiles": {"baseline", "constrained baseline", "main", "high", "extended"},
    "h264_max_level": 42,
    "hevc_profiles": {"main", "main 10"},
    "hevc_max_level": 153,
    "max_width": 3840,
    "max_height": 2160,
}


def probe(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
        capture_output=True, text=True)
    if r.returncode != 0:
        return None, r.stderr.strip() or "ffprobe a échoué"
    try:
        return json.loads(r.stdout), None
    except json.JSONDecodeError as e:
        return None, str(e)


def problems(info):
    out = []
    fmt = set((info.get("format", {}).get("format_name") or "").split(","))
    if not fmt & RULES["containers"]:
        out.append("conteneur " + ",".join(sorted(fmt)))
    streams = info.get("streams", [])
    videos = [s for s in streams if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    if not videos:
        out.append("aucun flux vidéo")
    for v in videos[:1]:
        c = v.get("codec_name")
        if c not in RULES["video_codecs"]:
            out.append("codec vidéo " + str(c))
        prof = (v.get("profile") or "").lower()
        lvl = v.get("level") or 0
        if c == "h264":
            if prof and prof not in RULES["h264_profiles"]:
                out.append("profil H.264 " + prof)
            if lvl > RULES["h264_max_level"]:
                out.append("niveau H.264 %s" % lvl)
            if "10" in (v.get("pix_fmt") or "") or "422" in (v.get("pix_fmt") or "") \
                    or "444" in (v.get("pix_fmt") or ""):
                out.append("pix_fmt H.264 " + v["pix_fmt"])
        elif c == "hevc":
            if prof and prof not in RULES["hevc_profiles"]:
                out.append("profil HEVC " + prof)
            if lvl > RULES["hevc_max_level"]:
                out.append("niveau HEVC %s" % lvl)
        if (v.get("width") or 0) > RULES["max_width"] or (v.get("height") or 0) > RULES["max_height"]:
            out.append("résolution %sx%s" % (v.get("width"), v.get("height")))
    if audios:
        if not any(a.get("codec_name") in RULES["audio_codecs"] for a in audios):
            out.append("codec audio " + ",".join(str(a.get("codec_name")) for a in audios))
    return out


def check(path):
    info, err = probe(path)
    if info is None:
        return path, ["illisible/corrompu: " + err.splitlines()[-1] if err else "erreur"]
    return path, problems(info)


def needs_video_encode(pb):
    return any(not (m.startswith("conteneur") or m.startswith("codec audio")) for m in pb)


def build_cmd(src, dst, info, pb, crf, preset):
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-stats", "-i", src,
           "-map", "0:v:0", "-map", "0:a?", "-map", "0:s?", "-map_chapters", "0"]
    if needs_video_encode(pb) and v is not None:
        deep = any(k in (v.get("pix_fmt") or "") for k in ("10", "12"))
        if (v.get("width") or 0) > RULES["max_width"] or (v.get("height") or 0) > RULES["max_height"]:
            vf = ["scale=3840:2160:force_original_aspect_ratio=decrease:force_divisible_by=2"]
        else:
            vf = []
        cmd += ["-c:v", "libx265", "-crf", str(crf), "-preset", preset,
                "-pix_fmt", "yuv420p10le" if deep else "yuv420p",
                "-profile:v", "main10" if deep else "main", "-x265-params", "log-level=error"]
        if vf:
            cmd += ["-vf", vf[0]]
    else:
        cmd += ["-c:v", "copy"]
    audio_i = 0
    for s in streams:
        if s.get("codec_type") != "audio":
            continue
        if s.get("codec_name") in RULES["audio_codecs"] and s.get("codec_name") != "dts":
            cmd += ["-c:a:%d" % audio_i, "copy"]
        elif (s.get("channels") or 2) > 2:
            cmd += ["-c:a:%d" % audio_i, "ac3", "-b:a:%d" % audio_i, "640k"]
        else:
            cmd += ["-c:a:%d" % audio_i, "aac", "-b:a:%d" % audio_i, "192k"]
        audio_i += 1
    cmd += ["-c:s", "srt" if any(s.get("codec_name") == "mov_text" for s in streams) else "copy"]
    return cmd + ["-y", dst]


def duration_of(info):
    try:
        return float(info.get("format", {}).get("duration") or 0)
    except ValueError:
        return 0.0


def run_with_progress(cmd, duration, label, done, total):
    cmd = [("-nostats" if c == "-stats" else c) for c in cmd]
    cmd[1:1] = ["-progress", "pipe:1"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
    cur = 0.0
    for line in p.stdout:
        k, _, v = line.strip().partition("=")
        if k == "out_time_us" and v.lstrip("-").isdigit():
            cur = min(max(int(v) / 1e6, 0.0), duration) if duration else 0.0
            pf = 100.0 * cur / duration if duration else 0.0
            pt = 100.0 * (done + cur) / total if total else 0.0
            print("\r[%s] fichier %5.1f%% | total %5.1f%%" % (label, pf, pt),
                  end="", file=sys.stderr, flush=True)
    rc = p.wait()
    print(file=sys.stderr)
    return rc


def reencode(src, outdir, crf, preset, overwrite, label="", done=0.0, total=0.0):
    """Retourne (message, durée traitée en secondes)."""
    base = os.path.splitext(os.path.basename(src))[0] + ".lgtv.mkv"
    dst = os.path.join(outdir or os.path.dirname(src), base)
    info, err = probe(src)
    dur = duration_of(info) if info else 0.0
    if os.path.exists(dst) and not overwrite:
        return "ignoré (existe) " + dst, dur
    if info is None:
        return "échec probe " + src, 0.0
    pb = problems(info)
    tmp = dst + ".part.mkv"
    cmd = build_cmd(src, tmp, info, pb, crf, preset)
    if run_with_progress(cmd, dur, label, done, total) != 0:
        if os.path.exists(tmp):
            os.remove(tmp)
        return "ÉCHEC " + src, dur
    os.replace(tmp, dst)
    return "OK " + dst, dur


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reencode", action="store_true",
                    help="réencode les vidéos incompatibles en MKV (HEVC x265 si besoin, sinon copie du flux vidéo)")
    ap.add_argument("--outdir", help="dossier de sortie (défaut : à côté de la source)")
    ap.add_argument("--crf", type=int, default=18, help="qualité x265 (18 = quasi transparent)")
    ap.add_argument("--preset", default="slow", help="preset x265 (slow, slower, medium...)")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("directory")
    ap.add_argument("-o", "--output", default="incompatibles.txt", help="fichier de sortie (chemins)")
    ap.add_argument("-r", "--report", help="fichier optionnel chemin + raisons")
    ap.add_argument("-j", "--jobs", type=int, default=4)
    a = ap.parse_args()

    files = []
    for root, _, names in os.walk(a.directory):
        for n in names:
            if os.path.splitext(n)[1].lower() in VIDEO_EXT:
                files.append(os.path.abspath(os.path.join(root, n)))
    files.sort()

    bad = []
    try:
        with ThreadPoolExecutor(max_workers=a.jobs) as ex:
            for i, (p, pb) in enumerate(ex.map(check, files), 1):
                print("\r%d/%d" % (i, len(files)), end="", file=sys.stderr)
                if pb:
                    bad.append((p, pb))
    except FileNotFoundError:
        sys.exit("ffprobe introuvable (installer ffmpeg : dnf install ffmpeg-free ou RPM Fusion ffmpeg)")
    print(file=sys.stderr)

    with open(a.output, "w", encoding="utf-8") as f:
        f.writelines(p + "\n" for p, _ in bad)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.writelines("%s\t%s\n" % (p, "; ".join(pb)) for p, pb in bad)
    print("%d/%d vidéos incompatibles -> %s" % (len(bad), len(files), a.output))

    if a.reencode:
        if a.outdir:
            os.makedirs(a.outdir, exist_ok=True)
        todo = [p for p, pb in bad if not any(m.startswith("illisible") for m in pb)]
        for p, pb in bad:
            if p not in todo:
                print("ignoré (illisible) " + p)
        durs = {}
        for p in todo:
            info, _ = probe(p)
            durs[p] = duration_of(info) if info else 0.0
        total = sum(durs.values())
        done = 0.0
        for i, p in enumerate(todo, 1):
            msg, d = reencode(p, a.outdir, a.crf, a.preset, a.overwrite,
                              "%d/%d" % (i, len(todo)), done, total)
            print(msg)
            done += durs[p]


if __name__ == "__main__":
    main()
