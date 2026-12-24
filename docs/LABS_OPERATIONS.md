# Labs operations

This runbook is for operators of the four advanced labs: the market simulator, the research workbench, the risk lab and the data lab ([ADVANCED_LABS_PRD.md](ADVANCED_LABS_PRD.md)). It lists the settings the labs added, how to run the research worker, the migrations, how to back up, the caps and quotas per owner, deletion, the practical exercises and the known limits. Each lab's own guide has the details:

- [MARKET_SIMULATOR.md](MARKET_SIMULATOR.md) and [ORDER_BOOK.md](ORDER_BOOK.md);
- [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md), including the M8 model registry;
- [RISK_LAB.md](RISK_LAB.md);
- [DATA_LAB.md](DATA_LAB.md);
- [DATABASE_MIGRATIONS.md](DATABASE_MIGRATIONS.md).

Every dataset the labs ship is synthetic and labelled so. Simulated and hypothetical results are never actual performance.

## Environment variables

The `QUANTA_` variables that M1 to M13 read. Variables not listed here (`DATABASE_URL`, `REDIS_URL`, `JWT_SECRET`, `ALLOWED_ORIGINS`, the AI provider settings) predate the labs; see the [backend guide](../backend/README.md).

| Variable | Default | Read by | Meaning |
| --- | --- | --- | --- |
| `QUANTA_STORAGE` | `backend/storage` | all | Root of the storage volume: the SQLite database by default, dataset blobs, simulation results, ingestion scratch and the JWT secret |
| `QUANTA_DATA_DIR` | `backend/data` | research, data | Historical datasets read by research imports |
| `QUANTA_SANDBOX` | `guided` | research | Sandbox runtime for strategy code: `guided` or `docker` |
| `QUANTA_RESEARCH_WORKERS` | min(4, CPUs) | research | Sandbox threads per process; Compose sets 2 |
| `QUANTA_RESEARCH_QUEUE` | 8 | research | Active research jobs across all processes before a start gets 503 |
| `QUANTA_WORKER` | `embedded` | research | `embedded` (the API runs jobs) or `external` (a worker process runs them) |
| `QUANTA_WORKER_CONCURRENCY` | 2 | research | Jobs one external worker runs at once |
| `QUANTA_WORKER_POLL` | 1 | research | Seconds between polls |
| `QUANTA_WORKER_GRACE` | 20 | research | Seconds a stopping worker waits before it releases its jobs |
| `QUANTA_WORKER_HEALTH_FILE` | unset | research | File the worker touches on every poll, for a health check |
| `QUANTA_JOB_LEASE` | 30 | research | Job lease in seconds, renewed every third |
| `QUANTA_JOB_ATTEMPTS` | 2 | research | Claims before an expired lease fails the job |
| `QUANTA_RUN_DEADLINE` | 900 | research | Seconds per run attempt |
| `QUANTA_GUEST_RUN_DEADLINE` | 600 | research | Seconds per run attempt for a guest; the smaller of this and `QUANTA_RUN_DEADLINE` applies |
| `QUANTA_GIT_COMMIT` | unset; the Docker image bakes in its build argument | research | Commit recorded in provenance; otherwise `git rev-parse HEAD` ([Image and commit](#image-and-commit)) |
| `QUANTA_IMAGE` | unset; the Docker image bakes in its build argument (`quanta-backend:local`) | research | Image name recorded in provenance ([Image and commit](#image-and-commit)) |
| `QUANTA_LAB_JOB_WAIT` | 30 | lab jobs | Seconds a create waits for its lab job before answering 202 with the job; a request's `wait` overrides it, up to 120 ([Lab jobs](#lab-jobs)) |
| `QUANTA_STREAM_MAX_WALL_MS` | 20000 | stream runs | Wall-clock bound of one stream pipeline run; a run stopped by it says `wall_time` and is not reproducible ([DATA_LAB.md](DATA_LAB.md#streaming-pipelines)) |
| `QUANTA_SIM_JOB_*`, `QUANTA_RISK_JOB_*`, `QUANTA_INGEST_JOB_*`, `QUANTA_STREAM_JOB_*` | see [Lab jobs](#lab-jobs) | lab jobs | Per kind: `DEADLINE`, `GUEST_DEADLINE`, `ATTEMPTS`, `CONCURRENCY`, `ACTIVE`, `GUEST_ACTIVE`, `QUEUE` |
| `QUANTA_MODEL_MIN_OOS_BARS` | 126 | models | Out-of-sample bars a version needs before Approved |
| `QUANTA_DATA_QUOTA_BYTES` | 1 GiB | data, simulator | Bytes a signed-in owner may retain ([Caps and quotas](#caps-and-quotas)) |
| `QUANTA_DATA_GUEST_QUOTA_BYTES` | 64 MiB | data, simulator | Bytes a guest may retain |
| `QUANTA_INGEST_REST_HOSTS` | empty (REST off) | data | Comma-separated https hosts a REST ingestion may reach |
| `QUANTA_ENGINE_LIB` | the built library | simulator, research | Path of the C++ engine library; its SHA-256 is recorded in provenance |
| `QUANTA_SIM_THREADS` | hardware, at most 8 | simulator | Engine threads per request; the Docker image sets 2 |
| `QUANTA_API_IMAGE` | `quanta-api:latest` | build only | Base image of `backend/Dockerfile.sandbox` (a build argument) |
| `QUANTA_AUDIT_RETENTION_DAYS` | `365` | API | Days an audit event is kept; older ones are deleted when the API starts |
| `QUANTA_TEST_POSTGRES_URL` | unset | tests only | Runs the migration tests on Postgres too |
| `QUANTA_ENGINE_CORPUS` | unset | tests only | Writes the engine's differential-test corpus |

The worker and the API must agree on `DATABASE_URL`, `QUANTA_STORAGE`, `QUANTA_DATA_DIR`, `QUANTA_SANDBOX`, `QUANTA_IMAGE` and `QUANTA_GIT_COMMIT`. Compose shares the first four through `x-research-env` in `compose.yaml`, and builds the API and the worker from one build definition, so they bake in the same image and commit.

### Image and commit

`backend/Dockerfile` declares two build arguments and copies them into the image's environment: `QUANTA_IMAGE` (default `quanta-backend:local`) and `QUANTA_GIT_COMMIT` (default empty). Compose passes both from the shell or `.env` that runs it (`build.args` in `compose.yaml`), and tags the api and worker image with `QUANTA_IMAGE` (`image:`), so the recorded name is the image that runs. The build context excludes `.git`, so the commit must be given when building. `scripts/build-images.sh` does that: it passes the checkout's `git rev-parse HEAD`, tags the backend image `quanta-backend:<short commit>` unless `QUANTA_IMAGE` is set, and hands its arguments to `docker compose build`:

```bash
scripts/build-images.sh
docker compose up -d
```

It refuses a checkout with uncommitted changes to tracked files, since the image would not be the commit it records; `QUANTA_ALLOW_DIRTY=1` builds it anyway and records `<commit>-dirty`. A plain `docker compose build` still works but records no commit. `backend/tests/test_build_images.py` runs the script against a stub `docker`.

They are build-time values: changing them needs a rebuild, not only a restart. A runtime `environment:` entry would override the baked value, so Compose sets none. An empty commit is recorded as "not recorded" (`code_revision_source` `unknown`). The Reproducibility Report (`/research/runs/:runId/report`) shows both, and compares them with `GET /api/v1/research/environment`, which reports the API process's own values.

## Running the worker

Research runs and studies go through the research queue (`researchjob`). Market simulations, risk reports and ingestion go through the lab queue (`labjob`, [Lab jobs](#lab-jobs)). One worker process serves both, with separate claims and threads, so lab work never takes a research run's slot.

- **Development and tests.** `QUANTA_WORKER=embedded` (the default): the API process runs the jobs. Nothing else to start.
- **External.** Start the API with `QUANTA_WORKER=external`, then one or more workers. From `backend/`:

  ```bash
  QUANTA_WORKER=external .venv/bin/uvicorn quanta.main:app
  .venv/bin/python -m quanta.execution.worker                  # poll and run jobs
  .venv/bin/python -m quanta.execution.worker --once           # run what is queued, then exit
  .venv/bin/python -m quanta.execution.worker --concurrency 4
  ```

- **Compose.** The `worker` service runs `python -m quanta.execution.worker` with the API's image, volumes and research settings. Scale it with `docker compose up -d --scale worker=2`. Its health check fails when `QUANTA_WORKER_HEALTH_FILE` is more than 60 s old.

The worker applies pending migrations when it starts. On SIGTERM it stops claiming, gives running jobs `QUANTA_WORKER_GRACE` seconds and releases the rest to the queue. Leases, recovery, cancellation and deadlines are described in [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md#running-the-worker).

## Lab jobs

A market simulation (`POST /api/v1/simulator/markets`, or `POST /api/v1/data/streams/runs/{id}/simulations`), a risk report (`POST /api/v1/risk/reports`), an ingestion (`POST /api/v1/data/ingest`), an ingestion resume (`POST /api/v1/data/jobs/{id}/resume`) and a stream pipeline run (`POST /api/v1/data/streams/runs`) each queue one lab job (`services/labjobs.py`, `execution/lab_worker.py`).

- **Answer.** The request waits up to `wait` seconds (query parameter; default `QUANTA_LAB_JOB_WAIT`, at most 120). When the job ends in that time, the answer is what the synchronous path answered before: 201 with the resource (200 for an ingestion record), or the same error status and detail. Otherwise the answer is 202 with the job and a `Location` header. `wait=0` answers 202 at once. The web app sends `wait=2`, then polls the job and shows its progress and a Cancel job button.
- **Jobs API.** `GET /api/v1/labs/jobs` lists the owner's jobs of every kind, newest first, with `kind` and `active` filters. Research runs' jobs appear there read-only. `GET /api/v1/labs/jobs/{id}` returns state, progress, error and links. `POST /api/v1/labs/jobs/{id}/cancel` cancels: a queued job at once, a running one at its next safe point (`cancelling` until then). `GET /api/v1/labs/jobs/policies` returns each kind's settings.
- **States.** queued, running, cancelling, completed, failed, cancelled. A lease that expires with attempts left puts the job back in the queue.
- **Safe points.** A simulation checks between engine events, a Monte Carlo report between steps and resamples, an ingestion between pages, a stream run every 50 ticks (`core/cancel.py`). A checkpoint never changes what is computed, so a job stores exactly what the synchronous path stored for the same input and seed. A cancel that arrives after the last safe point still wins: the job closes in the same transaction that stores its result, sees `cancelling`, rolls back and ends cancelled. A cancelled or failed ingestion keeps its last saved page: a resume continues from there.
- **Idempotency.** An `Idempotency-Key` header returns the job an earlier request with the same key started. The same key with a different request is a 409.
- **Admission.** An active job holds one of its owner's slots of its kind (`active_slot`, unique in the table, so the cap holds across processes). Over the owner's cap: 429. Over the kind's queue cap: 503.

| Kind | Deadline (s) | Guest deadline (s) | Attempts | Threads per worker | Active per owner | Active per guest | Queue |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `simulation` (`QUANTA_SIM_JOB_*`) | 300 | 120 | 2 | 2 | 2 | 1 | 32 |
| `risk_report` (`QUANTA_RISK_JOB_*`) | 300 | 120 | 2 | 2 | 2 | 1 | 32 |
| `ingestion` (`QUANTA_INGEST_JOB_*`) | 900 | 120 | 3 | 2 | 2 | 1 | 32 |
| `stream` (`QUANTA_STREAM_JOB_*`) | 120 | 60 | 2 | 2 | 2 | 1 | 32 |

A guest gets the smaller of the two deadlines. A stream run also has its own bounds, well inside its deadline: 5,000 source events and `QUANTA_STREAM_MAX_WALL_MS` (20,000) of wall-clock time ([DATA_LAB.md](DATA_LAB.md#streaming-pipelines)). Simulations, reports and ingestion records stored before migration 0011 have no job and load as before.

## Migrations

The API and the worker apply pending migrations at start, under a lock ([DATABASE_MIGRATIONS.md](DATABASE_MIGRATIONS.md)). The labs added:

| Revision | Milestone | Adds |
| --- | --- | --- |
| `0001_baseline` | M1b | The schema as `create_all` built it at M1, including `artifact` |
| `0002_add_research_jobs` | M3 | `researchjob`, the run queue |
| `0003_add_experiment_links` | M2 | `experimentlink`, forks and their parents |
| `0004_add_data_lab_tables` | M4 | The eight data lab tables |
| `0005_add_risk_lab_tables` | M11 | `portfolio`, `scenario`, `riskreport` |
| `0006_add_research_trials` | M7 | `researchtrial` |
| `0007_add_model_registry` | M8 | `model`, `modelversion`, `modelstageevent` |
| `0008_add_trial_recovery` | Items 3, 7 | `objective_values`, `signals` and `history` on `researchtrial`, for multi-objective studies and study recovery |
| `0009_add_sectors_and_action_terms` | Items 2, 8 | `sectorclassification`; `price`, `cash`, `other_security_id` and `version` on `corporateaction`; `version` on `pitobservation` |
| `0010_add_strategies_run_ids_and_dataset_restores` | Item 4 | `strategy` and `datasetrestore`; `strategy_id` and `signature` on `strategyversion`; `strategy_version_id` on `researchexperiment`; `strategy_version_id`, `execution_config_id` and `environment_id` on `researchrun` |
| `0011_add_lab_jobs` | Item 9 | `labjob`, the queue for market simulations, risk reports and ingestion |

Items are the build queue of [ADVANCED_LABS_STATUS.md](ADVANCED_LABS_STATUS.md#build-queue). M13 adds no migration. Market simulations, ingestion jobs and model-deletion receipts are rows of the M1 `artifact` table.

To check a database from `backend/`:

```bash
.venv/bin/python -m quanta.db.migrations current   # the revision the database records
.venv/bin/python -m quanta.db.migrations check     # fails if the database differs from the models
docker compose exec -w /app/backend api python -m quanta.db.migrations current
```

## Backup

State lives in two places, and they must be copied together:

- **The database.** SQLite at `QUANTA_STORAGE/quanta.db` by default; Postgres in the `postgres_data` volume under Compose.
- **The storage volume** (`api_storage` under Compose, `QUANTA_STORAGE` otherwise):
  - `datasets/`: content-addressed dataset and artifact blobs;
  - `simulations/`: content-addressed market-simulation results;
  - `ingestion/`: staged files of unfinished ingestion jobs;
  - `datasets/.guard`: the lock file blob registration and collection share;
  - `jwt-secret`: the signing key for sessions and guest cookies, when `JWT_SECRET` is unset.

The `market_data` volume (`QUANTA_DATA_DIR`) holds imported historical files; back it up if you use imports.

Rows name files by SHA-256, and a deletion collects files no row names. A database copy and a storage copy taken at different moments can therefore disagree: a row whose file was collected meanwhile cannot be read. Stop the writers for a consistent pair:

```bash
docker compose stop api worker
docker compose exec -T postgres pg_dump -U quanta -Fc quanta > quanta-$(date +%F).dump
docker run --rm -v quanta_api_storage:/s:ro -v "$PWD":/b alpine \
  tar czf /b/api_storage-$(date +%F).tgz -C /s .
docker compose start api worker
```

Without Compose, stop the API and any worker, then copy `QUANTA_STORAGE` as a whole (it holds the SQLite file too). To restore, stop the API and worker, restore both copies, and start them: start-up applies any newer migrations. A restored database must not record a revision newer than the code ([DATABASE_MIGRATIONS.md](DATABASE_MIGRATIONS.md#downgrades)).

### The backup tool

`python -m quanta.ops.backup` (in `backend/`, with the API's environment) does the SQLite case in one archive and checks it:

```bash
python -m quanta.ops.backup create quanta-$(date +%F).tar.gz     # database + storage volume
python -m quanta.ops.backup verify quanta-2026-12-14.tar.gz
python -m quanta.ops.backup restore quanta-2026-12-14.tar.gz --storage /srv/quanta/storage
```

- **create** takes an online SQLite backup (consistent on its own, even while the API writes) and every file of `QUANTA_STORAGE` except the live database, and writes `manifest.json` with each file's size and SHA-256, the migration revision and the row count of every table. The archive is written with mode 0600: it holds `jwt-secret` when the server generated one, so keep it as private as that key.
- **verify** checks every file against the manifest, and that every stored file a row of the archived database names is in the archive: a dataset version's blob, a simulation's or a stream's result. A copy taken while the API was writing can miss a file collected between the database snapshot and the storage copy; verify reports it by path. So stop the API and workers for a backup you will rely on, as above.
- **restore** verifies first and writes nothing if verification fails. It accepts only regular files named `manifest.json`, `database/quanta.db` or `storage/<relative path>` in normal form (no absolute path, `.`, `..`, empty part or backslash), and refuses to write through a symbolic link in the target, so an archive cannot write outside the storage folder. It refuses a non-empty `--storage` unless `--force`, and an archive whose database is at a migration revision this code does not know (restore it with the release that wrote it). The database goes to `--database` (a SQLite URL), or to `quanta.db` in the storage folder.
- **Postgres.** `create` refuses a non-SQLite `DATABASE_URL`: back the database up with `pg_dump` as above and archive the volume with `create --storage-only`.
- Exit codes: 0 done, 1 verification found problems (each printed), 2 refused.

`backend/tests/test_backup.py` is the restore test: it builds a migrated database and a storage folder, backs them up, restores them elsewhere, and compares every byte and row; it also checks a missing blob, changed bytes, a non-empty target, an unknown revision and the Postgres refusal.

## Caps and quotas

Ownership is per owner: a signed-in account, or a guest identified by the signed guest cookie (`guest:<uuid>`). Another owner's object is a 404. Guests get smaller caps and no long jobs. A request over a count cap gets 409 with the cap in the message; a study over a guest cap gets 422.

| Lab | Cap | Account | Guest | Over the cap |
| --- | --- | --- | --- | --- |
| Data and simulator | Retained bytes: unique dataset blobs, staged ingestion files and unique stored simulation results | 1 GiB (`QUANTA_DATA_QUOTA_BYTES`) | 64 MiB (`QUANTA_DATA_GUEST_QUOTA_BYTES`) | 409 naming the quota |
| Data | Stores; snapshots | 50; 200 | 50; 200 | 409 |
| Data | Ingestion upload | 64 MiB | 4 MiB | 413 |
| Data | Ingestion rows; pages | 1,000,000; 5,000 | 50,000; 500 | The job fails |
| Data | Work per ingestion request | 60 s, then pause | 10 s, then pause | Resume the job |
| Data | REST ingestion | Hosts in `QUANTA_INGEST_REST_HOSTS` | Refused | 403 |
| Data | Dead letters kept per job | 10,000 | 10,000 | Counted, not stored |
| Research | Experiments | 200 | 200 | 409 |
| Research | Active research jobs | 1 per owner; `QUANTA_RESEARCH_QUEUE` (8) in all | Same | 409 for the owner; 503 when the queue is full |
| Research | Run deadline | 900 s (`QUANTA_RUN_DEADLINE`) | 600 s (`QUANTA_GUEST_RUN_DEADLINE`) | The run fails |
| Research | Study `max_trials`; `max_wall_seconds` | 200; 3,600 s | 50; 600 s | 422 |
| Models | Models; versions per model | 50; 50 | 5; 10 | 409 |
| Simulator | Stored simulations | 50 | 10 | 409 |
| Simulator | Per simulation | 24 agents, 4 h session, 150,000 events, 5,000 snapshots | Same | 422 with a code |
| Simulator | Create, replay and delete | 20 per minute | 20 per minute | 429 |
| Risk | Portfolios; scenarios; reports | 100; 200; 500 | 20; 40; 100 | 409 |
| Risk | Risk requests, including deletes | 30 per minute | 30 per minute | 429 |

**Simulations share the data byte quota.** A simulation's result file counts once per owner, however many of the owner's simulations name it. A result the owner already keeps costs nothing more, so a replayed configuration is never refused for room. The count is checked before the simulation runs; the byte quota is checked after it runs, before anything is written.

**Usage.** `GET /api/v1/data/usage` reports:

- `bytes`: `datasets`, `staging`, `simulations`, `used` (their sum), `cap` and `free`;
- `counts`: `stores`, `snapshots`, `blobs`, `simulations`, and `max_stores`, `max_snapshots`, `max_simulations`;
- `limits`: the ingestion caps above, and `guest`.

`GET /api/v1/simulator/markets/defaults` lists `simulations_per_owner` and `simulations_per_guest`.

The caps live in the services: `datasets.LIMITS` and `quota`, `ingestion.USER_CAPS` and `GUEST_CAPS`, `studies.LIMITS` and `GUEST_LIMITS`, `model_registry.LIMITS`, `market_sim.LIMITS` and `GUEST_LIMITS`, `risk.LIMITS` and `GUEST_LIMITS`. `backend/tests/test_labs_operations.py` checks that every lab gives guests caps no larger than accounts.

## Audit log

Every write request to a lab API (POST, PUT, PATCH or DELETE under `/api/v1/data/`, `/api/v1/research/`, `/api/v1/risk/`, `/api/v1/simulator/markets`, `/api/v1/labs/` or `/api/v1/contracts/`) is kept as an `auditevent` row (revision `0013`, `core/audit.py`), written by the request middleware after the response:

- **Who:** the owner the route resolved, a user id or `guest:<uuid>`. A route that resolves no owner records none. A guest's first request that fails gets no guest cookie, so its event names a guest the browser never received.
- **What:** the method, the route template (`/api/v1/data/datasets/{dataset_id}`), the path and its path parameters, which name the resource.
- **Outcome:** the status code and the duration.

It keeps no request body and no query string: a body can be a whole upload, and neither is needed to say who changed what. Reads are not logged, because their volume would swamp the log; a request refused before routing (a disallowed origin, a body over the size cap) is not logged either. Rows are never updated (the ORM refuses it). Writing one uses its own session, and a failure is logged and dropped, so the log never fails or changes a request.

`GET /api/v1/labs/audit` returns the caller's own events, newest first (`limit` up to 500, `offset`, `method`, `prefix`). No endpoint reads another owner's events; an operator reads the table directly. Events older than `QUANTA_AUDIT_RETENTION_DAYS` are deleted when the API starts. The per-object histories stay where they were: `modelstageevent`, `experimentedit` and `datasetrestore`.

## Deletion

Every delete is owner-scoped: another owner's object is a 404.

| Object | Route | Success | Refused (409) when | Also removes |
| --- | --- | --- | --- | --- |
| Dataset; version | `DELETE /api/v1/data/datasets/{id}`; `…/versions/{n}` | 204 | A research run, risk portfolio or derived dataset uses it | Versions, reference rows, quality results; blobs no version names |
| Ingestion job | `DELETE /api/v1/data/jobs/{id}` | 204 | Never | Its staged files; never data |
| Experiment | `DELETE /api/v1/research/experiments/{id}` | 200 | A model version is trained on one of its runs | Runs, jobs, trials, artifacts, links |
| Model | `DELETE /api/v1/research/models/{id}` | 204 | A version is in Staging or Production-ready | Versions, stage events, validation-report artifacts |
| Market simulation | `DELETE /api/v1/simulator/markets/{id}` | 204 | Never | Its row; its result file when no simulation of any owner names it |
| Risk report | `DELETE /api/v1/risk/reports/{id}` | 204 | Never | The report |
| Portfolio | `DELETE /api/v1/risk/portfolios/{id}` | 204 | A stored risk report reads it | The portfolio |
| Scenario | `DELETE /api/v1/risk/scenarios/{id}` | 204 | A stored risk report reads it | The scenario |

- **Models.** A model holding Staging or Production-ready is refused with the version and stage named: move the version to Approved or Archived first. A deleted model's stage events go with it, so the deletion leaves a receipt: an `artifact` row of kind `model_deletion` (producer kind `model`, producer id the model id, owner the model's owner). Its `provenance` holds the model's name, description, creation and deletion times, the actor, the number of events, and each version's number, stage, experiment, run and evaluation digest; `sha256` is the digest of that record. Once the model is gone, the experiments that trained it can be deleted again, and its name can be registered again.
- **Simulations.** Results are content-addressed: one configuration and seed give one file, which several simulations, of one owner or several, can share. Deleting a simulation deletes its row, then its file only when no simulation names that SHA-256. Storing and collecting hold the data lab's blob guard, as dataset blobs do, so a collection never deletes a file between another simulation's write and its commit.
- **Risk.** Reports are refused rather than cascaded: a portfolio or scenario that a stored report reads cannot be deleted, and the 409 names the reports. Delete those reports first. A portfolio built from a dataset snapshot keeps that dataset from being deleted until the portfolio is deleted.

## Practical exercises

`content/labs/exercises.json` holds the PRD §16 exercises of each lab: §5.4's seven for the simulator, §6.4's seven for the research workbench, §7.4's seven for the risk lab and §8.4's eight for the data lab. Each lab has at least one exercise in each mode: guided, research and challenge. The schema is the Pydantic model in `backend/quanta/services/lab_exercises.py`; `content/labs/exercises.schema.json` is generated from it:

```bash
cd backend && .venv/bin/python -m quanta.services.lab_exercises
```

Every exercise has learning objectives, prerequisite lessons from `content/catalog/curriculum.json`, synthetic datasets, steps naming API endpoints or web pages, expected outputs, checkable evaluation criteria, common failure modes and references to the repository's docs. Research exercises name their `variables`; challenges state their `constraints`. A dataset requirement names the request that loads or generates the synthetic data, or carries a small synthetic file in full (`content`) to upload.

| Route | Returns |
| --- | --- |
| `GET /api/v1/labs/exercises?lab=&mode=&full=` | The labs and the exercises, as summaries unless `full=true` |
| `GET /api/v1/labs/exercises/{exercise_id}` | One exercise, in full |
| `GET /api/v1/labs/exercises/schema` | The JSON schema |

Course and lesson pages link to the exercises (PRD §16, modules attached to courses; `features/labs/components/CourseLabs.tsx`). A lesson page lists the exercises that name the lesson as a prerequisite. A course page lists each lab that names the course in `related_courses`, and each lab with an exercise built on one of the course's lessons, with those exercises and a link to all of the lab's exercises. Both read the listing above once per page load and show nothing when the API cannot be reached.

The content routes are read-only and need no sign-in; grading (below) reads the caller's results. `backend/tests/test_lab_exercises.py` checks that every prerequisite is a lesson, every endpoint a route of the app, every page a route of the web app, and every reference a citation in its doc. It checks that every request body is accepted whole by its route's model. It also runs at least one guided exercise per lab end to end (five in all), from the exercise's own steps, and asserts each of its evaluation criteria by id. Each such exercise names its test in `verified_by`.

### Challenge grading

A challenge is graded against the learner's own results (PRD §16 challenge mode; `backend/quanta/services/lab_grading.py`).

**What a challenge declares.**
- Its `submission` slots name what to link: a source (`simulation`, `run` or `risk_report`), an optional role (`tuning`, `reported`, `original`, `reproduction`…) and a minimum count.
- A criterion's optional `check` is a declarative test over a linked result's JSON. Its `path` uses dotted keys, `[n]`, `[*]` (list items or object values) and `[field=value]`.

**The operators.**
- `le`, `ge`, `eq`, `is_null`, `exists`: every value at the path compares.
- `count_ge`: at least N non-null values.
- `gt_path`: one value exceeds another in the same result.
- `sum_close`: the values sum to a total, within a relative tolerance.
- `same`: one value across links, optionally only some `fields`.
- `distinct`: a different value in each link.
- `differ_only_in`: identical once the `allowed` parts are removed; `agents[kind=pov]` removes only the POV agents.
- `disjoint`: no shared value between two roles, such as tuning seeds and reported seeds.

The model refuses a check whose source and role no slot asks for, and any check outside a challenge.

| Route | Does |
| --- | --- |
| `POST /api/v1/labs/exercises/{exercise_id}/evaluate` | `{"links": [{source, id, role?}]}` (at most 20): loads each result through its owner-scoped service (another owner's id is a 404) and grades every check |
| `GET /api/v1/labs/exercises/{exercise_id}/evaluations` | The caller's evaluations of the exercise, newest first |

**Statuses.**
- A checked criterion is `pass`, `fail` (with the values that failed) or `missing` (fewer links than it needs).
- A criterion without a check is `self`: the learner assesses it, and it never counts as passed.
- The evaluation is `passed` when every checked criterion passes, `failed` when one fails, and `incomplete` otherwise.

**The record.** Each evaluation is kept as an `artifact` row of kind `exercise_evaluation`. Its provenance holds the links, the catalogue version and every criterion's status and detail, and it is hashed with its owner and id. Like every lab write, the request is in the audit log.

**What is graded today.** The six challenges grade 15 criteria between them, from their own constraints. Examples: the inventory bound on every reported seed; tuning and reported seeds disjoint; a controlled stress (only the POV seller and the band differ); at least 24 deflated configurations on zero-drift data; three distinct cost levels with everything else fixed; scenario attribution summing to its total; at least four shocks, and a loss beyond the 99% historical VaR; a pinned, identical reproduction of a snapshot run.

**Where.** The exercise page has a "Grade your results" panel (`ExerciseDetail.tsx`, `features/labs/model/grading.ts`). Tests: `backend/tests/test_lab_grading.py` and `grading.test.ts`.

The Docker image copies the exercises with the catalogue (`backend/Dockerfile`).

## Known limits

- **Risk deletes and concurrent reports.** A portfolio or scenario delete checks for reports, then deletes. A report created between the two can name a deleted portfolio. The window is one request; reading that report still works, because a report stores its inputs.
- **Deletion receipts accumulate.** `model_deletion` receipts are never deleted and count toward no quota.
- **Guests and research runs.** Guests have the same experiment count and one active job as accounts, but no long jobs: a guest's attempt stops at `QUANTA_GUEST_RUN_DEADLINE` (600 s), or at `QUANTA_RUN_DEADLINE` if that is smaller. This matches the guest study wall-time cap.
- **Rate limits without Redis are per process.** With `REDIS_URL` set (Compose sets it) the limiter counts in Redis; without it, it counts in memory, so several API processes each allow the stated rate.
- **One storage volume.** Blobs and results are on the local volume behind `services/blob_store.py`. There is no object storage, replication or per-owner disk isolation beyond the byte quota.
- **Orphan files.** A failed registration can leave a blob or result file that no row names. It counts toward no quota and is collected only if a row naming it is later deleted.
- **Postgres.** CI runs the whole backend suite, deletes and quota accounting included, on Postgres 17 (the `backend-postgres` job in `.github/workflows/ci.yml`, with `QUANTA_TEST_DATABASE_URL` set). A full run also passed locally on a throwaway Postgres 18 cluster (`c5310bf`).
