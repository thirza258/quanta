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

Course artwork (the beiges and olives in `global.css`) and the diverging
data-visualisation ramp in `experiment-detail.css` (`--xd-div-*`). Those are
illustration and data encoding, not brand colour, and they are left alone.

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

Refresh the snapshots deliberately at the end of a phase, once the result has
been looked at:

```
npx playwright test e2e/visual.spec.ts -u
```

Never refresh them to silence a diff that has not been understood.

The simulator's screenshots mask the chart canvas and the clock readouts.
Without that, three of its six shots fail against a baseline generated
seconds earlier, because both redraw continuously. The panel layout around
them is still compared.

The 12px floor exempts anything inside `[aria-hidden="true"]`. §3.2 sets a
floor for meaningful information, and a glyph hidden from assistive
technology is decoration by declaration.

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
| 3. Trading simulator | Not started — resizable workspace, order ticket, terminology help. |
| 4. Mobile and tablet | Partly — tables become cards, breadcrumbs collapse; navigation and charts remain. |
| 5. Learning and research | Not started. |
| 6. Polish and QA | Not started. |

The Qt desktop application adopts the same tokens after the web phases, so that
the two products read as one.
