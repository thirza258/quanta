# Tests still to run

The last commits on this branch were made with the end-to-end run
interrupted. Everything below is a check that has **not** been confirmed
green since those changes, together with the command for it. Nothing here is
known to be failing; it is simply unverified.

## Why there is a list at all

The fixes in `566595d` (`fix(frontend): the course-content failures`) were
written against failures reproduced one at a time, and each was re-run on its
own as it was fixed. The combined run of `applied-courses` and `book-courses`
that would have confirmed the final capstone-selection change was stopped
before it reported.

## Set up the servers first

Both servers must be running, and the API must accept writes from the preview
server's origin, or roughly seventeen simulator tests fail with 403 for a
reason that has nothing to do with the change under test.

```sh
cd backend && ALLOWED_ORIGINS="http://127.0.0.1:5174" \
  .venv/bin/uvicorn quanta.main:app --host 127.0.0.1 --port 8000 &
cd frontend && npm run build && npx vite preview --host 127.0.0.1 --port 5174 &
```

## Outstanding

| What | Command | Why it matters |
| --- | --- | --- |
| The capstone-selection change | `npx playwright test --project=chromium e2e/book-courses.spec.ts e2e/applied-courses.spec.ts` | The one change in `566595d` never confirmed. `book-courses` was 7 of 8 with exactly this failure outstanding. |
| Firefox and WebKit | `npx playwright test --project=firefox`<br>`npx playwright test --project=webkit` | Not re-run since the curriculum split, which changed how modules load. Last clean run: 84 of 86, both failures passing on re-run. |
| The whole Chromium suite | `npx playwright test --project=chromium` | The figure to beat is **226 passed, 12 failed**, measured before the content fixes. All twelve were pre-existing; the fixes in `dd42cab` and `566595d` should have removed most of them. |

## Confirmed green, for reference

These were run after the changes they cover and need no repeat unless
something else moves.

| Suite | Result |
| --- | --- |
| Frontend unit (`npx vitest run`) | 255 passed |
| Backend (`cd backend && .venv/bin/python -m pytest tests`) | 1188 passed |
| `e2e/responsive.spec.ts` | 46 passed, including three new sub-routes |
| `e2e/visual.spec.ts`, `accessibility`, `sidebar`, `certifications`, `course-readability`, `course-attribution`, `c-lab` | 77 passed |
| `e2e/applied-courses.spec.ts` | 42 passed, after the artwork and ordering fixes |
| Desktop (`cd desktop/build && QT_QPA_PLATFORM=offscreen ctest`) | 4 of 4 |

Run `backend` tests on their own. A concurrent build makes a sandbox guard
test fail and the suite roughly eight times slower, and
`scripts/test_native.py` fails collection unless the engine is built — hence
`pytest tests` rather than bare `pytest`.

## Known flake

Three specs have failed once and passed on an immediate re-run, on both this
branch and the commit it started from. Re-run before investigating:

- `simulator.spec.ts:325` on Firefox, `:439` on WebKit
- `c-lab.spec.ts:4`
- `assessments.spec.ts:432`

## Known not-ours

`certifications.spec.ts:96` used to fail here and on `7ad61e5` because a
Google AdSense iframe loads at 1200px and does not reflow when the test
resizes the viewport afterwards. `dd42cab` bounds that slot, so it should
pass now — if it fails again, check the ad slot before anything else.
