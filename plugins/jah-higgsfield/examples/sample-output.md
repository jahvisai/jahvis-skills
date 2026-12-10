# Sample output: jah-higgsfield

What one run looks like for an agency making a short ad clip for a dog groomer. Credit numbers vary by model and
length, so this sample shows where they appear, not real prices.

![Mock frame of a 9:16 clip next to the job report](../assets/result-mock.png)

## The report it gives you

```
Model:      Seedance 2.0 (id taken from `higgsfield model list --video`)
Prompt:     Happy golden retriever in a bubble bath, sunny backyard, slow push-in, bright and playful.
Cost:       <credits from `higgsfield generate cost`>, approved by you before the job
Job id:     <id returned by `higgsfield generate create`>
Status:     completed
Saved to:   outputs/dog-bath-backyard.mp4
```

## Files it touches

| File | What it is |
|---|---|
| `outputs/<name>.mp4` or `.png` | The finished clip or image, downloaded from the job result. |
| Nothing else | No keys or tokens are written anywhere. Sign-in lives in the Higgsfield CLI. |

## The routine it follows every time

```
higgsfield account                              # proves you are signed in
higgsfield model list --video                   # finds the exact model id
higgsfield generate cost <model> --prompt "..." # shows the price, then waits for your yes
higgsfield generate create <model> --prompt "..." --json
higgsfield generate wait <job_id>
higgsfield generate get <job_id> --json         # download link, saved to outputs/
```
