# jah-higgsfield

Make Higgsfield images and video clips from Claude Code, with the price shown before any credits are spent.
Same routine every time: cost, create, wait, get.

![Example session: a cost check, a yes, then the finished clip](assets/demo.svg)

## What it produces

![Mock frame of a vertical clip next to the job report](assets/result-mock.png)

- A finished image or video clip, saved in your project's `outputs/` folder.
- A cost line before every job, and a pause for your yes on any video.
- A short report: model, prompt, cost, job id and file path.
- Optional: reframed clips (for example 9:16), consistent characters (Soul-ID) and voices.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You make short ad clips or product images and want to see the price before you spend.
- You want image-to-video: animate a still you already have.
- You want the same steps every time, so nothing gets made by accident.

Skip it for one quick image where cost does not matter.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-higgsfield/` | You make Higgsfield media from many different project folders. |
| **Project (recommended)** | `<your-content-folder>/.claude/skills/jah-higgsfield/` | Your videos live in one content folder. Commit the folder so teammates get it. |

Recommendation: install it **in your content project**. It saves every file to that project's `outputs/`
folder, so your clips stay next to your scripts.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your content folder and paste:

```
Install the jah-higgsfield skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-higgsfield/skills/jah-higgsfield) into .claude/skills/ in this project
```

Or in a terminal, from your content folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-higgsfield/skills/jah-higgsfield .claude/skills/
```

Run it with `/jah-higgsfield`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-higgsfield@jahvis-skills
```

Run it with `/jah-higgsfield:jah-higgsfield`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-higgsfield`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- A [Higgsfield](https://higgsfield.ai) account with credits.
- The Higgsfield command line, from its official repo:
  [github.com/higgsfield-ai/cli](https://github.com/higgsfield-ai/cli). Follow the install steps there.

Sign in once, yourself, in a terminal. It opens your browser to approve:

```bash
higgsfield auth login
higgsfield account
```

`higgsfield account` should show your credits. The skill never logs in for you and never prints your token.

## How to use it

```
/jah-higgsfield Make a 6 second vertical ad clip for a dog groomer: a happy golden retriever in a bubble bath. First tell me the cost, then wait for my yes.
```

1. It checks you are signed in and finds the right model.
2. It shows the cost and waits. Reply `yes` only if you are happy to spend it.
3. It makes the clip, waits, and saves it to `outputs/`.

Other prompts that trigger it:

- `Same clip, but a sunny backyard.`
- `Animate outputs/product.png with a slow push-in.`
- `Reframe outputs/clip.mp4 to 9:16.`

## Customize it

Edit `SKILL.md` in your copy:

- **Your default model:** add a line under "3. Video" naming the model id you use most.
- **Your output folder:** change `outputs/` under "Hard rules".
- **Your prompt style:** edit the last hard rule (subject, lighting, camera move, mood, under ~60 words).
- **Images without a pause:** the yes-pause is required for video. You can allow images to skip it in "Hard
  rules" if you prefer.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-higgsfield` does not appear | Check the folder is `.claude/skills/jah-higgsfield/SKILL.md` in the project you opened, then run `/reload-skills` or start a new session. |
| `higgsfield: command not found` | Install the CLI from [github.com/higgsfield-ai/cli](https://github.com/higgsfield-ai/cli), then open a new terminal. |
| It says you are not signed in | Run `higgsfield auth login` yourself, then `higgsfield account`. |
| It stops on a model name | That model is not in `higgsfield model list`. Check the name, or ask it to list the models. |
| Not enough credits | Top up in your Higgsfield account, or pick a shorter clip or a cheaper model. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
