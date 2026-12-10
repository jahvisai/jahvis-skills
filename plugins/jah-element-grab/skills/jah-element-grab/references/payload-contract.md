# jah-element-grab payload contract

What `window.__EG_GRAB(selector, allStyles)` returns, field by field, and why each field
is there. Read this when extending the extractor or when a consumer needs to rely on a
field. Schema string: `jah-element-grab/1`.

Everything is JSON-serializable: `evaluate_script` returns JSON, so no DOM nodes, no
functions, no cycles.

## Top level

| Field | Type | Notes |
|---|---|---|
| `schema` | string | `jah-element-grab/1`. Bump on a breaking change. |
| `ok` | boolean | `false` plus `error` and `selector` when nothing matched. |
| `page` | object | Page-level context at capture time. |
| `target` | object | The element. |
| `styles` | object | Computed properties, curated by default. |
| `customProperties` | object | Custom properties this element actually uses. |
| `matchedRules` | array | Authored CSS rules that match, nearest thing to "why". |
| `ancestors` | array | Up to 6 parents with their layout roles. |
| `nearby` | array | Sibling text previews, up to 8. |
| `react` | object | Component trace when the page is React and in dev. |
| `notes` | array | Everything the capture wants the consumer to know. |

## `page`

`url` (query and fragment stripped), `title`, `viewportWidth`, `viewportHeight`,
`documentWidth`, `documentHeight`, `scrollX`, `scrollY`, `devicePixelRatio`, `capturedAt`.

`viewportWidth` and `documentWidth` are the crop basis: the host script computes the
screenshot scale as `png_width / viewportWidth` (viewport shot) or
`png_width / documentWidth` (full-page shot) rather than trusting `devicePixelRatio`,
because the headless browser's scale factor and the display's need not agree.

## `target`

| Field | Notes |
|---|---|
| `requestedSelector` | What was asked for. |
| `uniqueSelector` | A selector that resolves to this exact node in a fresh session. Prefer it. |
| `matchCount` | More than 1 means the request was ambiguous and the first was taken. |
| `tagName`, `id`, `classes` | |
| `attributes` | Allowlist plus every `aria-*`. See the safety model below. |
| `text` | Trimmed, whitespace collapsed, 400 chars. |
| `html` | `outerHTML`, up to 64 KB, credential-shaped runs replaced. |
| `htmlTruncated` | True when the budget clipped it. |
| `accessibility` | `role`, `accessibleName`, `ariaLabel`, `ariaLabelledBy`. |
| `isFixed` | `position: fixed` or `sticky`. Such an element sits at its viewport position in a full-page screenshot, so crop it from a viewport shot. |
| `rectViewport` | Box relative to the viewport, after `scrollIntoView`. Crop basis for a viewport shot. |
| `rectPage` | Box relative to the document. Crop basis for a full-page shot. |

The extractor calls `scrollIntoView({block: "center"})` before measuring. That is its only
effect on the page, and it is what makes the screenshot in the next step contain the
element. Nothing is highlighted, injected, or restyled.

## `styles`

Default: a curated list of about 90 properties that matter for restyling, grouped by the
host script into box model, position, flex and grid, typography, colour and paint, border
and shadow, motion and interaction. Pass `allStyles = true` for every computed property
(roughly 340, mostly noise, useful when diffing after a change).

Computed style says what the browser resolved, never what the source asked for. For the
latter, read `matchedRules`.

## `customProperties`

Filtered, not raw. A framework like Tailwind v4 declares its whole theme on `:root`, so
the in-scope list is in the hundreds. A property is kept only when:

- a rule in `matchedRules` references it as `var(--name)`, or
- its value is **distinctive** (5 or more characters, not one of `0`, `1`, `none`,
  `normal`, `auto`, `solid`, `0px`, `initial`, `0s`, `rgba(0, 0, 0, 0)`, `start`,
  `visible`, `hidden`, `block`, `inline`, `100%`) and exactly equals one of this element's
  computed values.

Without the distinctiveness test, every internal flag whose value happens to be `0`
collides with a real computed value and comes back as a "token in play". With it, a
typical Tailwind element reports 4 to 8 genuine tokens. The `notes` array records the
narrowing as `custom-properties-narrowed-K-of-N-in-scope`.

## `matchedRules`

Walks `document.styleSheets`, recursing into `@media`, `@supports` and `@layer` blocks,
and keeps rules where `el.matches(rule.selectorText)`. Each entry: `selector`, `condition`
(the enclosing at-rule, if any), `origin` (stylesheet URL or `inline`), `css` (up to 900
chars). An inline `style` attribute is unshifted to the front as `(inline style attribute)`.

