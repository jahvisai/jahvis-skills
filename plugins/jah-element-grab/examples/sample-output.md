# Sample output: jah-element-grab

A real capture of a "Back to dashboard" button on a small test page, at 1280 x 800.

## The capture folder

`.element-grabs/back-button/`:

| File | What it is |
|---|---|
| `PROMPT.md` | The paste-ready prompt block (below). The deliverable. |
| `element.png` | Screenshot cropped to the element. |
| `element-context.png` | The element with some space around it. |
| `page.png` | The whole viewport. |
| `element.html` | The full markup. |
| `computed.css` / `computed.json` | The style the browser resolved, grouped and raw. |
| `box.json` | Size and position, for comparing after a fix. |
| `meta.json` | Ancestors, matched CSS rules, React component trace. |
| `payload.json` | Everything as captured. |

`element-context.png` from this capture:

![The captured button with its surroundings](../assets/element-context.png)

## `PROMPT.md`

````markdown
# Element capture: back button

Paste this whole block into a Claude Code session opened at `~/code/booking-site`. Everything needed is inline; the files referenced are on disk if you want more.

## What I want changed

Make this button match the outline style of the secondary buttons.

## The element

- Page: `http://localhost:3477/book` (Book a call)
- Selector: `body > div > button`
- Requested as: the button that goes back to the dashboard
- Tag / role / name: `button` / no explicit role / Back to dashboard
- Classes: `cta`
- Box: 161.09 x 37 CSS px at (80, 166) in a 1280x800 viewport
- React: no app component in the client tree
note: no react fiber on this node (not a react app, or a production build)

## Screenshots (Read these files, they are the visual truth)

- Just the element: `.element-grabs/back-button/element.png`
- With surrounding context: `.element-grabs/back-button/element-context.png`
- Whole page: `.element-grabs/back-button/page.png`
- Capture basis: viewport screenshot 1280x800px, scale 1.00x vs CSS pixels

## Markup

```html
<button class="cta">Back to dashboard</button>
```

## Computed style (what the browser actually resolved)

```css
element {
  /* box model */
  display: inline-block;
  box-sizing: border-box;
  width: 161.094px;
  height: 37px;
  margin-top: 4px;
  padding-top: 10px;
  padding-right: 18px;
  padding-bottom: 10px;
  padding-left: 18px;
  /* typography */
  font-family: Arial;
  font-size: 15px;
  font-weight: 400;
  text-align: center;
  /* colour and paint */
  color: rgb(255, 255, 255);
  background-color: rgb(37, 99, 235);
  /* border and shadow */
  border-radius: 10px;
  /* motion and interaction */
  cursor: default;
}
```

## Design tokens this element actually uses

```css
--brand: #2563eb;
--radius: 10px;
```

## Authored CSS rules that match this element

```css
/* inline */
.cta { background: var(--brand); color: rgb(255, 255, 255); border: 0px; border-radius: var(--radius); padding: 10px 18px; font-size: 15px; margin-top: 4px; }
```

## Layout context (ancestor chain, nearest first)

1. <div> body > div
   display:block position:static
   class: card
2. <body> body
   display:block position:static

## Siblings on the page

- h1: Book a free strategy call
- p: Pick a time that works for you. Calls last 20 minutes.

## How to act on this

1. Find the source that renders it. Search the repo for the accessible name, then for the distinctive class names above, then for the React component names if any were captured.
2. Confirm you have the right file by matching the markup shape, not just one class name.
3. Make the change at the narrowest level that fixes it: the component, then its variant, then a design token. Do not edit a global stylesheet to fix one element.
4. If the fix touches a shared component or token, say which other places it changes before you make it.
5. Verify by re-rendering the page and re-grabbing the same selector, then compare boxes and computed values against `box.json` and `computed.json` in the capture folder.

## Capture files

- Folder: `.element-grabs/back-button`
- `element.html` full markup, `computed.css` grouped computed style, `computed.json` raw map, `box.json` geometry, `meta.json` ancestors plus matched rules plus React trace, `payload.json` everything as captured.
````
