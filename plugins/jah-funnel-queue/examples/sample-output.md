# Sample output: jah-funnel-queue

The queue file before and after one run, and the report it gives you.

## `funnel-queue.md` before

```markdown
# Funnel queue

| # | Build | Source | Status | Added | Notes |
|---|---|---|---|---|---|
| 1 | Meeting notes sorter | projects/notes-sorter/ | BUILT | 2026-10-20 | To do: store page, price |
| 2 | Invoice reminder bot | projects/invoice-bot/ | QUEUED | 2026-11-02 | |
| 3 | Lead intake form | projects/intake-form/ | QUEUED | 2026-11-09 | |
| 4 | Weekly report builder | projects/weekly-report/ | NOT-READY | 2026-11-15 | still testing |
```

## `funnel-queue.md` after

```markdown
| 2 | Invoice reminder bot | projects/invoice-bot/ | BUILT | 2026-11-02 | Built 2026-12-09. To do (needs your OK): 1. store page 2. price 3. payment setup 4. publish free guide 5. record lesson video |
```

Row 3 is untouched. It is next in line.

## The report

```
Processed: #2 Invoice reminder bot
Drafts made (in products/invoice-bot-kit/):
  free guide      lesson/diy/diy-guide.md
  lesson          lesson/LESSON.md
  kit             package-src/invoice-bot/ and dist/invoice-bot.zip
  marketing       marketing/ (carousel brief, captions)
Checks re-run: long dashes 0, real keys 0, zip unpacks, guide opens
Waiting for your OK: store page, price, payment setup, publishing, recording
Next in queue: #3 Lead intake form
```
