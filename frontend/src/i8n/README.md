# Locales

This directory holds the app's locale configuration, its runtime, and its
translation data.

## Configuration and URLs

`locales.json` is the one list of locales: English (`en`, the default) plus
`ru`, `id`, `ja`, `es`, `zh-CN` and `hi`. Each entry has its display names,
text direction, URL `pathSegment`, `hreflang`, `og:locale` and an `indexable`
flag. `config.ts` exposes it to the app with its resource templates; the
sitemap generator and the Vite plugin read the same file.

Every locale has its own URLs, so search engines index each language
separately:

- English keeps the unprefixed URLs (`/curriculum`) and is the `x-default`.
- Other locales live under their segment: `/ja/curriculum`, `/zh-cn/learn/1.1`.
- `main.tsx` reads the locale from the first path segment, loads its messages
  and passes the segment to the router as its `basename`, so existing
  `<Link to="/curriculum">` links stay under the active locale.
- Changing language is a full navigation through the plain links that
  `LanguageSwitcher` renders in the sidebar.

## Search engines

- `LocaleHead` sets `<html lang>`, the translated description, `og:locale`, a
  self-referencing canonical URL, and one `hreflang` alternate per indexable
  locale plus `x-default`. URLs use the production origin from `locales.json`,
  overridden by `VITE_SITE_URL` or `SITE_URL` at build time.
- `scripts/generate-sitemap.mjs` writes one `sitemap.xml` with every page in
  every indexable locale. Each URL lists all of its language alternates.
- `vite-plugins/i8n.ts` writes `dist/<segment>/index.html` after a build: the
  app shell with that locale's `lang`, title and description, for crawlers that
  do not run scripts. `deploy/nginx.conf` serves it for every URL under the
  prefix. Its `location ~ ^/(ru|id|ja|es|zh-cn|hi)` list must match
  `locales.json`; `routing.test.ts` fails when they differ.
- Set a locale's `indexable` to `false` to keep it out of search: it is then
  left out of the sitemap and the alternates, and its pages carry `noindex`.

To add a locale, add it to `locales.json`, add `translations/<code>.json`, and
add its segment to the nginx location.

## Translation files

`translations/<locale>.json` holds the curated, reviewed messages, one flat
file per locale: English source text mapped to its translation. `en.json` lists
the source texts as both key and value; every other file must have exactly its
keys (the unit tests and the generators check this, with the `{0}`
placeholders). The app loads only the active locale's messages, as a lazy
chunk. English loads none, and any text without a translation shows in
English.

Components translate with `useI18n().t("English text", ...values)`. The shell
(sidebar, breadcrumbs, page titles, the not-found page) and the course titles
and summaries use it. Most of the app's other text is not wrapped yet, so it
stays English in every locale until it is.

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

The translation files are partial. They hold manually translated common UI and
finance labels, the app shell, the site title and description, and all 36
course titles and summaries. Both translation generators apply these entries
first and preserve them while translating the remaining text. A complete
locale output is written only after every source string has a translation, so
these files are not presented as complete locales. The Google resource
generator's `--manual-only` mode reads these files and the curated overrides
without contacting a translation provider. It refuses to write locale files
while any source strings are still missing; run it to check new entries.

Generated resources land in `locales/<locale>/` (`ui.json`, `courses.json`,
`labs.json`). The app merges a generated `ui.json` under the curated file when
one exists, but only for English text the source passes to `t("…")` as a
literal: the generated file holds every source string (about 5,000), and the
page waits for the message chunk before its first render. Lab resources are
not loaded yet.


### After an English edit to a translated course

The app overlays `courses.json` onto the English catalog by position and keeps every number, such as a question's `answer`, from English (`frontend/vite-plugins/curriculum.ts`, `withTranslatedText`). An English change that reorders a question's options would therefore show one option's translation against another option's key, and a changed English string would keep its stale translation. Run:

```sh
python3 content/scripts/realign_locales.py HEAD --write
```

after any such change, with `HEAD` being the revision whose English catalog the translations still match. The script:
- reorders each translated option list exactly as English moved;
- drops the translations of English strings that changed, so the corrected English shows until the next translation run;
- checks that every translated key option is the translation of the English key.

It reads the translations from that revision, so it is idempotent. On 2026-12-25 it realigned 291 option lists per locale after the advanced courses' answer keys were rebalanced, and dropped 25 changed strings per locale.

## Translated courses

When `locales/<locale>/courses.json` exists at build time, the curriculum
plugin (`vite-plugins/curriculum.ts`) builds that locale's own catalog index,
lesson, case and search chunks from it. Before the first render,
`courses.ts` loads the active locale's index and writes its text into the
catalog every page reads. Lesson pages then load the locale's lesson chunks,
and the curriculum search uses the locale's text. English pages download none
of this.

- Ids, code, `expectedOutput` (what the English code really prints) and
  `level` (also a style key) always stay English.
- A course whose lessons, exams or cases changed since its translation stays
  English until the catalog is translated again, so a content change never
  breaks the build or shows one lesson's text under another.
- Rerun a generator after editing `content/catalog/curriculum.json`. Its
  cache retranslates only the changed strings.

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
machine. On Apple Silicon, `--device mps --compute-type float16` runs on the
GPU (CTranslate2 marks this backend experimental); one CPU process and one GPU
process on different `--target` locales roughly double the throughput. Use
`--target` for one locale per process; two processes must not share a locale.

The Argos model never sees markdown structure. `tools/markdown_layout.py`
splits each string into fixed scaffolding (newlines, heading and list
markers, table pipes, code blocks, display math, links) and prose pieces of
at most one line. Only the pieces are translated and cached. A piece whose
translation drops or adds emphasis, math, code or link markers, or loops, is
retried without its emphasis markers or with the prose between its protected
values translated separately. If both retries fail, the piece stays in
English. The run log reports how many pieces stayed English. Link text stays
English. Run `python3 -m unittest` in `tools/` after changing the splitter;
it needs no model.

The Google script can also use Cloud Translation when a key is configured.
That mode requires an explicit `--max-estimated-cost-usd` amount and refuses a
billed run without the cost opt-in. Check [Google Cloud Translation pricing](
https://cloud.google.com/translate/pricing) before using that mode.

