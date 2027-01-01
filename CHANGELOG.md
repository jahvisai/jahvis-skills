# Changelog

## 1.3.1 (2026-12-28)

The 5 cold email skills, made safer and less repetitive.

- Writer: plans the whole batch first, so no more than 3 in 10 emails share a shape. About 5 short sentences, no advert words, a one-word reply as an ask, and a second try before a person is left blank.
- List: a fact is a signal (just happened) or a standing fact (true today). An old signal is never news. Never buy a ready-made list.
- Signals: helps you choose who in the company to write to.
- Day: checks each answer before you send it, and shows stops from unknown addresses. Results by list and by pattern.
- Campaign: the count now adds up, and you can leave some people out by chance to compare. It tests your offer before it writes. It can also check a longer sequence for Instantly, up to 10 emails.
- Day: runs the warm-up with real notes to people who said yes.

## 1.3.0 (2026-12-28)

5 cold email skills. They work with the free [cold email starter](https://github.com/jahvisai/jahvis-cold-email-starter).

- `jah-cold-signals`: public signs that a company may need you now, each with a free check and an end date.
- `jah-cold-list`: a small list with a true fact, a source page and a checked address for each person.
- `jah-cold-email-writer` (version 1): a short first email and 1 follow-up. It leaves a person blank when there is no good fact.
- `jah-cold-email-day`: sorts replies and writes short answers. You send them.
- `jah-cold-campaign`: runs the first 3 in order and stops at drafts.
- Credits and the MIT licence for the adapted parts are in each plugin's `THIRD-PARTY.md`.

## 1.2.0 (2026-12-26)

The Meta ads skills now work the same for your own business, a student project or a client.

- One facts file, `advertiser.json`, with `type: own` or `client`. Every ad skill reads it first and still reads an
  old `client.json`, so folders made before this release keep working. Shape: `shared/advertiser-json.md`.
- A setup step for your own business: 5 questions and a read of your brand files. No client form, no agency ID,
  no plan page website.
- Skills hold the method only. One niche's lessons are gone from the general skills. Your own cautions live in your
  `rules.md`, which beats the labelled defaults in `ad_defaults.json` (one headline length, not two).
- Static and video ads start from winners: research builds a board of competitors' longest-running image ads, you
  pick the ones you want yours to be like, and every ad idea names the pick it learns from.
- Three ways to build a static ad: an AI photoshoot from reference images (the default, real people you list are
  allowed), native looks (notes, calendar, phone screen, pinned post, founder post, dashboard, member win), and a
  code-drawn text card as the last fallback.
- A brand check that fails a build which breaks your design rules, and a claims check that cuts any number not in
  your offer or proof.
- Money math for a store or a monthly membership (price times months kept), a checkout and a community-join
  tracking path, and return on ad spend in the weekly decisions.
- A competitor's ad is studied, never copied: each pick carries a "do not copy" line, its build is described in
  words, and its picture is never sent to an image tool. Reference pictures are your own photos only.
- A real person in two steps: design with a described stand-in, you pick, then one edit pass puts the real
  reference photo onto the picked design (two tries at most, and only that person judges the likeness).
- A route for a finished video you already have: the no-music export, a frame check of the whole length, the
  transcript and a checksum before upload.
- Launch guards in the ad builder: every command names the one checked ad account, a create that was sent with no id
  recorded stops the next run until you look it up in Meta, every value in a command is quoted, plus named
  countries, a start time, and a file that says exactly what your yes covered.
- A tall (9:16) static ad fills the band under the safe box with your own photo or a brand pattern, and a tall
  render with an empty band fails.
- Image spend is held before a request goes out. A timeout keeps the hold as "uncertain" and stops the run, so
  repeated failures cannot pass your cap.
- With a deadline on file, an ad may name the date. Words tied to the day it is seen ("today", "tomorrow",
  "2 days left") fail, because an ad runs for many days.
- Needs a change in old folders: every approved ad idea must name a picked ad (`learns_from`). The stop message lists
  the ideas and the three steps to add picks.
- The judge rule keeps its tested stop line (5 times the target cost, plus 1.5 times per result) and adds a
  "watch it" note at 2 times with no result. A number Meta did not return is written "not returned", never 0.
- The build command reads colors and fonts from a `DESIGN.md` top block and from `tokens.json`, saves the brand
  folder starting with `~/`, and on `--force` keeps every field you filled in (`--force --fresh` starts over).
- Static ads, after the first real run on a dark brand: the screenshot look shows the whole screenshot in a frame
  under the words, with the logo and the button in a row under it, and a render fails if the logo or any words sit on
  a screenshot. A plain offer card on a dark brand keeps the brand's own dark background. The highlight in the notes
  look sits on the letters.
- Three new static styles (24 in all): one plain sentence on a quiet card, a row of real screens, and real screens
  with a short label on each.
- Static ads with a person: the words go in the empty space beside the person, in all three shapes, on a soft dark
  panel, and the person keeps full brightness. You mark where the person is (`ads.py box --auto` guesses it on a
  plain background), and a render fails when a word touches them or when there is no empty space. The image prompt
  now names the part of the frame that must stay empty.
- Static ads with a person on top of a tall picture: the words sit in the band under the person at normal size (the
  logo moves beside the button). A band that is too short stops with the height it needs and where the person has to
  end. A shape with no usable cut from the tall master is skipped in a preview until `generate --variants` is run.
- `plan --idea <id>` writes only that idea. `plan --force` keeps the link to a picture that was already generated
  (a variant's own picture too; `--brief-photo` switches to the photo the brief names), and a photoshoot idea is
  never drawn without its picture.
- The founder name card is off unless the idea sets `name_card: true`, and it is readable on a dark brand. The offer
  look draws no color band over a photo on a dark brand.
- Tall (9:16) cards: a screenshot takes the width of the safe box, a logo and a long button stack instead of
  running off the edge, and the space under the card is the plain brand background with a soft glow. The drawn ring
  pattern is now opt-in (`brand.design.pattern: "rings"`). The notes highlight is a thin underline that stays in its line.
- Only the words you write are drawn: an idea's planning note is never used as the line under the headline.
- `render --preview` draws a stand-in (or any picture not yet approved) inside the layout with the words, stamped
  PREVIEW and saved as `<size>.preview.png`. A preview is never launched: `launch`, `check` and the ad builder all
  refuse a picture that carries the PREVIEW mark, even after it was renamed.
- Real person, step one: after the stand-in passes the check, the skill tells you to show the person the preview
  (`render --preview`, marked PREVIEW, STAND-IN) before their yes. Every refusal from the photoshoot steps, the
  person pass included, is one plain line and exit 1.
- A screenshot look draws only a whole PNG or JPEG that the reference pack lists as a screenshot or result, for every
  size. Screen labels are checked against your offer and proof like list lines.
- The style chooser follows the style or route the idea already names, then what the picked ad's picture is (a
  screenshot, words only, an offer stack, a person), and only then loose words in its description.
- `brand.logo` and `brand.logo_light` in `advertiser.json` point at your logo files wherever they are kept, and
  `ads.py doctor` checks them. `static_design.logo: false` and `button: false` leave either off one ad.
- Research: `pick`, `rank` and `board` also find `ads-raw.json` in the newest dated pull folder, and a missing file
  names every place that was looked in.
- Static ads honesty: an AI-made person is refused for any role that means a customer, reviewer, member, founder or
  staff ("happy customer" fails too), and for a role that ties them to your business. A real person must be on your
  `people` list even with a written OK on file. A picture edit checks these rules again before it runs. The role
  check reads words, so it is a net under the rule, not the rule.
- Tracking check: a blank or untouched test file fails every event check. Only an event you marked as seen can pass.
- The Meta lock also stops a change hidden inside `$( )`, backticks, a quoted `--help` or a one-line script. It reads
  the text of a command, so it cannot read inside a script file. The skill says so.
- Brief: the copy check against the ad you picked fails when it cannot run (no ads file, no saved words, no ad id).
  `--skip-copy-check` turns that into a warning to compare the words yourself.
- Research: a paste sheet adds to a paid pull instead of replacing it (`--replace` starts over), and ads you pasted
  before stay. The `.env` file is found in the folder you pass, the ads folder or the work folder above.
- KPI targets: your own cost per result comes from the account total or every row added up, never from a top-ads
  list or one ad alone. Rules you edited survive a rebuild (`--reset-rules` starts over).
- Sample files for the audit, ad builder, optimizer, report and Meta CLI skills were made again from their scripts.
- What did not change: no made-up review or quote, no invented number, no AI-made before and after, only true
  deadlines, Meta's AI label stays on, and nothing is ever switched on without a yes.

## 1.1.0 (2026-12-20)

- 16 new Meta ads skills, from client intake to the weekly keep, fix and stop call. They are taught in the
  "Meta Ads $ystems" course and share one client folder, so each skill reads what the last one saved.

## 1.0.0 (2026-12-09)

- First public release: every skill taught in the "Skills & MCPs Library" course, each as its own plugin with a
  README, an example session and a sample output.
