#!/usr/bin/env python3
"""qc_sheet.py -- Claude-readable evidence for a render: a labeled contact sheet, and (with a
comparison target) a side-by-side microscope reel around each cut. No video-watching required;
the orchestrating Claude Reads the sheet PNGs directly.

Usage:
  uv run --python 3.12 --with numpy --with pillow python qc_sheet.py RENDER.mp4 \\
      [--edl cuts.json] [--every 2.0] [--out-dir DIR] \\
      [--compare OTHER.mp4 --compare-label "ZOOM"]

Outputs (printed as absolute paths on stdout):
  <out-dir>/contact-sheet.png            -- every ~2s, plus one frame right after each EDL cut
  <out-dir>/microscope.mp4               -- (only with --compare) side-by-side reel around each cut
  <out-dir>/sheet-cut-NN.png             -- (only with --compare) per-cut frame grid, both renders
"""
import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qc_lib as L

CELL_W, CELL_H, PAD = 240, 427, 6  # 9:16 tile
COLS = 5


def grab_frame(path, t, out_png, w=CELL_W, h=CELL_H):
    L.sh(["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
          "-ss", f"{max(0, t):.4f}", "-i", str(path),
          "-frames:v", "1", "-vf", f"scale={w}:{h}", str(out_png)])


def build_contact_sheet(render, info, edl_segs, every, out_dir):
    from PIL import Image, ImageDraw, ImageFont
    dur = info["duration_s"]
    last = max(0.0, dur - 0.1)  # a frame at the very end has no image
    times = sorted({min(round(t, 2), last) for t in _frange(0, dur, every)})
    cut_frames = []
    if edl_segs:
        for j in L.edl_cut_times(edl_segs):
            cut_frames.append(round(min(j + 0.04, dur - 0.04), 2))
    labeled = sorted(set([(t, "beat") for t in times] + [(t, "cut") for t in cut_frames]))

    work = out_dir / "_frames"
    work.mkdir(parents=True, exist_ok=True)
    tiles = []
    for i, (t, kind) in enumerate(labeled):
        p = work / f"f{i:03d}.png"
        grab_frame(render, t, p)
        tiles.append((p, t, kind))

    rows = (len(tiles) + COLS - 1) // COLS
    label_h = 26
    sheet = Image.new("RGB", (COLS * (CELL_W + PAD) + PAD, rows * (CELL_H + label_h + PAD) + PAD),
                       L.CANVAS)
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(L.FONT_MONO, 16) if L.FONT_MONO else ImageFont.load_default()
    for i, (p, t, kind) in enumerate(tiles):
        r, c = divmod(i, COLS)
        x = PAD + c * (CELL_W + PAD)
        y = PAD + r * (CELL_H + label_h + PAD)
        im = Image.open(p)
        sheet.paste(im, (x, y))
        col = L.GOLD if kind == "cut" else L.MUTED
        d.rectangle([x, y, x + CELL_W - 1, y + CELL_H - 1], outline=col, width=2 if kind == "cut" else 1)
        tag = f"{t:.2f}s" + (" CUT" if kind == "cut" else "")
        d.text((x + 4, y + CELL_H + 4), tag, font=font, fill=(*L.IVORY, 255))
    out = out_dir / "contact-sheet.png"
    sheet.save(out)
    for p, _, _ in tiles:
        p.unlink()
    work.rmdir()
    return out, len(tiles)


def _frange(a, b, step):
    t = a
    while t < b:
        yield t
        t += step


def build_microscope(render, render_label, compare, compare_label, edl_segs, out_dir):
    from PIL import Image
    assert edl_segs, "--compare requires --edl to know the cut timestamps"
    joints = L.edl_cut_times(edl_segs)
    W = 0.7
    legs = [{"id": render_label, "video": str(render)}, {"id": compare_label, "video": str(compare)}]
    work = out_dir / "_micro"
    work.mkdir(parents=True, exist_ok=True)
    pieces = []
    for j_idx, t in enumerate(joints):
        inputs, fc = [], []
        for i, leg in enumerate(legs):
            inputs += ["-ss", f"{max(0, t - W):.3f}", "-t", f"{2 * W:.3f}", "-i", leg["video"]]
            fc.append(f"[{i}:v]scale=480:854,fps=30,format=yuv420p,setpts=PTS-STARTPTS[g{i}]")
        srcs = "".join(f"[g{i}]" for i in range(len(legs)))
        fc.append(f"{srcs}hstack=inputs={len(legs)}[v]")
        p = work / f"j{j_idx:02d}.mp4"
        L.sh(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", *inputs,
              "-filter_complex", ";".join(fc), "-map", "[v]", "-an",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(p)])
        pieces.append(p)

        tiles = []
        for leg in legs:
            row = []
            for k in range(-2, 3):
                fp = work / f"f{j_idx}_{leg['id']}_{k+2}.png"
                grab_frame(leg["video"], max(0, t + k / 30.0), fp, w=270, h=480)
                row.append(fp)
            tiles.append(row)
        cw, ch, pad = 270, 480, 4
        sheet = Image.new("RGB", (5 * (cw + pad) + pad, len(tiles) * (ch + pad) + pad), L.CANVAS)
        for r, row in enumerate(tiles):
            for c, fp in enumerate(row):
                try:
                    sheet.paste(Image.open(fp), (pad + c * (cw + pad), pad + r * (ch + pad)))
                except Exception:
                    pass
        sheet.save(out_dir / f"sheet-cut-{j_idx+1:02d}.png")

    blk = work / "blk.mp4"
    L.sh(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "lavfi",
          "-i", f"color=c=black:s={480*len(legs)}x854:r=30:d=0.3",
          "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(blk)])
    lst = work / "c.txt"
    with open(lst, "w") as f:
        for i, p in enumerate(pieces):
            f.write(f"file '{p}'\n")
            if i < len(pieces) - 1:
                f.write(f"file '{blk}'\n")
    out = out_dir / "microscope.mp4"
    L.sh(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "concat", "-safe", "0",
          "-i", str(lst), "-c", "copy", str(out)])
    shutil.rmtree(work, ignore_errors=True)
    return out, len(joints)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("render")
    ap.add_argument("--edl")
    ap.add_argument("--every", type=float, default=2.0)
    ap.add_argument("--out-dir")
    ap.add_argument("--compare")
    ap.add_argument("--compare-label", default="B")
    ap.add_argument("--render-label", default="A")
    a = ap.parse_args()

    render = Path(a.render).resolve()
    assert render.exists(), f"render not found: {render}"
    out_dir = Path(a.out_dir) if a.out_dir else render.parent / "qc"
    out_dir.mkdir(parents=True, exist_ok=True)

    info = L.ffprobe_info(render)
    edl_segs = L.load_edl(a.edl) if a.edl else None

    sheet, n = build_contact_sheet(render, info, edl_segs, a.every, out_dir)
    print(f"[qc_sheet] contact sheet ({n} frames): {sheet}")

    if a.compare:
        compare = Path(a.compare).resolve()
        assert compare.exists(), f"compare target not found: {compare}"
        micro, n_joints = build_microscope(render, a.render_label, compare, a.compare_label,
                                            edl_segs, out_dir)
        print(f"[qc_sheet] microscope reel ({n_joints} joints): {micro}")
        for i in range(n_joints):
            print(f"[qc_sheet] per-cut sheet: {out_dir / f'sheet-cut-{i+1:02d}.png'}")


if __name__ == "__main__":
    main()
