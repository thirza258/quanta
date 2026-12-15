import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { localeCodes, localeConfig } from "./config";
import { createTranslator, formatMessage, formatTrackLabel } from "./translate";

describe("formatMessage", () => {
  it("fills placeholders in order and keeps unmatched ones", () => {
    expect(formatMessage("{0}% complete", [40])).toBe("40% complete");
    expect(formatMessage("{1} of {0}", ["b"])).toBe("{1} of b");
    expect(formatMessage("No values")).toBe("No values");
  });
});

describe("createTranslator", () => {
  it("translates known text and falls back to English", () => {
    const t = createTranslator({ "{0}% complete": "{0}% selesai" });
    expect(t("{0}% complete", 75)).toBe("75% selesai");
    expect(t("New text")).toBe("New text");
    expect(t("constructor")).toBe("constructor");
  });
});

describe("formatTrackLabel", () => {
  it("translates START HERE and TRACK N badges", () => {
    const t = createTranslator({
      "START HERE": "MULAI DI SINI",
      "TRACK {0}": "JALUR {0}",
    });
    expect(formatTrackLabel("START HERE", t)).toBe("MULAI DI SINI");
    expect(formatTrackLabel("TRACK 05", t)).toBe("JALUR 05");
  });
});

describe("translations/<locale>.json", () => {
  const read = (locale: string) =>
    JSON.parse(
      readFileSync(
        new URL(`./translations/${locale}.json`, import.meta.url),
        "utf8",
      ),
    ) as Record<string, string>;
  const english = read(localeConfig.defaultLocale);
  const placeholders = (text: string) =>
    (text.match(/\{\d+\}/g) ?? []).sort().join(" ");

  it("lists each English source text as its own value", () => {
    for (const [source, value] of Object.entries(english)) {
      expect(value).toBe(source);
    }
  });

  for (const locale of localeCodes) {
    if (locale === localeConfig.defaultLocale) continue;
    it(`gives ${locale} every key, non-empty, with its placeholders`, () => {
      const messages = read(locale);
      expect(Object.keys(messages).sort()).toEqual(Object.keys(english).sort());
      for (const [source, value] of Object.entries(messages)) {
        expect(value.trim(), source).not.toBe("");
        expect(placeholders(value), source).toBe(placeholders(source));
      }
    });
  }
});
