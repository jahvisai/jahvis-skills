// jah-element-grab :: in-page candidate resolver for plain-English targets
//
// Injected verbatim as the `function` argument of the chrome-devtools MCP
// `evaluate_script` tool. Scores every visible element against a natural
// language description and returns a ranked shortlist. It does NOT decide:
// the calling session reads the shortlist and picks, so the choice is always
// visible and always attributable.
//
// Placeholder substituted by scripts/element_grab.py:
//   __EG_QUERY__   the plain-English description, JSON-escaped

() => {
  const QUERY = "__EG_QUERY__";

  const MAX_NODES = 6000;
  const TOP_N = 8;

  const STOPWORDS = new Set([
    "the", "a", "an", "of", "on", "in", "at", "to", "for", "with", "that",
    "this", "is", "it", "its", "and", "or", "my", "our", "please", "element",
    "thing", "one", "some", "there", "which", "shows", "showing", "says",
  ]);

  // Words that name a kind of element, mapped to how to recognise one.
  const KINDS = [
    { words: ["button", "btn", "cta"], test: (el, r) => el.tagName === "BUTTON" || r === "button" || (el.tagName === "A" && /btn|button/i.test(el.className || "")) || (el.tagName === "INPUT" && ["submit", "button"].includes(el.type)) },
    { words: ["link", "anchor", "href"], test: (el, r) => el.tagName === "A" || r === "link" },
    { words: ["heading", "headline", "title", "header"], test: (el, r) => /^H[1-6]$/.test(el.tagName) || r === "heading" },
    { words: ["input", "field", "textbox", "textarea", "box"], test: (el, r) => ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) || ["textbox", "combobox", "searchbox"].includes(r) },
    { words: ["image", "img", "picture", "photo", "logo"], test: (el, r) => ["IMG", "SVG", "PICTURE"].includes(el.tagName) || r === "img" || /logo/i.test(el.className || "") },
    { words: ["icon", "glyph"], test: (el) => el.tagName === "SVG" || /icon/i.test(el.className || "") },
    { words: ["card", "panel", "tile"], test: (el) => /card|panel|tile/i.test(el.className || "") },
    { words: ["nav", "navigation", "menu", "sidebar"], test: (el, r) => ["NAV", "ASIDE"].includes(el.tagName) || ["navigation", "menu"].includes(r) || /nav|sidebar|menu/i.test(el.className || "") },
    { words: ["list"], test: (el, r) => ["UL", "OL"].includes(el.tagName) || r === "list" },
    { words: ["row", "item", "cell"], test: (el, r) => ["LI", "TR", "TD"].includes(el.tagName) || ["listitem", "row", "cell"].includes(r) },
    { words: ["table"], test: (el, r) => el.tagName === "TABLE" || r === "table" },
    { words: ["form"], test: (el, r) => el.tagName === "FORM" || r === "form" },
    { words: ["badge", "pill", "chip", "tag", "label"], test: (el) => /badge|pill|chip|tag|label/i.test(el.className || "") || el.tagName === "LABEL" },
    { words: ["footer"], test: (el, r) => el.tagName === "FOOTER" || r === "contentinfo" || /footer/i.test(el.className || "") },
    { words: ["paragraph", "text", "copy", "caption", "subtitle"], test: (el) => ["P", "SPAN", "SMALL"].includes(el.tagName) },
    { words: ["dialog", "modal", "popover", "dropdown", "tooltip"], test: (el, r) => ["dialog", "tooltip", "menu"].includes(r) || /modal|dialog|popover|dropdown|tooltip/i.test(el.className || "") },
  ];

  // Words that bias by geometry rather than identity.
  const POSITION_WORDS = ["top", "bottom", "left", "right", "first", "last", "big", "biggest", "large", "largest", "small", "smallest", "centre", "center"];

  const rawTokens = QUERY.toLowerCase().match(/[a-z0-9]+/g) || [];
  const positionHints = rawTokens.filter((t) => POSITION_WORDS.includes(t));
  const kindHits = KINDS.filter((k) => k.words.some((w) => rawTokens.includes(w)));
  const kindWords = new Set(kindHits.flatMap((k) => k.words));
  // Content tokens: what the element should SAY or be NAMED, with the
  // structural and positional vocabulary removed.
  const tokens = rawTokens.filter((t) => !STOPWORDS.has(t) && !POSITION_WORDS.includes(t) && !kindWords.has(t) && t.length > 1);
  // A quoted "..." run in the query is treated as exact text to match.
  const quoted = (QUERY.match(/["'“‘]([^"'”’]{2,80})["'”’]/) || [])[1] || null;

  const round = (n) => Math.round((Number(n) || 0) * 100) / 100;
  const rect = (r) => ({ x: round(r.x), y: round(r.y), width: round(r.width), height: round(r.height) });

  const uniqueSelector = (el) => {
    if (!el || el.nodeType !== 1) return "";
    if (el.id) {
      const esc = "#" + CSS.escape(el.id);
      try { if (document.querySelectorAll(esc).length === 1) return esc; } catch { /* fall through */ }
    }
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && node !== document.documentElement && parts.length < 8) {
      let part = node.tagName.toLowerCase();
      if (node.id) { parts.unshift("#" + CSS.escape(node.id)); break; }
      const parent = node.parentElement;
      if (parent) {
        const sameTag = Array.from(parent.children).filter((c) => c.tagName === node.tagName);
        if (sameTag.length > 1) part += ":nth-of-type(" + (sameTag.indexOf(node) + 1) + ")";
      }
      parts.unshift(part);
      node = node.parentElement;
    }
    return parts.join(" > ");
  };

  const all = Array.from(document.body ? document.body.querySelectorAll("*") : []).slice(0, MAX_NODES);
  const vw = innerWidth, vh = innerHeight;
  const docH = Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 1);
  const scored = [];

  for (const el of all) {
    const tag = el.tagName;
    if (["SCRIPT", "STYLE", "META", "LINK", "NOSCRIPT", "TEMPLATE", "HEAD", "TITLE"].includes(tag)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none" || Number(cs.opacity) === 0) continue;

    const role = (el.getAttribute("role") || "").toLowerCase();
    const ownText = (el.textContent || "").trim().replace(/\s+/g, " ");
    const shortText = ownText.length <= 240 ? ownText.toLowerCase() : "";
    const label = [
      el.getAttribute("aria-label"), el.getAttribute("title"), el.getAttribute("alt"),
      el.getAttribute("placeholder"), el.getAttribute("name"), el.getAttribute("data-testid"),
      el.id,
    ].filter(Boolean).join(" ").toLowerCase();
    const classes = ((typeof el.className === "string" ? el.className : el.getAttribute("class")) || "").toLowerCase();

    let score = 0;
    const why = [];

    // 1. exact quoted text is the strongest possible signal
    if (quoted && shortText.includes(quoted.toLowerCase())) { score += 30; why.push('text contains "' + quoted + '"'); }

    // 2. content tokens in visible text
    let textHits = 0;
    for (const t of tokens) {
      if (!shortText) break;
      if (new RegExp("\\b" + t + "\\b").test(shortText)) { score += 9; textHits++; }
      else if (shortText.includes(t)) { score += 4; textHits++; }
    }
    if (textHits) why.push(textHits + "/" + tokens.length + " words in its text");

    // 3. content tokens in accessible name / id / testid
    let labelHits = 0;
    for (const t of tokens) {
      if (label.includes(t)) { score += 7; labelHits++; }
    }
    if (labelHits) why.push(labelHits + " in aria/id/testid");

    // 4. content tokens in class names (weak: utility classes are noisy)
    let classHits = 0;
    for (const t of tokens) if (classes.includes(t)) { score += 3; classHits++; }
    if (classHits) why.push(classHits + " in class names");

    // 5. the kind of element asked for
    if (kindHits.length) {
      const kindMatch = kindHits.some((k) => { try { return k.test(el, role); } catch { return false; } });
      if (kindMatch) { score += 14; why.push("is a " + kindHits[0].words[0]); }
      else score -= 6;
    }

    if (score <= 0) continue;

    // 6. prefer the tightest element that carries the match, so a query about
    //    a button resolves to the button and not to the section wrapping it.
    const area = r.width * r.height;
    const textRatio = shortText && ownText.length ? Math.min(1, (quoted ? quoted.length : tokens.join("").length) / ownText.length) : 0;
    score += textRatio * 6;
    if (area > vw * vh * 0.6) score -= 8;
    if (el.children.length === 0) score += 2;

    // 7. geometry hints
    const pageY = r.y + scrollY, pageX = r.x + scrollX;
    for (const hint of positionHints) {
      if (hint === "top" || hint === "first") score += (1 - Math.min(1, pageY / docH)) * 6;
      if (hint === "bottom" || hint === "last") score += Math.min(1, pageY / docH) * 6;
      if (hint === "left") score += (1 - Math.min(1, pageX / Math.max(1, vw))) * 4;
      if (hint === "right") score += Math.min(1, pageX / Math.max(1, vw)) * 4;
      if (["big", "biggest", "large", "largest"].includes(hint)) score += Math.min(1, area / (vw * vh)) * 6;
      if (["small", "smallest"].includes(hint)) score += (1 - Math.min(1, area / (vw * vh))) * 4;
    }

    scored.push({
      score: round(score),
      selector: uniqueSelector(el),
      tag: tag.toLowerCase(),
      role: role || null,
      id: el.id || null,
      classes: classes.slice(0, 120),
      text: ownText.slice(0, 90),
      rect: rect(r),
      why: why.join("; ") || "weak match",
    });
  }

  scored.sort((a, b) => b.score - a.score);

  // Drop ancestors of a better-scoring candidate: they describe the same hit
  // one box too wide, and they crowd out genuinely different alternatives.
  const kept = [];
  for (const cand of scored) {
    if (kept.length >= TOP_N) break;
    let node = null;
    try { node = document.querySelector(cand.selector); } catch { node = null; }
    const swallowsBetter = node && kept.some((k) => {
      let other = null;
      try { other = document.querySelector(k.selector); } catch { other = null; }
      return other && node.contains(other);
    });
    if (swallowsBetter) continue;
    kept.push(cand);
  }

  return {
    schema: "jah-element-grab/find/1",
    ok: kept.length > 0,
    query: QUERY,
    parsed: { contentTokens: tokens, quoted, kinds: kindHits.map((k) => k.words[0]), positionHints },
    scanned: all.length,
    candidates: kept,
  };
}
