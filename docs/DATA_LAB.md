# Data lab: point-in-time store, security master, corporate actions and universes

Milestone M4 of [ADVANCED_LABS_GAP_ANALYSIS.md](ADVANCED_LABS_GAP_ANALYSIS.md) §8 (PRD [§8.2](ADVANCED_LABS_PRD.md) A–C, F and G). It adds an owner-scoped security store with point-in-time reads, raw corporate actions, adjusted views computed on read, as-of universes, a configurable quality rule engine and dataset lineage. A research run can read one member of an as-of universe from it.

Milestone M5 (gap analysis §8 M5, PRD §8.2 D, E basics and H, §8.3) adds ingestion adapters for user-supplied CSV, Parquet and REST data, version numbers and a version diff, deletion with blob collection and a per-owner byte quota, unifies the simulator's `TradingDataset` reads behind the dataset store (risk 5), and the Financial Data Lab web pages. See [Ingestion](#ingestion-m5) and the sections after it.

**Synthetic fixtures only.** Following the user's decision on gap analysis §5, M4 ships no real market data, uses no vendor and makes no network call. The only data that can be loaded is a deterministic synthetic fixture generated in code. Every dataset row carries `synthetic` and a `label`, and every API response about synthetic data carries `"synthetic": true` and a label that says it is not historical. Nothing presents it as historical.

| Path | Role |
| --- | --- |
| `backend/quanta/domain/data/timeline.py` | Time conventions: parsing, `as_of`, session close, start of day |
| `backend/quanta/domain/data/pit.py` | The M1 `as_of` primitive, unchanged. Every point-in-time read goes through it |
| `backend/quanta/domain/data/corporate_actions.py` | Action types, visibility, and the four views (`adjust`) |
| `backend/quanta/domain/data/universe.py` | Tickers, universe membership and observations, point in time |
| `backend/quanta/domain/data/quality.py` | The rule engine: rules, configuration, `evaluate` |
| `backend/quanta/domain/data/fixtures.py` | The synthetic fixture |
| `backend/quanta/services/datasets.py` | Storage, ownership, lineage, snapshots, the run source |
| `backend/quanta/api/routes/datasets.py` | `/api/v1/data/…` |
| `backend/quanta/db/migrations/versions/0004_add_data_lab_tables.py` | The eight new tables |
| `backend/tests/test_data_lab.py` | The M4 tests |
| `backend/quanta/domain/data/ingest.py` | M5. Pure ingestion rules: columns, numbers, timestamps to UTC, dead-letter reasons, dedup and ordering |
| `backend/quanta/services/adapters.py` | M5. The adapter interface (a `MarketDataProvider`), CSV, Parquet, SQLite and REST adapters, retry with backoff |
| `backend/quanta/services/ingestion.py` | M5. Ingestion jobs: caps, pages, checkpoints, resume, dead letters, usage |
| `backend/quanta/services/dataset_diff.py` | M5. The diff of two dataset versions |
| `backend/quanta/services/blob_store.py` | M5. The storage interface: content-addressed blobs and the ingestion scratch area |
| `backend/tests/test_data_ingestion.py` | The M5 tests |
| `frontend/src/features/data/` | M5. The Financial Data Lab pages, API client and page logic |

## Storage model

### Why rows and one Parquet file

The store splits its content between relational rows and one Parquet file:

- **Reference data goes in rows** (revision `0004`). This covers the security master, ticker history, corporate actions, observations and membership events. Those reads are keyed by owner, dataset, security or universe, and the rows are few: 166 in the fixture. Ownership is one lookup on `dataset.owner`, as for experiments.
- **Raw daily bars go in one Parquet file per store version.** There are 5,443 bars in the fixture. The file is written through DuckDB and kept in M1's content-addressed dataset store, `STORAGE/datasets/<sha256[:2]>/<sha256>`. It is verified against its SHA-256 on every read and read with DuckDB, as imports are.

This choice follows the existing patterns. Metadata lives in SQLModel tables, and bars live in Parquet that DuckDB reads. M1 keeps dataset bytes by checksum. Raw bars being byte-identical after any number of views is then a fact about one file's SHA-256 (`test_raw_bars_are_byte_identical_after_every_view`).

**Nothing is written under `DATA_DIR`.** The historical provider lists `DATA_DIR/*.parquet` as imports. The store's files have no `.parquet` name and live under `STORAGE`, so they never appear as imports or in `/research/options` (`test_synthetic_data_is_never_written_where_imports_are_listed`).

**Rows are written once.** A store is registered in one transaction, and its rows are never updated. A new fact, such as a restatement, is a new row with its own publication time, not an edit.

### Tables

No table has a foreign key, like `artifact` and `researchjob`. Every row below `dataset` carries its `dataset_id`, and the service checks `dataset.owner` before it reads any of them. `datasetversion` keeps its columns.

