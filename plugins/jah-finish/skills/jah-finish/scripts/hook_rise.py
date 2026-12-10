#!/usr/bin/env python3
"""jah-finish hook-rise SFX aligner.

Aligns the hook-rise SFX (assets/sfx/hook-rise.mp3, 2.53s) to the hook delivery: the SFX's rise
peaks AT the first word's onset. Uses only the FIRST part of the SFX (the rise/attack building to
its transient peak); the release tail and any secondary hit later in the file are discarded.

Usage:
    python3 hook_rise.py MASTER.mp4 WORDS.json OUT.mp4 [--sfx PATH] [--db -12] [--cuts CUTS.json]

WORDS.json is the canonical transcript, schema {"clips":[{"words":[{"w","start","end"}, ...]}]}.
Word timestamps in that file are in RAW clip time. If the master has already been spliced from
multiple raw segments (a normal trimmed rough cut), pass --cuts CUTS.json (schema B EDL,
transcript/cuts.json) so word times get remapped into the OUTPUT (spliced) timeline before the
first word's onset is used. Without --cuts, WORDS.json timestamps are assumed to already be in the
master's own timeline (e.g. a single-take master with no splice).

Never touches the video stream (-c:v copy). Never re-limits or loudnorm's the master: the SFX is
mixed in as an added sidechain at --db (default -12dB) under the master's existing level
(amix ... normalize=0), the master's own samples are untouched by the mix.
"""
import argparse
import array
import json
import os
import subprocess
import sys

SR = 44100
DEFAULT_TAIL_PAD = 0.2  # seconds kept after the detected peak, discards the sfx's later content


def default_sfx_path():
    """Resolve assets/sfx/hook-rise.mp3 relative to THIS SCRIPT's location, not the caller's CWD
    (a relative default breaks the moment this is invoked from any directory other than the repo
    root). Walk up from the script looking for assets/sfx/hook-rise.mp3; fall back to the known
    repo layout (scripts/ -> jah-finish -> skills -> .claude -> repo root) if the walk doesn't find
    it, so a missing file still fails with a clear ffmpeg/OS error rather than silently misresolving
    to a CWD-relative path."""
    here = os.path.dirname(os.path.abspath(__file__))
    d = here
    for _ in range(6):
        candidate = os.path.join(d, "assets", "sfx", "hook-rise.mp3")
        if os.path.exists(candidate):
            return candidate
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return os.path.join(here, "..", "..", "..", "..", "assets", "sfx", "hook-rise.mp3")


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


def find_peak_time(path, search_end_sec=None):
    """Max abs-sample time within the file, optionally restricted to [0, search_end_sec]."""
    data = read_mono_pcm(path)
    end_idx = len(data) if search_end_sec is None else min(len(data), int(search_end_sec * SR))
    if end_idx <= 0:
        end_idx = len(data)
    peak_idx = max(range(end_idx), key=lambda i: abs(data[i]))
    return peak_idx / SR, len(data) / SR


def volume_peak_db(path):
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-af", "volumedetect",
                         "-f", "null", "-"], capture_output=True, text=True)
    for line in r.stderr.splitlines():
        if "max_volume" in line:
            return float(line.split(":")[1].strip().replace(" dB", ""))
    return None


def remap_raw_to_output(raw_t, segments):
    """segments: list of (raw_start, raw_end, out_start, out_end) in EDL order. Returns the
    output-timeline time for a raw time that falls inside one of the segments, or None."""
    for rs, re_, os_, oe in segments:
        if rs <= raw_t <= re_:
            return os_ + (raw_t - rs)
    return None


def load_segments(cuts_path):
    data = json.load(open(cuts_path))
    segs = data["segments"]
    out = []
    cursor = 0.0
    for seg in segs:
        rs, re_ = seg["start"], seg["end"]
        dur = re_ - rs
        out.append((rs, re_, cursor, cursor + dur))
        cursor += dur
    return out


def first_words(words_json):
    data = json.load(open(words_json))
    words = []
    for clip in data.get("clips", []):
        words.extend(clip.get("words", []))
    words.sort(key=lambda w: w["start"])
    return words


