---
name: jah-higgsfield
description: Generate Higgsfield images and video from the terminal with a cost check before every job (cost, create, wait, get). Use when the user says "generate an image", "generate a video", "make an ad clip", "seedance", "higgsfield", or "animate this image".
---

# jah-higgsfield: drive Higgsfield from the terminal

The `higgsfield` CLI (aliases `higgs`, `hf`) runs Higgsfield image, video, and Marketing Studio jobs from any shell. This skill is the CLI playbook: it runs the same routine every time and shows the price before any credits are spent.

**Environment rule:** if the Higgsfield MCP tools are connected, you may use them. Otherwise use this CLI. Same outcomes either way. Install the CLI from the official repo: https://github.com/higgsfield-ai/cli

## 0. Auth (one-time, human)

The CLI uses OAuth 2.0 PKCE. A human runs this once per machine; it opens a browser to approve:

```
higgsfield auth login
```

Verify before generating (an agent should run this first and stop with a clear message if it fails):

```
higgsfield account            # shows credits - proves auth works
higgsfield auth token >/dev/null 2>&1 && echo AUTHED || echo "run: higgsfield auth login"
```

Never print the token. If not authed, stop and tell the user to run `higgsfield auth login` - do not attempt to log in for them.

## 1. The core loop (always the same shape)

1. **Upload** any local input media -> get an `upload_id`:
   `higgsfield upload create ./input.png` (list past uploads: `higgsfield upload list --image|--video`)
2. **Pick a model**: `higgsfield model list --image` or `--video` (add `--json` to parse).
3. **Estimate cost FIRST** (credits are real money): `higgsfield generate cost <model> --prompt "..."`.
4. **Create the job**: `higgsfield generate create <model> --prompt "..." [--image <upload_id>]` (add `--json` to capture the `job_id`).
5. **Wait**: `higgsfield generate wait <job_id>`.
6. **Fetch the result**: `higgsfield generate get <job_id> --json` -> download URL(s). Save into the project output folder.

Golden rule: **cost -> create -> wait -> get.** Never skip the cost check on video (video is the expensive one).

## 2. Images

```
# fast studio/product image
higgsfield generate create nano_banana_2 --prompt "studio product photo of <X>, soft light, seamless background"

# brand-quality, prompt-enhanced product image
higgsfield product-photoshoot ...        # see: higgsfield product-photoshoot --help
```

## 3. Video - including Seedance 2.0

Find the exact model id first (ids change as Higgsfield adds models):

```
higgsfield model list --video            # look for the Seedance 2.0 entry, e.g. a `seedance*` id
higgsfield model list --video --json | jq -r '.[].id'   # machine-readable ids
```

Then generate (image-to-video or text-to-video):

```
# text-to-video on Seedance 2.0 (use the id from `model list --video`)
higgsfield generate cost   <seedance_2_id> --prompt "<shot description>"
higgsfield generate create <seedance_2_id> --prompt "<shot description>" --json

# image-to-video (animate a still): upload first, then pass --image
UP=$(higgsfield upload create ./hero.png --json | jq -r '.id')
higgsfield generate create <seedance_2_id> --prompt "slow push-in, cinematic" --image "$UP" --json
```

Aspect ratio / reframing for social: use the workflow path:

```
higgsfield workflow get reframe                     # see accepted params
higgsfield generate workflow reframe --video ./clip.mp4 --aspect-ratio 9:16
```

## 4. Character consistency - Soul-ID

Train a reusable character once, then reference it so faces stay consistent across shots. Only train on photos of a person who has agreed to it:

```
higgsfield soul-id create --name Cleo --soul-2 --image ./cleo1.png --image ./cleo2.jpg --image ./cleo3.png
higgsfield soul-id wait <soul_id>
higgsfield soul-id list                              # get the id to reference in generations
```

## 5. Voices / TTS

```
higgsfield voices list                               # pick a voice id
higgsfield voices get <voice_id>
# use the voice id with the voice-change / TTS workflow (see `higgsfield workflow list`)
```

## 6. Workflows & Marketing Studio

```
higgsfield workflow list                             # draw_to_video, reframe, voice-change, etc.
higgsfield workflow get <name> --json                # exact params + cost params
higgsfield marketing-studio ...                      # see --help
```

## Hard rules

- Never post anything. Ad copy stays plain and short.
- Stop and ask for a yes after showing the cost of any video job. Never create a video job without that yes.
- If a named model is not in `higgsfield model list`, stop and say so. Never swap in a different model silently.
- Always `generate cost` before creating video. Report credits used.
- Save outputs to the project's `outputs/` folder (create it if needed); return the local path and the Higgsfield job id.
- Prompts: describe subject, lighting, camera move, and mood; keep under ~60 words.