| Table | Fields | Notes |
| --- | --- | --- |
| `dataset` | `id`, `owner`, `name`, `kind`, `synthetic`, `label`, `source`, `schema_version`, `lineage` (JSON), `created_at` | Unique on (owner, name). `kind` is `security_store` or `universe_snapshot` |
| `datasetversionlink` | `dataset_id`, `number`, `version_id`, `lineage` (JSON), `created_at` | Primary key (dataset_id, number); unique on (dataset_id, version_id). Ties a dataset to a `datasetversion` row |
| `security` | `dataset_id`, `id`, `name`, `asset_class`, `currency`, `listed_on` | `id` is the stable security id, independent of any ticker |
| `symbolhistory` | `dataset_id`, `security_id`, `valid_from`, `ticker`, `valid_to`, `published_at` | A ticker valid from `valid_from` (inclusive) to `valid_to` (exclusive, or open) |
| `corporateaction` | `dataset_id`, `id`, `security_id`, `type`, `ex_date`, `published_at`, `ingested_at`, `ratio`, `amount`, `new_ticker`, `proceeds`, `reason`, `price`, `cash`, `other_security_id`, `version` | Raw records as published. `version` is the store version that added the row: null for a store's first version, set for rows an ingested action file adds |
| `pitobservation` | `dataset_id`, `id`, `security_id`, `field`, `period`, `value`, `event_time`, `published_at`, `ingested_at`, `effective_at`, `version` | One revision of one fact. `version` as for actions |
| `universemembership` | `dataset_id`, `id`, `universe`, `security_id`, `member`, `effective_at`, `published_at`, `ingested_at` | A join (`member` true) or a departure |
| `sectorclassification` | `dataset_id`, `id`, `security_id`, `scheme`, `sector`, `effective_from`, `effective_to`, `published_at`, `ingested_at`, `version` | A sector over an effective date range, published at a time (see [Sectors](#sectors-point-in-time)) |
| `dataqualityresult` | `id`, `owner`, `dataset_id`, `version_id`, `trigger`, `status`, `config` (JSON), `config_sha256`, `results` (JSON), `created_at` | One stored run of the rules. `trigger` is `registration`, `request` or `ingestion`. An ingestion of actions or statements adds `results.validation` |
| `datasetrestore` | `id`, `dataset_id`, `owner`, `actor`, `number`, `version_id`, `from_number`, `from_version_id`, `content_sha256`, `reason`, `created_at` | Item 4: one audited restore ([Restore](#restore-item-4)). Unique on (dataset_id, number); `owner` indexed; never changes |

Migration `0009_add_sectors_and_action_terms` (down revision `0008`) adds `sectorclassification`, the four `corporateaction` columns and `pitobservation.version`. Existing rows keep null in every new column, which reads as before. Migration `0010` adds `datasetrestore`.

### Dataset versions and lineage

A dataset starts at version 1. Three things add the next number to a store: a new ingestion into it ([Versions, labels and lineage](#versions-labels-and-lineage)), an actions or statements file ([Corporate-action and statement files](#corporate-action-and-statement-files)) and a restore ([Restore](#restore-item-4)). Numbers are never reused. Each version is an ordinary `datasetversion` row:

| Dataset kind | `datasetversion.key` | `sha256` | `meta` |
| --- | --- | --- | --- |
| `security_store` | `store:<dataset id>` | Digest of `{schema_version, bars_sha256, reference rows}`: the whole store's content. Sector rows are included only when the store has any, so a store without them keeps its digest | `label`, `source`, `synthetic`, `schema_version`, `settings`, `bars` (`sha256`, `rows`, `size`), row counts, `start`, `end`, `universes` |
| `universe_snapshot` | `snapshot:<dataset id>` | SHA-256 of the snapshot's Parquet bytes | `label`, `source`, `synthetic`, `universe`, `as_of`, `view`, `methodology`, `members` (id, ticker, bars, first and last session, applied actions), `bars`, `size`, `start`, `end`, `parent` |

The dataset id in the key keeps two owners' identical fixtures from colliding on (key, sha256). The `quality` column of a store version holds the status and configuration digest of the check run at registration.

The link's `lineage` records the PRD §8.2 G fields that `datasetversion` has no column for:

- `source` and `source_ids`, for example `quanta-fixture:synthetic-equities:seed=7`;
- `schema_version` (1);
- `parents`: `{dataset_id, version_id, key, version, sha256}` of each parent version;
- `code_revision`: the commit, as for runs;
- `adjustment`: the methodology applied, or "none" for raw records;
- `steps`, the transformation history:
  - a store has `generate`, then `store_raw` (with the bars' SHA-256 and the row counts), then `quality` (with the result id and status);
  - a snapshot has `universe_as_of` (universe, instant, members), then `adjust` (view, methodology, the action ids applied per member), then `materialize` (format, SHA-256, rows).

`GET /api/v1/data/datasets/{id}` returns the versions with their lineage.

## Timestamp semantics

Every observation distinguishes the four PRD §8.2 A times. They are ISO-8601 strings in UTC with an explicit `+00:00`. A naive time is refused.

| Time | Meaning | In the store |
| --- | --- | --- |
| Event time | When the thing happened | `event_time` of an observation (the end of the quarter it describes); a bar's session date; an action's `ex_date` |
| Publication time | When it became public | `published_at` of every action, observation, ticker interval and membership event; a bar's session close |
| Ingestion time | When Quanta received it | `ingested_at` (optional). Breaks ties between revisions published at the same instant. Ingested bars keep theirs in the version's receipts file (below); a bar without one was received when its version was created |
| Effective time | When it starts to apply | `effective_at` of observations (optional) and membership events; the start of an action's `ex_date` |

**Bar receipts.** An ingested bar's ingestion time is kept in a receipts file beside the bars, not in the bars file: it describes when Quanta received the bar, not the market, so it stays out of the bars' SHA-256 and every version digest. The same rows ingested at two different times are therefore the same content, and a repeated file still registers nothing.
- **Where.** `datasetversion.meta.bars.receipts` names the file (`sha256`, `rows`, `size`): one row per bar with `security_id`, `time` and `ingested_at`. Collection, quotas, restores and backups count it with the version's other files.
- **First receipt.** A bar repeated unchanged from the latest version (same session and values) keeps the time it was first received. A revised or new bar is stamped with the time Quanta read its page.
- **Without receipts.** Fixture stores, stream sinks and versions ingested before receipts have none. Their bars count as received at the version's creation time.
- **Reading.** The series endpoint returns `ingestion_time` (`bar` or `version`) and `received_at` (the version's creation time). With `bar`, each bar carries its own `ingested_at`. The Data Lab explorer shows them in an Ingested column.

**The visibility rule** is M1's `pit.visible`: a record is visible at instant `at` when `published_at <= at` and, if it has one, `effective_at <= at`. Among visible revisions of the same fact, `pit.as_of` returns the latest publication, with ties broken by ingestion time. A revision therefore supersedes the original only from its own publication, even though it describes the same earlier event.

**Conventions:**

- **`as_of`.** A date such as `2021-06-30` means the end of that day in UTC (`23:59:59.999999`), so a query sees everything published that day. A datetime must carry a time zone, or the request gets 422. With no `as_of`, the query uses now.
- **Bars.** A daily bar is known at its session close, taken as 21:00 UTC. A query sees the bars whose session closed at or before `at`.
- **Effective dates.** An action, a ticker interval or a membership event with a date takes effect at the start of that day, 00:00 UTC.
- **Facts.** An observation's key is (security, field, period). Two different revisions of one key that tie on every time are ambiguous: the query returns 409, and the duplicates rule reports them.
- **Tickers.** A ticker interval is visible from its `published_at`. A ticker resolves on the day of `at`.

## Corporate actions

Raw records, never changed by any view:

| `type` | Fields | Meaning |
| --- | --- | --- |
| `split` | `ratio` > 1 | New shares per old share; a 2:1 split is 2 |
| `reverse_split` | `ratio` < 1 | A 1:5 reverse split is 0.2 |
| `stock_dividend` | 1 < `ratio` < 2 | A 5% stock dividend is 1.05 |
| `cash_dividend` | `amount` > 0 | Cash per share, on the share basis of the ex-date |
| `delisting` | `reason`, `proceeds` | Ends the security's history. `proceeds` is the cash per share, 0 for a bankruptcy |
| `symbol_change` | `new_ticker` | Changes no price. `symbolhistory` holds the intervals |
| `rights_issue` | `ratio` N > 0, `price` S > 0 | N new shares offered per share held, at subscription price S per new share |
| `spin_off` | `ratio` n > 0, `other_security_id` | n shares of the spun-off security per share held. The spun-off security has its own bars from the ex-date |
| `merger`, `acquisition` | `cash` ≥ 0 and `ratio` ≥ 0, not both 0; `other_security_id` when `ratio` > 0 | Recorded on the target: `cash` per target share and `ratio` acquirer shares per target share (cash, stock or mixed consideration). Ends the target's history on the ex-date, like a delisting |

Rights issues, spin-offs, mergers and acquisitions came with build-queue item 8. Their factors are in [Rights issues, spin-offs, mergers and acquisitions](#rights-issues-spin-offs-mergers-and-acquisitions).

## Adjusted views

`GET …/securities/{security_id}/series?view=…&as_of=…` computes each view on read, from the raw bars and the actions visible at `as_of`. Each response names its `view`, its `methodology` (the text below), and `applied_actions`: the ids of the actions that changed at least one returned bar, by ex-date. It also lists the visible `actions`, any `delisting` (or merger or acquisition), and `factors`: by action id, the factor of each rights issue and spin-off, with its inputs, or the reason it is not applied.

**Notation.** For a bar on session t: `P_t` is the raw close. `r` is a share action's ratio (new shares per old). `r_t` is the product of the ratios of share actions with ex-date t, or 1 when there is none. `D_t` is the sum of cash dividends per share with ex-date t.

### Point in time

At instant `at`, the views use only:

- the bars whose session closed by `at`;
- the actions that are public (`published_at <= at`) and in effect (`ex_date` 00:00 UTC `<= at`).

An action whose ex-date is on or before the first returned bar changes nothing. A series "as of" a date before a split was announced, or announced but not yet effective, is the raw series (`test_a_view_as_of_a_date_before_the_split_was_known_is_raw`).

A rights issue's or spin-off's factor needs the ex-date close, and a stock deal's exit value needs the acquirer's close on the completion date. Each applies only once that session has closed by `at` (21:00 UTC). Before that, the action is listed but not applied (`test_a_factor_needing_an_ex_date_close_waits_for_that_close`).

### `raw`

Bars as stored.

### `split_adjusted`

Backward split adjustment. Each split, reverse split and stock dividend with ex-date x:

- multiplies every open, high, low and close before x by `1 / r`;
- multiplies every volume before x by `r`.

Bars on or after x are unchanged, so the series ends at the raw prices. Dollar volume (price × volume) equals the raw one on every bar.

Examples, for a bar before the ex-date with close 40 and volume 1,000:

- **2:1 split** (r = 2): 20 and 2,000.
- **1:5 reverse split** (r = 0.2): 200 and 200.
- **5% stock dividend** (r = 1.05): 38.095… and 1,050.

### `dividend_adjusted`

**Convention: the backward multiplicative factor, as CRSP and most data vendors apply it.**

1. Split-adjust as above.
2. For each cash dividend with ex-date x, multiply every price before x by `1 − r_x · D_x / C`. Here C is the raw close of the last session before x, and `r_x` converts D to that session's share basis (1 unless a share action shares the ex-date).

Volumes are split-adjusted only. On the ex-date the adjusted return is `P_x / (C − D_x)` when `r_x` = 1.

Worked example (`test_the_dividend_adjustment_convention_is_the_backward_factor`): closes 10.00, 10.50, 10.20, 10.40, with a 0.50 dividend going ex on the third session.

- The factor is 1 − 0.50 / 10.50 = 0.952380….
- The adjusted closes are 9.5238, 10.00, 10.20, 10.40.
- The ex-day return is 10.20 / 10.00 = 1.02.

### `total_return`

**Convention: dividends reinvested at the ex-date close, in the latest share basis.**

- `TR_0` is the split-adjusted close of the first returned bar.
- `TR_t = TR_(t−1) · r_t · (P_t + D_t) / P_(t−1)`.
- Open, high and low are scaled by `TR_t / P_t`, and volumes are split-adjusted.
- Each action belongs to the first bar on or after its ex-date.

The total-return index therefore equals the split-adjusted close at the first bar, and compounds every dividend from there.

Worked example (`test_total_return_matches_a_hand_computed_reference`), on the same closes and dividend:

| Session | Arithmetic | TR |
| --- | --- | --- |
| 0 | first close | 10.00 |
| 1 | 10.00 × 10.50 / 10.00 | 10.50 |
| 2 (ex-dividend) | 10.50 × (10.20 + 0.50) / 10.50 | 10.70 |
| 3 | 10.70 × 10.40 / 10.20 | 10.9098… |

Its ex-day return is 10.70 / 10.50 = 1.01905. The dividend-adjusted series gives 1.02 for the same session, so **the two views differ on ex-dates by design**:

- `dividend_adjusted` removes the dividend from the earlier prices;
- `total_return` adds it to the later ones.

With a 2:1 split on a fifth session (close 5.30), the index starts at 10.00 / 2 = 5.00 and its last value is 5.4549… × 2 × 5.30 / 10.40 = 5.5598….

### Rights issues, spin-offs, mergers and acquisitions

**Source.** The factors are those of the MSCI Corporate Events Methodology, May 2020 (<https://www.msci.com/eqb/methodology/meth_docs/MSCI_CEMethodology_May2020.pdf>):

- Appendix I, "PAF Formulas and Definitions" (formulas on pp. 83–85). The price adjustment factor is `PAF = [Cum Price Formula] / [Ex Price Formula]`:
  - rights issue: "If Issue P is < P(t) then [(P(t) * (Shares Before + Shares Issued) − Shares Issued * Issue P) / Shares Before] / [P(t)] else PAF=1";
  - spin-off, spun-off security traded on the ex-date: "[P(t) + Spun Off P(t) * Spun Off Shares Issued / Shares Before] / [P(t)]".
- Appendix I, "Terms/abbreviations" (pp. 86–87): P(t) is the "Closing price on the ex-date", and Spun Off P(t) the "Closing price of the spun off security on the ex-date".
- Section 2.1.2, "Deletion price" (p. 11): a target that has ceased trading is deleted "at a price that reflects the terms of the relevant deal", which for shares or cash and shares "is calculated based on the terms of the acquisition and the market price of the acquirer".

With N = Shares Issued / Shares Before, S = Issue P, n = Spun Off Shares Issued / Shares Before and Q = Spun Off P(t), the formulas are, with P the raw ex-date close:

| Event | PAF | Value per share V = P · (PAF − 1) |
| --- | --- | --- |
| Rights issue | (P · (1 + N) − N · S) / P when S < P; else 1 | N · (P − S) |
| Spin-off | (P + n · Q) / P | n · Q |

**Which view applies what.** The views below are this repository's own choice, built on the existing definitions above. They are not MSCI conventions:

- `raw`: nothing.
- `split_adjusted`: nothing. These events change no share basis of the security itself.
- `dividend_adjusted`: every price before the ex-date is multiplied by 1 / PAF, which is how a cash dividend is applied (V in place of D).
- `total_return`: V is counted as value paid in kind on the ex-date, like a dividend: `TR_t = TR_(t−1) · (P_t + V_t) / P_(t−1)`.

**Mergers and acquisitions.** The target's bars end before the ex-date (the completion date), and no view adds a bar. Following MSCI §2.1.2, the response's exit (`delisting`, with `type` merger or acquisition) values the target at `cash + ratio × the acquirer's close on the completion date`. It gives `proceeds`, `consideration` (cash, ratio, acquirer, the acquirer's close and session) and `delisting_return` = proceeds / last close − 1, reported and not compounded. A stock leg's proceeds are null until that session has closed. The acquirer's own share count rises by `ratio` per target share, which the fixture's shares-outstanding observations record.

**Worked examples** (`test_data_events.py`):

| Event | Inputs | Result |
| --- | --- | --- |
| Rights issue | Closes 19.50, 20.00, 18.40 (ex); N = 0.25, S = 12 | V = 0.25 × (18.40 − 12) = 1.60; PAF = 20.00 / 18.40 = 1.0870. Dividend-adjusted closes 17.94, 18.40, 18.40. Total return 19.50, 20.00, 20.00: no jump through the event |
| Rights issue, out of the money | S ≥ P | PAF = 1; the factor is reported as not applied, with the reason |
| Spin-off | Parent 48, 50, 40 (ex); child's ex-date close 20; n = 0.5 | V = 10; PAF = 50 / 40 = 1.25. Dividend-adjusted 38.40, 40, 40. Total return 48, 50, 50 |
| Cash acquisition | 33 cash | proceeds 33 |
| Stock merger | 0.75 acquirer shares; acquirer close 44 | proceeds 0.75 × 44 = 33 |
| Mixed merger | 10 cash + 0.5 acquirer shares; acquirer close 44 | proceeds 10 + 22 = 32 |

**Invariants**, tested on the corporate-events fixture for every event:

- **Total-return continuity.** Through each ex-date the total-return view recovers the return the fixture planted (to 1e-3 in log terms, the rounding of stored prices), so the event adds no jump of its own. On each ex-date the dividend-adjusted and total-return returns agree.
- **Share-count consistency.** Shares outstanding move by each event's terms. A rights issue multiplies them by 1 + N. A spin-off leaves the parent's unchanged and gives the spun-off security n × the parent's. The acquirer gains `ratio` shares per target share, and none for cash. `corporate_actions.entitlement` states what one share held before an event becomes.
- **Raw data is never overwritten.** Every view of every new action leaves the stored bars byte for byte (`test_raw_bars_are_byte_identical_after_every_view_of_the_new_actions`).
- **Lineage.** A snapshot's `adjust` step records `factors`: each member's PAFs with their inputs and the MSCI source.

### Delistings

A delisting adds no bar. The series ends at the last session. The response's `delisting` gives:

- the action id, `type`, the ex-date and the reason;
- `proceeds`;
- `delisting_return` = proceeds / last close − 1, which is −100% for the fixture's bankruptcy.

It is reported, not compounded into the index. Mergers and acquisitions are reported the same way (above).

### Cross-check

The fixture builds raw prices from planted total returns `r_t`. Each session, `P_t = P_(t−1) · e^(r_t) / r_t^share − D_t`. The total-return view recovers every planted return from the raw records alone, to within the four-decimal rounding of stored prices (`test_total_return_recovers_the_returns_the_fixture_planted`).

## Universes and identity

- **Security ids never change.** A ticker change ends one `symbolhistory` interval and starts another for the same id, and the bars form one history across the change. `GET …/securities?ticker=SYN.C&as_of=…` resolves a ticker to the security it named on that day.
- **Membership is a list of events.** For each (universe, security), the state at `at` is `pit.as_of` of its events: the latest event both public and in effect. Consequences:
  - an announced removal keeps the security a member until its effective date;
  - a late listing joins on the effective date of its addition, not at its announcement;
  - a delisted security is a member before its delisting date and not from that date.
- **The security master keeps delisted securities.** `GET …/securities?as_of=…` lists every security listed by then. A delisted, merged or acquired one has `status: "delisted"`, `delisted_on` and `exit_type`. A security not yet listed is omitted.

### The default universe of an ingested store

Build-queue item 2. Every ingested store has a universe, `ALL`, so snapshots, research store runs and risk portfolios work on uploaded data:

- **Members.** Every security of the store's latest version.
- **Joining.** A security joins at 00:00 UTC on its first session, published then.
- **Leaving.** It leaves from 00:00 UTC on the ex-date of a delisting, merger or acquisition the store records, published when that action was. When its bars stop before the store's last session, it leaves from the first session it misses. That is known only at that session's close (21:00 UTC), so a query before then still lists it.
- **Not a delisting.** Bars that stop do not make a security "delisted" in the master; only a recorded action does.
- **Still trading.** A security that trades to the store's last session stays a member.

The universe is derived on read from the bars (one DuckDB `GROUP BY` over the version's Parquet file) and the actions. It is never stored, so versions ingested before item 2 have it too. `GET /datasets/{id}` lists it in `universes`; each new ingested version records `universes: ["ALL"]` in its meta and the rule in its lineage (`default_universe`).

A snapshot is named per store version from version 2 on (`… · from <store> · v2`), so a new version makes a new snapshot; version 1 keeps the name snapshots always had.

## Quality rules

`POST /api/v1/data/datasets/{id}/quality` runs the configured rules on the store's latest version and stores the result. With no body (or `{}`), it runs the store's saved configuration ([below](#saved-configuration)), which is the six default rules until one is saved. With a body, it runs that configuration once (`config_version: null`). Every write also checks the version it makes, with the saved rules plus `schema`: registration (`trigger: registration`) and each ingestion (`trigger: ingestion`).

The six default rules:

| Rule | Fails when | Parameters (default) |
| --- | --- | --- |
| `missing_values` | A bar's price or volume, a share ratio, a dividend amount, a new ticker or an observation value is missing or not finite | `max_fraction` (0): the share of checked values allowed to be missing |
| `duplicates` | Two bars share (security, session); two actions share (security, type, ex-date); two revisions share (security, field, period, published, ingested); two membership events share (universe, security, effective, published); two ticker intervals share a start | none |
| `timestamp_order` | A security's bars do not strictly increase in stored order. An observation is published before its event or more than `max_lag_days` after it. Anything is ingested before it was published, or has an unreadable time | `max_lag_days` (400) |
| `price_sanity` | A price is at or below `min_price`; high is below low; high and low do not bracket open and close | `min_price` (0) |
| `volume_sanity` | A volume is negative, zero (unless allowed), or above `spike_multiple` times the security's median | `spike_multiple` (25), `allow_zero` (false) |
| `adjustment_consistency` | Several checks: <ul><li>a share ratio is not positive or does not fit its type;</li><li>on a share action's ex-date the raw close does not move by about `1 / r`: \|ln(P_x · r / P_prev)\| > `tolerance`;</li><li>a dividend is not below the previous close;</li><li>a rights issue lacks a positive ratio and price; a spin-off lacks a positive ratio or its spun-off security has no bar on the ex-date; a merger or acquisition has negative terms, no terms, or a share leg whose acquirer has no bars;</li><li>a symbol change has no ticker interval starting on its date;</li><li>bars continue after a delisting, merger or acquisition;</li><li>a close-to-close move beyond `max_unexplained_move` (in log terms) has no share action, rights issue or spin-off.</li></ul> | `tolerance` (0.25), `max_unexplained_move` (0.5) |

The opt-in rules (build-queue item 10; `GET /api/v1/data/quality/rules` lists every rule with its defaults and bounds). Each also reports `version`, `counts` by level and, where it has them, `metrics` and a `note`. A rule with nothing to check reports `skipped` with its note: no earlier version, too few returns, or daily bars for the session check.

| Rule | Flags | Parameters (default) |
| --- | --- | --- |
| `outliers` | Each security's log returns and log volumes scored z = 0.6745 (x − median) / MAD: a warning above `z_warn`, a failure above `z_fail`. Returns across one of the security's own action ex-dates are left out. A series with fewer than `min_observations` points or no spread is not scored. | `z_warn` (5), `z_fail` (10), `min_observations` (20), `check_volume` (true) |
| `distribution_drift` | Per security, the last `recent_sessions` sessions against the `reference_sessions` before them, or with `compare_versions` this version against `reference_version` (0: the previous one). See [Drift thresholds](#drift-thresholds). | `recent_sessions` (60), `reference_sessions` (250), `min_returns` (20), `ks_alpha_warn` (0.01), `ks_alpha_fail` (0.001), `psi_buckets` (10), `psi_warn` (0.1), `psi_fail` (0.25), `compare_versions` (false), `reference_version` (0) |
| `revisions` | Against `reference_version` (0: the previous version): bars whose open, high, low, close or volume changed, and bars removed, fail beyond `max_fraction` of the earlier version's bars and warn within it. With `flag_backfill`, a bar added inside a security's earlier history warns. Its counts agree with the [version diff](#version-diff-m5). | `reference_version` (0), `max_fraction` (0), `flag_backfill` (true) |
| `cross_asset` | A security missing a session that at least `presence_quorum` of the securities trading then had (or trading on one fewer had) fails. A return against the day's market (the median of at least `min_cross_section` returns) warns when its residual is more than `robust_k` robust deviations from the security's own residuals over time (at least `min_history` of them). Two securities with the same closes on all of at least `min_overlap` common sessions fail. | `presence_quorum` (0.5), `robust_k` (5), `min_cross_section` (5), `min_history` (20), `min_overlap` (20) |
| `market_calendar` | A bar on a weekend day or holiday of the calendar. With `check_missing`, a trading day missing between a security's first and last bar; a warning while the missing days stay within `max_missing_fraction`. | `check_missing` (true), `max_missing_fraction` (0) |
| `trading_session` | Intraday or tick times outside the calendar's session hours in its time zone, or without a time zone. Daily bars have no time of day and are skipped. | none |
| `schema` | A required table is missing, or a row lacks a field or has one of the wrong type. It records the store's schema version and, for an ingestion, the write-time `validate_schema` step. | none |

The calendar rules use the configuration's `calendar` (weekend days, holidays, time zone, session open and close). Without one, they use the synthetic calendar: Saturday and Sunday off, no holidays, UTC, 14:30 to 21:00.

#### Drift thresholds

- **Returns.** The two-sample Kolmogorov–Smirnov statistic D on log returns warns above c(α)·√((n + m)/(nm)) at `ks_alpha_warn` and fails above it at `ks_alpha_fail`, where c(α) = √(−ln(α/2)/2). This is the large-sample bound, used instead of a p-value so a stored result does not depend on which method a SciPy release picks.
- **Volume.** The population stability index Σ (p − q) ln(p/q) over `psi_buckets` reference quantile buckets. Shares are smoothed as (count + ½)/(n + k/2) over the k buckets either sample uses, so an empty bucket does not make the index infinite.
- **Why PSI has a second bound.** With no drift, nm/(n + m) times the index is close to χ² with k − 1 degrees of freedom, so the index grows as samples shrink. For 250 reference and 60 recent values its average is about 0.17, already above the conventional 0.1. An index is therefore flagged only above both `psi_warn` / `psi_fail` and χ²₁₋α,k−1 · (1/n + 1/m) at the KS alphas. In 20,000 simulated no-drift pairs (250 and 60, and 1,000 and 250 lognormal values, 10 buckets), 0.8% to 0.9% exceeded the bound at α = 0.01 and 0.12% to 0.14% at α = 0.001.

`GET /datasets/{id}/quality/drift` shows the comparison per security (`mode=window` with `recent_sessions` and `reference_sessions`, or `mode=version` with `base`), and with `security_id` that security's return histograms and volume buckets.

#### Saved configuration

`PUT /datasets/{id}/quality/config` saves a configuration as the store's next version, kept in the store's lineage with its SHA-256 and the history of earlier versions. Saving the current configuration again returns `unchanged: true` and no new version. `GET …/quality/config` returns it, or the default as version 0. A run on request without a body, and every write, use it and record `config_version` with the result.

**Configuration.** The request body is:

```json
{"rules": [{"id": "volume_sanity", "enabled": true, "severity": "error", "params": {"spike_multiple": 10}}]}
```

- Only the listed rules run, each at most once.
- An unknown rule or parameter, a value outside the parameter's bounds, a whole-number parameter with a fraction, a pair out of order (`z_warn` above `z_fail`), or an unknown time zone returns 422.

**Result.**

- Each rule reports `status`: `pass`, `fail`, `warn` (an opt-in rule's warnings only) or `skipped` (disabled, or nothing to check). It also reports its `severity`, the `count` of findings, up to five `examples` (each naming the table, security and session or record), and the `params` used.
- The overall `status` is:
  - `fail` when a rule of severity `error` fails;
  - `warn` when only `warn` rules fail;
  - `pass` otherwise.
- The stored row keeps the configuration and its SHA-256, so a result says exactly what was checked. Results are listed with `GET …/quality`, newest first.

`missing_values` also checks each new type's required terms (a rights issue's ratio and price, a spin-off's ratio and spun-off security). `duplicates` and `timestamp_order` cover sector rows: two rows sharing (security, scheme, effective from, published, ingested), and a row ingested before it was published.

**Validation of an ingested file.** An ingestion of actions or statements adds `validation` to the quality result of the version it makes: the records read, added and already stored, the dead letters by reason, and `status` (`warn` when any record was rejected, else `pass`). The Quality page shows it.

Both clean fixtures pass the six default rules, and a corrupted copy fails each one (`test_a_corrupted_copy_fails_each_rule`). At their defaults the opt-in rules find nothing in either fixture, except `cross_asset`, which warns on two 5% moves of one equity against the market (`test_both_fixtures_pass_the_new_rules_at_their_defaults`). A store is stored as given, faults included: raw data is kept, never repaired. A view that meets a missing or non-positive price returns 422 and points to the rules.

### Cross-source reconciliation

`POST /datasets/{id}/reconcile` compares a store version's bars (`version`, else the latest) with another of the owner's stores (`reference_dataset_id`, `reference_version`, else its latest). The pure module is `domain/data/reconcile.py`.

- **Matching.** The two sources have their own security ids, so rows are matched by ticker as of each session, from each store's symbol history (a security without history uses its current ticker), then by session. Tickers found in only one source are listed in the metrics and not compared.
- **Tolerances** (`params`):
  - `price_tolerance_bps` (default 5): an open, high, low or close more than this far from the reference's value is a failure;
  - `max_fraction` (default 0): the share of matched rows that may have such a price before the result fails;
  - `volume_tolerance` (default 0.05) with `check_volume` (default true): a volume more than this fraction apart, `|v − v_ref| / max(v, v_ref)`, is a warning, because consolidated and primary-venue volumes differ by design;
  - `check_missing` (default true): within the span both sources cover for a ticker, a session one has and the other lacks is a warning.
- **Stored result.** The result is kept as a quality result of the checked version, with `trigger: reconciliation`: its configuration names the reference (dataset, number, version id and digest), the parameters and the matching rule, and its one rule entry, `cross_source`, holds the findings and the metrics (matched rows, rows with a price outside the tolerance, volume and session differences, the maximum and median difference in bp). The Quality page runs it and lists it with the other results.
- **What it does not do.** It reports differences and does not say which source is right, and it does not change either store.

## Research runs on an as-of universe

`POST /api/v1/research/experiments/{id}/runs` accepts an optional body. A request without a body behaves exactly as before.

```json
{"store": {"dataset_id": "…", "universe": "SYN-BROAD", "as_of": "2022-12-30",
           "view": "total_return", "security_id": "syn-sec-0001"}}
```

**The request.**

1. The security must be a member of the universe at `as_of`. Otherwise the request gets 422 and nothing is materialized.
2. The request materializes the universe snapshot, or reuses the identical one: `POST …/universes/{universe}/snapshots` does the same. A snapshot is a new dataset version whose lineage names the store version.
3. The run is queued with a pin, `spec.dataset_version` = `{id, key, version, sha256, kind: "universe_snapshot", security_id, store}`. As with an M2 reproduction, the pin sits beside the specification, never inside it.

**Fingerprints.** The frozen specification is the experiment's own, so `config_sha256` equals that of the same specification on any data, and the digest golden values do not move. The specification still holds its own dataset section, which this run does not read.

**One path of its own data.** The pipeline must not draw anything from that unread section. A synthetic specification asks for alternative generated paths (`validation.seed_paths`); on a store run they would be paths of a different, generated market. The worker therefore hands the pipeline a copy of the specification whose dataset is marked single-path, without changing the pipeline, whose source is fingerprinted (gap analysis risk 3). The copy is never stored. As a result:

- `results.seeds.dataset` is null and `results.seeds.alternative_paths` is empty;
- the "other market paths" robustness check is skipped, with the reason "A data-lab snapshot is a single path of its own data; rely on walk-forward.";
- the random-timing seed is derived from the copy, so it differs from the seed of the same specification on its own synthetic data. It is the same for every rerun and reproduction of the store run;
- the research note's limitations say the data is one member of an as-of universe built from a labelled synthetic fixture, not historical.

**Ingested data.** A store run on an ingested store's `ALL` universe works the same way. Its `provenance.dataset` has `synthetic: false` and a label that starts "User-supplied, unverified ·", never "historical". A risk portfolio made from such a snapshot (`POST /api/v1/risk/portfolios/from-snapshot`) keeps the user-supplied label (`test_a_store_run_and_a_risk_portfolio_read_ingested_data`).

**The run.**

- The worker reads the snapshot's verified bytes, takes the member's bars, and runs the usual pipeline. The strategy contract is unchanged: one asset, a long or cash signal.
- The run's `provenance.dataset` names the snapshot:
  - `kind: "universe_snapshot"`;
  - its `key`, `version_id` and `version_sha256`;
  - a synthetic `label`, and `synthetic: true`;
  - `store`: the store dataset, universe, instant, view, security and snapshot dataset.
- `compare` does not read the new keys.

**Reruns and reproductions.**

- **A rerun** repeats the request on the store as it is now. M4 stores are immutable, so that is the same snapshot, and the verdict is `identical`.
- **A reproduction** reads the pinned snapshot's bytes. It gets 409 if they are gone or no longer verify.
- **Trial counting.** A store run's trial keys use the snapshot's digest and the security instead of the specification's dataset. Runs on other data are therefore distinct trials. The keys of every other run are unchanged.

## HTTP API

All paths start with `/api/v1/data`. Ownership is the research registry's: the signed-in account or the guest cookie. Another owner's dataset, and anything under it, returns 404. Responses carry `Cache-Control: no-store`. Loading a fixture and making a snapshot share a `data` budget of 20 a minute.

| Method | Path | Success | Purpose |
| --- | --- | --- | --- |
| POST | `/datasets/fixtures` | 201, or 200 when already loaded | Load a synthetic fixture. Optional body `{seed, fixture}`: seed 7 and `synthetic-equities` by default, or `synthetic-corporate-events`. Idempotent per owner, fixture and seed. 409 at 50 stores |
| GET | `/datasets` | 200 | The owner's datasets, each labelled, with its latest version |
| GET | `/datasets/{id}` | 200 | Detail: versions with meta, lineage, `restored_from` and `content_sha256`; `universes` (with `ALL` for an ingested store); recent quality results; and `restores`, the audit trail, newest first |
| GET | `/datasets/{id}/securities?as_of=&ticker=` | 200 | The security master as of an instant, with tickers, status and delisting date; `ticker` resolves a ticker on that day |
| GET | `/datasets/{id}/securities/{security_id}/series?view=&as_of=` | 200 | A view (`raw` by default) with methodology, applied action ids, visible actions, delisting and bars |
| GET | `/datasets/{id}/universes/{universe}?as_of=` | 200 | The members at an instant, with tickers. 404 for an unknown universe |
| POST | `/datasets/{id}/universes/{universe}/snapshots` | 201, or 200 when identical | Body `{as_of, view}` (`total_return` by default). 422 when the universe is empty then; 409 at 200 snapshots |
| GET | `/datasets/{id}/observations?as_of=&security_id=&field=` | 200 | The latest revision of each fact visible at the instant |
| GET | `/datasets/{id}/sectors?as_of=&security_id=&scheme=` | 200 | Item 8. Each security's sector in force and published at the instant, with its ticker then, the `schemes` and their `scheme_label` |
| POST | `/datasets/{id}/quality` | 201 | Run the saved rules (or a configuration sent as the body) and store the result |
| GET | `/datasets/{id}/quality/config` | 200 | The saved quality configuration and its version (0: the default) |
| PUT | `/datasets/{id}/quality/config` | 200 | Save a configuration as the next version |
| GET | `/datasets/{id}/quality/drift` | 200 | Distribution drift per security; one security's histograms with `security_id` |
| GET | `/quality/rules` | 200 | Every rule with its defaults and bounds, the calendars and the default configuration |
| GET | `/datasets/{id}/quality` | 200 | The stored results, newest first |
| GET | `/datasets/{id}/securities/{security_id}/series?version=` | 200 | M5: `version` reads an earlier version's bars (default the latest) |
| GET | `/datasets/{id}/actions?as_of=&security_id=&type=` | 200 | M5. The corporate actions known at the instant, with the ticker on the ex-date, and the types present |
| GET | `/datasets/{id}/diff?base=&target=&against=&change=&security_id=&offset=&limit=` | 200 | M5. Summary, changed fields and securities, source comparison and one page (at most 500) of changes. `against` compares with another dataset of the owner's |
| DELETE | `/datasets/{id}` | 204 | M5. Delete a dataset no run, portfolio or derived dataset uses; 409 names what uses it |
| DELETE | `/datasets/{id}/versions/{number}` | 204 | M5. Delete one unused version; 409 when it is the only one (delete the dataset) or in use |
| POST | `/datasets/{id}/versions/{number}/restore` | 201 | Item 4. Optional body `{reason}` (up to 500 characters). Registers version `number`'s content as a new version with an audit record ([Restore](#restore-item-4)). 409 for the latest version, for content the latest already holds, for a version later actions or statements were added to, for a snapshot, and for bytes that are gone or no longer verify; 404 for another owner's dataset or a missing version |
| GET | `/usage` | 200 | M5. Retained and staged bytes against the cap, counts against limits, the ingestion caps |
| POST | `/ingest?format=&name=` or `&dataset_id=` | 201 | M5. The request body is the file (`format` `csv`, `parquet` or `sqlite`; a SQLite file needs `table`). Settings in the query: `kind` (`bars` by default, `actions` or `statements`, which need `dataset_id`), `table`, `filename`, `symbol`, `timezone`, `currency`, `asset_class`, `delimiter`, `synthetic`, `page_rows`, `columns` (JSON). Returns the job. 413 over the upload cap, 409 over the quota, for a taken name or for actions into a fixture |
| POST | `/ingest/rest` | 201 | M5. JSON body: the same settings and `url`, plus `records_key`, `next_key`, `page_param`. Signed-in owners and allowlisted https hosts only |
| GET | `/jobs` | 200 | M5. The owner's ingestion jobs, newest first |
| GET | `/jobs/{job_id}` | 200 | M5. One job: state, statistics, checkpoint, result |
| POST | `/jobs/{job_id}/resume` | 200 | M5. Continue a `paused` or resumable `failed` job from its checkpoint. 409 for a completed or non-resumable job |
| GET | `/jobs/{job_id}/dead-letters?offset=&limit=` | 200 | M5. The rejected rows, by row number, with reasons and counts per reason |
| DELETE | `/jobs/{job_id}` | 204 | M5. Delete a job record and its staged files (not the dataset it made) |

Invalid views, dates and naive times return 422. The series, universe, observation, snapshot and quality endpoints need a `security_store` (409 for a snapshot); detail and quality results work for both kinds.

Uploads, REST ingestion, resumes and deletes share the `data` budget of 20 a minute with fixtures and snapshots. Every new route is owner-scoped: another owner's dataset, version or job returns 404, as do uploads naming another owner's `dataset_id`. The read routes are what a later read-only desktop view (M13) needs; M5 adds no desktop code.

## The synthetic fixture

`fixtures.synthetic_equities(seed=7)` is a pure function of its seed. It describes eight made-up companies over 756 weekday sessions from 2020-01-02. The dates only give the records a time axis.

- **Names.** Tickers are `SYN.A` to `SYN.H`, and `SYN.K` after the ticker change. Companies are "Synthetic Company A" to "H". Security ids are `syn-sec-0001` to `syn-sec-0008`.
- **Universe.** It has one, `SYN-BROAD`.
- **Prices** come from a seeded random walk per security.
- **Earnings.** Every security reports quarterly earnings per share about five weeks after each quarter.

| Security | Planted events |
| --- | --- |
| `syn-sec-0001` SYN.A | 2:1 split (announced 20 sessions ahead); quarterly cash dividends, halved per share after the split |
| `syn-sec-0002` SYN.B | 1:5 reverse split; removal from the universe announced 10 sessions before it takes effect |
| `syn-sec-0003` SYN.C, then SYN.K | Ticker change; quarterly cash dividends |
| `syn-sec-0004` SYN.D | 5% stock dividend |
| `syn-sec-0005` SYN.E | A 120-session slide, then a bankruptcy delisting with proceeds 0; leaves the universe that day |
| `syn-sec-0006` SYN.F | Its 2021Q2 earnings restated, published a quarter after the original |
| `syn-sec-0007` SYN.G | Lists at session 300; joins the universe at session 320, announced at 310 |
| `syn-sec-0008` SYN.H | Quarterly cash dividends |

Prices are stored to four decimals. The test fixture `Fixture.facts` names every planted event, with its dates and action ids.

**Sectors.** Each security has a sector in the synthetic scheme `SYN-SECTORS`, from its listing. Two reclassifications are planted. SYN.C moves to "Communication" at session 500, announced at 490. SYN.F moves to "Financials" at session 380, published late at session 390. The scheme's label says it is not GICS, ICB or any vendor's classification, and its sector names are generic words.

### The corporate-events fixture

`fixtures.synthetic_corporate_events(seed=7)`, loaded with `{"fixture": "synthetic-corporate-events"}`, has seven made-up companies over 504 weekday sessions from 2020-01-02 and one universe, `SYN-EVENTS`. It is labelled synthetic, like the first. It is a separate fixture so that the equities fixture, and the exercises that count its members, are unchanged.

| Security | Planted event |
| --- | --- |
| `syn-evt-0001` SYN.R | Rights issue at session 200, announced at 180: one new share per four held (N = 0.25) at 70% of the close at notice |
| `syn-evt-0002` SYN.P | Spins off `syn-evt-0003` at session 260, announced at 240: half a share per share held |
| `syn-evt-0003` SYN.S | Lists on the spin-off's ex-date |
| `syn-evt-0004` SYN.Q | The acquirer: issues shares in two mergers |
| `syn-evt-0005` SYN.T | Acquired for cash at session 300, announced at 270 |
| `syn-evt-0006` SYN.U | Merged into SYN.Q for shares at session 330, announced at 300 |
| `syn-evt-0007` SYN.V | Merged into SYN.Q for cash and shares at session 420, announced at 390 |

Raw prices come from planted total returns, so the invariants above are checked against known values. On a rights issue's ex-date `P = (C · e^r + N · S) / (1 + N)`. On a spin-off's ex-date `P = C · e^r − n · Q`, with Q the spun-off security's first close. Shares outstanding are point-in-time observations.

## Sectors, point in time

A row of `sectorclassification` says a security is in `sector` of `scheme` from `effective_from` (inclusive) to `effective_to` (exclusive, or open), as published at `published_at`. Rows are never rewritten:

- **A reclassification** is a new row.
- **Closing the old interval.** A revision of the old interval closes it: a row with the same (security, scheme, effective from) and a later publication.

`domain/data/sectors.in_force(rows, at)` returns each (security, scheme)'s classification in force at `at` and published by then:

1. Each interval's latest visible revision is found by `pit.as_of`. A revision is visible when published by `at` and in effect (`effective_from` 00:00 UTC ≤ `at`).
2. Of those, the intervals that contain the day of `at` remain.
3. When two remain, the later `effective_from` wins.

A late-published reclassification is therefore invisible until its publication. A query between its effective date and its publication sees the old sector (`test_a_late_published_reclassification_is_not_seen_before_its_publication`). A property test checks that no query reveals anything published after it. Sector data is synthetic fixture data only.

## Ingestion (M5)

### Adapters

`services/adapters.py` defines `SourceAdapter`, which satisfies the `MarketDataProvider` protocol of `services/market_data.py` (`kind`, `symbols`, `describe`, `bars`) and adds what ingestion needs: `source()` (name, checksum, size, source ids), `columns()` and `page(cursor, first_row)`, which returns one page of raw records and the next cursor. There are three adapters:

| Adapter | Reads | Cursor |
| --- | --- | --- |
| `CsvAdapter` | A UTF-8 file (BOM allowed), any one-character delimiter, header row required. Rows are numbered by their line in the file | Row offset |
| `ParquetAdapter` | A Parquet file through DuckDB (no new dependency). Zoned timestamps are read as epoch milliseconds, so the zone is kept | Row offset, in file order |
| `SqliteAdapter` | One base table (`table`) of the `main` schema of an uploaded SQLite file, opened read-only and immutable, with `trusted_schema` off and defensive mode on | Row offset, in rowid order |
| `RestAdapter` | JSON pages from an https endpoint: records under `records_key` (`data`), the next cursor under `next_key` (`next`), sent back as `page_param` (`page`) | The server's cursor |

**Database files are untrusted input.** The SQLite adapter reads one base table of the `main` schema, never a view, and takes no SQL from the request: `table` must be an identifier (`[A-Za-z_][A-Za-z0-9_]{0,63}`), and the check and every read name the same `"main"."<table>"`. The file is opened read-only and immutable, with `trusted_schema` off and defensive mode on. The same rows give the same bars, byte for byte, whether they arrive as CSV or SQLite. **Native DuckDB database files are refused:** DuckDB's storage format is not hardened against crafted files, so opening one in the worker would trust it. Export a DuckDB table to Parquet (`COPY prices TO 'prices.parquet'`) and upload that. A network database is not read: it needs stored credentials, which wait on the data-source decision.

The REST adapter uses `httpx` with a 10 s timeout, no redirects, a 16 MiB response cap and at most 50,000 records a page. Transport errors, 429 and 5xx answers are transient and retried; other answers fail the page. Tests inject an `httpx.MockTransport` (`adapters.TRANSPORT`); no test makes a network call, and Quanta ships no real data.

### Retry and resume

`adapters.retry` retries a transient failure with exponential backoff (4 attempts; 0.5 s, 1 s, 2 s, capped at 8 s) and counts retries in the job statistics. When retries run out the job fails **resumable**.

An ingestion is read page by page (`page_rows`, default 5,000 for files). After each page the job writes the page's accepted and rejected records to its scratch area (`api_storage/ingestion/<job_id>/page-NNNNNN.jsonl`, `dead-NNNNNN.jsonl`) and only then commits the checkpoint (`pages_done`, `cursor`, `rows_read`). A crash between the two redoes that page and overwrites its file, so a resumed job never duplicates a row; deduplication at assembly is a second guard. `POST /jobs/{id}/resume` rebuilds the adapter from the staged source (files) or the URL (REST) and continues from the checkpoint. A job holds a lock file while it runs; a lock older than 10 minutes is taken as stale.

### A lab job, with hard caps

An ingestion runs as a lab job (`labjob`, migration 0011; [LABS_OPERATIONS.md](LABS_OPERATIONS.md#lab-jobs)), separate from the research queue so it never blocks a research run. The upload or resume waits up to `wait` seconds and answers with the record, or with the job (202) when it has not ended; the web app then polls the job and offers Cancel job. A cancel stops between pages; the record keeps its last saved page and a resume continues from there. Each attempt works under the hard caps below and pauses when its time budget is spent; the record is then `paused`, and a resume continues it:

| Cap | Signed-in | Guest |
| --- | --- | --- |
| Upload size | 64 MiB | 4 MiB |
| Rows read | 1,000,000 | 50,000 |
| Pages | 5,000 | 500 |
| Time per request | 60 s | 10 s |
| REST sources | Allowlisted hosts | No (403) |

Guests are owners whose id starts with `guest:`, as in M3. A job over the row or page cap fails, not resumable.

The upload route streams the body and stops at the cap. The app's 1.5 MB guard on request bodies (`core/http.py`) and the 1500k nginx limit (`frontend/deploy/nginx.conf`) exempt `/api/v1/data/ingest` for that reason; every other route keeps them, and the origin check still applies.

Job records need no new table: each job is an `artifact` row (kind `ingestion_job`, producer `data_ingestion`) whose `provenance` holds its state, settings, statistics, checkpoint and result.

### Validation and normalisation

`domain/data/ingest.py` is pure and has no I/O.

- **Schema.** The required fields are `time`, `open`, `high`, `low`, `close` and `volume`, plus `symbol` or `security_id` unless a single `symbol` setting names the security. Headers match case-insensitively, with aliases (`date`, `timestamp`, `datetime`, `day`; `ticker`; `vol`) and an explicit `columns` mapping. A missing column fails the job before any row is read, not resumable.
- **Timestamps.** A `YYYY-MM-DD` value is the session date as given. Otherwise the value is epoch seconds (milliseconds above 10^11) or ISO-8601. An ISO time without a zone is rejected (`naive_timestamp`) unless the `timezone` setting (an IANA name) says which zone it is in. Every instant is normalised to UTC; the session date is the date in the `timezone` setting, else in UTC. The `normalize_timestamps` step counts conversions.
- **Dead letters.** A rejected row is kept with its row number, reason and the raw record: `missing_field`, `bad_number`, `non_finite`, `bad_timestamp`, `naive_timestamp`, `out_of_range` (before 1900 or after 2100), `bad_symbol`, `duplicate_conflict`. At most 10,000 are kept per job; the count is exact.
- **Duplicates.** An exact duplicate of a (security, session) record is dropped and counted. A record that disagrees with an earlier one is a dead letter (`duplicate_conflict`, naming the kept row); the first record wins.
- **Order.** Records may arrive in any order. Those that arrive before a session already seen are counted as `out_of_order`, and the stored bars are sorted by security and session.

### Versions, labels and lineage

A completed ingestion registers an immutable M4 `security_store` version: one Parquet blob of the bars (volume as DOUBLE) and security and ticker rows. `name` makes a new dataset; `dataset_id` adds a version to one of the owner's ingested datasets. Version numbers are never reused, even after a deletion (the counter is in the dataset's lineage JSON). Content identical to the latest version registers nothing and the job reports `unchanged`.

Ingested data is labelled **user-supplied**: `origin` is `user_supplied`, `synthetic` is false and the label says "provenance not verified by Quanta". Nothing user-supplied is called historical or verified. An upload may set `synthetic=true`, which labels it synthetic.

Each version's lineage records `source_ids` (`upload:sha256:<sha>` or `rest:<url>`), `provenance: "user-supplied"`, the previous version, the adapter and its version, the settings, the schema version, the checksums (`source_sha256`, `bars_sha256`, `base_sha256`, `version_sha256`), the job id, `default_universe` (the rule above), and the steps `fetch`, `validate_schema`, `normalize_timestamps`, `deduplicate`, `order`, `dead_letters`, `store_raw` and `quality`. The quality rules run on every ingestion (`trigger: "ingestion"`).

**Digests.** A version's `base_sha256` is the M5 digest of its bars and securities. When the store holds no ingested action or statement, the version's digest is that digest, byte for byte as before item 2: re-uploading the same file is still `unchanged`. Otherwise the digest covers the base and every ingested action and statement row up to that version.

### Corporate-action and statement files

Build-queue item 2. `kind=actions` or `kind=statements` reads a CSV or Parquet file of corporate actions or financial statements into an ingested store (`dataset_id`). The pure module is `domain/data/ingest_reference.py`, and it reuses the bar rules for numbers, symbols, time zones and dead letters.

| Kind | Required columns | Optional |
| --- | --- | --- |
| `actions` | `type`, `ex_date`, `published_at`, and `symbol` or `security_id` | `ratio`, `amount`, `price`, `cash`, `proceeds`, `other_security_id`, `reason`, `id` |
| `statements` | `field`, `period`, `value`, `event_time`, `published_at`, and `symbol` or `security_id` | `effective_at`, `id` |

- **Point in time.** Every time is normalised to UTC. A naive time is a dead letter unless `timezone` is set. Each bare date has the conservative reading:
  - `published_at`: the end of that day (in `timezone`, else UTC), so a record is never visible before it could have been known;
  - `event_time`: the end of that day;
  - `ex_date`: the session, in effect from 00:00 UTC;
  - `effective_at`: the start of that day.

  The views, the master, the universes and the observations then read the rows with the usual rules.
- **Ingestion time.** Quanta stamps every accepted record's `ingested_at` with the instant it read the record's page.
- **Dead letters.**
  - `unknown_type`.
  - `unsupported_type`: symbol changes, because an ingested store's tickers come from its bars.
  - `missing_field` and `bad_terms`, for the terms each type needs.
  - `unknown_security`: the symbol, or the spun-off or acquiring security, is not in the store.
  - `bad_name`, and the bar reasons.
  - `duplicate_conflict`. Within a file, two records that share a key but differ conflict: an action's key is (security, type, ex-date), a statement revision's is (security, field, period, published). A record that differs from a stored row with its key also conflicts, because stored rows are never rewritten.

  A record already stored is counted, not added. A file whose records are all already stored is `unchanged`. A file with no usable record fails.
- **A new version.** Accepted rows are added to the store's tables with `version` set to the new version's number. The version reuses the latest version's bars blob and securities. Reads of an earlier version (`series?version=1`) leave later rows out. The lineage adds `stamp_ingestion_time` and `store_reference` (the table, the rows added and the version whose bars it reuses).
- **Validation.** The validation summary goes into the version's quality result (above).
- **Deletion.** Deleting a version deletes the rows it added. A version whose rows a later version includes is refused (409) until the later versions are deleted.

### Event and series layers

Build-queue item 15. Seven more kinds go into an ingested store (`dataset_id`) as a new version: `trades`, `quotes`, `book` (order-book levels), `indicators` (economic series), `rates` (interest-rate curve points), `fx` (exchange rates) and `commodities` (spot and futures prices). The pure module is `domain/data/ingest_events.py`. Like actions and statements, it reuses the bar rules for numbers, symbols, time zones and dead letters.

| Kind | Required columns | Optional |
| --- | --- | --- |
| `trades` | `time`, `price`, `size`, and `symbol` or `security_id` | `side` (buy, sell, B, S), `trade_id`, `venue` |
| `quotes` | `time`, `bid`, `ask`, `bid_size`, `ask_size`, and `symbol` or `security_id` | `venue` |
| `book` | `time`, `side` (bid, ask), `level` (1 is the best), `price`, `size`, and `symbol` or `security_id` | |
| `indicators` | `series_id`, `period`, `value`, `event_time`, `published_at` | `effective_at`, `unit` |
| `rates` | `curve_id`, `tenor`, `as_of` (the curve date), `value`, `published_at` | |
| `fx` | `time` (the observation or fixing), `rate` (quote currency per one base unit), and `pair` (`EUR/USD`, `EURUSD`) or `base` and `quote` | `bid`, `ask`, `fixing` (the benchmark or source), `published_at` |
| `commodities` | `commodity` (a root such as `CL`), `as_of` (the price's date), `price` | `delivery` (contract month, `YYYY-MM`, `YYYYMM` or a date; none is spot), `unit` (`USD/bbl`), `venue`, `published_at` |

- **Storage.** A layer is one Parquet file per kind on the store version: `meta.layers[kind] = {sha256, rows, size}`. The file holds the whole layer. A new file of a kind replaces that kind's layer in the new version; the earlier version keeps its own file. Later versions of any kind (new bars, actions, statements, restores) keep every layer. A version digest folds its layers in (`layers_base_sha256` is the digest without them), so a store without layers keeps the digest it always had.
- **Tick time.** Event times are instants in UTC with microseconds. Epoch numbers are read as seconds, milliseconds, microseconds or nanoseconds by their size. A longer fraction is cut to microseconds and counted as `converted`. A bare date is not a tick: it is a `date_only` dead letter.
- **Point in time.** Indicators, rates, FX and commodities follow the statement rules: a bare `published_at` or `event_time` is the end of that day, a bare `effective_at` its start. A later publication of the same fact is a revision: an indicator's series and period, a curve's tenor and date, a pair's time and fixing, a commodity's contract, date and venue. `as_of` returns the latest revision of each fact published by then, never a later one. An FX or commodity record without `published_at` counts as published at its observation: the FX time (a bare date is the end of that day), or the end of the commodity price's date.
- **Currencies and contracts.** A currency is a three-letter code (the ISO 4217 form; the list itself is not checked), and a pair's two must differ; a pair is stored as `EUR/USD` with its `base` and `quote`. A contract month is stored as `YYYY-MM`. Commodity prices may be zero or negative: futures have settled below zero (WTI's May 2020 contract settled at -37.63 USD a barrel on 20 April 2020).
- **Units.** Rates are stored as decimal fractions. `rate_unit` (`percent`, the default; `decimal`; `bps`) says what the file's values are, and the lineage records it. A tenor is `ON`, `TN`, `SN` (also `O/N`) or a count of days, weeks, months or years (`3M`, `10Y`), and is stored with its length in years (ON is 1/365; a month is 1/12).
- **Dead letters.** `date_only`, `bad_price`, `bad_size`, `bad_side`, `bad_level`, `bad_tenor`, `bad_currency`, `bad_delivery`, and the bar reasons. Within a file, two records with the same key but different values are a `duplicate_conflict`; exact repeats are dropped and counted. A trade's key is its `trade_id` when it has one, else every column.
- **Checks, not rejections.** Crossed and locked quotes are kept and counted. Each book snapshot (security and time) is checked for gaps in its levels, prices out of order and a best bid at or above the best ask. FX rates are counted when bid is above ask (`crossed`), when the rate lies outside its own bid and ask (`outside_spread`), and when a file has both a pair and its inverse (`inverse_pairs`). Commodity prices are counted when negative, zero, or dated after their contract month (`after_delivery`). The counts go into the version's quality result and the `check` step of its lineage.
- **Ingestion time.** Every record carries the time Quanta first read it. Ingesting the same file again registers nothing (`unchanged`). A changed file keeps the first ingestion time of each record it repeats.
- **Reads.** `GET /datasets/{id}/layers/{kind}` returns a version's rows (latest by default, or `version`). Events filter by `security_id` and by time (`start` inclusive, `end` exclusive). Series filter by `series` (the indicator, curve, pair such as `EUR/USD`, or commodity) and take `as_of`. A filter that does not apply to the kind is refused (422). `limit` (up to 5000) and `offset` page the rows. The Explorer page shows a version's layers in the same way.
- **Quota, deletion and backups.** A layer file is a content-addressed blob like the bars: it counts toward the owner's quota once, it is collected only when no remaining version names it, a restore checks it is still kept, and the backup tool's `verify` expects it in the archive.
- **Not yet.** No currency conversion or futures roll is applied: FX and commodity layers are read as stored. No adjustment applies to ticks, and the simulator does not replay ingested ticks. The version diff compares bars only, so two versions that differ only in a layer show no bar changes; their `meta.layers` digests show the difference.

### REST sources

A server-side fetch is a request-forgery risk, so REST ingestion is off by default. `QUANTA_INGEST_REST_HOSTS` lists the allowed host names (comma-separated); when it is empty every REST request returns 403. The URL must be https, on a listed host, without credentials. Guests cannot use it.

## Version diff (M5)

`services/dataset_diff.py` joins two versions' bars in DuckDB on (security, session) and classes each record as added, removed, changed (any field `IS DISTINCT FROM` the other) or unchanged. The answer has:

- the summary counts;
- the number of changed records per field;
- the securities added, removed and changed;
- the source comparison: `modified` when the two versions' source checksums differ, `content_modified` when their content digests differ (a restored version's is its source's, so it compares equal to it);
- each side's version, checksum and source ids;
- one page of changes (`offset`, `limit` up to 500, filters `change` and `security_id`), ordered by security and session, each with the changed fields and the values before and after.

`against` compares with a version of another of the owner's datasets. A version whose blob is missing returns 409.

## Restore (item 4)

PRD §8.2 H. `POST /datasets/{id}/versions/{number}/restore` brings back an earlier version of a store without rewriting history.

- **A new version.** The restore registers the next number (numbers are never reused). The new version names the same bars blob as version `number`, so it costs no quota, and copies its `meta` and `quality`. It also records `restored_from` (`{number, version_id, sha256, content_sha256}`) and `content_sha256`. Its own `sha256` is a digest of the restore (`{schema_version, restore_of, number}`), because the store keeps one row per (key, sha256).
- **Its lineage.** The source's `source`, `source_ids`, `provenance`, `parents`, `adjustment`, `adapter`, `settings` and `checksum` are copied. `previous` is the latest version before the restore. `restored_from` and `restore` (`{id, actor, at, reason}`) are added, and the steps are `restore`, then `quality` copied from the source.
- **The audit record.** A `datasetrestore` row is written in the same transaction: who (`actor`, the owner id), when, which version became which, the content digest and the reason. Detail returns them as `restores`, newest first. The row is never updated, and it outlives the versions it names: deleting version `number` or the restored version keeps it. Deleting the dataset deletes it.
- **Nothing to restore: 409.** Restoring the latest version is refused rather than treated as a no-op, so a client always knows whether a version was made. Restoring content the latest version already holds (it was restored before, or re-uploaded) is refused the same way.
- **Rows a restore cannot leave out: 409.** Action, statement and sector rows apply to every version after the one that added them, and rows are never rewritten. A version that a later version added such rows to therefore cannot be restored; delete those later versions first. A bars-only store, the common case, is always restorable.
- **Verified bytes.** The source's blob is read and verified under the blob store's guard before the commit, so it cannot be collected in between; missing or altered bytes return 409.
- **Same content, same answer.** Re-uploading a file whose content a restored version holds returns that version (`unchanged`), the newest holding it. The diff of a restored version against its source is empty, with `content_modified` false.
- **Securities.** The security master and ticker intervals are shared by every version of a store, as before: a restore does not remove securities a later upload added. They have no bars in the restored version.
- **The page.** The Versions page has a Restore action on every row it can apply to. A disabled action says why in its tooltip. It opens an in-app confirmation (the design system's `Modal`, not a browser dialog) that names the new number and asks for an optional reason. Restored versions are tagged "Restored from vN", and the audit trail is listed under the table.

## Deletion, quota and blob collection (M5)

- **Delete.** `DELETE /datasets/{id}` removes a dataset, its versions, reference rows and quality results. `DELETE /datasets/{id}/versions/{n}` removes one version when the dataset has another, with the action and statement rows it added (only when no later version includes them). Both refuse (409, naming the users) while a research run (pinned version, read version or store), a risk portfolio or a derived dataset (a snapshot's parents) uses it. A job's record is deleted separately and never deletes data.
- **Blob collection.** Blobs are content-addressed and can be shared between versions and owners. After a deletion only the deleted versions' blobs are candidates, and a candidate is removed only when no remaining version names its hash. Registration and collection hold the same lock (a thread lock plus `flock` on `api_storage/datasets/.guard`), so a blob being registered is never collected.
- **Quota.** Each owner's retained bytes (each unique blob once, staged ingestion files and, since M13, each unique stored market-simulation result once) are capped: `QUANTA_DATA_QUOTA_BYTES` (default 1 GiB) for signed-in owners and `QUANTA_DATA_GUEST_QUOTA_BYTES` (default 64 MiB) for guests. A fixture load, snapshot or ingestion that would exceed it returns 409 with a message naming the quota; deleting datasets, versions, jobs or simulations frees room. `GET /usage` reports the bytes (`datasets`, `staging`, `simulations`, `used`, `cap`, `free`), the counts (with `simulations` and `max_simulations`) and the limits. Every lab's caps are listed in [LABS_OPERATIONS.md](LABS_OPERATIONS.md#caps-and-quotas).
- **Storage interface.** `services/blob_store.py` defines `BlobStore` (put, get, exists, size, delete, local path, guard) and `ScratchStore`, with local implementations over the `api_storage` volume. Object storage can be added behind them later.

## Simulator datasets (M5, risk 5)

A new historical simulator run keeps its bars in the dataset store: one blob addressed by the SHA-256 of `json.dumps(bars, sort_keys=True)` (the same id the run's `dataset_id` always had) and a `trading_bars` version keyed `trading:<symbol>`. `simulator_market` reads bars through `datasets.trading_bars`, which reads that blob and falls back to the `TradingDataset` row, so runs stored before M5 still open. No `TradingDataset` row is written any more; the table stays for old runs. Like those rows, trading versions belong to no owner and are shared by content: they count toward no quota, are never deleted, and their blobs are never collected.

## Pages (M5)

The Financial Data Lab (`/data-lab`, in the Research platform navigation group) has ten pages sharing a dataset choice (`?dataset=`):

| Page | Path | What it shows |
| --- | --- | --- |
| Catalog | `/data-lab` | Datasets with origin badge, kind, versions, size, sessions, quality; load either fixture; delete; storage usage |
| Explorer | `/data-lab/explorer` | A security's series chart (recharts) and bars, views raw, split-adjusted, dividend-adjusted and total return (raw drawn behind for comparison), an as-of picker (UTC) and a version picker; methodology, actions with their terms and factors, and the delisting, merger or acquisition with its consideration |
| Ingestion | `/data-lab/ingestion` | Upload CSV or Parquet bars, corporate actions or statements, with column mapping, symbol, time zone and delimiter; jobs with state and statistics; resume; dead letters with reasons, paged |
| Versions and diff | `/data-lab/versions` | Versions with source, checksum and quality; restore an earlier version with an in-app confirmation and see the restore audit trail (item 4); delete a version; diff any two with filters, paging and before/after cells |
| Lineage | `/data-lab/lineage` | Sources and parent datasets, derived datasets, and each version's steps with the recorded fields |
| Quality | `/data-lab/quality` | Rule results per run, with counts, examples, notes and the config version, and an ingestion's validation; run the saved rules again. The rule editor includes, enables and sets the severity and parameters of each rule and the calendar, checks bounds and ordered pairs before saving, and saves the next version (history listed). The drift panel compares windows or versions per security, with return and volume histograms |
| Corporate actions | `/data-lab/actions` | Actions known at an instant, with their terms, filtered by type and security |
| Point in time | `/data-lab/point-in-time` | Securities and tickers, universe members (with `ALL` for an ingested store), the sectors in force and published, and the latest fundamentals revision known at an instant. A panel starts a research run on a member of the universe as of the instant, under a chosen view, in one of the owner's experiments |
| Pipeline designer | `/data-lab/pipelines` | Start from a template (a replay template takes the chosen dataset) or from an earlier run, edit the specification as JSON, see every problem from `POST /streams/validate` as you type and the graph in columns, set the event bound and a title, and run it as a lab job with its progress and a Cancel job button. The draft is kept in this browser only ([Streaming pipelines](#streaming-pipelines)) |
| Streaming monitor | `/data-lab/streams` | The owner's runs; for one run its label, headline counts, how it ended and whether it is reproducible, the replayed and written versions, a timeline of emitted, processed, queued and dead-lettered events in virtual time, per-stage metrics, dead letters and late events (each exportable as CSV). Open the run in the designer, queue the simulation its simulator sink made ready, or delete it |

Synthetic data carries a "Synthetic — not historical" badge everywhere it appears, and a page notice when any dataset is synthetic; user-supplied data carries "User-supplied — unverified". The badge always has words and a symbol, never colour alone. The client is `features/data/api/client.ts`; uploads send the raw file with a 120 s timeout. The page logic (diff rows, pager, badge, lineage, as-of, action terms, factors, validation, universes and the store-run request) is tested in `features/data/**/*.test.ts`.

## Streaming pipelines

PRD §8.2E. A pipeline is configuration, not code: a JSON graph of one source, stages and sinks, run deterministically on a virtual clock as a queued lab job. The domain code is `backend/quanta/domain/data/streaming/`; the service is `backend/quanta/services/streams.py`. The initial version streams simulated events, replayed dataset versions and hand-written events. It has no live external connection.

### The specification

`{"tick_ms", "nodes": [...], "edges": [...]}`. Each node has an `id` and a `type`. An edge joins `source` to `target`, from the `out` port or, for a watermark stage, from its `late` side output.

- **Graph rules.** Node ids are unique. There is exactly one source and at least one sink. A source has no input and a sink no output. Every other node has exactly one input (no merges) and at least one output. Every node is reachable from the source, and there is no cycle.
- **Order rules.** Deduplication, watermarks, the dataset sink and the simulator sink need a `normalize_time` stage upstream; the two sinks also need `validate_schema` upstream, so they only ever see well-formed events.
- **Bounds.** At most 20 nodes, 40 edges and 1,000 inline events; queues of at most 100,000 events.
- `POST /api/v1/data/streams/validate` returns every problem as `{path, message}` without running anything, and the stages' order when the specification is valid. A run with an invalid specification gets 422 with the same list.

### Events

An event is a flat record: `id`, `kind` (`trade`, `quote` or `bar`), `symbol`, `time` and the kind's fields. The declared schema `market_events_v1` requires:

| Kind | Fields |
| --- | --- |
| `trade` | `price` (positive), `size` (positive), `side` (`buy` or `sell`) |
| `quote` | `bid` and `ask` (positive), `bid_size` and `ask_size` (at or above 0); bid below ask |
| `bar` | `open`, `high`, `low`, `close` (positive), `volume` (at or above 0); high at or above low, open and close between them |

In flight, an event also carries the source's sequence number, the virtual time it arrived at and, once `normalize_time` has read it, its event time in UTC milliseconds.

### Sources

| Type | What it emits |
| --- | --- |
| `simulated` | Seeded synthetic trades, quotes and bars: a random walk per symbol, delivered with network latency and jitter, so out of order. Optional faults, as shares of the events: duplicates, conflicting duplicates, malformed events, naive local times and late arrivals. Labelled "Simulated stream: synthetic events generated in code, not market data." |
| `replay` | A stored version's bars, one event per bar at its session close, ordered by (event time, security). `speed` maps event time to virtual time; without it every event arrives at once. Only the owner's own stores can be replayed (another owner's id is a 404, as for every dataset read). Labelled as a replay of the version's own label, so a synthetic fixture stays synthetic. |
| `inline` | Hand-written events, each with its arrival time. Labelled as hand-written, not market data. |

### Stages

| Type | What it does |
| --- | --- |
| `validate_schema` | Checks each event against `market_events_v1` for the kinds it accepts. A rejection is a dead letter with its reason. |
| `normalize_time` | Reads `time` as ISO-8601 or epoch seconds into UTC milliseconds. A time without a zone is read in the stage's `timezone`, or rejected as `naive_timestamp` when it has none. A date alone is not an event time. |
| `dedup` | Drops a repeat of a key (`id`, or the whole `content`) seen within `window_ms` of event time. With the id as key, a repeat whose content differs is a `duplicate_conflict` dead letter, and the first is kept. |
| `watermark` | Reorders by event time behind a watermark: the largest event time seen minus `max_out_of_orderness_ms`. Buffered events before the watermark are released in (event time, arrival) order. An event behind the watermark is late by the difference: up to `allowed_lateness_ms` it is emitted at once and flagged late, beyond that it goes to the `late` port. |
| `inject_faults` | Seeded failures to exercise retries: each attempt fails transiently with `transient_rate`, and an event fails for good with `permanent_rate`. |

Every stage and sink has a bounded input queue (`capacity`, default 1,000) with a policy for when it is full:

- `block` leaves the event with its producer, which stops taking input until there is room. A blocked source falls behind its arrival schedule and its lag grows; nothing is lost.
- `shed_newest` drops the offered event.
- `shed_oldest` drops the queue's oldest event and takes the new one.

Dropped events are counted as `shed` on the stage that dropped them. A stage may also have `rate_per_s`, which caps what it takes per tick. A `retry` policy (attempts, initial backoff, multiplier, maximum backoff) holds a transiently failing event and tries again on the virtual clock. The last failure, a permanent failure or a schema rejection sends the event to the dead letters with its stage, reason and attempts.

Dead-letter reasons: `missing_field`, `bad_type`, `non_finite`, `bad_value`, `bad_symbol`, `unknown_kind`, `too_many_fields`, `crossed_quote`, `inconsistent_bar`, `bad_timestamp`, `naive_timestamp`, `out_of_range`, `duplicate_conflict`, `permanent_failure` and `retries_exhausted`. `GET /streams/templates` returns each with its explanation.

### Sinks

- **`preview_sink`** keeps the first `keep` events (at most 200) in the run document.
- **`dataset_sink`** rolls bar events up to daily bars and registers them as the next version of the owner's user-supplied store named `dataset_name`, creating it on the first run.
  - **Roll-up.** A bar's session is the UTC date of its event time. Bars of one symbol and session become one bar: the first open, the highest high, the lowest low, the last close and the summed volume. Trades and quotes are counted and left out.
  - **Labels.** The store is synthetic when the stream was: a simulated source, or a replay of a synthetic version. A replay of a user upload, or hand-written events, stay user-supplied ("provenance not verified by Quanta"). A stream never makes data look historical.
  - **Lineage.** The version's lineage names the run, the specification's SHA-256 and the run's digest. A replay also names the version it replayed as its parent. The pipeline's `validate_schema` stage is recorded as the write-time schema check, which the `schema` quality rule then reports.
  - **Unchanged content.** Content equal to an existing version registers nothing, as for any ingestion.
  - **Limits.** A pipeline writes at most one dataset, and a dataset sink cannot write into a fixture (409).
- **`simulator_sink`** maps one symbol's events to a market simulation's external event stream ([MARKET_SIMULATOR.md](MARKET_SIMULATOR.md#an-external-event-stream)) and keeps the resulting configuration in the run. `POST /streams/runs/{id}/simulations` queues that simulation. No simulation starts inside a stream job.

### Runs

`POST /api/v1/data/streams/runs` with `{"spec", "max_events", "title"}` queues a lab job of kind `stream` (LABS_OPERATIONS.md, "Lab jobs"). It answers 201 with the stored run when the job ends within `wait` seconds, and 202 with the job otherwise.

The request is refused before it is queued in these cases:

- an invalid specification (422);
- a replay of a dataset that is not the owner's (404);
- a dataset sink naming a fixture (409);
- the stored-run cap: 50 runs, 10 for a guest (409).

A run reads at most `max_events` source events (at most 5,000) and stops after `QUANTA_STREAM_MAX_WALL_MS` of wall-clock time (20,000 by default). `stop_reason` says which bound stopped it: `max_events`, `wall_time` or `tick_limit`.

**Determinism.** Processing time is a virtual clock that moves in steps of `tick_ms` while anything is queued and jumps to the next arrival otherwise. Nothing sleeps. The wall clock is read only to enforce the bound and never enters the output or the digests. The same specification, seed, input and `max_events` therefore give the same `output_sha256`, `metrics_sha256` and `run_sha256`. A run stopped by the wall clock may stop at a different point each time.

**The run document.** It holds:

- the specification snapshot;
- each stage's metrics: received, processed and emitted counts, shed events, dead letters by reason, retries, duplicates, late events accepted and dropped, queue depth (final and peak), ticks blocked, lag, throughput and peak rate per second;
- a timeline of at most 200 points: per stage, processed and emitted events, queue depth, dead letters, late events and watermarks;
- dead letters and late events (counts exact, up to 500 of each kept);
- each sink's events and digest;
- any simulation configuration a simulator sink made ready.

The document is canonical JSON stored under `STORAGE/streams/` by its SHA-256, checked on every read, and counted toward the owner's byte quota (`GET /data/usage`, `bytes.streams`). The run is one `artifact` row (kind `stream_run`) with the specification, source, digests, headline counts and outputs as its provenance. No migration was needed.

**Cancel.** The runner reaches a safe point every 50 ticks, where a cancelled job stops. The run row, a dataset version and the job's close commit in one transaction, so a cancel that arrives while a run is being stored leaves neither the run nor the version.

**Delete.** `DELETE /streams/runs/{id}` removes the run and then its document when no other run names it. A dataset version the run wrote stays; that store has its own delete.

| Method | Path (under `/api/v1/data/streams`) | Status | What it does |
| --- | --- | --- | --- |
| GET | `/templates` | 200 | The starting pipelines, node types, dead-letter reasons and a run's limits |
| POST | `/validate` | 200 | Every problem with a specification, or the stages' order |
| POST | `/runs` | 201 or 202 | Queue a run |
| GET | `/runs` | 200 | The owner's runs, newest first |
| GET | `/runs/{id}` | 200 | A run with its document |
| POST | `/runs/{id}/simulations` | 201 or 202 | Queue the simulation a simulator sink made ready (`sink` picks one) |
| DELETE | `/runs/{id}` | 204 | Delete a run |

## Limits

- **What ingestion reads.** Adapters ingest daily bars, corporate actions (not symbol changes) and financial statements. Universe membership is not ingested: an ingested store has only its derived `ALL` universe. Sectors come only from the synthetic fixture. There is no vendor adapter and no real data.
- **Streams are simulated, replayed or hand-written.** There is no live external connection or subscription, and a run is bounded (5,000 source events, 20 seconds of wall-clock time).
- **Time budget per attempt.** An ingestion job works for at most 60 s (10 s for a guest) and then pauses; a resume continues it.
- **Corporate actions not modelled.**
  - A spun-off security that does not trade on the ex-date (MSCI's "detached" case).
  - Rights traded separately (MSCI's `Right P(t)` variants).
  - Tender offers, and elections between cash and stock.
  - A target that keeps trading after its deal's ex-date: the quality rules flag it.
  - The acquirer's own PAF when it issues shares.

  Cross-source reconciliation, drift, calendar and session validation are not implemented.
- **Daily bars, one session close.** The 21:00 UTC close is a convention for the fixture, not an exchange calendar.
- **Counts and bytes.** An owner can keep 50 stores and, separately, 200 snapshots, and a byte quota (above). An owner at a limit deletes unused datasets or versions to make room. A failed registration can still leave an orphan blob, which counts toward no one's quota and is collected only if a version naming it is later deleted.
- **Experiment summaries name the specification's dataset.** An experiment's list and detail views label it from its specification (for example "Geometric Brownian motion · seed 42"), even when its runs read a store. Each run's provenance and the research note name the snapshot.
- **Single-asset runs.** A research run reads one member of a universe, because the strategy contract is single-asset (gap analysis risk 7). Portfolio runs over a whole universe are later work.
- **Engine fingerprint.** The data-lab modules are not in `provenance.ENGINE_SOURCES`, so adding them did not mark old runs' reruns as "Research engine" changed. A later change to an adjustment formula does not reach existing snapshots either: a snapshot is materialized once per (store, universe, instant, view) and reused, so a rerun reads the snapshot its original read. Only a new request uses the new formula. The snapshot's lineage records the methodology it was built with.
- **Research UI.** A store run starts from the Data Lab's Point-in-Time page, which posts to the research API. The research pages themselves do not offer it yet.
- **Idempotency keys.** A repeated `Idempotency-Key` on a run start returns the first run even if the second request named a different store source, as for any other body.
