# Quanta design system

The one place colour, type, space, radius and elevation are decided. Every
feature consumes it. A feature that defines a palette of its own is a bug, and
two tests fail when one tries.

## Where it lives

| File | What it holds |
| --- | --- |
| `frontend/src/styles/tokens.css` | Every token, light and dark. Imported before anything else. |
| `frontend/src/styles/tokens.test.ts` | Contrast and hygiene checks. 65 assertions. |
| `frontend/src/design-system/` | The shared React primitives and their stylesheet. |
| `frontend/src/design-system/index.ts` | The single import path. |

```ts
import { Button, DataTable, Metric, StatusBadge, format } from "@/design-system";
```

## Colour

The palette is the product brief's professional blue. Three of its starting
values did not reach WCAG 2.2 AA for body text on the `#F4F6F9` application
background, and each was darkened by the smallest amount that clears 4.5:1:

| Token | Brief | Shipped | Why |
| --- | --- | --- | --- |
| text secondary | `#64748B` | `#5E6E83` | 4.40 → 4.81 |
| positive | `#16835D` | `#157B58` | 4.37 → 4.84 |
| warning | `#B7791F` | `#956219` | 3.36 → 4.80 |

`tokens.test.ts` checks every text token against the application background,
a panel surface and a sunken surface, in both themes, and fails if one drifts
back. That test is the reason the palette can be trusted; do not weaken it to
make a colour fit.

Dark mode is a separate design, not an inversion: deep charcoal with a blue
cast, panels that separate from the background, and status colours chosen to
stay legible rather than glow.

### Using colour

Colour never carries meaning on its own. A gain is `+2.45%` with an upward
arrow, not merely green text. A status badge carries its own words. A field
error is announced and worded, not signalled by a red border.

### What is deliberately not a token

Three things, and `frontend/src/styles/palette.test.ts` is where the list
lives, because an exemption a reviewer cannot see is indistinguishable from an
oversight. That test walks every stylesheet under `src/features` and
`src/design-system` and fails on a literal colour.

* **The printed certificate** (`certifications.css`). It is a document, not
  application chrome. Its cream and sage are the paper and the seal, and they
  must not change when the interface theme does — a certificate exported in
  dark mode is still a certificate.
* **The diverging ramp** (`--xd-div-*` in `experiment-detail.css`), with the
  three chart neutrals beside it. A diverging scale has to be perceptually
  even end to end, which no semantic token can promise. The exemption is
  scoped to those property names; the rest of that file is held to the rule.
* **Course artwork** — the beiges and olives in `global.css`. That file is not
  walked yet; it carries a budget instead, a number that may fall freely and
  cannot rise without a reviewer being asked why.

## Typography

Inter for the interface, IBM Plex Mono for anything with a decimal point in it.
Both are bundled locally; neither is fetched from a CDN.

Apply `.num` to every price, quantity, percentage and currency figure. It sets
the mono family and tabular numerals, which is what makes a column of prices
line up.

| Token | Size | Use |
| --- | --- | --- |
| `--text-xs` | 12px | Small labels. The floor for anything meaningful. |
| `--text-dense` | 13px | Dense table cells, terminal toolbars. |
| `--text-sm` | 14px | Interface copy, table content. |
| `--text-base` | 16px | Body and long-form reading. |
| `--text-lg` | 18px | Subsection title. |
| `--text-xl` | 22px | Section title. |
| `--text-2xl` / `--text-3xl` | 26 / 30px | Page title. |

Establish hierarchy with weight before reaching for another size.

## Formatting financial values

Use `format` from the design system rather than formatting at the call site.

```ts
format.currency(102450.25)  // "$102,450.25"
format.percent(-1.25)       // "-1.25%"
format.shares(1250)         // "1,250"
format.ratio(Infinity)      // "N/A"  — undefined by the maths
format.currency(null)       // "—"    — absent, which is not the same thing
```

A missing figure is never rendered as zero. An undefined ratio and an absent
one are different states and are shown differently.

## Tables

`DataTable` gives sorting, a sticky header, right-aligned tabular numerals, CSV
export and an empty state that explains why there is no data. Below 768px each
row becomes a card from the same markup, so sorting and export keep working on
a phone. Missing values sort last in either direction, because an absent figure
is not a small one.

## Visual regression

`frontend/e2e/visual.spec.ts` screenshots each key route at 320, 375, 768,
1024, 1440 and 1920px, and asserts no page-level horizontal scrolling, no text
below the 12px floor, and a visible focus ring.

