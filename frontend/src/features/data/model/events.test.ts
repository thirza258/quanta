import { describe, expect, it } from "vitest";
import {
  actionTerms,
  DEFAULT_UNIVERSE,
  exitTitle,
  factorLine,
  INGEST_KINDS,
  isSeriesLayer,
  layerColumns,
  needsDataset,
  versionLayers,
  plain,
  sectorSpan,
  storeRunRequest,
  universeNames,
  validationLines,
  FORMAT_LABELS,
  TABLE_NAME,
  formatOf,
  isDatabase,
  refusedFile,
} from "./events";
import type {
  CorporateAction,
  DatasetDetail,
  VersionDetail,
} from "@/features/data/model/types";

function action(fields: Partial<CorporateAction>): CorporateAction {
  return {
    id: "a",
    security_id: "S",
    type: "split",
    ex_date: "2021-01-04",
    published_at: "2020-12-01T12:00:00+00:00",
    ingested_at: null,
    ratio: null,
    amount: null,
    new_ticker: null,
    proceeds: null,
    reason: null,
    ...fields,
  };
}

function version(universes?: string[]): VersionDetail {
  return {
    number: 1,
    version_id: "v",
    key: "store:x",
    version: 1,
    sha256: "0".repeat(64),
    kind: "security_store",
    meta: universes ? { universes } : {},
    lineage: {
      source: "s",
      source_ids: [],
      schema_version: 1,
      parents: [],
      code_revision: null,
      adjustment: "",
      steps: [],
    },
    created_at: "2026-12-10T00:00:00Z",
  };
}

function detail(fields: Partial<DatasetDetail>): DatasetDetail {
  return {
    id: "d",
    name: "Mine",
    kind: "security_store",
    source: "s",
    schema_version: 1,
    lineage: {},
    created_at: "2026-12-10T00:00:00Z",
    versions: [],
    quality: [],
    synthetic: false,
    label:
      "User-supplied data from a CSV upload: provenance not verified by Quanta.",
    origin: "user_supplied",
    ...fields,
  };
}

describe("universeNames", () => {
  it("takes the API's list, which names ALL for an ingested store", () => {
    expect(
      universeNames(
        detail({ universes: [DEFAULT_UNIVERSE], versions: [version()] }),
      ),
    ).toEqual(["ALL"]);
  });

  it("falls back to the universes the versions record", () => {
    const d = detail({
      versions: [version(["SYN-BROAD"]), version(["SYN-BROAD", "SYN-B"])],
    });
    expect(universeNames(d)).toEqual(["SYN-B", "SYN-BROAD"]);
    expect(universeNames(null)).toEqual([]);
    expect(universeNames(detail({ versions: [version()] }))).toEqual([]);
  });
});

describe("actionTerms", () => {
  it("describes the new corporate actions by their terms", () => {
    expect(
      actionTerms(action({ type: "rights_issue", ratio: 0.25, price: 12 })),
    ).toBe("0.25 new share(s) per share at 12");
    expect(
      actionTerms(
        action({ type: "spin_off", ratio: 0.5, other_security_id: "SYN.S" }),
      ),
    ).toBe("0.5 share(s) of SYN.S per share");
    expect(actionTerms(action({ type: "acquisition", cash: 33 }))).toBe(
      "33 cash per share",
    );
    expect(
      actionTerms(
        action({ type: "merger", ratio: 0.75, other_security_id: "SYN.Q" }),
      ),
    ).toBe("0.75 share(s) of SYN.Q per share");
    expect(
      actionTerms(
        action({
          type: "merger",
          cash: 10,
          ratio: 0.5,
          other_security_id: "SYN.Q",
        }),
      ),
    ).toBe("10 cash + 0.5 share(s) of SYN.Q per share");
  });

  it("keeps the older actions' wording", () => {
    expect(actionTerms(action({ ratio: 2 }))).toBe("ratio 2");
    expect(
      actionTerms(
        action({ type: "delisting", proceeds: 4.5, reason: "bankruptcy" }),
      ),
    ).toBe("proceeds 4.5 · bankruptcy");
    expect(actionTerms(action({ type: "symbol_change" }))).toBe("—");
  });
});

describe("factorLine", () => {
  it("shows the factor with the close and value it came from", () => {
    expect(
      factorLine({
        type: "rights_issue",
        session: "2021-01-05",
        source: "MSCI",
        paf: 20 / 18.4,
        value_per_share: 0.25 * (18.4 - 12),
        applied: true,
        inputs: { close: 18.4, ratio: 0.25, subscription_price: 12 },
      }),
    ).toBe("PAF 1.0870 = (18.4 + 1.6) / 18.4 at the 2021-01-05 close");
  });

  it("says why a factor is not applied", () => {
    expect(
      factorLine({
        type: "rights_issue",
        session: "2021-01-05",
        source: "MSCI",
        paf: 1,
        value_per_share: 0,
        applied: false,
        inputs: { close: 10, ratio: 0.25, subscription_price: 12 },
        reason: "The subscription price is not below the ex-date close.",
      }),
    ).toBe(
      "No factor at the 2021-01-05 close: The subscription price is not below the ex-date close.",
    );
  });
});

describe("exitTitle", () => {
  it("names the event that ended the bars", () => {
    expect(exitTitle("merger")).toBe("Merger");
    expect(exitTitle("acquisition")).toBe("Acquisition");
    expect(exitTitle("delisting")).toBe("Delisting");
    expect(exitTitle(undefined)).toBe("Delisting");
  });
});

