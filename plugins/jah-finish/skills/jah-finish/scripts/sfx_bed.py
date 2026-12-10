#!/usr/bin/env python3
"""Mix MANY peak-aligned SFX under a master in one pass (one pass, many cues).

Why this exists alongside sfx_peak_align.py: that script places ONE sound and holds a
0.5dB peak-growth cap per call. Placing a dozen sounds meant a dozen decode/encode passes,
and worse, on a hot master the per-call cap drove each SFX down until it was inaudible
while still printing PASS. A PASS there means "the peak did not grow", never "you can hear
it", and that is exactly how a render shipped with no audible SFX at all.

This builds ONE bed of every cue, peak-aligned, then mixes the bed under the untouched
master and holds the real ceiling: a true-peak target, measured, with the whole bed
attenuated together if it is exceeded. The dialogue is never re-limited or re-normalised;
the master goes through as input [0:a] at its own level, exactly as the other mixers do.

  python3 sfx_bed.py MASTER.mp4 CUES.json OUT.mp4 [--ceiling-dbtp -1.0] [--audio-codec pcm_s16le]

CUES.json:  {"cues": [{"sfx": "path/to/whoosh.mp3", "t": 23.45, "db": -18,
                       "label": "money card entrance"}, ...]}

`t` is the output-timeline second the sound's TRANSIENT PEAK should land on, not where the
file starts, so a sound with a slow attack still hits on the beat.
"""
import argparse, json, math, os, subprocess, sys, tempfile, wave, struct


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def peak_offset(path):
    """Seconds from the file's start to its loudest sample."""
    with tempfile.TemporaryDirectory() as d:
        w = os.path.join(d, "p.wav")
        r = run(["ffmpeg", "-y", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", w])
        if r.returncode != 0:
            raise SystemExit(f"cannot decode {path}: {r.stderr[:200]}")
        with wave.open(w) as f:
            n, sr = f.getnframes(), f.getframerate()
            data = struct.unpack("<%dh" % n, f.readframes(n))
    if not data:
        return 0.0
    i = max(range(len(data)), key=lambda k: abs(data[k]))
    return i / sr


def max_volume(path):
    r = run(["ffmpeg", "-v", "info", "-i", path, "-af", "volumedetect", "-f", "null", "-"])
    for line in r.stderr.splitlines():
        if "max_volume:" in line:
            return float(line.split("max_volume:")[1].split("dB")[0].strip())
    return None


def build(master, cues, out, ceiling, codec, bed_trim_db):
    inputs, filters, mixed = ["-i", master], [], []
    for i, c in enumerate(cues, start=1):
        inputs += ["-i", c["sfx"]]
        delay_ms = max(0, int(round(c["_delay"] * 1000)))
        gain = c["db"] + bed_trim_db
        filters.append(f"[{i}:a]adelay={delay_ms}|{delay_ms},volume={gain:.2f}dB[s{i}]")
        mixed.append(f"[s{i}]")
    if mixed:
        filters.append("".join(mixed) + f"amix=inputs={len(mixed)}:duration=longest:"
                                        f"dropout_transition=0:normalize=0[bed]")
        filters.append("[0:a][bed]amix=inputs=2:duration=first:dropout_transition=0:"
                       "normalize=0[aout]")
    else:
        filters.append("[0:a]anull[aout]")
    cmd = (["ffmpeg", "-y", "-v", "error", *inputs,
            "-filter_complex", ";".join(filters),
            "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", codec, out])
    r = run(cmd)
    if r.returncode != 0:
        raise SystemExit("ffmpeg mix failed:\n" + r.stderr[-1200:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("master"); ap.add_argument("cues"); ap.add_argument("out")
    ap.add_argument("--ceiling-dbtp", type=float, default=-1.0,
                    help="hard peak ceiling for the MIX. The bed is attenuated as a whole "
                         "to hold it; the dialogue is never touched. Default -1.0.")
    ap.add_argument("--audio-codec", default="pcm_s16le")
    ap.add_argument("--max-attempts", type=int, default=6)
    a = ap.parse_args()

    cues = json.load(open(a.cues))["cues"]
    if not cues:
        raise SystemExit("no cues")
    for c in cues:
        if not os.path.exists(c["sfx"]):
            raise SystemExit(f"missing sfx file: {c['sfx']}")
        off = peak_offset(c["sfx"])
        c["_delay"] = c["t"] - off
        if c["_delay"] < 0:
            print(f"  NOTE: {os.path.basename(c['sfx'])} at t={c['t']:.2f}s peaks "
                  f"{off:.2f}s in, so it would start before 0; clamped to 0 and its peak "
                  f"lands late by {-c['_delay']:.2f}s")
            c["_delay"] = 0.0

    m_peak = max_volume(a.master)
    print(f"master peak {m_peak:+.2f} dBFS, ceiling {a.ceiling_dbtp:+.2f} dBTP, "
          f"{len(cues)} cue(s)")

    trim = 0.0
    for attempt in range(1, a.max_attempts + 1):
        build(a.master, cues, a.out, a.ceiling_dbtp, a.audio_codec, trim)
        out_peak = max_volume(a.out)
        over = out_peak - a.ceiling_dbtp
        status = "OK" if over <= 0 else f"over by {over:.2f}dB, trimming bed"
        print(f"  attempt {attempt}: bed trim {trim:+.2f}dB -> mix peak "
              f"{out_peak:+.2f} dBFS  {status}")
        if over <= 0:
            break
        trim -= (over + 0.25)
    else:
        raise SystemExit("could not hold the ceiling within --max-attempts")

    print(f"\nOutput: {a.out}")
    print(f"Bed trim applied: {trim:+.2f}dB (delivered levels below)")
    for c in cues:
        print(f"  {c['t']:6.2f}s  {c['db'] + trim:+6.1f}dB  {os.path.basename(c['sfx']):<20}"
              f"  {c.get('label','')}")
    print(f"\nVoice untouched: master went through at its own level "
          f"({m_peak:+.2f} dBFS peak in).")


if __name__ == "__main__":
    main()
