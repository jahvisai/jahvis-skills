# Loop recipes: copy-pasteable ffmpeg

Every ffmpeg command used by `jah-loop-shortvideoskit` Step 7 (Assembly) and Step 8 (QC), with
the canonical encode target. Substitute the bracketed values; nothing else changes.

**Canonical encode target:** 1080x1920 @ 30fps, `yuv420p`, `libx264 -crf 18 -g 30 -keyint_min 30`.

## 1. Split the loop-point shot at the split second

`$SPLIT` is the split second (`$c` in the architecture), measured from the loop-point clip's own
timing sidecar (the line boundary between the pre-split fragment and the opening hook line).
`$SOURCE` is the loop-point Seedance clip.

Front half (split second through the end of the clip, becomes the OPENING of the final video):

```bash
ffmpeg -y -ss $SPLIT -i "$SOURCE" \
  -vf "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30" \
  -c:v libx264 -crf 18 -g 30 -keyint_min 30 -pix_fmt yuv420p \
  -c:a aac \
  loop_front.mp4
```

Tail half (start of the clip through the split second, becomes the ENDING of the final video):

```bash
ffmpeg -y -t $SPLIT -i "$SOURCE" \
  -vf "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30" \
  -c:v libx264 -crf 18 -g 30 -keyint_min 30 -pix_fmt yuv420p \
  -c:a aac \
  loop_tail.mp4
```

## 2. Concat the front, body clip(s), and tail

Every input scaled/normalized inside the filter graph (safe when clip frame rates/sizes differ).
VIDEO ONLY: generated clips (Seedance/Higgsfield) often carry no audio stream, and referencing a
missing `[N:a]` aborts ffmpeg. All audio comes from the Step 3 mix, so the concat never touches
audio:

```bash
ffmpeg -y \
  -i loop_front.mp4 -i body_1.mp4 -i body_2.mp4 -i loop_tail.mp4 \
  -filter_complex "
    [0:v]scale=1080:1920,setsar=1,fps=30[v0];
    [1:v]scale=1080:1920,setsar=1,fps=30[v1];
    [2:v]scale=1080:1920,setsar=1,fps=30[v2];
    [3:v]scale=1080:1920,setsar=1,fps=30[v3];
    [v0][v1][v2][v3]concat=n=4:v=1:a=0[outv]
  " \
  -map "[outv]" -an \
  -c:v libx264 -crf 18 -g 30 -keyint_min 30 -pix_fmt yuv420p \
  assembly_silent_prezoom.mp4
```

Fast path (all clips already normalized to 1080x1920@30 yuv420p, same codec/params, and either
ALL carry audio or ALL are silent; a mix aborts the demuxer): use the concat DEMUXER with
`-c copy -an` instead of the filter graph.

```bash
printf "file 'loop_front.mp4'\nfile 'body_1.mp4'\nfile 'body_2.mp4'\nfile 'loop_tail.mp4'\n" > concat_list.txt
ffmpeg -y -f concat -safe 0 -i concat_list.txt -c copy -an assembly_silent_prezoom.mp4
```

## 3. Music/VO mix

`$BED` is the CC0 lo-fi bed, `$VO` is the concatenated VO WAV from Step 5, `$DUR` is
the final assembly duration in seconds.

```bash
ffmpeg -y -i assembly_silent_prezoom.mp4 -i "$BED" -i "$VO" -filter_complex "
  [2:a]apad=whole_dur=$DUR,asplit=2[vo_key][vo_mix];
  [1:a]atrim=0:$DUR,volume=0.28[bed];
  [bed][vo_key]sidechaincompress=threshold=0.03:ratio=8:attack=5:release=250[bed_ducked];
  [bed_ducked][vo_mix]amix=inputs=2:duration=longest[mixed];
  [mixed]afade=t=in:st=0:d=0.01,afade=t=out:st=$DUR-0.01:d=0.01,loudnorm=I=-14:TP=-1.5:LRA=11[aout]
" \
  -map 0:v -map "[aout]" \
  -c:v libx264 -crf 18 -g 30 -keyint_min 30 -pix_fmt yuv420p -c:a aac \
  final_prezoom.mp4
```

**Bug fix (2026-07-14, found in Phase E0 dry run):** `sidechaincompress` has no duration/EOF
option. `$VO` (dialogue-length) is almost always shorter than `$BED` (spans the full `$DUR`
timeline), and without padding, the filter graph silently truncates the ducked bed to `$VO`'s
length, so the bed goes dead for the remainder of the timeline instead of continuing (unducked)
after the last line. Fix: `apad=whole_dur=$DUR` on `$VO` first, then use the padded stream as
both the sidechain key and the `amix` second input, so `sidechaincompress` runs the full `$DUR`
and the bed reverts to full volume in the silent tail as intended.

**Bug fix 2 (2026-07-14, found in Phase E1 real run):** the padded stream must be `asplit` into
two labels (`[vo_key]` for the sidechain, `[vo_mix]` for the amix). A CREATED filtergraph label
can only be consumed once; referencing `[vo_padded]` twice fails on ffmpeg 8 with "Stream
specifier 'vo_padded' matches no streams". (The pre-apad recipe got away with referencing
`[2:a]` twice because raw INPUT stream specifiers auto-duplicate; created labels do not.)

Run the SSIM loop-close gate (Step 8, gate iii) against `final_prezoom.mp4` (or the pre-mix
silent assembly, whichever is the last stage before any zoom/blur pass) BEFORE step 4 below.

## 4. Optional "sell the loop" zoom/blur pass (`--zoom-sell` only)

Runs AFTER the SSIM gate passes, never before (a zoom pass changes the first/last frame content
that the gate is verifying). Direction (`--zoom-dir seam|mirror|reverse`, default `seam`) is an OPEN
tuning item, see `loop-mechanic.md`. `gblur` sigma ramps from 0 to a max of 16 across the
~0.5s window at head and tail.

**`mirror` direction** (zoom IN on the last frame, zoom OUT on the first frame). `seam` uses the same
graph shape with one short zoom-in ramp across the join:

```bash
ffmpeg -y -i final_prezoom.mp4 -filter_complex "
  [0:v]split[head][rest];
  [head]trim=0:0.5,setpts=PTS-STARTPTS,
    zoompan=z='1+0.15*(1-in/15)':d=15:s=1080x1920,
    gblur=sigma='16*(1-in/15)':enable='lte(t,0.5)'[headout];
  [rest]trim=0.5,setpts=PTS-STARTPTS[tailsrc];
  [headout][tailsrc]concat=n=2:v=1:a=0[vout]
" -map "[vout]" -map 0:a \
  -c:v libx264 -crf 18 -g 30 -keyint_min 30 -pix_fmt yuv420p -c:a aac \
  final.mp4
```

**`reverse` direction** (zoom IN at the start, zoom OUT at the end): swap which end (head vs tail)
gets the zoom-in easing vs the zoom-out easing in the same filter graph shape above.

## 5. QC (Step 8)

```bash
# size, frame rate and audio present
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate -of csv=p=0 final.mp4   # expect 1080,1920,30/1
ffprobe -v error -select_streams a -show_entries stream=codec_type -of csv=p=0 final.mp4                   # expect: audio
# loudness, expect about -14 LUFS integrated
ffmpeg -hide_banner -i final.mp4 -af ebur128 -f null - 2>&1 | grep -A2 "Integrated loudness"
python3 references/scripts/loop_frame_check.py final_prezoom.mp4 --threshold 0.90
```
