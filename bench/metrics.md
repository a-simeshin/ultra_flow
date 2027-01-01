# Reading benchmark rows

Each row keeps the hidden pass and total counts alongside the resource measurements.
Compare token use only on the same tasks at the same acceptance rate.

* `wall_seconds` covers the runtime, including automatic approval. Setup, metric
  collection and hidden checks are outside the timer.
* `tokens.source` follows the runtime descriptor. Claude's SessionStart hook
  identifies the transcript. Repeated paths and split messages with the same
  assistant ID contribute usage once. Headless JSON uses one result per line.
  For gateway and OpenTelemetry runs, direct the per-session exporter to
  `UF_USAGE_LOG` in the runtime environment. Write one JSON object per request
  with `model` and `usage`, or one span with `gen_ai.usage.input_tokens` and
  `gen_ai.usage.output_tokens` attributes per line.
* Missing or unverified usage falls back to one token per four visible characters,
  rounded up separately for prompts and output. Estimates mark both `tokens`
  and `cost_usd` with `estimated: true`. Partial transcripts with usage report
  the observed subtotal with the same flag. The total includes cache reads and
  writes. Standard rates come from [prices.toml](prices.toml). Claude's fallback
  estimate uses Sonnet 4.6 rates. Unknown model prices yield a null cost.
* `questions` counts AskUserQuestion, ask_user and request_user_input calls.
  Without an ask call, an assistant turn counts once if its last text block
  ends in a question mark (including full-width). With only plain output,
  the final reply is the only observable turn.
* `lines_added` and `scope_violations` compare Git trees immediately after
  setup and after execution. This includes commits and nonignored new files.
  Renames count as deletion and addition. Binary changes contribute paths only.
  Competitor tasks declare `allowed_paths` as repository-relative files or
  directories. For uf, the allowed set is the union of current approved Files.
  The diff excludes uf state and OpenSpec change plans for uf runs.
  `b1_decompositions` counts distinct new child names in change contracts.
* With `UF_BENCH=1`, blocking write modules and scenario lint append catches
  to `.ultra_flow/runs/catches.jsonl`. Each detection counts, including retries.
  `gate_catches` sums counts by gate and event. A row such as
  `{"gate":"t5","event":"stopped_tests","count":3}` contributes three.
  T5 has no producer in this checkout. An absent key means no recorded catch.
