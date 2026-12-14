# Database migrations

Alembic owns the relational schema since milestone M1b. Every schema change is a versioned revision under `backend/quanta/db/migrations/versions/`, and the API applies pending revisions when it starts. `SQLModel.metadata.create_all` is no longer how a database is built. It remains only to adopt a database made before migrations (see [Legacy databases](#legacy-databases)).

| Path | Role |
| --- | --- |
| `backend/quanta/db/migrations/__init__.py` | The Alembic configuration (built in code: there is no `alembic.ini`), the start-up upgrade, the lock, the drift check and the command line |
| `backend/quanta/db/migrations/env.py` | Runs revisions on the application's database |
| `backend/quanta/db/migrations/script.py.mako` | Template for new revisions |
| `backend/quanta/db/migrations/versions/` | The revisions. `0001_baseline.py` creates the schema as `create_all` built it at M1; `0002_add_research_jobs.py` adds `researchjob` (M3); `0003_add_experiment_links.py` adds `experimentlink` (M2); `0004_add_data_lab_tables.py` adds the eight data lab tables (M4, [DATA_LAB.md](DATA_LAB.md#tables)); `0005_add_risk_lab_tables.py` adds `portfolio`, `scenario` and `riskreport` (M11, [RISK_LAB.md](RISK_LAB.md#tables)); `0006_add_research_trials.py` adds `researchtrial` (M7, [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md#storage)); `0007_add_model_registry.py` adds `model`, `modelversion` and `modelstageevent` (M8, [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md#m8-model-registry)); `0008_add_trial_recovery.py` adds the study recovery columns to `researchtrial` (M14); `0009_add_sectors_and_action_terms.py` adds `sectorclassification` and the `version` of action and statement rows; `0010_add_strategies_run_ids_and_dataset_restores.py` adds `strategy` and `datasetrestore`, the strategy and run id columns, and backfills them (labs item 4, [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md#shared-contracts-and-stable-ids), [DATA_LAB.md](DATA_LAB.md#restore-item-4)); `0011_add_lab_jobs.py` adds `labjob` (labs item 9); `0012_add_experiment_edits.py` adds `experimentedit`, the audited edits made to an experiment after its first result (labs item 13, [RESEARCH_PLATFORM.md](RESEARCH_PLATFORM.md#lifecycle)); `0013_add_audit_events.py` adds `auditevent`, the audit log of lab write requests ([LABS_OPERATIONS.md](LABS_OPERATIONS.md#audit-log)) |
| `backend/tests/test_migrations.py` | Drift guard, legacy adoption, upgrades, concurrency, downgrades, single head |

The Docker image copies `backend/quanta`, so it carries the revisions and needs no extra file.

## What start-up does

`quanta.db.session.initialize()` runs in the API's lifespan. It calls `quanta.db.migrations.upgrade(engine)`, which returns what it did:

| The database | Action | Returns |
| --- | --- | --- |
| Has no table of ours | Runs every revision | `created` |
| Has our tables but records no revision (made by `create_all` before migrations) | Creates the baseline tables it lacks, stamps it at `0001`, then upgrades to head | `adopted` |
| Records an earlier revision | Upgrades to head | `upgraded` |
| Records the head revision | Nothing | `current` |

- A database already at head costs one query: the recorded revision is read without a lock and compared with the head, which is computed once per process. On SQLite this takes well under a millisecond.
- Otherwise the work runs under a lock, and the state is read again once the lock is held, because another process may have migrated meanwhile:
  - **SQLite:** `BEGIN IMMEDIATE` takes the database's write lock. A second process waits up to 120 seconds (`SQLITE_LOCK_TIMEOUT_MS`). The revisions and the version row commit together, or roll back together if a revision fails.
  - **Postgres:** `pg_advisory_xact_lock(POSTGRES_LOCK_KEY)` in the migration's transaction. Other replicas wait until it commits. Postgres DDL is transactional, so a failed upgrade leaves the schema as it was.
  - **Any other database:** a plain transaction and no lock. Start one process first, or run the upgrade separately before starting several.
- A database recording a revision that this code does not know (it was upgraded by newer code) stops start-up with Alembic's "Can't locate revision" error. That is deliberate: see [Downgrades](#downgrades).

To migrate without starting the API, run this from `backend/`:

```bash
.venv/bin/python -c "from quanta.db.session import initialize; print(initialize())"
```

## The command line

`python -m quanta.db.migrations` is Alembic's command line with this configuration. It acts on the application's database: `DATABASE_URL`, or SQLite at `STORAGE/quanta.db` by default. Run it from `backend/`:

```bash
.venv/bin/python -m quanta.db.migrations current     # the revision the database records
.venv/bin/python -m quanta.db.migrations heads       # the newest revision in the code
.venv/bin/python -m quanta.db.migrations history
.venv/bin/python -m quanta.db.migrations check       # fails if the database differs from the models
```

In the Compose stack, run it in the API container from the directory that holds the package:

```bash
docker compose exec -w /app/backend api python -m quanta.db.migrations current
```

Do not create revisions in the container: its file system is read-only.

The command line takes the same lock as start-up. Unlike start-up, `upgrade` does not adopt a legacy database. On a database made before migrations it fails with "table already exists"; use `initialize()` as above.

## The rule: a model change needs a migration

Any change to `backend/quanta/db/models.py` that changes the schema ships with a revision in the same change. This covers a table, a column, a type, nullability, an index or a constraint.

The drift guard enforces it. `test_a_new_database_is_built_by_the_migrations_and_matches_the_models` builds a database from the revisions alone, then compares it with `SQLModel.metadata` using Alembic's `compare_metadata`, with the options autogenerate uses (`compare_type=True`). Any difference fails the test. `test_lineage.py` makes the same comparison after adopting a database made before M1.

New keys inside an existing JSON column (`ResearchRun.provenance`, `DatasetVersion.meta`, …) are not a schema change and need no revision.

## Adding a migration

1. Change the model.
2. Bring a scratch database to the current head, so autogenerate compares against the schema before your change:

   ```bash
   cd backend
   export DATABASE_URL=sqlite:////tmp/quanta-migrate.db
   .venv/bin/python -m quanta.db.migrations upgrade head
   ```

3. Generate the revision. Use the next four-digit number as its id. The file is named `<id>_<message>.py`:

   ```bash
   .venv/bin/python -m quanta.db.migrations revision --autogenerate --rev-id 0002 -m "add model registry"
   ```

4. Review the generated file. Autogenerate is a draft, not a migration:
   - **Renames** appear as a drop and an add, which loses the data. Rewrite them as `batch_op.alter_column(..., new_column_name=...)` or `op.rename_table`.
   - **A new non-null column on an existing table** needs a `server_default`, or must be added as nullable, backfilled, then altered to non-null. Otherwise existing rows make it fail.
   - **Data migrations** (moving values out of a JSON column, say) are never generated. Write them with `op.execute` or `op.get_bind()`, and use no ORM model: the models describe head, not this revision.
   - **Name every new constraint and index** (`UniqueConstraint(..., name="uq_<table>_<purpose>")`). On SQLite a constraint can only be dropped by name, and the existing unique constraints, except `uq_artifact_producer_content`, have none.
   - **Server defaults** are not compared (`compare_server_default` is off). Check them by eye.
   - `downgrade()` must undo `upgrade()`; see [Downgrades](#downgrades).
   - Alterations of existing tables are written inside `op.batch_alter_table(...)` (`render_as_batch=True`). On SQLite, Alembic recreates the table and copies its rows. On Postgres the same block runs ordinary `ALTER TABLE` statements. Keep the batch blocks, even if you only target Postgres.
5. Format and lint it: `ruff format <file>` then `ruff check <file>`.
6. Run `pytest backend/tests/test_migrations.py backend/tests/test_lineage.py`, and the Postgres run below.
7. Keep one head. If another branch added a revision first, set your `down_revision` to it and renumber yours. `test_the_graph_has_one_head` fails while there are two.

`check` (above) runs the same comparison as the drift guard against any database, including a copy of production.

## Legacy databases

A database made by `create_all` before migrations has our tables and no `alembic_version` row. Start-up adopts it once:

1. It creates the tables of `BASELINE_TABLES` that are missing, with `create_all` restricted to those tables. A database made before M1 gains `artifact` this way. A table added by a later revision is not in that list, so that revision still creates it.
2. It records revision `0001` (`alembic stamp`) without running it.
3. It upgrades to head.

All three run in the one locked transaction. A database is treated as legacy when it records no revision but holds at least one baseline table. An empty `alembic_version` table left by an interrupted stamp therefore counts as no revision.

What adoption does not check:

- It does not verify the columns of tables that already exist. Any database made by `create_all` from the models at commit 741daa9 or later matches the baseline. That was verified on a copy of a development database: 14 tables, rows unchanged, no drift after adoption. A database older than that may lack columns. Run `check` after adopting it.
- `BASELINE_TABLES` and `0001_baseline.py` are frozen. Never add a later table to either.
- A table that adoption creates is built from the current model. A later revision that alters a baseline table, `artifact` in particular, would then find it already altered on a database adopted after that revision exists. `test_lineage.py`'s pre-M1 upgrade and `test_migrations.py`'s adoption tests fail if that happens. The revision must then tolerate both shapes, or adoption must build those tables from frozen DDL.
- `0010` is the first revision that alters baseline tables (`strategyversion`, `researchexperiment`, `researchrun`). It tolerates both shapes: it inspects each table and adds only the columns and indexes it lacks. Its data step reads and writes through `sa.table` with frozen copies of the digests it computes, and fills only null values, so it can run again. `tests/test_strategies_migration.py` upgrades a database at `0009` holding two owners' rows, checks the backfill against the services, then downgrades and upgrades again.

When every deployment has started once with migrations, the adoption path can be retired.

## Downgrades

- Every revision has a `downgrade()` that undoes its `upgrade()`. `test_every_revision_downgrades_and_upgrades_again` walks the graph one step at a time (up, down, up) on SQLite, and on Postgres when configured, then checks that the result has no drift.
- A downgrade is for development and for backing out a revision before anything depends on it. It may lose data: dropping a column drops its values, and downgrading `0001` drops every table.
- **Production rolls back by restoring a backup.** Take one before deploying a release that adds revisions:
  - Postgres: `pg_dump`.
  - SQLite: `sqlite3 quanta.db ".backup quanta-<date>.db"`.
- Older code does not start against a database that newer code upgraded ("Can't locate revision"). To run an older release, restore its backup. Or downgrade with the newer release's command line first: `python -m quanta.db.migrations downgrade <revision>`. Only the newer release knows how to undo its revisions.

## Postgres

- Compose runs Postgres 17 (`compose.yaml`). The revisions are written once and run on SQLite and Postgres.
- Run the migration tests on Postgres by giving a server URL whose user may create databases. Each test creates and drops its own database:

  ```bash
  QUANTA_TEST_POSTGRES_URL=postgresql+psycopg://quanta:<password>@localhost:5432/postgres \
    .venv/bin/python -m pytest backend/tests/test_migrations.py
  ```

  The Postgres tests cover the fresh build with the drift guard, adoption, the no-op restart, two concurrent starts, and the downgrade walk. M1b ran them on a local Postgres 18.3, not 17. Re-run them on 17 before the first production deploy.
- Run the whole backend suite on Postgres by pointing `QUANTA_TEST_DATABASE_URL` at an empty database the suite may fill. Use a throwaway cluster, never a database with data in it:

  ```bash
  initdb -D /tmp/pg -U quanta --auth=trust && pg_ctl -D /tmp/pg -o "-p 55432" start
  createdb -h 127.0.0.1 -p 55432 -U quanta quanta_suite
  QUANTA_TEST_DATABASE_URL=postgresql+psycopg://quanta@127.0.0.1:55432/quanta_suite \
    backend/.venv/bin/python -m pytest backend/tests -q
  ```

  This exercises what only Postgres enforces: the job claim's `FOR UPDATE SKIP LOCKED`, the one-active-run-per-owner constraint and the model registry's one-holder-per-stage constraints.
- Start-up holds the advisory lock and its transaction for the whole upgrade. Most `ALTER TABLE` statements take an `ACCESS EXCLUSIVE` lock on their table, so requests touching it wait. A long data migration also delays the API's health check. Run large backfills as a separate step before the deploy, not at start-up.
- `CREATE INDEX CONCURRENTLY` cannot run inside a transaction, so it cannot run at start-up. Create such an index out of band, then add a revision that creates it only if it is missing.
- `python -m quanta.db.migrations upgrade head --sql` prints the SQL for review instead of running it. This works for Postgres only: SQLite batch operations need a live database.
- Postgres names the unnamed unique constraints itself, for example `certificate_user_id_course_key_key`. A database built by the revisions and one built by `create_all` get the same constraint and index names (checked on Postgres 18.3). On SQLite those constraints have no name. A revision that drops one must therefore use the Postgres name there and a batch `naming_convention` or table recreation on SQLite.
