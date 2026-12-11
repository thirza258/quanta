import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";
import React from "react";
import ReactDOMServer from "react-dom/server";
import { RestoreForm } from "@/features/data/components/RestoreDialog";
import { stepSummary } from "./lineage";
import {
  REASON_MAX,
  contentOf,
  nextNumber,
  restorable,
  restoreBody,
  restoredFromLabel,
  restoreSummary,
} from "./restore";
import type { DatasetDetail, VersionDetail } from "./types";

function version(
  number: number,
  sha256: string,
  extra: Partial<VersionDetail> = {},
): VersionDetail {
  return {
    number,
    version_id: `v${number}`,
    key: "store:d",
    version: number,
    sha256,
    kind: "security_store",
    meta: {},
    lineage: {
      source: "csv",
      source_ids: [],
      schema_version: 1,
      parents: [],
      code_revision: null,
      adjustment: "",
      steps: [],
    },
    created_at: "2026-12-11T00:00:00+00:00",
    ...extra,
  };
}

function dataset(
  versions: VersionDetail[],
  lastVersion?: number,
): DatasetDetail {
  return {
    synthetic: false,
    label: "User-supplied",
    origin: "user_supplied",
    id: "d",
    name: "store",
    kind: "security_store",
    source: "csv",
    schema_version: 1,
    lineage: lastVersion === undefined ? {} : { last_version: lastVersion },
    created_at: "2026-12-11T00:00:00+00:00",
    versions,
    quality: [],
  } as DatasetDetail;
}

const restored = (number: number, from: VersionDetail) =>
  version(number, `r${number}`, {
    content_sha256: contentOf(from),
    restored_from: {
      number: from.number,
      version_id: from.version_id,
      sha256: from.sha256,
      content_sha256: contentOf(from),
    },
  });

describe("restorable", () => {
  const one = version(1, "a".repeat(64));
  const two = version(2, "b".repeat(64));
  const three = version(3, "c".repeat(64));

  it("allows any earlier version and refuses the latest", () => {
    const versions = [one, two, three];
    expect(restorable(versions, 1)).toEqual({ ok: true });
    expect(restorable(versions, 2)).toEqual({ ok: true });
    expect(restorable(versions, 3)).toMatchObject({ ok: false });
    expect(restorable(versions, 9)).toMatchObject({ ok: false });
  });

  it("refuses content the latest version already holds", () => {
    const versions = [one, two, restored(3, one)];
    const refused = restorable(versions, 1);
    expect(refused.ok).toBe(false);
    expect(!refused.ok && refused.reason).toContain("already holds");
    expect(restorable(versions, 2)).toEqual({ ok: true });
  });

  it("refuses a version later actions or statements were added to", () => {
    const actions = version(3, "d".repeat(64));
    actions.lineage.steps = [{ step: "store_reference", table: "actions" }];
    const refused = restorable([one, two, actions], 1);
    expect(!refused.ok && refused.reason).toContain("v3 added actions");
  });
});

describe("the restore's wording", () => {
  it("numbers the new version after every number ever issued", () => {
    expect(nextNumber(dataset([version(1, "a"), version(3, "c")]))).toBe(4);
    expect(nextNumber(dataset([version(1, "a"), version(3, "c")], 7))).toBe(8);
  });

  it("says what will happen and that nothing is rewritten", () => {
    const one = version(1, "a".repeat(64));
    const detail = dataset([one, version(2, "b".repeat(64))]);
    const text = restoreSummary(detail, one);
    expect(text).toContain("v3 will be registered with the content of v1");
    expect(text).toContain("aaaaaaaaaaaa");
    expect(text).toContain("stay as they are");
  });

  it("labels restored versions and trims the reason", () => {
    const one = version(1, "a");
    expect(restoredFromLabel(restored(4, one))).toBe("Restored from v1");
    expect(restoredFromLabel(one)).toBeNull();
    expect(restoreBody("  ")).toBeUndefined();
    expect(restoreBody("  bad feed ")).toEqual({ reason: "bad feed" });
    expect(restoreBody("x".repeat(600))?.reason).toHaveLength(REASON_MAX);
  });

  it("summarises the restore step and a copied quality step", () => {
    expect(
      stepSummary({
        step: "restore",
        from: { number: 2, content_sha256: "f".repeat(64) },
      }),
    ).toBe(
      "Content of v2 registered again (ffffffffffff); no version rewritten",
    );
    expect(
      stepSummary({ step: "quality", status: "pass", copied_from: 2 }),
    ).toBe("Rules pass (copied from v2)");
  });
});

describe("RestoreForm", () => {
  const render = (
    props: Partial<React.ComponentProps<typeof RestoreForm>> = {},
  ) =>
    ReactDOMServer.renderToStaticMarkup(
      React.createElement(RestoreForm, {
        number: 2,
        summary: "v4 will be registered with the content of v2.",
        reason: "",
        onReason: () => {},
        busy: false,
        error: "",
        onCancel: () => {},
        onConfirm: () => {},
        ...props,
      }),
    );

  it("asks in the page, never through window.confirm", () => {
    const confirm = vi.fn(() => true);
    vi.stubGlobal("window", { confirm });
    const html = render();
    vi.unstubAllGlobals();
    expect(confirm).not.toHaveBeenCalled();
    expect(html).toContain("v4 will be registered with the content of v2.");
    expect(html).toContain("Restore v2");
    expect(html).toContain("Cancel");
    expect(html).toContain(`maxLength="${REASON_MAX}"`);
    expect(html).not.toContain('role="alert"');
  });

  it("is the restore's only confirmation: no browser dialog on that path", () => {
    for (const file of ["../components/RestoreDialog.tsx", "./restore.ts"]) {
      const source = readFileSync(
        fileURLToPath(new URL(file, import.meta.url)),
        "utf8",
      );
      expect(source).not.toMatch(/\bconfirm\(/);
    }
  });

  it("shows the API's refusal and disables the actions while busy", () => {
    const html = render({
      busy: true,
      error: "Version 2 is the latest version: there is nothing to restore.",
    });
    expect(html).toContain('role="alert"');
    expect(html).toContain("nothing to restore");
    expect(html.match(/disabled=""/g)?.length).toBe(3);
  });
});
