# 21st.dev components: links, install, licence check

21st.dev is a place where people share React components. We do NOT bundle any of their code. Our own section components in `components.md` already cover every section below. Use a 21st.dev component only when you want a look we do not have, and only in a React or Next.js site (our pages are plain HTML, so a 21st.dev component means a different build).

## Rules

1. **Licence first.** Each component has its own licence. Most show MIT. At least one (a two-column FAQ) shows "no licence", which means you may NOT use it. Open the component page and read the licence line before you install. If it says nothing, skip it.
2. **No key in a web address.** The install command on the site can put your API key in a `?api_key=` part of a URL. Do not do that: URLs end up in shell history and logs. Put the key in an environment variable, use the tool's header option if it has one, and never commit it. If the only way is a key in the URL, copy the component by hand instead.
3. **Use your own account.** Sign in to 21st.dev with the student's account. Do not share one account.
4. **Prompts leave your computer.** The Magic MCP is a hosted service: what you type goes to their server. Do not put client details in the prompt.
5. **Prices change.** Check the live pricing page. Sources disagree.
6. **After install,** run the page through the same checks: contrast, labels, focus, reduced motion, and a phone screenshot.

## Where to look, by section

Search 21st.dev for these words. Links open the category, not one component:

| Section | Search words | Our own version |
|---|---|---|
| Hero | hero, hero section | `hero.*` |
| Social proof | testimonials, logos, stats | `proof.band`, `proof.stats` |
| Features | features, bento | `features`, `tiles` |
| Pricing | pricing | `pricing` |
| FAQ | faq, accordion | `faq` |
| Comparison | comparison, table | `comparison` |
| Call to action | cta | `cta` |
| Forms | form, multi-step | the form engine |
| Calculator, sticky bar | none found | `calculator`, sticky bar (ours) |

Address: https://21st.dev/community/components (the search box is on the page).

## Install at build time

1. Open the component page. Read the licence line. Write it in your notes.
2. Copy the install command. Remove any key from the address. Set the key in your environment instead.
3. Run it in a copy of the site, not your only copy.
4. Check the licence file it adds. Keep it.
5. Screenshot at 390 and 1280. Fix contrast and focus.
