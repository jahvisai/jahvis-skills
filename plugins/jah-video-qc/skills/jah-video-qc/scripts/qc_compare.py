#!/usr/bin/env python3
"""qc_compare.py -- two-render comparison for regression checks (e.g. a golden-render gate:
SSIM >= 0.98 before/after a dedupe or a refactor).

Usage:
  uv run --python 3.12 --with numpy --with pillow python qc_compare.py A.mp4 B.mp4 \\
      [--edl cuts.json] [--ssim-gate 0.98] [--out-dir DIR] \\
      [--label-a A] [--label-b B]

Reports: SSIM mean/min (ffmpeg ssim filter), duration delta, loudness (LUFS) delta, plus the
per-cut sheet (delegates to qc_sheet.py --compare when --edl is given).
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qc_lib as L


def ssim_stats(a, b, stats_path):
    L.sh(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(a), "-i", str(b),
          "-lavfi", f"ssim=stats_file={stats_path}", "-f", "null", "-"])
    alls = []
    for line in Path(stats_path).read_text().splitlines():
        m = re.search(r"All:([\d.]+)", line)
        if m:
            alls.append(float(m.group(1)))
    if not alls:
        return None
    return {"mean": round(sum(alls) / len(alls), 5), "min": round(min(alls), 5),
            "n_frames": len(alls)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("render_a")
    ap.add_argument("render_b")
    ap.add_argument("--edl")
    ap.add_argument("--ssim-gate", type=float, default=0.98)
    ap.add_argument("--out-dir")
    ap.add_argument("--label-a", default="A")
    ap.add_argument("--label-b", default="B")
    a = ap.parse_args()

    ra, rb = Path(a.render_a).resolve(), Path(a.render_b).resolve()
    assert ra.exists(), f"not found: {ra}"
    assert rb.exists(), f"not found: {rb}"
    out_dir = Path(a.out_dir) if a.out_dir else ra.parent / "qc" / f"compare-{ra.stem}-vs-{rb.stem}"
    out_dir.mkdir(parents=True, exist_ok=True)

    info_a, info_b = L.ffprobe_info(ra), L.ffprobe_info(rb)
    dur_delta = info_b["duration_s"] - info_a["duration_s"]

    ssim_log = out_dir / "ssim.log"
    ssim = ssim_stats(ra, rb, ssim_log)
    if ssim is None:
        ssim_check = {"id": "ssim", "status": "WARN", "detail": "ssim filter produced no per-frame stats"}
    else:
        status = "PASS" if ssim["mean"] >= a.ssim_gate else "FAIL"
        ssim_check = {"id": "ssim", "status": status,
                      "detail": f"mean {ssim['mean']} / min {ssim['min']} over {ssim['n_frames']} frames "
                                f"(gate >= {a.ssim_gate})", **ssim}

    dur_status = "PASS" if abs(dur_delta) < 0.05 else "WARN"
    dur_check = {"id": "duration_delta", "status": dur_status,
                 "detail": f"{a.label_a} {info_a['duration_s']:.3f}s vs {a.label_b} {info_b['duration_s']:.3f}s "
                           f"({dur_delta*1000:+.0f}ms)", "delta_s": round(dur_delta, 3)}

    audio_a, audio_b = L.audio_metrics(ra), L.audio_metrics(rb)
    lufs_a, lufs_b = audio_a.get("lufs_i"), audio_b.get("lufs_i")
    if lufs_a is not None and lufs_b is not None:
        lufs_delta = lufs_b - lufs_a
        lufs_status = "PASS" if abs(lufs_delta) < 1.0 else "WARN"
        loud_check = {"id": "loudness_delta", "status": lufs_status,
                      "detail": f"{a.label_a} {lufs_a:.1f} LUFS vs {a.label_b} {lufs_b:.1f} LUFS "
                                f"({lufs_delta:+.1f} LU)", "delta_lu": round(lufs_delta, 2)}
    else:
        loud_check = {"id": "loudness_delta", "status": "WARN", "detail": "could not measure both LUFS"}

    checks = [ssim_check, dur_check, loud_check]

    sheet_paths = []
    if a.edl:
        edl_segs = L.load_edl(a.edl)
        joints = L.edl_cut_times(edl_segs)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import qc_sheet
        micro, n_joints = qc_sheet.build_microscope(ra, a.label_a, rb, a.label_b, edl_segs, out_dir)
        sheet_paths = [str(out_dir / f"sheet-cut-{i+1:02d}.png") for i in range(n_joints)]
        checks.append({"id": "per_cut_sheet", "status": "PASS",
                       "detail": f"{n_joints} per-cut sheets + microscope reel written to {out_dir}"})

    report = {
        "render_a": str(ra), "render_b": str(rb),
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "info_a": info_a, "info_b": info_b,
        "verdict": L.overall_verdict(checks),
        "checks": checks,
        "sheet_paths": sheet_paths,
    }
    stem = f"compare-{ra.stem}-vs-{rb.stem}"
    report["render"] = stem  # for the shared markdown renderer's title line
    json_path, md_path = L.write_report(out_dir, "compare", report)

    print(f"[qc_compare] verdict: {report['verdict']}")
    for c in checks:
        print(f"  [{c['status']:4}] {c['id']}: {c['detail']}")
    for p in sheet_paths:
        print(f"[qc_compare] sheet: {p}")
    print(f"[qc_compare] json:     {json_path}")
    print(f"[qc_compare] markdown: {md_path}")


if __name__ == "__main__":
    main()