`frontend/e2e/responsive.spec.ts` takes no pictures. It walks every route in
the navigation model at 320, 375 and 768px and asserts the two rules that are
acceptance criteria rather than taste: the page never scrolls sideways, and no
control that lays itself out as a box of its own is under 24×24 CSS pixels
(WCAG 2.2 §2.5.8). A link that is a word inside a sentence is exempt, because
it cannot be made square without breaking the line, and so is Monaco's
`textarea.inputarea`, which is the editor's hidden keystroke proxy rather than
anything the user aims at.

That suite is where `/library` was found scrolling 117px sideways at 320px and
a `/resources` filter squeezed to 18 pixels wide. Neither route is in the
screenshot set, which is the argument for having both kinds of check.

Refresh the snapshots deliberately at the end of a phase, once the result has
been looked at:

```
npx playwright test e2e/visual.spec.ts -u
```

Never refresh them to silence a diff that has not been understood.

The per-shot tolerance is `maxDiffPixelRatio: 0.005`. It was 0.02, which on a
320×720 screenshot is about 4,600 pixels — loose enough that Phase 2's
breadcrumb rewrite changed a whole trail on the curriculum shot and the suite
reported a pass for two phases. 0.005 still absorbs font antialiasing.

The simulator's screenshots mask the chart canvas and the clock readouts.
Without that, three of its six shots fail against a baseline generated
seconds earlier, because both redraw continuously. The panel layout around
them is still compared.

The 12px floor exempts anything inside `[aria-hidden="true"]`. §3.2 sets a
floor for meaningful information, and a glyph hidden from assistive
technology is decoration by declaration.

Two checks exist because the terminal hides most of itself:

* *the terminal holds the 12px floor on every panel* walks all five side tabs
  and all six blotter tabs, measuring each. A single page load shows the
  ordinary floor check perhaps a third of the terminal's text.
* *no terminal label is clipped without an ellipsis* looks for an element
  whose own text is wider than the box drawing it. `.trading-terminal` is
  `overflow: hidden`, so the page-level horizontal-scroll assertion cannot
  see a label that outgrew a fixed-height bar inside it.

## Accessibility

`frontend/e2e/accessibility.spec.ts` checks the mechanical parts of §11 on
every route: one `main` landmark and one visible `h1`, no skipped heading
level, a name on every control, an `alt` on every image, a skip link that
becomes visible when focused, reduced motion honoured, and — in the terminal
— that no gain or loss is carried by colour alone.

It does not establish that the application is accessible. It establishes that
those rules hold, which is all an automated check can do.

`tone()` in the simulator's `model/format.ts` is the reason the last of those
passes. `value >= 0 ? "sim-up" : "sim-down"` paints an unchanged account
green, which says it made money; `tone()` returns no class for zero, for an
absent figure and for one that is not a number.

## Browsers

`playwright.config.ts` declares three projects. `chromium` runs everything,
including the screenshot comparisons — those compare against baselines from
one engine on one platform, and Firefox and WebKit shape text differently,
which is not a regression. `firefox` and `webkit` run the suites that assert
behaviour and computed layout: responsive, accessibility, sidebar, simulator.

```
npx playwright test --project=firefox
npx playwright test --project=webkit
```

WebKit found two things Chromium could not. A `<select>` that keeps
`appearance: auto` ignores `min-height` there — the engine's own control
metric wins, and the same markup measured 20px in Safari against 32px in
Chrome, below the 24px target minimum. Every select now sets
`appearance: none` and draws its own chevron, which also makes the control
look the same everywhere. And Safari does not move Tab focus to links unless
the user has turned on full keyboard access, so the skip-link test focuses
the link directly there and still asserts it becomes visible: the browser's
setting is not this application's bug, but an invisible focused skip link
would be.

## Running the checks

```
cd frontend
npm run build
npm test                                  # unit, including the token checks
npx playwright test                       # needs the API and a preview server
```

The end-to-end suite needs both servers, and the API rejects writes from an
origin it does not know:

```
cd backend && ALLOWED_ORIGINS="http://127.0.0.1:5174" \
  .venv/bin/uvicorn quanta.main:app --host 127.0.0.1 --port 8000 &
cd frontend && npx vite preview --host 127.0.0.1 --port 5174 &
```

Without that variable every POST returns 403 and roughly seventeen simulator
tests fail for a reason that has nothing to do with the change under test.

## Phase status

The redesign runs in six phases.

