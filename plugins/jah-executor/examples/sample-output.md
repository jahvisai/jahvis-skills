# Sample output: jah-executor

The report jah-executor hands back after a three-step plan on a salon's `prices.md`.

## The plan it was given

```
1. In prices.md, change "Cut and style" from $60 to $65.
2. Add a line "Updated this month" at the bottom.
3. Run cat prices.md and show me the output.
```

## The report

```
Step 1: PASS. prices.md: "Cut and style" $60 -> $65.
Step 2: PASS. Added "Updated this month" as the last line.
Step 3: PASS. Output of cat prices.md:

  # Prices
  Cut and style ........ $65
  Color ................ $95
  Blow dry ............. $40
  Updated this month

Changed: prices.md (1 file).
Verification: no test command in CLAUDE.md; the plan's own check (step 3) ran and is shown above.
Outside the plan (not touched): "Blow dry" is listed twice in services.md.
```

## A stop instead of a guess

When the plan does not match the files, it stops:

```
STOPPED at step 1. prices.md has no "Cut and style" line. It has "Haircut and style" at $60.
Nothing was changed. Tell me if step 1 means "Haircut and style".
```
