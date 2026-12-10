# Sample output: jah-loop-shortvideoskit

One run for a creator making a loop skit about AI and jobs. Costs, job ids and scores are examples.

![Mock storyboard: 6 cuts from 3 clips, the first and last cut from one continuous clip](../assets/loop-storyboard.png)

## The run folder

```
videos/loops/2026-12-09-ai-job/
  script.md           the skit, with [LOOP SPLIT] marked
  SHOTS.md            3 shot prompts and the cut list
  PRODUCTION-LOG.md   every paid call, its cost and your yes
  loop_script.json    how the loop works (for re-cuts)
  assets/             clips, voice files, music bed
  final.mp4           1080x1920, 30 fps, about 14 seconds
```

## `script.md` (excerpt)

```
A: "AI isn't coming for your job, it's coming for your to-do list."
B: "That's what they all say."
[wide title: THE TO-DO LIST TAKEOVER]
B: "So what do I do with my day?"
B: "Wait, what was the first thing you said?"
A: "I said" [LOOP SPLIT] "AI isn't coming for your job, it's coming for your to-do list."
```

## `PRODUCTION-LOG.md` paid-call table

| Shot | Model | Cost | Job id | Approved |
|---|---|---|---|---|
| 1 loop point | Seedance 2.0 | <from generate cost> | <job id> | yes |
| 2 B body | Seedance 2.0 | <from generate cost> | <job id> | yes |
| 3 wide title | Seedance 2.0 | <from generate cost> | <job id> | yes |

## QC report

```
Spec check:    1080x1920 @ 30/1, audio stream present, integrated loudness -14.2 LUFS   PASS
Editor check:  loop line clean, first/last frame match, no pop, 3 watches                PASS
Frame check:   RESULT: {"ssim": 0.94, "threshold": 0.9, "gate": "PASS", "path": "final_prezoom.mp4"}
```
