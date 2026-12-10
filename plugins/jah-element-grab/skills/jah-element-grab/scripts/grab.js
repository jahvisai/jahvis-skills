// jah-element-grab :: in-page payload extractor
//
// Injected verbatim as the `function` argument of the chrome-devtools MCP
// `evaluate_script` tool. Everything below runs inside the page, returns one
// JSON-serializable object, and touches nothing on the page except a single
// scrollIntoView (so the element is inside the viewport when the screenshot
// is taken straight after).
//
// The two placeholders are substituted by scripts/element_grab.py:
//   __EG_SELECTOR__   the CSS selector of the target element
//   __EG_ALLSTYLES__  "true" to dump every computed property, else "false"
//
// Payload shape is documented in references/payload-contract.md.

() => {
  const TARGET_SELECTOR = "__EG_SELECTOR__";
  const ALL_STYLES = __EG_ALLSTYLES__;

  const BUDGET = {
    html: 65536,
    htmlAttrValue: 500,
    text: 400,
    nearbyEntries: 8,
    nearbyLength: 160,
    ancestors: 6,
    matchedRules: 40,
    ruleText: 900,
    selector: 700,
    classes: 500,
    reactFrames: 12,
  };

  // Mirrors GRAB_SAFE_ATTRIBUTE_NAMES in stablyai/orca. Anything not on this
  // list (and not aria-*) never leaves the page, because attributes are where
  // pages park tokens, ids and user data.
  const SAFE_ATTRS = new Set([
    "id", "class", "name", "type", "role", "href", "src", "alt", "title",
    "placeholder", "for", "action", "method", "value", "disabled", "checked",
    "target", "rel", "width", "height", "loading", "data-testid", "data-state",
    "data-slot", "data-variant", "data-size",
  ]);

  // Substring patterns that mark a value as credential-shaped. Deliberately
  // narrow: broad words like "code" or "state" match ordinary class names and
  // would gut extraction quality on normal pages.
  const SECRET_SUBSTRINGS = [
    "access_token", "auth_token", "api_key", "apikey", "client_secret",
    "oauth_state", "x-amz-", "session_id", "sessionid", "csrf", "secret",
    "password", "passwd", "private_key",
  ];
  const SECRET_SHAPES = [
    /\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{6,}/,
    /\bgh[pousr]_[A-Za-z0-9]{20,}/,
    /\bxox[baprs]-[A-Za-z0-9-]{10,}/,
    /\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/,
    /\bAKIA[0-9A-Z]{16}\b/,
    /-----BEGIN [A-Z ]*PRIVATE KEY-----/,
    /\bBearer\s+[A-Za-z0-9._~+/-]{20,}/i,
  ];

  const notes = [];
  const note = (n) => { if (!notes.includes(n)) notes.push(n); };

  const looksSecret = (value) => {
    if (typeof value !== "string" || !value) return false;
    const lower = value.toLowerCase();
    if (SECRET_SUBSTRINGS.some((p) => lower.includes(p))) return true;
    return SECRET_SHAPES.some((re) => re.test(value));
  };

  const clamp = (value, max) => {
    const str = typeof value === "string" ? value : "";
    return str.length <= max ? str : str.slice(0, max) + " ...[truncated]";
  };

  const scrub = (value, max) => {
    const str = clamp(value, max);
    if (!str) return str;
    if (looksSecret(str)) { note("redacted-secret-shaped-value"); return "[REDACTED]"; }
    return str;
  };

  // Strip query and fragment: that is where OAuth callbacks and signed URLs
  // carry their tokens.
  const safeUrl = (raw) => {
    if (typeof raw !== "string" || !raw) return "";
    try {
      const url = new URL(raw, document.baseURI);
      if (!["http:", "https:", "file:"].includes(url.protocol)) return "";
      if (url.search || url.hash) note("url-query-stripped");
      url.search = "";
      url.hash = "";
      return url.toString();
    } catch { return ""; }
  };

  const round = (n) => Math.round((Number(n) || 0) * 100) / 100;
  const rect = (r) => ({ x: round(r.x), y: round(r.y), width: round(r.width), height: round(r.height) });

  // A selector that gets you back to this exact node in a fresh session.
  const uniqueSelector = (el) => {
    if (!el || el.nodeType !== 1) return "";
    if (el.id && document.querySelectorAll(CSS.escape(el.id) ? "#" + CSS.escape(el.id) : "").length === 1) {
      return "#" + CSS.escape(el.id);
    }
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && node !== document.documentElement && parts.length < 8) {
      let part = node.tagName.toLowerCase();
      if (node.id) {
        parts.unshift("#" + CSS.escape(node.id));
        break;
      }
      const parent = node.parentElement;
      if (parent) {
        const sameTag = Array.from(parent.children).filter((c) => c.tagName === node.tagName);
        if (sameTag.length > 1) part += ":nth-of-type(" + (sameTag.indexOf(node) + 1) + ")";
      }
      parts.unshift(part);
      node = node.parentElement;
    }
    return clamp(parts.join(" > "), BUDGET.selector);
  };

  const el = document.querySelector(TARGET_SELECTOR);
  if (!el) {
    return { schema: "jah-element-grab/1", ok: false, error: "no element matched selector", selector: TARGET_SELECTOR };
  }
  const matchCount = document.querySelectorAll(TARGET_SELECTOR).length;
  if (matchCount > 1) note("selector-matched-" + matchCount + "-elements-took-first");

  // Put the element on screen so a viewport screenshot contains it.
  try { el.scrollIntoView({ block: "center", inline: "center", behavior: "instant" }); } catch { el.scrollIntoView(); }

  const view = el.getBoundingClientRect();
  const computed = getComputedStyle(el);
  const isFixed = computed.position === "fixed" || computed.position === "sticky";
  if (view.height > innerHeight || view.width > innerWidth) note("tall-element-viewport-shot-will-clip");
  if (view.width === 0 || view.height === 0) note("zero-area-element");

  // ---- attributes -------------------------------------------------------
  const attributes = {};
  for (const attr of Array.from(el.attributes)) {
    const name = attr.name.toLowerCase();
    if (!name.startsWith("aria-") && !SAFE_ATTRS.has(name)) continue;
    if (name === "href" || name === "src" || name === "action") {
      attributes[name] = safeUrl(attr.value);
    } else if (name === "class") {
      attributes[name] = scrub(attr.value, BUDGET.classes);
    } else {
      attributes[name] = scrub(attr.value, BUDGET.htmlAttrValue);
    }
  }
  // A filled password or token field must never reach disk.
  if (el.tagName === "INPUT" && ["password", "hidden"].includes((el.getAttribute("type") || "").toLowerCase())) {
    attributes.value = "[REDACTED]";
    note("input-value-redacted");
  }

  // ---- html -------------------------------------------------------------
  let html = el.outerHTML || "";
  let htmlTruncated = false;
  if (html.length > BUDGET.html) { html = html.slice(0, BUDGET.html); htmlTruncated = true; note("html-truncated"); }
  // Redact credential-shaped runs inside the markup itself (inline scripts,
  // data attributes, prefilled values) without dropping the structure.
  for (const re of SECRET_SHAPES) {
    const global = new RegExp(re.source, re.flags.includes("g") ? re.flags : re.flags + "g");
    if (global.test(html)) { note("redacted-secret-shaped-value"); html = html.replace(global, "[REDACTED]"); }
  }

  // ---- computed styles --------------------------------------------------
  const CURATED = [
    "display", "position", "top", "right", "bottom", "left", "float", "clear",
    "box-sizing", "width", "height", "min-width", "min-height", "max-width", "max-height",
    "margin-top", "margin-right", "margin-bottom", "margin-left",
    "padding-top", "padding-right", "padding-bottom", "padding-left",
    "flex-direction", "flex-wrap", "flex-grow", "flex-shrink", "flex-basis",
    "justify-content", "align-items", "align-self", "align-content", "gap", "order",
    "grid-template-columns", "grid-template-rows", "grid-column", "grid-row", "grid-auto-flow",
    "color", "background-color", "background-image", "background-size", "background-position",
    "border-top-width", "border-right-width", "border-bottom-width", "border-left-width",
    "border-style", "border-color", "border-radius", "outline", "box-shadow",
    "font-family", "font-size", "font-weight", "font-style", "line-height",
    "letter-spacing", "text-align", "text-transform", "text-decoration-line",
    "text-overflow", "white-space", "word-break", "vertical-align",
    "opacity", "visibility", "overflow-x", "overflow-y", "z-index",
    "transform", "transition", "animation", "cursor", "pointer-events",
    "aspect-ratio", "object-fit", "filter", "backdrop-filter", "mix-blend-mode",
    "isolation", "content-visibility", "user-select",
  ];
  const styles = {};
  if (ALL_STYLES) {
    for (let i = 0; i < computed.length; i++) {
      const prop = computed.item(i);
      styles[prop] = clamp(computed.getPropertyValue(prop), 400);
    }
  } else {
    for (const prop of CURATED) {
      const value = computed.getPropertyValue(prop);
      if (value !== "" && value !== undefined) styles[prop] = clamp(value, 400);
    }
  }
  // Custom properties in scope are how a token system actually themes a
  // component. A framework like Tailwind v4 puts its whole theme on :root, so
  // the raw list is hundreds of entries of noise. Collect them all here and
  // narrow to the ones this element genuinely uses further down, once the
  // authored rules are known.
  const rawCustomProps = {};
  try {
    for (let i = 0; i < computed.length; i++) {
      const prop = computed.item(i);
      if (prop.startsWith("--")) rawCustomProps[prop] = clamp(computed.getPropertyValue(prop).trim(), 200);
    }
  } catch { note("custom-properties-unavailable"); }

  // ---- authored rules that match ---------------------------------------
  const matchedRules = [];
  const walkRules = (ruleList, origin, condition) => {
    for (const rule of Array.from(ruleList || [])) {
      if (matchedRules.length >= BUDGET.matchedRules) return;
      const nested = rule.cssRules || (rule.styleSheet && rule.styleSheet.cssRules);
      if (rule.selectorText) {
        let hit = false;
        try { hit = el.matches(rule.selectorText); } catch { hit = false; }
        // A rule that declares nothing but custom properties is a token dump,
        // not styling. Tailwind v4 ships one of these on the universal
        // selector and it would otherwise swallow the whole rule budget.
        if (hit && rule.style && rule.style.length) {
          let onlyVars = true;
          for (let i = 0; i < rule.style.length; i++) {
            if (!rule.style.item(i).startsWith("--")) { onlyVars = false; break; }
          }
          if (onlyVars) { hit = false; note("skipped-custom-property-only-rules"); }
        }
        if (hit) {
          matchedRules.push({
            selector: clamp(rule.selectorText, 300),
            condition: condition || null,
            origin,
            css: clamp(rule.cssText, BUDGET.ruleText),
          });
        }
      }
      if (nested) {
        const cond = rule.conditionText
          ? clamp((rule.constructor && rule.constructor.name === "CSSMediaRule" ? "@media " : "@") + rule.conditionText, 160)
          : condition;
        walkRules(nested, origin, cond);
      }
    }
  };
  for (const sheet of Array.from(document.styleSheets)) {
    let rules = null;
    try { rules = sheet.cssRules; } catch { note("stylesheet-unreadable-cross-origin"); continue; }
    walkRules(rules, sheet.href ? safeUrl(sheet.href) : "inline", null);
  }
  if (el.getAttribute && el.getAttribute("style")) {
    matchedRules.unshift({ selector: "(inline style attribute)", condition: null, origin: "inline", css: scrub(el.getAttribute("style"), BUDGET.ruleText) });
  }

  // ---- narrow custom properties to the ones in play ---------------------
  // Kept if the element's own authored rules reference them by name, or if
  // their value is exactly what one of its computed properties resolved to.
  const customProps = {};
  const ruleBlob = matchedRules.map((r) => r.css).join(" ");
  const styleValues = new Set(Object.values(styles));
  // Matching a token by its VALUE only means something when the value is
  // distinctive. Half the framework's internal flags are "0" or "none", and
  // they collide with a real computed value by pure coincidence.
  const TRIVIAL = new Set(["0", "1", "none", "normal", "auto", "solid", "0px", "initial",
    "0s", "rgba(0, 0, 0, 0)", "start", "visible", "hidden", "block", "inline", "100%"]);
  const distinctive = (value) => value.length >= 5 && !TRIVIAL.has(value);
  const rawCount = Object.keys(rawCustomProps).length;
  for (const [prop, value] of Object.entries(rawCustomProps)) {
    const referenced = ruleBlob.includes("var(" + prop);
    if (referenced || (value && distinctive(value) && styleValues.has(value))) customProps[prop] = value;
  }
  const keptCount = Object.keys(customProps).length;
  if (rawCount > keptCount) {
    note("custom-properties-narrowed-" + keptCount + "-of-" + rawCount + "-in-scope");
  }

  // ---- ancestors --------------------------------------------------------
  const ancestors = [];
  let parent = el.parentElement;
  while (parent && ancestors.length < BUDGET.ancestors && parent !== document.documentElement) {
    const pc = getComputedStyle(parent);
    ancestors.push({
      selector: uniqueSelector(parent),
      tag: parent.tagName.toLowerCase(),
      classes: scrub(parent.getAttribute("class") || "", 200),
      display: pc.display,
      position: pc.position,
      flex: pc.display.includes("flex") ? pc.flexDirection + " / " + pc.justifyContent + " / " + pc.alignItems : null,
      grid: pc.display.includes("grid") ? pc.gridTemplateColumns : null,
      overflow: pc.overflowX + " " + pc.overflowY,
      rect: rect(parent.getBoundingClientRect()),
    });
    parent = parent.parentElement;
  }

  // ---- nearby text ------------------------------------------------------
  const nearby = [];
  const sibs = el.parentElement ? Array.from(el.parentElement.children) : [];
  for (const sib of sibs) {
    if (sib === el || nearby.length >= BUDGET.nearbyEntries) continue;
    const text = (sib.textContent || "").trim().replace(/\s+/g, " ");
    if (text) nearby.push(scrub(sib.tagName.toLowerCase() + ": " + text, BUDGET.nearbyLength));
  }

  // ---- react component trace (best effort) ------------------------------
  // Framework plumbing that sits between every element and its real component.
  // Reporting it as "the component that renders this" sends the next session
  // hunting through node_modules.
  // Wrappers never render the element you clicked; they surround it. Reporting
  // one as "the component" sends the next session into node_modules.
  const FRAMEWORK_FIBERS = /Boundary|Router|Provider|Context|Ctx$|^__|^Render|^SegmentViewNode$|^Root$|^Client(Page|Segment)Root$|^DevOverlay|^HotReload|^ReactDevOverlay|^AppDevOverlay|^ServerRoot$|^MetadataTree$|^NonIndex$|ScrollAndFocusHandler|ScrollAndMaybeFocusHandler|^Clerk/;

  const react = { components: [], frameworkOnly: false, sourceFile: null, note: null };
  try {
    const fiberKey = Object.keys(el).find((k) => k.startsWith("__reactFiber$") || k.startsWith("__reactInternalInstance$"));
    if (!fiberKey) {
      react.note = "no react fiber on this node (not a react app, or a production build)";
    } else {
      let fiber = el[fiberKey];
      let hops = 0;
      let sawFramework = false;
      while (fiber && react.components.length < BUDGET.reactFrames && hops < 60) {
        const type = fiber.type || fiber.elementType;
        const name = typeof type === "function" ? (type.displayName || type.name) : (type && type.displayName) || null;
        if (name && FRAMEWORK_FIBERS.test(name)) sawFramework = true;
        else if (name && !react.components.includes(name)) react.components.push(clamp(name, 80));
        const src = fiber._debugSource || (fiber._debugInfo && fiber._debugInfo.source);
        if (src && src.fileName && !react.sourceFile) {
          react.sourceFile = clamp(src.fileName + (src.lineNumber ? ":" + src.lineNumber : ""), 500);
        }
        fiber = fiber.return;
        hops++;
      }
      if (!react.components.length) {
        react.frameworkOnly = sawFramework;
        react.note = sawFramework
          ? "only framework fibers above this node: it is server rendered, so search the route's own file rather than a client component"
          : "no named component fibers found above this node";
      } else if (!react.sourceFile) {
        react.note = "component names only; react 19 dropped _debugSource so there is no file path to report";
      }
    }
  } catch (e) { react.note = "fiber walk failed: " + clamp(String(e && e.message), 120); }

  const a11y = {
    role: el.getAttribute("role") || el.computedRole || null,
    accessibleName: scrub(el.getAttribute("aria-label") || el.getAttribute("title") || (el.textContent || "").trim().replace(/\s+/g, " "), 160),
    ariaLabel: el.getAttribute("aria-label") || null,
    ariaLabelledBy: el.getAttribute("aria-labelledby") || null,
  };

  return {
    schema: "jah-element-grab/1",
    ok: true,
    page: {
      url: safeUrl(location.href),
      title: scrub(document.title, 200),
      viewportWidth: innerWidth,
      viewportHeight: innerHeight,
      documentWidth: Math.max(document.documentElement.scrollWidth, document.body ? document.body.scrollWidth : 0),
      documentHeight: Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0),
      scrollX: round(scrollX),
      scrollY: round(scrollY),
      devicePixelRatio: devicePixelRatio,
      capturedAt: new Date().toISOString(),
    },
    target: {
      requestedSelector: clamp(TARGET_SELECTOR, BUDGET.selector),
      uniqueSelector: uniqueSelector(el),
      matchCount,
      tagName: el.tagName.toLowerCase(),
      id: el.id || null,
      classes: scrub(el.getAttribute("class") || "", BUDGET.classes),
      attributes,
      text: scrub((el.textContent || "").trim().replace(/\s+/g, " "), BUDGET.text),
      html,
      htmlTruncated,
      accessibility: a11y,
      isFixed,
      rectViewport: rect(view),
      rectPage: rect({ x: view.x + scrollX, y: view.y + scrollY, width: view.width, height: view.height }),
    },
    styles,
    customProperties: customProps,
    matchedRules,
    ancestors,
    nearby,
    react,
    notes,
  };
}
