import ts from "typescript";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const scriptDirectory = dirname(fileURLToPath(import.meta.url));
const sourceDirectory = resolve(scriptDirectory, "../../");
const outputPath = resolve(scriptDirectory, "../ui.en.json");
const files = [];

function collectFiles(directory) {
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) {
      // The locale runtime under i8n/ renders text too (the language
      // switcher, the site title); only its generator tools are skipped.
      if (path === join(sourceDirectory, "i8n", "tools")) continue;
      collectFiles(path);
    } else if (/\.(tsx?|jsx?)$/.test(path) && !/\.(test|spec)\./.test(path)) {
      files.push(path);
    }
  }
}

const messages = new Map();
const displayProperties = new Set([
  "alt",
  "aria-description",
  "aria-label",
  "aria-roledescription",
  "aria-valuetext",
  "caption",
  "description",
  "emptyMessage",
  "errorMessage",
  "heading",
  "helpText",
  "hint",
  "label",
  "message",
  "placeholder",
  "summary",
  "title",
  "tooltip",
]);

function normalized(text) {
  return text.replace(/\s+/g, " ").trim();
}

function isHumanText(text, force = false) {
  const value = normalized(text);
  if (!value || !/[A-Za-z\u00c0-\u024f\u0370-\u03ff\u0400-\u04ff]/u.test(value)) {
    return false;
  }
  if (/^(?:\.{1,2}\/|@\/|\/|https?:\/\/)/iu.test(value)) return false;
  if (/^(?:var|calc|rgba?|hsla?)\(/iu.test(value)) return false;
  if (force || /\s/u.test(value) || /[.!?…:;()[\]]/u.test(value)) return true;
  return /^[A-Z][a-z\u00c0-\u024f]{1,}$/u.test(value);
}

function add(text, file, force = false) {
  const value = normalized(text);
  if (!isHumanText(value, force)) return;
  const locations = messages.get(value) ?? new Set();
  locations.add(file.replace(`${sourceDirectory}/`, ""));
  messages.set(value, locations);
}

function templateMessage(node, sourceFile) {
  if (ts.isNoSubstitutionTemplateLiteral(node)) return node.text;
  if (!ts.isTemplateExpression(node)) return undefined;
  let result = node.head.text;
  node.templateSpans.forEach((span, index) => {
    result += `{${index}}${span.literal.text}`;
  });
  return result;
}

collectFiles(sourceDirectory);
for (const path of files) {
  const source = readFileSync(path, "utf8");
  const kind = path.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS;
  const sourceFile = ts.createSourceFile(path, source, ts.ScriptTarget.Latest, true, kind);
  const relativePath = path.replace(`${sourceDirectory}/`, "");

  function visit(node, ignoreSubtree = false) {
    const nonDisplayJsxAttribute =
      ts.isJsxAttribute(node) && !displayProperties.has(node.name.getText(sourceFile));
    const isStyleAttribute =
      (ts.isJsxAttribute(node) && ["class", "className", "style"].includes(node.name.getText(sourceFile))) ||
      (ts.isPropertyAssignment(node) &&
        ["class", "className", "style"].includes(
          node.name.getText(sourceFile).replace(/^[\"']|[\"']$/g, ""),
        ));
    const isModulePath =
      ts.isImportDeclaration(node) ||
      ts.isExportDeclaration(node) ||
      (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword);
    ignoreSubtree ||= nonDisplayJsxAttribute || isStyleAttribute || isModulePath;
    if (ignoreSubtree) {
      ts.forEachChild(node, (child) => visit(child, true));
      return;
    }

    if (ts.isJsxText(node)) add(node.text, relativePath, true);

    if (ts.isJsxAttribute(node)) {
      const name = node.name.getText(sourceFile);
      const initializer = node.initializer;
      if (displayProperties.has(name) && initializer) {
        if (ts.isStringLiteral(initializer)) add(initializer.text, relativePath, true);
        const template = templateMessage(initializer, sourceFile);
        if (template !== undefined) add(template, relativePath, true);
      }
    }

    if (ts.isPropertyAssignment(node)) {
      const name = node.name.getText(sourceFile).replace(/^['"]|['"]$/g, "");
      if (displayProperties.has(name)) {
        if (ts.isStringLiteral(node.initializer)) add(node.initializer.text, relativePath, true);
        const template = templateMessage(node.initializer, sourceFile);
        if (template !== undefined) add(template, relativePath, true);
      }
    }

    if (ts.isStringLiteral(node)) add(node.text, relativePath);
    const template = templateMessage(node, sourceFile);
    if (template !== undefined) add(template, relativePath);

    ts.forEachChild(node, (child) => visit(child, false));
  }

  visit(sourceFile);
}

const output = Object.fromEntries(
  [...messages.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([message, locations]) => [message, [...locations].sort()]),
);
writeFileSync(outputPath, `${JSON.stringify(output, null, 2)}\n`);
console.log(`Extracted ${Object.keys(output).length} UI messages to ${outputPath}`);