| Phase | State |
| --- | --- |
| 1. Design foundation | Done — tokens, themes, fonts, primitives, formatting, visual-regression suite. |
| 2. Application shell | Done — §5.2 navigation groups, model-derived breadcrumbs, PageHeader/Section, §8.1 overview. |
| 3. Trading simulator | Done — one palette, 12px floor, sortable blotters, order ticket, glossary, resettable layout. |
| 4. Mobile and tablet | Done — every nav route fits and stays tappable at 320/375/768, blotters become cards. |
| 5. Learning and research | Done — one palette everywhere, guarded by a test; §8.1 activity; corrected help. |
| 6. Polish and QA | Done — accessibility suite, three browser engines, select and heading fixes. |
| 7. Qt desktop | Done — palette and type generated from tokens.css, with a drift test. |

## The Qt desktop application

`desktop/tools/generate_design_tokens.py` reads `tokens.css` and writes
`desktop/src/ui/DesignTokens.h`. The header is committed so the build never
needs Python; the ctest case `quanta_desktop_token_drift` re-runs the
generator with `--check` and fails if the header and the stylesheet disagree
in either direction. `desktop-ci.yml` triggers on `tokens.css` as well as on
`desktop/**`, because a tokens-only change would otherwise never run it.

```
cmake --build desktop/build
cd desktop/build && QT_QPA_PLATFORM=offscreen ctest --output-on-failure
```

Change a colour in `tokens.css`, run the generator, and both products move
together. Edit the header by hand and the test says so.

Two things the desktop does not take from the web: the seven syntax-highlight
colours in `CodeEditor.cpp`, because `tokens.css` defines no code colours and
borrowing the status ones would make a keyword look like a profit; and
shadows, because QSS has no `box-shadow` and the tokens are `#rrggbbaa` where
Qt reads `#aarrggbb`. Neither Inter nor IBM Plex Mono is bundled for the
desktop, so Qt falls back to the nearest system face.

## The trading terminal

The terminal was the last part of the application with a palette and a type
scale of its own. Phase 3 removed both.

* **Colour.** Fifty-seven literal hex values — its own greens, reds, ambers and
  blues — now resolve to `--positive`, `--negative`, `--warning`, `--primary`
  and the neutrals. Four `.dark` overrides went with them: the tokens already
  flip. The watchlist symbol chip used to cycle through four hues, two of them
  the gain and loss colours, which beside a change percentage read as a signal.
  Every chip is the same neutral now.
* **Type.** 111 declarations between 7px and 12px were mapped onto `--text-xs`,
  and 13px onto `--text-dense`. The map is monotone, so nothing that used to be
  larger than its neighbour became smaller; hierarchy inside the terminal is
  carried by weight and colour, as §3.2 asks.
* **What grew.** Raising the floor made the expanded mission briefing tall
  enough to push the replay controls off the bottom of the terminal. It is
  bounded and scrolls now. The status bar's run description truncates rather
  than overflowing its bar.

### Explaining the figures

`model/glossary.ts` defines what the terminal's numbers mean, and every entry
describes what this engine computes rather than what a textbook says. Equity is
cash plus positions with a short counting negative; buying power is twice
equity less gross exposure; the account is bought in below 30% of gross. Those
three numbers come from `backend/quanta/domain/simulator_margin.py` and
`backend/engine/src/engine.cpp`, and `model/workspace.test.ts` fails if the
help and the engine disagree.

The definitions are attached with the shared `HelpTip`. Note that the help
button is a labelable element: it cannot sit inside the `<label>` that names a
control, or it becomes the thing that label names and the control is left
without one. Where a field carries help, the label wraps its own text and the
control is tied to it by `id`.

### Layout

`LAYOUT` in `model/preferences.ts` is the one definition of how far the two
separators travel. The drag handler, the keyboard handlers and
`normalizePreferences` all read it, so a workspace saved under the older, 
narrower bounds is brought inside the current ones on load rather than kept and
rendered too narrow to read. `Home` on a separator, and the toolbar's reset
button, restore the layout — and only the layout: the watchlist, indicators and
drawings are the trader's work, not the furniture.


## Responsive and touch

Four rules, applied across the application rather than per page.

* **A grid minimum must be able to shrink.** `repeat(auto-fit, minmax(280px,
  1fr))` cannot go under 280px, so on a 320px screen it pushes the page
  sideways. Every fixed minimum is now `minmax(min(280px, 100%), 1fr)`.
* **A flex item needs `min-width: 0` to shrink under its content.** This is
  what made a long unbroken source title overflow `/library` by 117px.
* **A strip of tabs scrolls rather than crushing its tabs.** Squeezing them
  clipped "All" to eighteen pixels.
* **A target is at least 24×24.** `.text-link`, `summary`, the help button and
  a short tab label all needed a minimum; a search field now fills the box
  that frames it instead of being a 22px strip inside it. On a coarse pointer
  the controls that can afford it grow to 44px.

