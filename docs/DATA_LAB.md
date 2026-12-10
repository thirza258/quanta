# Data lab: point-in-time store, security master, corporate actions and universes

Milestone M4 of [ADVANCED_LABS_GAP_ANALYSIS.md](ADVANCED_LABS_GAP_ANALYSIS.md) §8 (PRD [§8.2](ADVANCED_LABS_PRD.md) A–C, F and G). It adds an owner-scoped security store with point-in-time reads, raw corporate actions, adjusted views computed on read, as-of universes, a configurable quality rule engine and dataset lineage. A research run can read one member of an as-of universe from it.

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
| `corporateaction` | `dataset_id`, `id`, `security_id`, `type`, `ex_date`, `published_at`, `ingested_at`, `ratio`, `amount`, `new_ticker`, `proceeds`, `reason` | Raw records as published |
| `pitobservation` | `dataset_id`, `id`, `security_id`, `field`, `period`, `value`, `event_time`, `published_at`, `ingested_at`, `effective_at` | One revision of one fact |
| `universemembership` | `dataset_id`, `id`, `universe`, `security_id`, `member`, `effective_at`, `published_at`, `ingested_at` | A join (`member` true) or a departure |
| `dataqualityresult` | `id`, `owner`, `dataset_id`, `version_id`, `trigger`, `status`, `config` (JSON), `config_sha256`, `results` (JSON), `created_at` | One stored run of the rules. `trigger` is `registration` or `request` |

### Dataset versions and lineage

Each dataset has, for now, one version, number 1. It is an ordinary `datasetversion` row:

| Dataset kind | `datasetversion.key` | `sha256` | `meta` |
| --- | --- | --- | --- |
| `security_store` | `store:<dataset id>` | Digest of `{schema_version, bars_sha256, reference rows}`: the whole store's content | `label`, `source`, `synthetic`, `schema_version`, `settings`, `bars` (`sha256`, `rows`, `size`), row counts, `start`, `end`, `universes` |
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
| Ingestion time | When Quanta received it | `ingested_at` (optional). Breaks ties between revisions published at the same instant |
| Effective time | When it starts to apply | `effective_at` of observations (optional) and membership events; the start of an action's `ex_date` |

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

**Deferred:** mergers, acquisitions, spin-offs and rights issues. Registering a store that holds one is refused with a message that says so. Their adjustment rules depend on terms (exchange ratios, cash legs, subscription prices) that the synthetic fixture does not model. They are left to a later milestone rather than given a rule nobody tests.

## Adjusted views

`GET …/securities/{security_id}/series?view=…&as_of=…` computes each view on read, from the raw bars and the actions visible at `as_of`. Each response names its `view`, its `methodology` (the text below), and `applied_actions`: the ids of the actions that changed at least one returned bar, by ex-date. It also lists the visible `actions` and any `delisting`.

**Notation.** For a bar on session t: `P_t` is the raw close. `r` is a share action's ratio (new shares per old). `r_t` is the product of the ratios of share actions with ex-date t, or 1 when there is none. `D_t` is the sum of cash dividends per share with ex-date t.

### Point in time

At instant `at`, the views use only:

- the bars whose session closed by `at`;
- the actions that are public (`published_at <= at`) and in effect (`ex_date` 00:00 UTC `<= at`).

An action whose ex-date is on or before the first returned bar changes nothing. A series "as of" a date before a split was announced, or announced but not yet effective, is the raw series (`test_a_view_as_of_a_date_before_the_split_was_known_is_raw`).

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

### Delistings

A delisting adds no bar. The series ends at the last session. The response's `delisting` gives:

- the action id, the ex-date and the reason;
- `proceeds`;
- `delisting_return` = proceeds / last close − 1, which is −100% for the fixture's bankruptcy.

It is reported, not compounded into the index.

### Cross-check

The fixture builds raw prices from planted total returns `r_t`. Each session, `P_t = P_(t−1) · e^(r_t) / r_t^share − D_t`. The total-return view recovers every planted return from the raw records alone, to within the four-decimal rounding of stored prices (`test_total_return_recovers_the_returns_the_fixture_planted`).

## Universes and identity

- **Security ids never change.** A ticker change ends one `symbolhistory` interval and starts another for the same id, and the bars form one history across the change. `GET …/securities?ticker=SYN.C&as_of=…` resolves a ticker to the security it named on that day.
- **Membership is a list of events.** For each (universe, security), the state at `at` is `pit.as_of` of its events: the latest event both public and in effect. Consequences:
  - an announced removal keeps the security a member until its effective date;
  - a late listing joins on the effective date of its addition, not at its announcement;
  - a delisted security is a member before its delisting date and not from that date.
- **The security master keeps delisted securities.** `GET …/securities?as_of=…` lists every security listed by then. A delisted one has `status: "delisted"` and `delisted_on`. A security not yet listed is omitted.

## Quality rules

`POST /api/v1/data/datasets/{id}/quality` runs the configured rules on the store's tables and stores the result. With no body, it runs every rule with its defaults. A store is also checked once at registration (`trigger: registration`).

