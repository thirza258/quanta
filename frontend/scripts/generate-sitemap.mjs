import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const candidateCurriculumPaths = [
  path.resolve(__dirname, "../../content/catalog/curriculum.json"),
  path.resolve(__dirname, "../content/catalog/curriculum.json"),
  path.resolve(process.cwd(), "content/catalog/curriculum.json"),
  path.resolve(process.cwd(), "../content/catalog/curriculum.json"),
];

const curriculumPath = candidateCurriculumPaths.find((p) => fs.existsSync(p));
if (!curriculumPath) {
  console.error("Could not find curriculum.json in any expected path.");
  process.exit(1);
}

const rawCatalog = fs.readFileSync(curriculumPath, "utf-8");
const tracks = JSON.parse(rawCatalog);

// The locale list the app uses (src/i8n/config.ts reads the same file).
const localeRegistry = JSON.parse(
  fs.readFileSync(path.resolve(__dirname, "../src/i8n/locales.json"), "utf-8"),
);
const indexableLocales = Object.entries(localeRegistry.locales)
  .filter(([, locale]) => locale.indexable)
  .map(([code, locale]) => ({ code, ...locale }));
const defaultLocale = {
  code: localeRegistry.defaultLocale,
  ...localeRegistry.locales[localeRegistry.defaultLocale],
};

const rawBaseUrl =
  process.env.SITE_URL || process.env.VITE_SITE_URL || localeRegistry.siteUrl;
const baseUrl = rawBaseUrl.replace(/\/+$/, "");
const lastmod = new Date().toISOString().slice(0, 10);

const urls = [
  { loc: "/", changefreq: "weekly", priority: "1.0" },
  { loc: `/curriculum`, changefreq: "weekly", priority: "0.9" },
  { loc: `/course-map`, changefreq: "weekly", priority: "0.9" },
  { loc: `/pathways`, changefreq: "weekly", priority: "0.8" },
  { loc: `/specializations`, changefreq: "weekly", priority: "0.8" },
  { loc: `/certifications`, changefreq: "weekly", priority: "0.8" },
  { loc: `/verify`, changefreq: "monthly", priority: "0.6" },
  { loc: `/simulator`, changefreq: "weekly", priority: "0.8" },
  { loc: `/simulator/terminal`, changefreq: "monthly", priority: "0.6" },
  { loc: `/workbench`, changefreq: "weekly", priority: "0.8" },
  { loc: `/notebook`, changefreq: "monthly", priority: "0.7" },
  { loc: `/experiments`, changefreq: "monthly", priority: "0.7" },
  { loc: `/research`, changefreq: "monthly", priority: "0.7" },
  { loc: `/research/new`, changefreq: "monthly", priority: "0.6" },
  { loc: `/library`, changefreq: "monthly", priority: "0.7" },
  { loc: `/resources`, changefreq: "monthly", priority: "0.7" },
  { loc: `/methodology`, changefreq: "monthly", priority: "0.7" },
  { loc: `/privacy`, changefreq: "monthly", priority: "0.5" },
  { loc: `/terms`, changefreq: "monthly", priority: "0.5" },
];

for (const track of tracks) {
  if (track.id) {
    urls.push({
      loc: `/curriculum/${encodeURIComponent(track.id)}`,
      changefreq: "weekly",
      priority: "0.8",
    });
    if (track.certificate && track.certificate.enabled !== false) {
      urls.push({
        loc: `/certifications/course/${encodeURIComponent(track.id)}`,
        changefreq: "monthly",
        priority: "0.7",
      });
    }
  }

  for (const mod of track.modules || []) {
    if (mod.id) {
      urls.push({
        loc: `/learn/${encodeURIComponent(mod.id)}`,
        changefreq: "monthly",
        priority: "0.6",
      });
    }
  }

  for (const exam of track.exams || []) {
    if (exam.id) {
      urls.push({
        loc: `/exams/${encodeURIComponent(exam.id)}`,
        changefreq: "monthly",
        priority: "0.5",
      });
    }
  }
}

function xmlEscape(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/'/g, "&apos;")
    .replace(/"/g, "&quot;")
    .replace(/>/g, "&gt;")
    .replace(/</g, "&lt;");
}

/** The absolute URL of an app path in a locale: `/ja/curriculum`, `/ja`. */
function localizedUrl(appPath, locale) {
  if (!locale.pathSegment) return `${baseUrl}${appPath}`;
  const prefix = `/${locale.pathSegment}`;
  return `${baseUrl}${appPath === "/" ? prefix : `${prefix}${appPath}`}`;
}

/**
 * One sitemap for every locale. Each URL lists all its language versions,
 * itself included, and `x-default` (English), as Google's hreflang sitemap
 * format requires.
 */
const xmlLines = [
  '<?xml version="1.0" encoding="UTF-8"?>',
  '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">',
];
for (const locale of indexableLocales) {
  for (const entry of urls) {
    xmlLines.push("  <url>");
    xmlLines.push(
      `    <loc>${xmlEscape(localizedUrl(entry.loc, locale))}</loc>`,
    );
    for (const alternate of indexableLocales) {
      xmlLines.push(
        `    <xhtml:link rel="alternate" hreflang="${alternate.hreflang}" href="${xmlEscape(localizedUrl(entry.loc, alternate))}"/>`,
      );
    }
    xmlLines.push(
      `    <xhtml:link rel="alternate" hreflang="x-default" href="${xmlEscape(localizedUrl(entry.loc, defaultLocale))}"/>`,
    );
    xmlLines.push(`    <lastmod>${lastmod}</lastmod>`);
    xmlLines.push(`    <changefreq>${entry.changefreq}</changefreq>`);
    xmlLines.push(`    <priority>${entry.priority}</priority>`);
    xmlLines.push("  </url>");
  }
}
xmlLines.push("</urlset>\n");
const xmlContent = xmlLines.join("\n");

const candidateOutDirs = [
  path.resolve(__dirname, "../public"),
  path.resolve(process.cwd(), "frontend/public"),
  path.resolve(process.cwd(), "public"),
];

let targetDir = candidateOutDirs.find((d) => fs.existsSync(d));
if (!targetDir) {
  targetDir = path.resolve(__dirname, "../public");
  fs.mkdirSync(targetDir, { recursive: true });
}

const targetFile = path.join(targetDir, "sitemap.xml");
fs.writeFileSync(targetFile, xmlContent, "utf-8");

const distDir = path.resolve(__dirname, "../dist");
if (fs.existsSync(distDir)) {
  fs.writeFileSync(path.join(distDir, "sitemap.xml"), xmlContent, "utf-8");
}

console.log(
  `Generated ${urls.length * indexableLocales.length} URLs (${urls.length} pages x ${indexableLocales.length} locales) in sitemap for ${baseUrl} -> ${targetFile}`,
);
