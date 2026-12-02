# lgtv-video-reencoder

Command-line tool (Linux: Fedora, RHEL, etc.) that:
1. scans a directory and its subdirectories for videos likely to be unplayable on an LG 64SM8600PLA TV (webOS 5.40.20);
2. writes their full paths to a text file;
3. optionally re-encodes them to HEVC (x265) / MKV.

## Requirements
- Python 3.8+ (standard library only)
- `ffmpeg` and `ffprobe` (with `libx265`)

Fedora: `sudo dnf install ffmpeg-free` (or `ffmpeg` from RPM Fusion). Check x265 support with `ffmpeg -encoders | grep x265`.

## Usage
```
# Listing only
python3 lgtv_scan.py /path/to/videos -o incompatibles.txt [-r reasons.tsv] [-j 4]

# Listing + re-encoding
python3 lgtv_scan.py /path/to/videos --reencode [--outdir out_folder] [--crf 18] [--preset slow] [--overwrite]
```

| Option | Description |
|---|---|
| `-o` | output file: one absolute path per line (default `incompatibles.txt`) |
| `-r` | optional file with path + reasons (tab-separated) |
| `-j` | number of parallel `ffprobe` analyses |
| `--reencode` | re-encode incompatible videos |
| `--outdir` | output directory (default: next to the source file) |
| `--crf` | x265 quality (default 18) |
| `--preset` | x265 preset (default `slow`) |
| `--overwrite` | overwrite existing outputs |

## Detection
A video is flagged if its container, video/audio codec, H.264/HEVC profile/level, pixel format (10-bit, 4:2:2 or 4:4:4 H.264) or resolution (> 3840×2160) falls outside the rules in the `RULES` dictionary in `lgtv_scan.py`, or if the file is unreadable.

**Warning:** these rules are assumptions, not verified against the official specifications of this model. Adjust `RULES` based on your own tests.

## Re-encoding
- Video: HEVC x265, CRF 18 (visually near-transparent, not strictly lossless); 10-bit is preserved if the source is 10-bit. If only the container or audio is the problem, the video stream is copied.
- Audio: compatible tracks are copied; DTS and other tracks are converted (AC3 640k if more than 2 channels, otherwise AAC 192k).
- Subtitles and chapters are kept.
- Output: `<name>.lgtv.mkv`, first written as `.part.mkv`. Originals are never modified.
- Progress: a line shows the current file's progress and the overall progress (weighted by duration).

## License
Dual license:
- **GNU GPL v3** (`LICENSE` file): anyone may use, modify and redistribute the code free of charge, provided distributed derivative works remain under GPLv3 (copyleft).
- **Commercial license**: any commercial use outside the terms of the GPLv3 (e.g. integration into a proprietary product or service) requires the author's prior written agreement.

**Important limitation:** the GPLv3 itself allows commercial use and forbids adding restrictions. No open-source license (in the OSI sense) can prohibit commercial use. The statement above therefore relies on dual licensing: the GPLv3 still applies to anyone who complies with it, and written agreement is required to be exempt from it. To strictly forbid commercial use, a non-open-source license is needed (e.g. PolyForm Noncommercial). For legal validation, consult a lawyer.

Contact for a commercial license: _to be completed_.
