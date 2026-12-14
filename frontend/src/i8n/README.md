# Locale resources

This directory contains translation data and its configuration. The React app
does not import it yet.

## Resources

Each translated locale has three JSON resources:

- `ui.json` maps original English UI text to its translation. English text stays
  as the key so a future integration can use English as the fallback.
- `courses.json` mirrors the complete course array in
  `content/catalog/curriculum.json`, including metadata, lesson bodies,
  examples, exercises, cases, and exams. IDs, code, formulas, URLs, and numeric
  values remain stable for future joins with the English catalog.
- `labs.json` mirrors `content/labs/exercises.json`.

The configured target locales are `ru` (Russian), `id` (Indonesian), `ja`
(Japanese), `es` (Spanish), `zh-CN` (Simplified Chinese), and `hi` (Hindi).
`config.ts` defines their display names, the English default and fallback, and
resource path templates. Its `sourceLocaleResources` points English course and
lab data at the existing catalogs; the null English UI resource means a message
falls back to its own source text. A future integration can load translated
resources with the locale templates without changing the English default.

`manual_translations.json` stores resumable, manually translated entries. The
current batch covers common UI and finance labels plus all 36 course titles
and summaries in all six locales; its metadata marks the batch as partial. Both translation
generators apply these entries first and preserve them while translating
remaining text. A complete locale output is written only after every source
string has a translation, so this batch is not presented as a complete locale.
The Google resource generator's `--manual-only` mode reads these translations
and the curated manual overrides without contacting a translation provider. It
refuses to write locale files while any source strings are still missing.

## Translation generation

`tools/extract_ui_messages.mjs` scans production React/TypeScript source for
static user-facing text and writes `ui.en.json` as the English inventory.
`tools/generate_google_translations.py` batches the catalog, lab exercises,
and UI inventory through Google Translate's public web endpoint. It needs no
API key, uses no billed Cloud API, caches completed strings, and validates
resource structure plus protected code, formulas, URLs, placeholders, and
numbers before writing locale files. The public endpoint can rate-limit large
runs, so the generator supports resumable caches and a configurable worker
count.
The generator includes AI-reviewed locale overrides for the course title,
reused call-to-action text, and high-visibility finance terms such as maximum
drawdown and the Sharpe ratio.

Run the extractor and generator from the repository root:

```sh
node frontend/src/i8n/tools/extract_ui_messages.mjs
env -u GOOGLE_TRANSLATE_API_KEY python3 frontend/src/i8n/tools/generate_google_translations.py --target all --max-workers 1
```

The Google generator accepts `--target ru|id|ja|es|zh-CN|hi`, `--max-workers N`,
and `--cache-dir PATH`. Its default cache is under `/tmp`. It defaults to one
worker and backs off when the public endpoint returns a rate limit.

`tools/generate_argos_translations.py` is a fully local alternative. It
downloads open Argos models once and keeps translation text on this machine.
Its `--threads N`, `--parallel-batches N`, `--max-input-tokens N`,
`--cache-dir PATH`, and `--model-dir PATH` options tune CPU use and cache/model
locations. It defaults to 120 input tokens per segment, below Argos's
documented approximate 150-token limit, and checkpoints partial segments.
Argos works offline after the models are downloaded, but a full catalog can
take many hours on CPU. Use `--threads` and `--parallel-batches` to match the
machine.

The Google script can also use Cloud Translation when a key is configured.
That mode requires an explicit `--max-estimated-cost-usd` amount and refuses a
billed run without the cost opt-in. Check [Google Cloud Translation pricing](
https://cloud.google.com/translate/pricing) before using that mode.

## Future integration

`config.ts` and the resource templates are intentionally not imported by the
app. A future wiring change can resolve `ui`, `courses`, and `labs` for the
selected locale and fall back to English when a resource or UI key is missing.