describe("validationLines", () => {
  it("summarises the records and lists rejections by count", () => {
    expect(
      validationLines({
        kind: "actions",
        job_id: "j",
        rows_read: 8,
        accepted: 3,
        added: 3,
        already_stored: 0,
        dead_letters: 5,
        reasons: { unknown_type: 1, missing_field: 1, unknown_security: 3 },
        status: "warn",
      }),
    ).toEqual([
      "8 record(s) read: 3 added, 0 already stored, 5 dead letter(s).",
      "unknown security: 3",
      "missing field: 1",
      "unknown type: 1",
    ]);
  });
});

describe("sectors and uploads", () => {
  it("shows a classification's effective range", () => {
    const row = {
      id: "r",
      security_id: "S",
      scheme: "SYN-SECTORS",
      sector: "Energy",
      effective_from: "2021-01-04",
      effective_to: null,
      published_at: "2021-01-04T12:00:00+00:00",
      ingested_at: null,
      ticker: "SYN.A",
    };
    expect(sectorSpan(row)).toBe("from 2021-01-04");
    expect(sectorSpan({ ...row, effective_to: "2021-06-01" })).toBe(
      "from 2021-01-04 to 2021-06-01",
    );
  });

  it("maps each kind of upload to its columns and target", () => {
    expect(INGEST_KINDS.bars.fields).toContain("close");
    expect(INGEST_KINDS.actions.fields).toContain("other_security_id");
    expect(INGEST_KINDS.statements.fields).toContain("period");
    expect(needsDataset("bars")).toBe(false);
    expect(needsDataset("actions")).toBe(true);
    expect(needsDataset("statements")).toBe(true);
    for (const kind of [
      "trades",
      "quotes",
      "book",
      "indicators",
      "rates",
      "fx",
      "commodities",
    ] as const) {
      expect(needsDataset(kind)).toBe(true);
      expect(INGEST_KINDS[kind].fields.length).toBeGreaterThan(3);
    }
    expect(INGEST_KINDS.rates.fields).toEqual([
      "curve_id",
      "tenor",
      "as_of",
      "value",
      "published_at",
    ]);
    expect(plain(1.6000000000000014)).toBe("1.6");
    expect(plain(null)).toBe("—");
  });
});

describe("storeRunRequest", () => {
  const input = {
    experimentId: "e",
    datasetId: "d",
    universe: "ALL",
    asOf: "2024-06-28",
    view: "total_return" as const,
    securityId: "USR.A",
  };

  it("builds the research run's store source", () => {
    expect(storeRunRequest(input)).toEqual({
      ok: true,
      experimentId: "e",
      source: {
        dataset_id: "d",
        universe: "ALL",
        as_of: "2024-06-28",
        view: "total_return",
        security_id: "USR.A",
      },
    });
  });

  it("names what is missing", () => {
    expect(storeRunRequest({ ...input, experimentId: "" })).toMatchObject({
      ok: false,
      reason: expect.stringContaining("experiment"),
    });
    expect(storeRunRequest({ ...input, securityId: "" })).toMatchObject({
      ok: false,
      reason: expect.stringContaining("member"),
    });
    expect(storeRunRequest({ ...input, asOf: undefined })).toMatchObject({
      ok: false,
      reason: expect.stringContaining("instant"),
    });
    expect(storeRunRequest({ ...input, universe: "" })).toMatchObject({
      ok: false,
    });
  });
});

describe("upload formats", () => {
  it("reads the format from the file name and needs a table for a database", () => {
    expect(formatOf("prices.csv")).toBe("csv");
    expect(formatOf("prices.PARQUET")).toBe("parquet");
    expect(formatOf("market.sqlite")).toBe("sqlite");
    expect(formatOf("market.sqlite3")).toBe("sqlite");
    expect(formatOf("market.db")).toBe("sqlite");
    expect(refusedFile("market.duckdb")).toMatch(/Parquet/);
    expect(refusedFile("market.sqlite")).toBeNull();
    expect(formatOf("notes.txt")).toBe("csv");
    expect(isDatabase("sqlite")).toBe(true);
    expect(isDatabase("csv") || isDatabase("parquet")).toBe(false);
    expect(TABLE_NAME.test("prices_2024")).toBe(true);
    expect(TABLE_NAME.test('prices"; DROP')).toBe(false);
    expect(TABLE_NAME.test("1prices")).toBe(false);
    expect(FORMAT_LABELS.sqlite).toBe("SQLite");
  });
});

describe("layers", () => {
  it("reads series layers as of an instant and events by time", () => {
    expect(isSeriesLayer("rates")).toBe(true);
    expect(isSeriesLayer("indicators")).toBe(true);
    expect(isSeriesLayer("trades")).toBe(false);
    expect(isSeriesLayer("fx")).toBe(true);
    expect(isSeriesLayer("commodities")).toBe(true);
    expect(layerColumns("fx")).toContain("fixing");
    expect(layerColumns("commodities")).toContain("delivery");
    expect(layerColumns("book")).toEqual([
      "time",
      "security_id",
      "side",
      "level",
      "price",
      "size",
    ]);
  });

  it("lists a version's layers in panel order", () => {
    const info = (kind: "trades" | "rates") => ({
      kind,
      sha256: kind,
      rows: 1,
      size: 1,
    });
    expect(versionLayers(undefined)).toEqual([]);
    expect(
      versionLayers({ rates: info("rates"), trades: info("trades") }).map(
        (l) => l.kind,
      ),
    ).toEqual(["trades", "rates"]);
  });
});