Anything revealed only on `:hover` is unreachable on a touch screen. The
watchlist's reorder and remove controls are shown unconditionally under
`@media (hover: none)`.

A blotter row in the terminal becomes a card below 700px from the same markup,
each cell carrying its column name in `data-label` — the pattern `DataTable`
already used on the rest of the application. Sorting and CSV export keep
working, because only the drawing changed.
## The end-to-end failures are not this project's

The full Chromium run on this branch is 226 passed, 12 failed, every failure
in the course-content suites. They were all there before the redesign.

Proving that took two attempts. The first compared against a baseline whose
preview server sat on port 5178 while the API only accepted writes from 5174,
so the baseline failed a further forty tests for a reason that had nothing to
do with the code, and the comparison was worthless. Run again with
`ALLOWED_ORIGINS` naming both ports, the two sets are identical:

| Specs | Baseline `7ad61e5` | This branch |
| --- | --- | --- |
| assistant, c-lab, certifications, course-attribution, course-readability | 4 failed, 14 passed | 4 failed, 14 passed |
| applied-courses, assessments, book-courses | 9 failed, 53 passed | 9 failed, 53 passed |

Same failures, name for name, in both directions — nothing regressed and
nothing was accidentally fixed. Three specs that failed on the branch in an
earlier run passed in both here, so those were flake.

Two of the thirteen have known causes. `certifications.spec.ts:96` fails
because a Google AdSense iframe loads at 1200px and does not reflow when the
test resizes the viewport afterwards. The curriculum-content assertions date
from `0f5fa4c`, which reordered the curriculum after the specs were written in
`e80650a`.

To reproduce the comparison:

```
git worktree add --detach /tmp/qbase 7ad61e5
cd backend && ALLOWED_ORIGINS="http://127.0.0.1:5174,http://127.0.0.1:5178" \
  .venv/bin/uvicorn quanta.main:app --host 127.0.0.1 --port 8000 &
# build and preview each tree on its own port, then run the same specs at both
```

## Performance

The entry chunk was 5.5 MB, and four fifths of it was lesson prose,
exercises, exam questions and case studies, reached through one eager import
of `content/catalog/curriculum.json`. Every first paint downloaded all 471
lessons to draw a dashboard.

`frontend/vite-plugins/curriculum.ts` splits that file while bundling, so
`content/` is untouched and the chunks cannot drift from the single source. It
serves a light index, one chunk per course for lesson bodies and exam
questions, another per course for case studies, and separate chunks for the
curriculum search text and the reference library's sources.

What makes it safe rather than merely smaller is the type split. `Lesson`
divides into `LessonMeta` and `LessonBody`, `Track` into `TrackMeta` and
`Track`, `Exam` into `ExamMeta` and `Exam`, so reading a body field off the
light catalogue is a compile error, not a runtime `undefined`. Pages that need
bodies call `use()` and suspend into the boundary Layout already had.

Two separate build faults were fixed alongside it. `manualChunks` in object
form assigns each package's whole dependency subgraph, so `recharts` swallowed
react-dom and the entry then statically imported — and preloaded — 594 kB of
charting libraries on the landing page. And `TrackCard` rendered a course
description through `MarkdownRenderer`, which pulled 434 kB of KaTeX into the
first paint to draw text that contains no markdown at all.

Measured on this branch, production build, throttled to 1.6 Mbit/s with the
CPU at a quarter speed, ad network blocked:

| Route | LCP before | after | Transferred before | after |
| --- | --- | --- | --- | --- |
| `/` | 8,936 ms | 2,172 ms | 1,807 KiB | 435 KiB |
| `/curriculum` | 8,780 ms | 1,940 ms | 1,790 KiB | 418 KiB |
| `/learn/0.1` | 9,800 ms | 3,260 ms | 1,851 KiB | 518 KiB |
| `/research` | 8,976 ms | 2,228 ms | 1,669 KiB | 297 KiB |

Against §13.3: CLS is 0.000–0.041 against a 0.1 target on all four. LCP is
under 2.5 s on three; `/learn/0.1` is 3.26 s on this profile because it also
fetches the markdown and KaTeX chunk and its course's text.

Two layout-shift fixes went with it. A route-level spinner is 180px tall, so
everything below it rendered high and jumped when the route arrived; a
route-level loading state now holds the viewport's height. And `index.html`
loaded the AdSense script twice and gave its slot no reserved height, which
was measurably the whole of this application's shift.

Not measured, so not claimed: Lighthouse scores and INP.

## Left open

Nothing from this project. The thirteen end-to-end failures are pre-existing,
as the comparison above shows, and two of them have known causes recorded
there.
