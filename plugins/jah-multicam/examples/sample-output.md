# Sample output: jah-multicam

What one run on a 7.8 second span gives you before and after the paid generation.

## Beats report (from the script)

```
DURATION: 7.80
LANGUAGE: unknown

WORDS:
    0.10 ->   0.35  Never
    0.40 ->   0.65  skip
    0.70 ->   0.90  your
    0.95 ->   1.05  hook.
    ...

GAPS (silences >= 0.25s):
  after 'here,': 2.84 -> 3.12  (gap 0.28s)
  after 'first.': 6.31 -> 6.60  (gap 0.29s)

NAIVE_CUTS (deterministic first guess -- refine against phrase meaning):
  1.0
  2.6
  4.4
  6.2
```

## Phrase table and refined cuts (shown at the checkpoint)

| Shot | Window | Phrase | Angle |
|---|---|---|---|
| 1 | 0.0s to 1.1s | "Never skip your hook." | Original camera |
| 2 | 1.1s to 2.9s | "Most people lose the viewer here," | Left profile |
| 3 | 2.9s to 4.6s | "in the first two seconds." | High angle (cut lands in a breath) |
| 4 | 4.6s to 6.4s | "So say the result first." | Close-up (key message, longest hold) |
| 5 | 6.4s to 7.8s | "Then show how." | Back to original (cut lands in a breath) |

Cost: the credit cost per generation shown by `higgsfield model get gemini_omni`. Asked before spending.

## Filled shot lines (the only lines that changed)

```
* At [1.1s]:
* At [2.9s]:
* At [4.6s]:
* At [6.4s]:
```

## Delivery report

```
Render: 720p24, 7.8s
Conformed: outputs/reel-04-multicam-1080x1920.mp4 (1080x1920, 30fps)
Drift check: 41ms mean, 77ms max across 21 words. PASS (gate 120ms)
Detail check: glasses and necklace match in all 5 shots.
Ready to splice at 12.0s in reel-04.
```
