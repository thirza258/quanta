import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { localeCodes, localeConfig } from "./config";
import {
  alternateLinks,
  canonicalUrl,
  localeFromPath,
  localizeHref,
  localizePath,
} from "./routing";

describe("localeFromPath", () => {
  it("leaves an English path unprefixed", () => {
    expect(localeFromPath("/curriculum/c-1")).toEqual({
      locale: "en",
      basename: "",
      path: "/curriculum/c-1",
    });
  });

  it("reads the locale from the first segment", () => {
    expect(localeFromPath("/ja/learn/1.1")).toEqual({
      locale: "ja",
      basename: "/ja",
      path: "/learn/1.1",
    });
    expect(localeFromPath("/zh-cn")).toEqual({
      locale: "zh-CN",
      basename: "/zh-cn",
      path: "/",
    });
  });

  it("matches whole segments only, in their URL spelling", () => {
    expect(localeFromPath("/identity").locale).toBe("en");
    expect(localeFromPath("/zh-CN/curriculum").locale).toBe("en");
  });
});

describe("localizePath", () => {
  it("puts a locale's home at its bare prefix", () => {
    expect(localizePath("/", "ru")).toBe("/ru");
    expect(localizePath("/curriculum", "ru")).toBe("/ru/curriculum");
    expect(localizePath("/curriculum", "en")).toBe("/curriculum");
  });
});

describe("localizeHref", () => {
  it("moves app links under the locale", () => {
    expect(localizeHref("/learn/2.1#exercise", "id")).toBe(
      "/id/learn/2.1#exercise",
    );
    expect(localizeHref("/research?tab=runs", "id")).toBe(
      "/id/research?tab=runs",
    );
  });

  it("leaves external, API, static and already localized links alone", () => {
    for (const href of [
      "https://example.com/learn",
      "//cdn.example.com/x",
      "#section",
      "/api/v1/research/runs/1",
      "/course-assets/c-hpc-trading/README.md",
      "/third-party-notices.txt",
      "/id/learn/1.1",
    ]) {
      expect(localizeHref(href, "id")).toBe(href);
    }
    expect(localizeHref("/learn/1.1", "en")).toBe("/learn/1.1");
  });
});

describe("canonical and alternate URLs", () => {
  const site = "https://example.test/";

  it("is absolute and self-referencing", () => {
    expect(canonicalUrl("/curriculum", "es", site)).toBe(
      "https://example.test/es/curriculum",
    );
    expect(canonicalUrl("/", "en", site)).toBe("https://example.test/");
  });

  it("lists every indexable locale and x-default", () => {
    const links = alternateLinks("/curriculum", site);
    const indexable = localeCodes.filter(
      (code) => localeConfig.locales[code].indexable,
    );
    expect(links).toHaveLength(indexable.length + 1);
    expect(links).toContainEqual({
      hreflang: "zh-CN",
      href: "https://example.test/zh-cn/curriculum",
    });
    expect(links.at(-1)).toEqual({
      hreflang: "x-default",
      href: "https://example.test/curriculum",
    });
  });
});

describe("locale registry", () => {
  it("does not shadow a top-level app route", () => {
    const routes = readFileSync(
      new URL("../app/App.tsx", import.meta.url),
      "utf8",
    );
    for (const code of localeCodes) {
      const segment = localeConfig.locales[code].pathSegment;
      if (segment) expect(routes).not.toContain(`path="${segment}`);
    }
  });

  it("matches the locale prefixes the web server routes", () => {
    const nginx = readFileSync(
      new URL("../../deploy/nginx.conf", import.meta.url),
      "utf8",
    );
    const served = nginx.match(/location ~ \^\/\(([^)]+)\)\(\?:\/\|\$\)/)?.[1];
    const segments = localeCodes
      .map((code) => localeConfig.locales[code].pathSegment)
      .filter(Boolean);
    expect(served?.split("|").sort()).toEqual(segments.sort());
  });
});
