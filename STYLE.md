# Ultra Flow style guide

These rules apply to the documentation site in `docs/en`, `docs/ru` and `docs/zh`, to the READMEs and to every
other text in this repository. Vale checks the site pages against them (`.vale.ini`, `.vale/styles/UltraFlow/`).

## Language

- Repository text is in English: `docs/`, reference files, flow prompts, configuration comments, commit
  messages, PR titles and descriptions, branch names.
- The site and the README exist in English, Russian and Simplified Chinese. English is the source: a change to
  an English page is mirrored in its Russian and Chinese twins in the same PR. CI warns when an English page was
  changed after one of its twins (`dev/docs_sync.py`).
- Keep established English developer terms (gate, hook, runtime, merge) in translations instead of literal
  calques.

## Punctuation

- Never use the em dash (U+2014). Use a colon for an explanation, commas or parentheses for an aside, and a new
  sentence for a change of thought. A hyphen is fine in compound words, ranges and command flags. Vale rule:
  `UltraFlow.EmDash`.

## Principle labels

- Principles are labelled A1-A6, B1-B11 and T1-T14 in every language. Any other label in that form is an error.
  Vale rule: `UltraFlow.PrincipleLabels`.

## Structure

- The site follows Diátaxis: `tutorials/` teach a first change, `how-to/` solve one goal by role or environment,
  `reference/` lists facts generated from the code, `explanation/` says why.
- One page covers one kind of content; link to the other kinds instead of mixing them.
- Write full sentences. Each table and code block gets a sentence that introduces it.
