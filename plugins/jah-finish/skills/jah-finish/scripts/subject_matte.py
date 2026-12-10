#!/usr/bin/env python3
"""Per-frame subject matte for depth compositing 

Use case: title text that sits slightly behind the speaker's head. That needs a real
matte of the speaker, per frame, so the title can be drawn UNDER them and they cut into
the glyphs.

The matte comes from **Apple Vision's person segmentation**, which ships with macOS. No
model download, no network, no vendor. It runs offline on any Mac (macOS only).

    python3 subject_matte.py IN.mp4 OUT_MATTE.mp4 [--start 0] [--end 2.8]
                             [--quality accurate|balanced|fast] [--feather 2.0]

OUT_MATTE is a grayscale video, same size and fps as the span it covers: white where the
person is, black everywhere else. Feed it to ffmpeg's `alphamerge` to punch the subject
back out in front of something:

    ffmpeg -i base.mp4 -i title.mov -i matte.mp4 -filter_complex \\
      "[0:v][1:v]overlay=0:0[under];[0:v][2:v]alphamerge[subj];[under][subj]overlay=0:0" ...

Quality note: `accurate` is the only level worth using for a face at 1080p. `fast` frays
the hair, which is exactly where the effect is judged.
"""
import argparse, json, os, shutil, subprocess, sys, tempfile

import numpy as np
from PIL import Image, ImageFilter

try:
    import Quartz, Vision
except ImportError:
    raise SystemExit(
        "needs pyobjc. Run this file through uv, which is how the pipeline calls it:\n"
        "  uv run --python 3.12 --with pyobjc-framework-Vision --with pyobjc-framework-Quartz "
        "--with pillow --with numpy python subject_matte.py ...")

QUALITY = {
    "accurate": Vision.VNGeneratePersonSegmentationRequestQualityLevelAccurate,
    "balanced": Vision.VNGeneratePersonSegmentationRequestQualityLevelBalanced,
    "fast": Vision.VNGeneratePersonSegmentationRequestQualityLevelFast,
}


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,r_frame_rate", "-of", "default=noprint_wrappers=1:nokey=1",
         path], capture_output=True, text=True, check=True).stdout.split()
    w, h, rate = int(out[0]), int(out[1]), out[2]
    n, d = rate.split("/")
    return w, h, float(n) / float(d)


def matte_one(req, path, size):
    """One frame -> uint8 matte at `size`, white on the person."""
    b = path.encode()
    url = Quartz.CFURLCreateFromFileSystemRepresentation(None, b, len(b), False)
    ci = Quartz.CIImage.imageWithContentsOfURL_(url)
    handler = Vision.VNImageRequestHandler.alloc().initWithCIImage_options_(ci, {})
    ok, err = handler.performRequests_error_([req], None)
    if not ok:
        raise SystemExit(f"Vision failed on {path}: {err}")
    results = req.results()
    if not results:                       # no person found: an empty matte is correct,
        return Image.new("L", size, 0)    # the overlay simply stays in front
    pb = results[0].pixelBuffer()
    w = Quartz.CVPixelBufferGetWidth(pb)
    h = Quartz.CVPixelBufferGetHeight(pb)
    Quartz.CVPixelBufferLockBaseAddress(pb, 1)
    try:
        bpr = Quartz.CVPixelBufferGetBytesPerRow(pb)
        base = Quartz.CVPixelBufferGetBaseAddress(pb)
        arr = np.frombuffer(base.as_buffer(bpr * h), dtype=np.uint8)\
                .reshape(h, bpr)[:, :w].copy()
    finally:
        Quartz.CVPixelBufferUnlockBaseAddress(pb, 1)
    return Image.fromarray(arr).resize(size, Image.LANCZOS)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("src")
    p.add_argument("out")
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--end", type=float, default=None)
    p.add_argument("--quality", choices=list(QUALITY), default="accurate")
    p.add_argument("--feather", type=float, default=2.0,
                   help="gaussian blur in px on the matte edge; softens the hair line")
    p.add_argument("--keep-frames", action="store_true")
    p.add_argument("--bbox", metavar="T[,T...]",
                   help="measure only: print the subject's bounding box at these timestamps "
                        "as JSON and exit. This is what placement is derived from, so it is "
                        "MEASURED per shot and never assumed.")
    a = p.parse_args()

    if a.bbox:
        w, h, _ = probe(a.src)
        req = Vision.VNGeneratePersonSegmentationRequest.alloc()\
                    .initWithCompletionHandler_(None)
        req.setQualityLevel_(QUALITY[a.quality])
        req.setOutputPixelFormat_(Quartz.kCVPixelFormatType_OneComponent8)
        out = {}
        tmp = tempfile.mkdtemp(prefix="bbox-")
        try:
            for t in [float(x) for x in a.bbox.split(",")]:
                f = os.path.join(tmp, "f.png")
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t}", "-i", a.src,
                                "-frames:v", "1", f], check=True)
                m = np.asarray(matte_one(req, f, (w, h)))
                ys, xs = np.nonzero(m > 140)
                out[f"{t:.3f}"] = None if not len(ys) else [
                    int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        print(json.dumps({"frame": [w, h], "subject": out}, indent=1))
        return

    w, h, fps = probe(a.src)
    tmp = tempfile.mkdtemp(prefix="matte-")
    try:
        cut = ["-ss", f"{a.start}"] + ([] if a.end is None else ["-to", f"{a.end}"])
        subprocess.run(["ffmpeg", "-y", "-v", "error", *cut, "-i", a.src,
                        "-vsync", "0", os.path.join(tmp, "f_%05d.png")], check=True)
        frames = sorted(f for f in os.listdir(tmp) if f.startswith("f_"))
        if not frames:
            raise SystemExit(f"no frames extracted from {a.src} over the requested span")

        req = Vision.VNGeneratePersonSegmentationRequest.alloc()\
                    .initWithCompletionHandler_(None)
        req.setQualityLevel_(QUALITY[a.quality])
        req.setOutputPixelFormat_(Quartz.kCVPixelFormatType_OneComponent8)

        outdir = os.path.join(tmp, "m")
        os.makedirs(outdir)
        for i, f in enumerate(frames, 1):
            m = matte_one(req, os.path.join(tmp, f), (w, h))
            if a.feather > 0:
                m = m.filter(ImageFilter.GaussianBlur(a.feather))
            m.save(os.path.join(outdir, f"m_{i:05d}.png"))
            if i % 25 == 0 or i == len(frames):
                print(f"  matte {i}/{len(frames)}", flush=True)

        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", f"{fps}",
                        "-i", os.path.join(outdir, "m_%05d.png"),
                        "-c:v", "libx264", "-crf", "12", "-preset", "slow",
                        "-pix_fmt", "yuv420p", a.out], check=True)
        print(f"wrote {a.out}  ({len(frames)} frames, {w}x{h} @ {fps:.3f}fps, "
              f"quality={a.quality}, feather={a.feather})")
    finally:
        if a.keep_frames:
            print(f"frames kept in {tmp}")
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