| Rule | Fails when | Parameters (default) |
| --- | --- | --- |
| `missing_values` | A bar's price or volume, a share ratio, a dividend amount, a new ticker or an observation value is missing or not finite | `max_fraction` (0): the share of checked values allowed to be missing |
| `duplicates` | Two bars share (security, session); two actions share (security, type, ex-date); two revisions share (security, field, period, published, ingested); two membership events share (universe, security, effective, published); two ticker intervals share a start | none |
| `timestamp_order` | A security's bars do not strictly increase in stored order. An observation is published before its event or more than `max_lag_days` after it. Anything is ingested before it was published, or has an unreadable time | `max_lag_days` (400) |
| `price_sanity` | A price is at or below `min_price`; high is below low; high and low do not bracket open and close | `min_price` (0) |
| `volume_sanity` | A volume is negative, zero (unless allowed), or above `spike_multiple` times the security's median | `spike_multiple` (25), `allow_zero` (false) |
| `adjustment_consistency` | Several checks: <ul><li>a share ratio is not positive or does not fit its type;</li><li>on a share action's ex-date the raw close does not move by about `1 / r`: \|ln(P_x · r / P_prev)\| > `tolerance`;</li><li>a dividend is not below the previous close;</li><li>a symbol change has no ticker interval starting on its date;</li><li>bars continue after a delisting;</li><li>a close-to-close move beyond `max_unexplained_move` (in log terms) has no share action.</li></ul> | `tolerance` (0.25), `max_unexplained_move` (0.5) |

**Configuration.** The request body is:

```json
{"rules": [{"id": "volume_sanity", "enabled": true, "severity": "error", "params": {"spike_multiple": 10}}]}
```

- Only the listed rules run, each at most once.
- An unknown rule or parameter, or a value that is not a number from 0 to 1e9 (or a boolean where one is expected), returns 422.

**Result.**

- Each rule reports `status`: `pass`, `fail` or `skipped` (disabled). It also reports its `severity`, the `count` of findings, up to five `examples` (each naming the table, security and session or record), and the `params` used.
- The overall `status` is:
  - `fail` when a rule of severity `error` fails;
  - `warn` when only `warn` rules fail;
  - `pass` otherwise.
- The stored row keeps the configuration and its SHA-256, so a result says exactly what was checked. Results are listed with `GET …/quality`, newest first.

The clean fixture passes every rule. A corrupted copy fails each one (`test_a_corrupted_copy_fails_each_rule`). A store is stored as given, faults included: raw data is kept, never repaired. A view that meets a missing or non-positive price returns 422 and points to the rules.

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
| POST | `/datasets/fixtures` | 201, or 200 when already loaded | Load the synthetic fixture. Optional body `{seed}` (default 7). Idempotent per owner and seed. 409 at 50 stores |
| GET | `/datasets` | 200 | The owner's datasets, each labelled, with its latest version |
| GET | `/datasets/{id}` | 200 | Detail: versions with meta and lineage, and recent quality results |
| GET | `/datasets/{id}/securities?as_of=&ticker=` | 200 | The security master as of an instant, with tickers, status and delisting date; `ticker` resolves a ticker on that day |
| GET | `/datasets/{id}/securities/{security_id}/series?view=&as_of=` | 200 | A view (`raw` by default) with methodology, applied action ids, visible actions, delisting and bars |
| GET | `/datasets/{id}/universes/{universe}?as_of=` | 200 | The members at an instant, with tickers. 404 for an unknown universe |
| POST | `/datasets/{id}/universes/{universe}/snapshots` | 201, or 200 when identical | Body `{as_of, view}` (`total_return` by default). 422 when the universe is empty then; 409 at 200 snapshots |
| GET | `/datasets/{id}/observations?as_of=&security_id=&field=` | 200 | The latest revision of each fact visible at the instant |
| POST | `/datasets/{id}/quality` | 201 | Run the rules (optional configuration) and store the result |
| GET | `/datasets/{id}/quality` | 200 | The stored results, newest first |

Invalid views, dates and naive times return 422. The series, universe, observation, snapshot and quality endpoints need a `security_store` (409 for a snapshot); detail and quality results work for both kinds.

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

## Limits

- **Synthetic data only.** There is no ingestion API, no CSV or vendor adapter, and no upload. Ingestion adapters with retry, a catalogue, version diffs and the lineage viewer are M5.
- **One version per dataset.** A store is registered once. Appending or correcting data as a new version is M5. The rows' publication and ingestion times already support it: the store is append-only by design.
- **Deferred actions.** Mergers, acquisitions, spin-offs and rights issues are not modelled. Cross-source reconciliation, drift, calendar and session validation are not implemented.
- **Daily bars, one session close.** The 21:00 UTC close is a convention for the fixture, not an exchange calendar.
- **Nothing is deleted.** Snapshots, datasets and their bytes are kept; there is no delete endpoint yet. An owner can keep 50 stores and, separately, 200 snapshots: a store run on a new instant or view makes a snapshot, and must not use up the room fixtures need. An owner at a limit stays there until deletion exists (M5). A failed registration can leave an orphan blob in the content-addressed store, which is harmless.
- **Experiment summaries name the specification's dataset.** An experiment's list and detail views label it from its specification (for example "Geometric Brownian motion · seed 42"), even when its runs read a store. Each run's provenance and the research note name the snapshot.
- **Single-asset runs.** A research run reads one member of a universe, because the strategy contract is single-asset (gap analysis risk 7). Portfolio runs over a whole universe are later work.
- **Engine fingerprint.** The data-lab modules are not in `provenance.ENGINE_SOURCES`, so adding them did not mark old runs' reruns as "Research engine" changed. A later change to an adjustment formula does not reach existing snapshots either: a snapshot is materialized once per (store, universe, instant, view) and reused, so a rerun reads the snapshot its original read. Only a new request uses the new formula. The snapshot's lineage records the methodology it was built with.
- **No frontend.** The pages of PRD §8.3 (catalogue, explorer, corporate actions explorer, PIT explorer, quality dashboard, lineage viewer) are M5. The research UI does not offer a store run yet.
- **Idempotency keys.** A repeated `Idempotency-Key` on a run start returns the first run even if the second request named a different store source, as for any other body.
