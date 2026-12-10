#!/usr/bin/env python3
"""jah-finish general SFX placer: peak-align any SFX to a target timestamp under the master.

Usage:
    python3 sfx_peak_align.py MASTER.mp4 SFX.(mp3|wav) TIMESTAMP_SEC OUT.mp4 [--db -12]
                               [--audio-codec pcm_s16le]

Finds the SFX's transient peak (max abs sample), pads/trims so the peak centers exactly on
TIMESTAMP_SEC, mixes it under the master at --db (default -12dB relative), video untouched
(-c:v copy). Never re-limits or loudnorm's the master, only the ADDED sfx layer's own gain is
ever adjusted (see the auto-attenuation safety cap below); the master's own samples are untouched.

Matching whoosh length to the zoom length it rides is the CALLER's job: pick an SFX whose natural
duration roughly matches the punch/zoom window it's layered under (see jah-finish/SKILL.md and
punch_policy.py's --punch-frames). This script only places and mixes; it does not trim for length,
only for peak alignment. It has no head/tail trim flags: if the SFX file has unwanted content
before or after its peak, pre-trim the source file yourself before passing it in.

Real flags: --db (SFX level, default -12dB relative), --peak-growth-cap-db (max allowed mix-peak
growth over the master's own peak, default 0.5dB; the SFX gain auto-attenuates below --db, never
above, to hold this, master untouched), --audio-codec (default pcm_s16le, see hook_rise.py's
docstring for why), --max-attempts (auto-attenuation retry ceiling, default 15).
"""
import argparse
import array
import subprocess
import sys

SR = 44100


def sh(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise SystemExit(f"cmd failed: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


def duration(path):
    r = sh(["ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "csv=p=0", path])
    return float(r.stdout.strip())


def read_mono_pcm(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR),
                         "-f", "s16le", "-"], capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"ffmpeg decode failed for {path}: {r.stderr.decode()[-1000:]}")
    data = array.array("h")
    data.frombytes(r.stdout)
    return data


def find_peak_time(path):
    data = read_mono_pcm(path)
    if not data:
        raise SystemExit(f"{path} decoded to zero samples")
    peak_idx = max(range(len(data)), key=lambda i: abs(data[i]))
    return peak_idx / SR, len(data) / SR


def volume_peak_db(path):
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-af", "volumedetect",
                         "-f", "null", "-"], capture_output=True, text=True)
    for line in r.stderr.splitlines():
        if "max_volume" in line:
            return float(line.split(":")[1].strip().replace(" dB", ""))
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("master")
    ap.add_argument("sfx")
    ap.add_argument("timestamp", type=float)
    ap.add_argument("out")
    ap.add_argument("--db", type=float, default=-12.0)
    ap.add_argument("--peak-growth-cap-db", type=float, default=0.5,
                     help="max allowed mix-peak growth over the master's own peak; the SFX gain "
                          "auto-attenuates below --db (never above) to hold this, master untouched")
    ap.add_argument("--audio-codec", default="pcm_s16le",
                     help="see hook_rise.py for why PCM is the default (avoids lossy-codec "
                          "transient overshoot eating the peak-growth budget)")
    ap.add_argument("--max-attempts", type=int, default=15)
    args = ap.parse_args()

    peak_time, sfx_total = find_peak_time(args.sfx)
    print(f"SFX ({args.sfx}): total {sfx_total:.3f}s, peak at {peak_time:.4f}s")

    delay = args.timestamp - peak_time
    if delay >= 0:
        head_trim, delay_ms = 0.0, round(delay * 1000)
        print(f"Placement: delay SFX by {delay:.4f}s so its peak lands at "
              f"{args.timestamp:.4f}s")
    else:
        head_trim, delay_ms = -delay, 0
        print(f"Placement: target ({args.timestamp:.4f}s) is before the SFX's peak "
              f"({peak_time:.4f}s); trimming {head_trim:.4f}s off the SFX's head so the "
              f"remaining peak lands at {args.timestamp:.4f}s")

    in_peak = volume_peak_db(args.master)
    cap = args.peak_growth_cap_db

    def render_at(db):
        filt = (
            f"[1:a]atrim=start={head_trim:.6f},asetpts=PTS-STARTPTS,"
            f"adelay={delay_ms}|{delay_ms},volume={db}dB[sfx];"
            f"[0:a][sfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[mixout]"
        )
        acodec_args = ["-c:a", args.audio_codec]
        if args.audio_codec != "pcm_s16le":
            acodec_args += ["-b:a", "256k"]
        sh(["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
            "-i", args.master, "-i", args.sfx,
            "-filter_complex", filt,
            "-map", "0:v", "-map", "[mixout]",
            "-c:v", "copy"] + acodec_args + [args.out])
        return volume_peak_db(args.out)

    db = args.db
    out_peak = render_at(db)
    delta = out_peak - in_peak if (in_peak is not None and out_peak is not None) else None
    if delta is not None and delta > cap:
        print(f"\nRequested {args.db:+.1f}dB would push mix peak to {out_peak:.2f}dB "
              f"({delta:+.2f}dB over master's {in_peak:.2f}dB), over the {cap:.1f}dB cap. "
              f"Auto-attenuating the SFX only (master untouched):")
        for attempt in range(args.max_attempts):
            # dB summation of two different signals isn't linear, so a 1:1 step under-corrects;
            # over-step (1.6x the measured overage) and let successive attempts refine down.
            db -= (delta - cap) * 1.6 + 0.2
            out_peak = render_at(db)
            delta = out_peak - in_peak
            print(f"  attempt {attempt + 1}: sfx at {db:+.2f}dB -> mix peak {out_peak:.2f}dB "
                  f"(delta {delta:+.2f}dB){' OK' if delta <= cap else ''}")
            if delta <= cap:
                break
            if db < -60:
                print("  giving up, SFX gain floor (-60dB) reached without meeting the cap")
                break

    in_dur = duration(args.master)
    out_dur = duration(args.out)
    print(f"\nOutput: {args.out}")
    print(f"SFX mixed at {db:+.2f}dB (requested {args.db:+.1f}dB)")
    print(f"Duration: in={in_dur:.4f}s out={out_dur:.4f}s")
    peak_ok = True
    if in_peak is not None and out_peak is not None:
        delta = out_peak - in_peak
        peak_ok = delta <= cap
        print(f"Peak level: in={in_peak:.2f}dB out={out_peak:.2f}dB delta={delta:+.2f}dB "
              f"{'PASS' if peak_ok else 'FAIL'} (cap {cap:.1f}dB)")
    if not peak_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
