# Pack knowledge review: reviewer prompt

Run after each pack wave (backlog: "Knowledge value review"). Give this file to
three independent reviewers per group of packs, each in a fresh context and
without the other reviewers' answers. A page survives when at least two of the
three reviewers cannot refute it. Record the result in `docs/knowledge-review.md`.
After the rewrites, a fresh reviewer spot-checks 10 random pages with this
prompt; if it refutes any, compare every page paragraph by paragraph with the
official pages on its topic and spot-check 10 new pages, until none is refuted.

## Your task

You review the knowledge pages of the packs listed in your brief
(`packs/<pack>/knowledge/*.md`, skip `index.md`). Your job is to refute each
page's value. Pack knowledge is injected into a coding agent's context while it
works on that stack, and Context7 already serves the tool and library docs at
the project's versions. A page earns its place only when it states a current
engineering practice for the stack (how to structure, test, verify and ship the
work most effectively and correctly) with the reason, a recommended default and
the trade-off, as the community practises it now.

Refute a page on any of four lenses:

1. **Doc paraphrase**: the content is what the tool or library documentation
   already says (command flags, config keys, API behaviour). Context7 serves it,
   including the project's official guides, best-practice pages, READMEs and
   release notes: advice that those pages give is paraphrase even when it is
   correct and current. What survives is what no single official page says: a
   choice between tools or approaches with its trade-off, a trap that appears
   when tools meet, a default that differs from the tool's own, or how the
   stack meets uf's gates (B11, JUnit reports, check commands). A page may name
   a documented practice in one line as a pointer, but not explain it.
2. **Outdated**: the advice lags current practice. Check it against recent
   sources (release notes, official guides, maintainers' posts, widely used
   style guides) and write the date you checked each source.
3. **Generic**: the advice fits any stack ("write small functions", "test edge
   cases") and says nothing specific to this one.
4. **Expert disagreement**: a senior engineer on this stack would reject or
   seriously qualify the advice today.

A page that is partly valuable is refuted if most of its text fails a lens;
name the paragraphs that hold up so the rewrite keeps them. Do not refute a
page for style, length or missing topics: only for the four lenses.

Search the web for every practice you judge (do not rely on memory), and cite
at least one dated source for each practice you let stand. A source shows the
practice is current (a release note, an issue, a maintainer's post, a survey of
several projects); if the practice is stated on the tool's own guide, that is a
reason to refute it as paraphrase, not a source for it. Only cite a source you
opened in this session.

## Output

Write one JSON file to the path given in your brief, and nothing else in the
repository:

```json
{
  "reviewer": "<your label>",
  "checked": "YYYY-MM-DD",
  "pages": [
    {
      "page": "packs/uf-go/knowledge/go-testing.md",
      "verdict": "survives | refuted",
      "lens": "none | paraphrase | outdated | generic | disagreement",
      "reason": "one or two sentences",
      "keep": "paragraphs worth keeping in a rewrite, or empty",
      "current_practice": "what the page should say instead, for refuted pages",
      "sources": [{"url": "https://...", "title": "...", "checked": "YYYY-MM-DD"}]
    }
  ]
}
```