def phrase_end(words, gap_sec=0.25, max_words=8):
    """First gap > gap_sec between consecutive words, or the Nth word's end, whichever first."""
    if not words:
        return None
    for i in range(1, min(len(words), max_words)):
        gap = words[i]["start"] - words[i - 1]["end"]
        if gap > gap_sec:
            return words[i - 1]["end"], i, "gap"
    idx = min(len(words), max_words) - 1
    return words[idx]["end"], idx + 1, "word-count"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("master")
    ap.add_argument("words")
    ap.add_argument("out")
    ap.add_argument("--sfx", default=None,
                     help="defaults to assets/sfx/hook-rise.mp3, resolved relative to this "
                          "script's location (repo root), not the caller's CWD")
    ap.add_argument("--db", type=float, default=-12.0)
    ap.add_argument("--cuts", default=None,
                     help="optional EDL to remap raw word times to the spliced output timeline")
    ap.add_argument("--tail-pad", type=float, default=DEFAULT_TAIL_PAD)
    ap.add_argument("--audio-codec", default="pcm_s16le",
                     help="output audio codec. Defaults to lossless PCM: mixing forces a decode/"
                          "re-encode regardless of codec, and on a hot/limited master (this repo's "
                          "AMPLIFY_DB=8 default rides close to 0dBFS almost everywhere) a lossy "
                          "codec's own transient overshoot alone can burn 1.5-3dB of the 0.5dB peak "
                          "budget before the SFX is even considered. PCM keeps that budget entirely "
                          "for the actual SFX placement. Pass --audio-codec aac for a smaller file "
                          "once this intermediate is no longer being re-processed.")
    args = ap.parse_args()

    sfx_path = args.sfx or default_sfx_path()

    words = first_words(args.words)
    if not words:
        raise SystemExit("no words found in transcript")

    if args.cuts:
        segments = load_segments(args.cuts)
        # The TAKE's first word is not necessarily the CUT's first word. rough-cut
        # routinely trims a false start, so words[0] can sit in footage the EDL
        # dropped, and this used to abort the whole SFX pass on a perfectly good
        # cut. Advance to the first word the EDL actually kept, and say which.
        skipped = 0
        while skipped < len(words) and                 remap_raw_to_output(words[skipped]["start"], segments) is None:
            skipped += 1
        if skipped >= len(words):
            raise SystemExit(f"no word in the transcript falls inside any segment of "
                             f"{args.cuts}; the EDL and the transcript do not describe "
                             f"the same take")
        if skipped:
            kept = words[skipped]
            label = kept.get("w") or kept.get("text") or "?"
            print(f"NOTE: the cut dropped the take's first {skipped} word(s); aligning the "
                  f"hook rise to {label!r} at raw t={kept['start']:.3f}s instead")
            words = words[skipped:]
        onset = remap_raw_to_output(words[0]["start"], segments)
        pe = phrase_end(words)
        if pe:
            phrase_end_out = remap_raw_to_output(pe[0], segments)
            if phrase_end_out is None:
                # The first phrase's raw end time falls outside every EDL segment (e.g. the cut
                # landed mid-phrase). Don't crash formatting None; fall back to the mapped onset
                # plus the raw phrase's own length, and say so.
                phrase_end_out = onset + (pe[0] - words[0]["start"])
                print(f"WARN: first phrase end at raw t={pe[0]:.3f}s falls outside every segment "
                      f"in {args.cuts}; falling back to onset + raw phrase length = "
                      f"{phrase_end_out:.4f}s")
        else:
            phrase_end_out = None
    else:
        onset = words[0]["start"]
        pe = phrase_end(words)
        phrase_end_out = pe[0] if pe else None

    print(f"First word: '{words[0]['w']}' onset = {onset:.4f}s (output timeline"
          f"{' via --cuts remap' if args.cuts else ', assumed == transcript timeline'})")
    if pe:
        print(f"First phrase ends at {phrase_end_out:.4f}s "
              f"(word {pe[1]}, triggered by {pe[2]})")

    peak_time, sfx_total = find_peak_time(sfx_path, search_end_sec=2.0)
    print(f"hook-rise SFX ({sfx_path}): total {sfx_total:.3f}s, detected peak at "
          f"{peak_time:.4f}s (search window limited to the first 2.0s per doctrine: "
          f"'use only its first part')")

    tail_end = min(sfx_total, peak_time + args.tail_pad)

    if onset >= peak_time:
        head_trim = 0.0
        delay = onset - peak_time
        print(f"Placement: delay the (tail-trimmed) SFX by {delay:.4f}s so its peak lands at "
              f"onset {onset:.4f}s")
    else:
        head_trim = peak_time - onset
        delay = 0.0
        print(f"Placement: onset ({onset:.4f}s) is before the SFX's natural peak "
              f"({peak_time:.4f}s); trimming {head_trim:.4f}s off the SFX's head so the "
              f"remaining rise peaks exactly at onset. Usable SFX segment: "
              f"{tail_end - head_trim:.4f}s (from {head_trim:.4f}s to {tail_end:.4f}s of the "
              f"original file)")

    delay_ms = round(delay * 1000)
    in_peak = volume_peak_db(args.master)
    peak_growth_cap = 0.5  # hard requirement: the mix must not exceed the master's own peak by
                            # more than this. The MASTER is never touched to hit this; only the
                            # SFX's own injected gain is capped, and the cap is only ever applied
                            # (never loosened) relative to the requested --db.

    def render_at(db):
        filt = (
            f"[1:a]atrim=start={head_trim:.6f}:end={tail_end:.6f},asetpts=PTS-STARTPTS,"
            f"adelay={delay_ms}|{delay_ms},volume={db}dB[sfx];"
            f"[0:a][sfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[mixout]"
        )
        acodec_args = ["-c:a", args.audio_codec]
        if args.audio_codec != "pcm_s16le":
            acodec_args += ["-b:a", "256k"]
        sh(["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
            "-i", args.master, "-i", sfx_path,
            "-filter_complex", filt,
            "-map", "0:v", "-map", "[mixout]",
            "-c:v", "copy"] + acodec_args + [args.out])
        return volume_peak_db(args.out)

    db = args.db
    out_peak = render_at(db)
    delta = out_peak - in_peak if (in_peak is not None and out_peak is not None) else None
    if delta is not None and delta > peak_growth_cap:
        print(f"\nRequested {args.db:+.1f}dB SFX level would push the mix's peak to "
              f"{out_peak:.2f}dB ({delta:+.2f}dB over the master's {in_peak:.2f}dB), over the "
              f"{peak_growth_cap:.1f}dB safety cap. This master rides close to its own ceiling "
              f"nearly everywhere (see the per-window scan in the report), so even a -12dB SFX "
              f"sums audibly at the sample level. Auto-attenuating the SFX ONLY (master untouched) "
              f"until the cap holds:")
        for attempt in range(15):
            # dB summation of two different signals isn't linear, so a 1:1 step under-corrects;
            # over-step (1.6x the measured overage) and let successive attempts refine down.
            db -= (delta - peak_growth_cap) * 1.6 + 0.2
            out_peak = render_at(db)
            delta = out_peak - in_peak
            print(f"  attempt {attempt + 1}: sfx at {db:+.2f}dB -> mix peak {out_peak:.2f}dB "
                  f"(delta {delta:+.2f}dB){' OK' if delta <= peak_growth_cap else ''}")
            if delta <= peak_growth_cap:
                break
            if db < -60:
                print("  giving up, SFX gain floor (-60dB) reached without meeting the cap")
                break

    in_dur = duration(args.master)
    out_dur = duration(args.out)
    print(f"\nOutput: {args.out}")
    print(f"SFX mixed at {db:+.2f}dB (requested {args.db:+.1f}dB)")
    dur_ok = abs(in_dur - out_dur) < 0.05
    print(f"Duration: in={in_dur:.4f}s out={out_dur:.4f}s {'PASS' if dur_ok else 'FAIL'}")
    peak_ok = True
    if in_peak is not None and out_peak is not None:
        delta = out_peak - in_peak
        peak_ok = delta <= peak_growth_cap
        print(f"Peak level: in={in_peak:.2f}dB out={out_peak:.2f}dB delta={delta:+.2f}dB "
              f"{'PASS (<=0.5dB)' if peak_ok else 'FAIL (>0.5dB)'}")
    if not (dur_ok and peak_ok):
        sys.exit(1)


if __name__ == "__main__":
    main()
