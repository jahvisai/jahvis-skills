# Attribution

`jah-diagram` is a fork of **[cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design)** v2.1, MIT licensed, Copyright (c) 2025 Cathryn Lavery. Verified against the upstream `LICENSE` file on 2026-08-11. MIT permits commercial use, modification, and redistribution; the upstream copyright notice is preserved below.

```
MIT License

Copyright (c) 2025 Cathryn Lavery

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## What is upstream, what is ours

**Upstream text, adapted only where paths, colors or fonts required it:**

- `references/type-*.md` (27 files), `references/primitive-*.md` (4 files)
- `references/export.md`, `references/import-drawio.md`, `references/output-spec.md`
- `scripts/drawio_extract.py`, `scripts/build-icons.py`, `scripts/verify-drawio-import.py`
- `scripts/vendor/icons/` (87 SVGs)
- `assets/example-*.html`, re-colored to the default skin

**Written for this fork (JAHVIS AI):**

- `SKILL.md` (rewritten: onboarding gate removed, one default skin, palette and typography sections rewritten)
- `references/style-guide.md` (neutral default skin the user can edit)
- the palette and font changes in `scripts/lint-skin.py`
- `assets/template*.html` (re-colored)

Long dashes in the upstream prose were changed to plain hyphens. No other wording was changed for that reason.

## Bundled icons

Documented upstream in `THIRD_PARTY_LICENSES.md` and carried forward unchanged. All four sources permit commercial use and modification.

| Source | License | Upstream |
|---|---|---|
| Tabler Icons | MIT | https://github.com/tabler/tabler-icons |
| Simple Icons | CC0 1.0 | https://github.com/simple-icons/simple-icons |
| log-z/logos | MIT | https://github.com/log-z/logos |
| Devicon | MIT | https://github.com/devicons/devicon |

One-off sourced icons in `scripts/vendor/icons/url/`: SAS from Wikimedia Commons (public domain) and Stata from the IcePanel technology icon collection.

**Trademarks.** Brand logos remain the trademarks of their respective owners. Their inclusion is for documentation and illustrative use only and does not imply endorsement, sponsorship, or affiliation.

## Fonts

Instrument Serif, Caveat, Inter, and JetBrains Mono are the default families and are loaded from Google Fonts at render time (Instrument Serif and Caveat are OFL, Inter is OFL, JetBrains Mono is OFL). For deterministic rendering, download the fonts and point `@font-face` rules at your local copies.

## Upstream sync

This is a one-time fork of upstream v2.1, taken on 2026-08-11. There is no live link. To pull upstream improvements, clone [cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design), compare its `references/type-*.md` files with these, and port changes by hand. Do not re-copy `SKILL.md`, `style-guide.md`, or `assets/template*.html`, since those carry this fork's changes.