Two filters:

- A cross-origin stylesheet throws on `.cssRules`. That is caught per sheet, the walk
  continues, and `stylesheet-unreadable-cross-origin` lands in `notes`.
- A rule whose declarations are **all** custom properties is skipped as a token dump, not
  styling, and `skipped-custom-property-only-rules` lands in `notes`.

Rules are in stylesheet order, not specificity order. Later usually wins, but do not rely
on that: `computed` is the ground truth for what the element ended up with.

## `ancestors`

Up to 6, nearest first, stopping before `<html>`. Each: `selector`, `tag`, `classes`,
`display`, `position`, `flex` (direction / justify / align, when the parent is flex),
`grid` (template columns, when grid), `overflow`, `rect`.

This is the field that answers "why is it centred", "why is it clipped", "why is it
stretched". A capture without it sends the next session guessing at layout.

## `react`

Best effort, dev builds only. Finds the `__reactFiber$*` key on the node and walks
`fiber.return`.

- `components`: named component fibers, nearest first, framework plumbing removed.
- `frameworkOnly`: true when every fiber above the node was plumbing, which means the
  element is server rendered and the search should start at the route file.
- `sourceFile`: `fileName:lineNumber` when React exposes `_debugSource`. React 19 removed
  it, so on a current Next.js app this is `null` and `note` says why.

Boundaries, routers, providers and contexts are filtered out. They wrap the element; they
never render it, and reporting one sends the next session into `node_modules`.

## Safety model

Mirrors stablyai/orca's, on both sides of the boundary: the page filters, and the host
script filters again before anything reaches disk. The page could be hostile or simply
broken, so nothing is trusted once.

**Attributes**: allowlist only (`id`, `class`, `name`, `type`, `role`, `href`, `src`,
`alt`, `title`, `placeholder`, `for`, `action`, `method`, `value`, `disabled`, `checked`,
`target`, `rel`, `width`, `height`, `loading`, `data-testid`, `data-state`, `data-slot`,
`data-variant`, `data-size`) plus every `aria-*`. Attributes are where pages park tokens
and user data, so anything unlisted never leaves the page.

**URLs**: `href`, `src` and `action` are parsed, restricted to `http`, `https` and `file`,
and stripped of query and fragment. That is where OAuth callbacks and signed URLs carry
their tokens. Stripping is recorded as `url-query-stripped`.

**Credential shapes**: substrings (`access_token`, `api_key`, `client_secret`, `csrf`,
`password`, and similar) and patterns (Stripe and Clerk style keys, GitHub tokens, Slack
tokens, JWTs, AWS access key ids, private key blocks, bearer headers). Matches are replaced
with `[REDACTED]` and only the pattern **name** is ever reported. The value is never
printed, logged, or written.

**Input values**: a `password` or `hidden` input's value is redacted outright.

**Budgets**: every string and array is clamped (html 64 KB, text 400, selector 700, classes
500, matched rules 40 at 900 chars, ancestors 6, nearby 8 at 160). A page cannot make a
capture unbounded.

None of this is a substitute for looking at the page first. Do not capture a page that is
showing a credential.

## `notes`

Free-form strings the consumer should surface. Current values:

`redacted-secret-shaped-value`, `url-query-stripped`, `html-truncated`,
`input-value-redacted`, `zero-area-element`, `tall-element-viewport-shot-will-clip`,
`selector-matched-N-elements-took-first`, `stylesheet-unreadable-cross-origin`,
`skipped-custom-property-only-rules`, `custom-properties-narrowed-K-of-N-in-scope`,
`custom-properties-unavailable`.

## The find payload

`window.__EG_FIND(query)` returns `jah-element-grab/find/1`: the `query`, how it was
`parsed` (content tokens, quoted phrase, element kinds, position hints), how many elements
were `scanned`, and up to 8 `candidates`, each with `score`, `selector`, `tag`, `role`,
`id`, `classes`, `text`, `rect` and a human-readable `why`.

Scoring, highest first: a quoted phrase found in the text (+30), content words in the
visible text (+9 whole word, +4 substring), words in the accessible name or id or testid
(+7), the requested kind of element (+14, with -6 when a kind was asked for and this is not
one), words in class names (+3), plus small adjustments for how tightly the element wraps
the matched text, for being a leaf, and for position hints like top, bottom, biggest.
Candidates that contain a better-scoring candidate are dropped, so a query about a button
does not resolve to the section around it.

The scorer narrows to a shortlist. **A human or the calling session picks.** The choice is
recorded in the capture's `meta.json` as `resolvedFrom`, so any capture can be audited back
to the words that produced it.
