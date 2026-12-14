/**
 * Locale support at build time.
 *
 * Serves `virtual:i8n-messages`, a map of one lazy loader per non-default
 * locale, and `virtual:i8n-messages/<locale>`, that locale's UI messages. A
 * locale's messages are the curated `src/i8n/translations/<locale>.json`,
 * plus the entries of its generated `src/i8n/locales/<locale>/ui.json` whose
 * English text the source passes to `t("…")` as a literal. The generated file
 * holds every string in the source (about 5,000), and the page waits for this
 * chunk before its first render, so the rest stays out.
 *
 * After a build it writes `dist/<segment>/index.html` for each non-default
 * locale: the same app shell with `<html lang>`, the title, the description and
 * `og:locale` in that language, so a crawler that does not run scripts still
 * reads the page's language. The web server returns it for every URL under the
 * locale's prefix (see `deploy/nginx.conf`).
 */
import {
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";
import { localeCodes, localeConfig, type LocaleCode } from "../src/i8n/config";
import { SITE_DESCRIPTION, SITE_TITLE } from "../src/i8n/seo";

const I8N_DIRECTORY = fileURLToPath(new URL("../src/i8n/", import.meta.url));
const SOURCE_DIRECTORY = fileURLToPath(new URL("../src/", import.meta.url));
const LITERAL_CALL = /\bt\(\s*"((?:[^"\\\n]|\\.)*)"/g;

/** English text passed to `t()` as a literal anywhere in the app source. */
export function literalMessageKeys(directory = SOURCE_DIRECTORY): Set<string> {
  const keys = new Set<string>();
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) {
      if (entry.name !== "node_modules")
        literalMessageKeys(path).forEach((key) => keys.add(key));
      continue;
    }
    if (!/\.tsx?$/.test(entry.name) || /\.test\.tsx?$/.test(entry.name))
      continue;
    for (const match of readFileSync(path, "utf8").matchAll(LITERAL_CALL)) {
      keys.add(JSON.parse(`"${match[1]}"`) as string);
    }
  }
  return keys;
}
const MODULE = "virtual:i8n-messages";

const translatedLocales = localeCodes.filter(
  (code) => code !== localeConfig.defaultLocale,
);

/** The curated, reviewed messages of one locale: English text to translation. */
function curatedPath(locale: LocaleCode) {
  return join(
    I8N_DIRECTORY,
    localeConfig.resourceTemplates.translations.replace("{locale}", locale),
  );
}

function generatedPath(locale: LocaleCode) {
  return join(
    I8N_DIRECTORY,
    localeConfig.resourceTemplates.ui.replace("{locale}", locale),
  );
}

export function messagesFor(locale: LocaleCode): Record<string, string> {
  const messages: Record<string, string> = {};
  const generated = generatedPath(locale);
  if (existsSync(generated)) {
    const entries = JSON.parse(readFileSync(generated, "utf8")) as Record<
      string,
      string
    >;
    for (const key of literalMessageKeys()) {
      if (entries[key]) messages[key] = entries[key];
    }
  }
  const curated = curatedPath(locale);
  if (existsSync(curated)) {
    const entries = JSON.parse(readFileSync(curated, "utf8")) as Record<
      string,
      string
    >;
    for (const [source, value] of Object.entries(entries)) {
      if (value) messages[source] = value;
    }
  }
  return messages;
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

/** The built `index.html`, with its language, title and description localized. */
export function localeShell(html: string, locale: LocaleCode): string {
  const definition = localeConfig.locales[locale];
  const messages = messagesFor(locale);
  const title = escapeHtml(messages[SITE_TITLE] ?? SITE_TITLE);
  const description = escapeHtml(
    messages[SITE_DESCRIPTION] ?? SITE_DESCRIPTION,
  );
  const replaced = html
    .replace(
      /<html lang="[^"]*"/,
      `<html lang="${definition.hreflang}" dir="${definition.direction}"`,
    )
    .replace(/<title>[\s\S]*?<\/title>/, `<title>${title}</title>`)
    .replace(
      /<meta\s+name="description"\s+content="[^"]*"\s*\/?>/,
      `<meta name="description" content="${description}" />`,
    )
    .replace(
      "</title>",
      `</title>\n    <meta property="og:locale" content="${definition.ogLocale}" />` +
        (definition.indexable
          ? ""
          : '\n    <meta name="robots" content="noindex, follow" />'),
    );
  for (const marker of [`lang="${definition.hreflang}"`, title, description]) {
    if (!replaced.includes(marker)) {
      throw new Error(`The ${locale} HTML shell is missing ${marker}`);
    }
  }
  return replaced;
}

export default function i8n(): Plugin {
  let outDir = "dist";
  return {
    name: "quanta:i8n",
    configResolved(config) {
      outDir = join(config.root, config.build.outDir);
    },
    resolveId(id) {
      if (id === MODULE || id.startsWith(`${MODULE}/`)) return `\0${id}`;
      return null;
    },
    load(id) {
      if (!id.startsWith(`\0${MODULE}`)) return null;
      if (id === `\0${MODULE}`) {
        const entries = translatedLocales
          .map(
            (code) =>
              `  ${JSON.stringify(code)}: () => import(${JSON.stringify(`${MODULE}/${code}`)}),`,
          )
          .join("\n");
        return `export const loaders = {\n${entries}\n};\n`;
      }
      const locale = id.slice(`\0${MODULE}/`.length) as LocaleCode;
      if (!translatedLocales.includes(locale)) {
        throw new Error(`Unknown locale module ${id}`);
      }
      for (const path of [curatedPath(locale), generatedPath(locale)]) {
        if (existsSync(path)) this.addWatchFile(path);
      }
      const json = JSON.stringify(messagesFor(locale));
      return `export default /* @__PURE__ */ JSON.parse(${JSON.stringify(json)});\n`;
    },
    writeBundle() {
      const index = join(outDir, "index.html");
      if (!existsSync(index)) return;
      const html = readFileSync(index, "utf8");
      for (const locale of translatedLocales) {
        const target = join(
          outDir,
          localeConfig.locales[locale].pathSegment,
          "index.html",
        );
        mkdirSync(dirname(target), { recursive: true });
        writeFileSync(target, localeShell(html, locale));
      }
    },
  };
}
