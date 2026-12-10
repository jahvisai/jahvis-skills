#!/usr/bin/env bash
# reverb_throw.sh, dry audio that blooms into a wet Freeverb tail right as it ends.
#
# Standalone-asset processor ONLY. Never run this on the master audio chain, your edit's
# master audio step owns that (see jah-finish/SKILL.md). Use it on an isolated spoken asset (a VO line,
# a stinger, a graphic's own narration) where you want the clip to play clean/dry through its
# body and only the LAST moment throws into a reverb tail that rings out into silence.
#
# Engine: SoX Freeverb (brew install sox). ffmpeg's afir convolution reverb is unreliable for
# this in current builds (silent output in testing), so this script does not use it, and will
# not attempt a fallback: if sox is missing it prints the install command and exits, it does not
# install anything itself.
#
# Usage: reverb_throw.sh IN.wav OUT.wav [THROW_SEC=0.7] [REVERB=78] [TAIL_PAD=4] [WET=1.0]
#   IN        = an already-trimmed audio clip (the asset you want to end on a reverb throw)
#   THROW_SEC = how much of the ENDING gets sent to reverb (0.7 = just the last beat/line)
#   REVERB    = sox reverberance 0-100 (tail length/lushness; 78 = a few seconds of hall)
#   TAIL_PAD  = seconds of silence appended so the tail has room to ring out
#   WET       = wet-tail mix weight relative to the dry body (1.0 default)
# Output is normalized to -3 dB.
set -euo pipefail

if ! command -v sox >/dev/null 2>&1; then
  echo "reverb_throw.sh: sox not found." >&2
  echo "Install it with:" >&2
  echo "  brew install sox" >&2
  echo "Not installing automatically. Re-run this script after installing." >&2
  exit 1
fi

IN="${1:?usage: reverb_throw.sh IN.wav OUT.wav [THROW_SEC] [REVERB] [TAIL_PAD] [WET]}"
OUT="${2:?usage: reverb_throw.sh IN.wav OUT.wav [THROW_SEC] [REVERB] [TAIL_PAD] [WET]}"
THROW="${3:-0.7}"; REV="${4:-78}"; PAD="${5:-4}"; WET="${6:-1.0}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

DUR=$(ffprobe -v quiet -show_entries format=duration -of csv=p=0 "$IN")
START=$(echo "$DUR - $THROW" | bc -l)
if (( $(echo "$START < 0" | bc -l) )); then
  echo "reverb_throw.sh: THROW_SEC ($THROW) is longer than the clip ($DUR s)" >&2
  exit 1
fi
DELAYMS=$(printf '%.0f' "$(echo "$START*1000" | bc -l)")

# 1. isolate the ending, pad so the reverb has room to ring
ffmpeg -y -loglevel error -ss "$START" -t "$THROW" -i "$IN" "$TMP/tailsrc.wav"
ffmpeg -y -loglevel error -i "$TMP/tailsrc.wav" -af "apad=pad_dur=$PAD" "$TMP/tailpad.wav"
# 2. wet-only Freeverb on just that ending
sox "$TMP/tailpad.wav" "$TMP/wet.wav" reverb -w "$REV" 45 100 100 20 1
# 3. dry full clip, padded to match
ffmpeg -y -loglevel error -i "$IN" -af "apad=pad_dur=$PAD" "$TMP/dry.wav"
# 4. bloom the wet tail in at the cut, mixed under the clean dry body
ffmpeg -y -loglevel error -i "$TMP/dry.wav" -i "$TMP/wet.wav" -filter_complex \
  "[1:a]adelay=${DELAYMS}|${DELAYMS}[wd];[0:a][wd]amix=inputs=2:weights=1 ${WET}:normalize=0[mix]" \
  -map "[mix]" "$TMP/raw.wav"
# 5. normalize to -3 dB
MAX=$(ffmpeg -i "$TMP/raw.wav" -af volumedetect -f null - 2>&1 | grep max_volume | grep -oE '\-?[0-9.]+ dB' | grep -oE '\-?[0-9.]+')
GAIN=$(echo "scale=2; -3.0 - ($MAX)" | bc)
ffmpeg -y -loglevel error -i "$TMP/raw.wav" -af "volume=${GAIN}dB" "$OUT"
echo "wrote $OUT (throw=${THROW}s reverb=${REV} pad=${PAD}s wet=${WET}, normalized to -3dB)"
